#!/usr/bin/env python3
"""Prepare an attributed detail snapshot in small, resumable, read-only batches.

Default is an inventory, with no network or production writes. Use an explicit
list or offset to sample; results require code, name and source URL agreement.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.services.detail_metadata import CACHE, FIELDS, csres_detail_id, matching_fields
from app.services.standard_normalizer import normalize_standard_code, normalized_name
from app.sources.base import SourceError
from app.sources.csres import CsresSource


def published_inventory():
    """Enumerate the real public catalog using a read-only database session."""
    from sqlalchemy import text
    from app.models.base import SessionLocal
    from app.models.models import StandardV2Model, StandardV2SourceModel
    from app.repositories.standard_v2_repo import StandardV2Repo
    with SessionLocal() as db:
        if db.bind.dialect.name == "postgresql":
            db.execute(text("SET TRANSACTION READ ONLY"))
        elif db.bind.dialect.name == "sqlite":
            db.execute(text("PRAGMA query_only = ON"))
        else:
            raise RuntimeError("No read-only mode configured for this database")
        published = StandardV2Repo._published(db)
        sources = {}
        for sid, name, url in db.query(
            StandardV2SourceModel.standard_id, StandardV2SourceModel.source_name,
            StandardV2SourceModel.source_url,
        ).join(StandardV2Model, StandardV2SourceModel.standard_id == StandardV2Model.id).filter(
            StandardV2Model.id.in_(published.with_entities(StandardV2Model.id).statement)
        ):
            sources.setdefault(sid, []).append({"source_name": name, "source_url": url})
        for row in published:
            yield {"code": row.code, "name": row.name, "edition": row.edition,
                   "publish_date": row.publish_date, "implement_date": row.implement_date,
                   "issuing_authority": row.issuing_authority, "sources": sources.get(row.id, [])}


def candidates(rows):
    by_code = {}
    for row in rows:
        code = row["code"]
        group = by_code.setdefault(code, {"code": code, "name": row["name"], "urls": set(), "row": row})
        if (normalized_name(group["name"]) != normalized_name(row["name"]) or
                group["row"].get("edition") != row.get("edition")):
            group["conflict"] = True
            continue
        group["urls"].update(
            source["source_url"] for source in row.get("sources", [])
            if source.get("source_name") == "csres" and csres_detail_id(source.get("source_url"))
        )
    return by_code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, default=ROOT / "data/standards_v2_seed.json")
    parser.add_argument("--published-db", action="store_true", help="read the configured public catalog instead of the archived seed")
    parser.add_argument("--output", type=Path, default=CACHE)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--code", action="append", default=[])
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, choices=range(1, 11), default=5)
    args = parser.parse_args()
    rows = candidates(published_inventory() if args.published_db else json.loads(args.inventory.read_text(encoding="utf-8"))["standards"])
    snapshot = json.loads(args.output.read_text(encoding="utf-8")) if args.output.exists() else {}
    if args.fetch:
        asked = {normalize_standard_code(code) for code in args.code}
        work = [r for _, r in sorted(rows.items())
                if r["urls"] and not r.get("conflict") and
                (normalize_standard_code(r["code"]) in asked if asked else r["code"] not in snapshot)]
        client = CsresSource(timeout=8, min_interval=2)
        client.max_retries = 0
        for row in work[args.offset:args.offset + args.limit]:
            urls = row["urls"]
            if len({csres_detail_id(url) for url in urls}) != 1:
                print(f"{row['code']}: skipped, multiple detail pages")
                continue
            url = sorted(urls)[0]
            try:
                record = client.fetch_detail(url)
            except SourceError as exc:
                print(f"{row['code']}: {exc.category}")
                if exc.category == "rate_limited" or exc.status_code in (401, 403, 429):
                    break
                continue
            observed = (record.raw_payload.get("detail_metadata") or {}) if record else {}
            fields = matching_fields(row["code"], row["name"], observed, urls, edition=row["row"].get("edition"))
            if not fields:
                print(f"{row['code']}: skipped, identity/fields not verified")
                continue
            snapshot[row["code"]] = {
                **observed, "fields": fields, "checked_at": datetime.now(timezone.utc).date().isoformat()
            }
            print(f"{row['code']}: {len(fields)} verified fields")
        if snapshot:
            out = args.output.with_suffix(".tmp")
            out.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            out.replace(args.output)
    counts = Counter(field for row in snapshot.values() for field in row.get("fields", {}))
    print(json.dumps({
        "inventory_codes": len(rows),
        "with_registered_csres_detail": sum(len(r["urls"]) > 0 and not r.get("conflict") for r in rows.values()),
        "without_registered_csres_detail": sum(not r["urls"] or bool(r.get("conflict")) for r in rows.values()),
        "snapshot_codes": len(snapshot),
        "snapshot_field_counts": {field: counts[field] for field in FIELDS},
        "canonical_dates": {key: sum(bool(r["row"].get(key)) for r in rows.values())
                            for key in ("publish_date", "implement_date", "issuing_authority")},
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
