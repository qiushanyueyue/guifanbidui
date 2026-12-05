"""Explicit user requests for adding missing standard identities."""

from __future__ import annotations

import re
from datetime import timedelta
from urllib.parse import urlsplit

from sqlalchemy import func, text

from app.models.enums import StandardStatus
from app.models.models import StandardIntakeModel, StandardV2Model
from app.services.standard_normalizer import normalized_name, parse_standard_code
from app.sources.base import SourceError
from app.sync.v2_pipeline import stage_record
from app.timeutil import utc_now


class QueueFull(Exception):
    pass


def submit(db, *, raw_code: str, raw_name: str):
    code = raw_code.strip()
    name = raw_name.strip()
    if not re.fullmatch(r"[A-Za-z0-9建标\s/().:：\-－–—]{3,100}", code) or not re.search(r"\d", code):
        raise ValueError("请填写完整规范编号")
    if not 2 <= len(name) <= 150 or re.search(r"[\r\n<>]|https?://", name, re.I):
        raise ValueError("请只填写规范名称")
    parsed = parse_standard_code(code)
    # Leave unrecognized provider-specific identifiers intact for manual review.
    code = parsed.normalized if parsed and len(parsed.raw) == len(code) else code
    key = normalized_name(name)
    if not key:
        raise ValueError("请填写规范名称")
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(65487321)"))
    if db.query(StandardV2Model.id).filter_by(base_code=code, normalized_name=key).first():
        return "already_listed"
    if db.query(StandardIntakeModel.id).filter_by(code=code, name_key=key).first():
        return "already_requested"
    used = db.query(func.count(StandardIntakeModel.id)).filter(
        StandardIntakeModel.created_at >= utc_now() - timedelta(days=1)
    ).scalar()
    if used >= 100:
        raise QueueFull
    db.add(StandardIntakeModel(code=code, name=name, name_key=key))
    db.commit()
    return "queued"


def _known_detail_url(value: str | None) -> bool:
    u = urlsplit(value or "")
    return (u.netloc == "www.csres.com" and u.scheme in {"http", "https"} and not u.query and not u.fragment
            and bool(re.fullmatch(r"/detail/\d+\.html", u.path)))


def process_one(db, item, source, fallback=None):
    item.attempts += 1
    try:
        candidates = [r for r in source.search(item.code) if r.normalized_code == item.code
                      and normalized_name(r.name) == item.name_key and _known_detail_url(r.source_url)]
        by_url = {r.source_url: r for r in candidates}
        if len(by_url) > 1:
            item.status, item.reason = "review", "ambiguous"
            return
        if by_url:
            url = next(iter(by_url))
            detail = source.fetch_detail(url)
        else:
            detail = fallback.verify_registered(item.code, item.name) if fallback else None
            url = detail.source_url if detail else None
        if (detail is None or detail.normalized_code != item.code or normalized_name(detail.name) != item.name_key
                or detail.status in {StandardStatus.UNKNOWN, StandardStatus.CONFLICT}):
            item.status, item.reason = "review", "detail_unconfirmed" if by_url else "no_exact_match"
            return
    except SourceError:
        item.reason = "source_unavailable"
        if item.attempts >= 3:
            item.status = "review"
        return
    stage_record(db, source_name=detail.source_name, source_url=url, source_record_id=url.rsplit("/", 1)[-1],
                 raw_code=detail.normalized_code, raw_name=detail.name, raw_status=detail.source_status,
                 raw_edition=detail.edition, raw_publish_date=detail.publish_date, raw_implement_date=detail.implement_date,
                 raw_abolish_date=detail.abolish_date)
    item.status, item.reason, item.evidence_url = "staged", None, url


def approve(db, item):
    # Inclusion confirms identity, not legal currency; no status is invented.
    parsed = parse_standard_code(item.code)
    if parsed is None or parsed.raw != item.code or not parsed.year:
        raise ValueError("请先恢复完整、可识别的编号和年份")
    stage_record(db, source_name="manual_upload", source_url=None, raw_code=item.code, raw_name=item.name,
                 raw_status=None, raw_text="owner confirmed inclusion")
    item.status, item.reason = "staged", "manual"
