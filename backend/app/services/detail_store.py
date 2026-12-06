"""Materialize reviewed bibliographic fields, without changing status evidence."""

from __future__ import annotations

from collections import defaultdict
import json

from sqlalchemy import inspect, or_
from sqlalchemy.orm import Session

from app.models.models import StandardV2DetailModel, StandardV2Model, StandardV2SourceModel, StagingStandardModel
from app.repositories.standard_v2_repo import StandardV2Repo
from app.services.detail_metadata import clean_detail_fields, csres_detail_id, detail_snapshot, matching_fields
from app.services.reviewed_detail_metadata import REVIEWED_DETAIL_METADATA, REVIEWED_OFFICIAL_DETAIL
from app.services.standard_normalizer import normalized_name
from app.timeutil import utc_now


def detail_evidence_query(db: Session):
    return (
        db.query(StandardV2SourceModel.standard_id, StagingStandardModel.raw_text)
        .join(StagingStandardModel, StagingStandardModel.id == StandardV2SourceModel.staging_id)
        .filter(StandardV2SourceModel.source_name == "csres",
                StagingStandardModel.parse_status == "ok",
                StagingStandardModel.raw_text.like('%"detail_metadata"%'))
        .order_by(StandardV2SourceModel.fetched_at.desc(), StandardV2SourceModel.id.desc())
    )


def unpack(raw: str) -> dict:
    try:
        decoded = json.loads(raw)
    except (TypeError, ValueError):
        return {}
    value = decoded.get("detail_metadata") if isinstance(decoded, dict) else None
    return value if isinstance(value, dict) else {}


def source_records(standard, urls: set[str], observed: list[dict], *, snapshot=None):
    """Return source-attributed fields for this exact published standard/edition."""
    if standard.source_conflict or standard.status == "conflict":
        return
    official = REVIEWED_OFFICIAL_DETAIL.get(standard.code)
    if official and not standard.edition and normalized_name(official["name"]) == normalized_name(standard.name):
        yield "mohurd", official["source"], clean_detail_fields(official["fields"])

    # Keep the fields from each exact detail URL separate. Do not attach fields
    # from a similarly titled or differently revised standard.
    by_url: dict[str, dict[str, str]] = {}
    archived = (snapshot if snapshot is not None else detail_snapshot()).get(standard.code, {})
    for item in [*observed, archived]:
        data = matching_fields(standard.code, standard.name, item, urls, edition=standard.edition)
        if data:
            for key, value in data.items():
                by_url.setdefault(item["source"], {}).setdefault(key, value)
    reviewed = REVIEWED_DETAIL_METADATA.get(standard.code)
    if reviewed and not standard.edition and reviewed["source"] in urls:
        source = reviewed["source"]
        fields = by_url.setdefault(source, {})
        for key, value in clean_detail_fields(reviewed["fields"]).items():
            fields.setdefault(key, value)
        fields.setdefault("summary", reviewed["fields"]["summary"])
    if by_url:
        # Distinct registered page identities are not merged into one result.
        if len({csres_detail_id(url) for url in by_url}) == 1:
            source, fields = next(iter(by_url.items()))
            yield "csres", source, fields


def read_details(db: Session, standard: StandardV2Model, urls: set[str]) -> list[tuple[str, str, dict]]:
    if standard.source_conflict or standard.status == "conflict":
        return []
    valid_detail_ids = {csres_detail_id(url) for url in urls}
    records = []
    for row in db.query(StandardV2DetailModel).filter_by(standard_id=standard.id).all():
        if (row.standard_code != standard.code or normalized_name(row.standard_name) != normalized_name(standard.name)
                or row.edition != standard.edition):
            continue
        if row.source_name == "csres":
            detail_id = csres_detail_id(row.source_url)
            if not detail_id or detail_id not in valid_detail_ids:
                continue
        if row.source_name in {"mohurd", "csres"}:
            records.append((row.source_name, row.source_url, row.fields))
    return sorted(records, key=lambda row: 0 if row[0] == "mohurd" else 1)


def materialize(db: Session, *, apply: bool = False, extra_snapshot: dict | None = None, reviewed_only: bool = False) -> dict:
    snapshot = {**detail_snapshot(), **(extra_snapshot or {})}
    known_codes = set(snapshot) | set(REVIEWED_DETAIL_METADATA) | set(REVIEWED_OFFICIAL_DETAIL)
    published = StandardV2Repo._published(db)
    evidence = defaultdict(list)
    if not reviewed_only:
        for sid, raw in detail_evidence_query(db).filter(
            StandardV2SourceModel.standard_id.in_(published.with_entities(StandardV2Model.id).statement)
        ):
            if len(evidence[sid]) < 12:
                evidence[sid].append(unpack(raw))
    rows = (
        published.filter(or_(StandardV2Model.code.in_(known_codes),
                             StandardV2Model.id.in_(list(evidence)))).all()
    )
    ids = [row.id for row in rows]
    urls = defaultdict(set)
    for sid, url in db.query(StandardV2SourceModel.standard_id, StandardV2SourceModel.source_url).filter(
            StandardV2SourceModel.standard_id.in_(ids), StandardV2SourceModel.source_name == "csres"):
        if url:
            urls[sid].add(url)
    detail_table = inspect(db.connection()).has_table(StandardV2DetailModel.__tablename__)
    if apply and not detail_table:
        raise RuntimeError("Apply requires the additive detail schema first")
    stored = {(row.standard_id, row.source_name): row for row in
              db.query(StandardV2DetailModel).filter(StandardV2DetailModel.standard_id.in_(ids))} if detail_table else {}
    counts = {"eligible_codes": 0, "inserted": 0, "updated": 0, "unchanged": 0, "mode": "apply" if apply else "plan"}
    for standard in rows:
        records = list(source_records(standard, urls[standard.id], evidence[standard.id], snapshot=snapshot))
        if records:
            counts["eligible_codes"] += 1
        for provider, url, fields in records:
            previous = stored.get((standard.id, provider))
            if (previous is not None and previous.source_url == url
                    and previous.standard_code == standard.code
                    and previous.standard_name == standard.name
                    and previous.edition == standard.edition):
                fields = {**previous.fields, **fields}
            payload = dict(source_url=url, standard_code=standard.code, standard_name=standard.name,
                           edition=standard.edition, fields=fields)
            if previous is None:
                counts["inserted"] += 1
                if apply:
                    db.add(StandardV2DetailModel(standard_id=standard.id, source_name=provider, **payload))
            elif all(getattr(previous, k) == v for k, v in payload.items()):
                counts["unchanged"] += 1
            else:
                counts["updated"] += 1
                if apply:
                    for k, v in payload.items():
                        setattr(previous, k, v)
                    previous.stored_at = utc_now()
    return counts
