#!/usr/bin/env python3
"""Preview or stage a bounded batch from CSRES's recent additions catalogue."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from bs4 import BeautifulSoup  # noqa: E402

from app.models.enums import StandardStatus  # noqa: E402
from app.services.standard_normalizer import normalized_name, parse_standard_code  # noqa: E402
from app.sources.base import ParseError, SourceError  # noqa: E402
from app.sources.csres import BASE_URL, CsresSource, parse_csres_detail_html  # noqa: E402


@dataclass(frozen=True)
class Candidate:
    id: str
    code: str
    name: str

    @property
    def url(self) -> str:
        return f"{BASE_URL}/detail/{self.id}.html"


def parse_latest_input(html: str) -> list[Candidate]:
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else ""
    if "最新入库标准" not in title or not soup.find("b", string=re.compile(r"^\s*最新入库的标准目录\s*$")):
        raise ParseError("CSRES recent-input list structure is missing", source="csres")
    found: dict[str, Candidate] = {}
    for link in soup.find_all("a", href=re.compile(r"^/detail/\d+\.html$")):
        key = re.fullmatch(r"/detail/(\d+)\.html", link["href"])
        code, sep, name = link.get_text(strip=True).partition("\xa0")
        if not key or not sep or not name.strip():
            continue
        parsed = parse_standard_code(code.strip())
        if parsed is None or parsed.raw.strip() != code.strip() or not parsed.year:
            continue
        record = Candidate(key.group(1), parsed.normalized, name.strip())
        if record.id in found and found[record.id] != record:
            raise ParseError("CSRES recent list contains conflicting identities", source="csres")
        found[record.id] = record
    if not found:
        raise ParseError("CSRES recent-input list contains no parseable entries", source="csres")
    return list(found.values())


def _get_html(adapter: CsresSource, url: str) -> str:
    response = adapter._request("GET", url, max_retries=1, allow_redirects=False)
    if response.status_code != 200:
        raise ParseError("unexpected CSRES recent-input response", source="csres", url=url)
    return adapter.response_text(response, fallback_encoding="gb18030")


def collect(adapter: CsresSource, pages: int) -> list[Candidate]:
    found: dict[str, Candidate] = {}
    for page in range(1, pages + 1):
        for item in parse_latest_input(_get_html(adapter, f"{BASE_URL}/new/input/{page}.html")):
            if item.id in found and found[item.id] != item:
                raise ParseError("CSRES recent list changed identity across pages", source="csres")
            found[item.id] = item
    return list(found.values())


def validate_candidate(adapter: CsresSource, candidate: Candidate):
    detail = parse_csres_detail_html(_get_html(adapter, candidate.url), url=candidate.url)
    if (detail.normalized_code != candidate.code or not normalized_name(detail.name)
            or normalized_name(detail.name) != normalized_name(candidate.name)):
        raise ParseError("CSRES list and detail identity differ", source="csres", url=candidate.url)
    return detail


def stage_verified(db, candidates, *, limit: int, date, adapter: CsresSource) -> dict:
    from app.models.models import StandardV2Model, StagingStandardModel
    from app.sync.v2_pipeline import stage_record

    urls = {candidate.url for candidate in candidates}
    already = {url for (url,) in db.query(StagingStandardModel.source_url).filter(
        StagingStandardModel.source_name == "csres",
        StagingStandardModel.source_url.in_(urls),
        StagingStandardModel.parse_status.in_(("pending", "ok")),
    )} if urls else set()
    codes = {candidate.code for candidate in candidates}
    known = {code for (code,) in db.query(StandardV2Model.base_code).filter(
        StandardV2Model.base_code.in_(codes),
    )} if codes else set()
    stats = {"listed": len(candidates), "already_staged": len(already), "known_codes": len(known),
             "checked": 0, "staged": 0, "evidence_rejected": 0}
    pending = [row for row in candidates if row.url not in already and row.code not in known]
    for item in pending:
        if stats["checked"] >= limit:
            break
        if item.code in known:
            continue
        stats["checked"] += 1
        try:
            detail = validate_candidate(adapter, item)
        except SourceError as exc:
            print(json.dumps({"candidate": item.code, "result": exc.category}, ensure_ascii=False))
            stats["evidence_rejected"] += 1
            continue
        if not safe_explicit_status(detail, date):
            stats["evidence_rejected"] += 1
            continue
        _, inserted = stage_record(
            db, source_name="csres", source_url=item.url, source_record_id=item.id,
            raw_code=detail.normalized_code, raw_name=detail.name, raw_edition=detail.edition,
            raw_status=detail.source_status, raw_publish_date=detail.publish_date,
            raw_implement_date=detail.implement_date, raw_abolish_date=detail.abolish_date,
            raw_text=json.dumps({"discovery": "csres_recent_input"}, sort_keys=True),
        )
        # First rollout only adds the proven identity and explicit source status.
        # Replacement relationships remain on the existing reviewed path.
        stats["staged"] += int(inserted)
        known.add(item.code)
    db.commit()
    return stats


def safe_explicit_status(record, today) -> bool:
    from datetime import date
    if record.status in (StandardStatus.UNKNOWN, StandardStatus.CONFLICT):
        return False
    try:
        implementation = date.fromisoformat(record.implement_date) if record.implement_date else None
    except ValueError:
        return False
    if record.status == StandardStatus.CURRENT and implementation and implementation > today:
        return False
    if record.status == StandardStatus.UPCOMING and (not implementation or implementation <= today):
        return False
    return True


def main() -> int:
    from datetime import datetime
    from zoneinfo import ZoneInfo

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", type=int, choices=range(1, 6), default=2)
    parser.add_argument("--limit", type=int, choices=range(1, 21), default=10)
    parser.add_argument("--stage", action="store_true", help="write verified evidence to staging only")
    args = parser.parse_args()
    adapter = CsresSource(min_interval=1.5, timeout=10)
    try:
        candidates = collect(adapter, args.pages)
    except SourceError as exc:
        print(json.dumps({"result": exc.category, "staged": 0}))
        return 2
    if not args.stage:
        print(json.dumps({"listed": len(candidates), "staged": 0,
                          "sample": [item.__dict__ for item in candidates[:args.limit]]}, ensure_ascii=False))
        return 0
    from app.models.base import SessionLocal, database_is_configured
    if not database_is_configured():
        parser.error("--stage requires a configured database")
    with SessionLocal() as db:
        print(json.dumps(stage_verified(db, candidates, limit=args.limit,
                                       date=datetime.now(ZoneInfo("Asia/Shanghai")).date(), adapter=adapter)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
