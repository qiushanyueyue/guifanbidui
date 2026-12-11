#!/usr/bin/env python3
"""Conservatively enrich staged Soujianzhu candidates with CSRES metadata."""

from __future__ import annotations

import argparse
from bisect import bisect_right
import json
import logging
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.models.base import SessionLocal  # noqa: E402
from app.models.models import StandardV2Model, StagingStandardModel, SyncCheckpointModel, SyncRunModel  # noqa: E402
from app.services.standard_normalizer import (  # noqa: E402
    code_identity,
    code_year_aliases,
    names_compatible,
    normalize_standard_code,
    normalized_name,
)
from app.sources.base import ParseError, SourceError  # noqa: E402
from app.sources.csres import CsresSource, SEARCH_URL  # noqa: E402
from app.sources.ndls import DETAIL_IDS, NdlsSource  # noqa: E402
from app.sync.v2_pipeline import stage_record  # noqa: E402
from app.timeutil import utc_now  # noqa: E402


def resume_start(*, candidate_count: int, checkpoint_offset: int | None) -> int:
    """Return a bounded cursor and start a new verification cycle at EOF."""

    if candidate_count <= 0:
        return 0
    offset = max(0, checkpoint_offset or 0)
    return 0 if offset >= candidate_count else offset


def unresolved_unknown_codes(unknown_codes: set[str], resolved_codes: set[str]) -> set[str]:
    """Avoid rechecking an unknown base identity after a verified edition exists."""

    return unknown_codes - resolved_codes


def unknown_resume_start(codes: list[str], last_code: str | None) -> int:
    """Advance a sorted unresolved queue even when resolved rows disappear."""
    index = bisect_right(codes, last_code) if last_code else 0
    return index if index < len(codes) else 0


def registered_supplement(codes: list[str], regular: list[str]) -> list[str]:
    """Add a small, verified-source queue without moving the main rotation cursor."""
    taken = set(regular)
    return [code for code in codes if code in DETAIL_IDS and code not in taken][:6]


def _best_exact(records, code: str, expected_name: str):
    exact = [row for row in records if row.normalized_code == code]
    if not exact:
        aliases = code_year_aliases(code)
        # Older catalogues print 1990s editions as two digits (CJJ 46-91).
        exact = [row for row in records if row.normalized_code in aliases]
    if not exact:
        identity = code_identity(code)
        if identity is None or not identity[2]:
            return None
        # A prefix variant (GB -> GB/T after the 2017 consolidation, JGT ->
        # JG/T, DB -> DB/T) with the same serial and year. Outside the GB
        # family the title must also agree, since the prefix is all we have.
        exact = [
            row for row in records
            if code_identity(row.normalized_code) == identity
            and (identity[0] == "GB" or names_compatible(row.name, expected_name))
        ]
        if not exact:
            return None
    non_translations = [row for row in exact if "英文版" not in row.name]
    candidates = non_translations or exact
    wanted_name = normalized_name(expected_name)
    return sorted(candidates, key=lambda row: (normalized_name(row.name) != wanted_name, len(row.name)))[0]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--run-id-file", type=Path, help="write this batch ID for the post-publication quality gate")
    parser.add_argument(
        "--unknown-only",
        action="store_true",
        help="prioritize only currently published unknown standards; each publish pass removes resolved rows",
    )
    parser.add_argument(
        "--code",
        action="append",
        default=[],
        help="verify one exact code (repeatable), including codes absent from Soujianzhu",
    )
    parser.add_argument("--ndls-fallback", action="store_true", help="check reviewed NDLS records after an exact CSRES miss")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    delay = float(os.getenv("CRAWLER_DELAY_SECONDS", "1.2"))
    adapter = CsresSource(min_interval=max(0.8, delay), timeout=12)
    fallback = NdlsSource(min_interval=max(0.8, delay), timeout=10) if args.ndls_fallback else None
    fallback_hits = 0
    with SessionLocal() as db:
        candidates = (
            db.query(StagingStandardModel)
            .filter(StagingStandardModel.source_name == "soujianzhu")
            .filter(StagingStandardModel.raw_code.isnot(None))
            .order_by(StagingStandardModel.id)
            .all()
        )
        unique: dict[str, StagingStandardModel] = {}
        for candidate in candidates:
            code = normalize_standard_code(candidate.raw_code)
            if code:
                unique.setdefault(code, candidate)
        explicit_codes = [normalize_standard_code(code) for code in args.code]
        if explicit_codes:
            codes = list(dict.fromkeys(code for code in explicit_codes if code))
        elif args.unknown_only:
            unknown_codes = {
                row.base_code
                for row in db.query(StandardV2Model.base_code)
                .filter(StandardV2Model.status == "unknown")
                .all()
            }
            resolved_codes = {
                row.base_code
                for row in db.query(StandardV2Model.base_code)
                .filter(StandardV2Model.status != "unknown")
                .all()
            }
            unresolved = unresolved_unknown_codes(unknown_codes, resolved_codes)
            codes = sorted(code for code in unique if code in unresolved)
        else:
            codes = list(unique)
        checkpoint_scope = "verify_v2_unknown" if args.unknown_only else "verify_v2"
        checkpoint = (
            db.query(SyncCheckpointModel)
            .filter(SyncCheckpointModel.source_name == "csres")
            .filter(SyncCheckpointModel.scope == checkpoint_scope)
            .first()
        )
        explicit_mode = bool(explicit_codes)
        start = 0
        if args.resume and not explicit_mode:
            start = (
                unknown_resume_start(codes, checkpoint.last_record_id if checkpoint else None)
                if args.unknown_only
                else resume_start(candidate_count=len(codes), checkpoint_offset=checkpoint.page_number if checkpoint else None)
            )
        regular = codes[start : start + max(1, args.limit)]
        supplemental = registered_supplement(codes, regular) if fallback and args.unknown_only and not explicit_mode else []
        selected = regular + supplemental
        run = SyncRunModel(
            source="csres",
            mode=(
                "verify_v2_explicit"
                if explicit_mode
                else "verify_v2_unknown"
                if args.unknown_only
                else "verify_v2"
            ),
            status="running",
            found=len(selected),
        )
        db.add(run)
        db.commit()
        if args.run_id_file:
            args.run_id_file.write_text(str(run.id), encoding="utf-8")
        for offset, code in enumerate(selected, start=start):
            candidate = unique.get(code)
            expected_name = candidate.raw_name if candidate is not None else ""
            try:
                search_rows = adapter.search(code)
                logging.info("CSRES search code=%s result=%s count=%s", code, "results" if search_rows else "empty", len(search_rows))
                record = _best_exact(search_rows, code, expected_name or "")
                if record is None and fallback is not None:
                    try:
                        record = fallback.verify_registered(code, expected_name or "")
                    except SourceError as exc:
                        logging.warning("NDLS fallback code=%s result=%s", code, exc.category)
                    if record is not None:
                        fallback_hits += 1
                        logging.info("NDLS fallback code=%s result=verified", code)
                if record is None:
                    failed, _ = stage_record(
                        db,
                        source_name="csres",
                        source_url=f"{SEARCH_URL}?keyword={code}",
                        raw_code=code,
                        raw_name=expected_name,
                        raw_text="search returned no exact code",
                        sync_run_id=run.id,
                    )
                    failed.parse_status = "not_found"
                    failed.parse_error = "NotFound: exact normalized code absent"
                    run.failed += 1
                else:
                    search_status = record.source_status
                    if record.source_name == "csres" and record.source_url:
                        try:
                            detail = adapter.fetch_detail(record.source_url)
                            if detail is not None:
                                if detail.normalized_code != record.normalized_code:
                                    logging.warning("CSRES detail result=identity_mismatch expected=%s observed=%s", record.normalized_code, detail.normalized_code)
                                    raise ParseError("CSRES detail identity differs from search", source="csres")
                                detail.source_status = detail.source_status or search_status
                                if expected_name and normalized_name(detail.name) != normalized_name(expected_name):
                                    detail.name = record.name
                                record = detail
                        except SourceError as exc:
                            logging.warning("CSRES detail fallback code=%s error=%s", code, exc.category)
                    staged, inserted = stage_record(
                        db,
                        source_name=record.source_name,
                        source_url=record.source_url,
                        source_record_id=(record.source_url or "").rsplit("/", 1)[-1],
                        raw_code=record.normalized_code,
                        raw_name=record.name,
                        raw_edition=record.edition,
                        raw_status=str(record.source_status or ""),
                        raw_text=json.dumps(record.raw_payload, ensure_ascii=False, sort_keys=True),
                        raw_publish_date=record.publish_date,
                        raw_implement_date=record.implement_date,
                        raw_abolish_date=record.abolish_date,
                        raw_relation_text=(record.raw_payload or {}).get("raw_replacement_text"),
                        sync_run_id=run.id,
                    )
                    staged.parse_status = "pending"
                    # A successful fresh fetch may have unchanged content.
                    # Only this verified path refreshes the observation time.
                    staged.fetched_at = utc_now()
                    run.inserted += int(inserted)
                    run.unchanged += int(not inserted)
                if record is None:
                    logging.info("CSRES verification code=%s result=not_found_exact", code)
            except SourceError as exc:
                logging.warning("CSRES verification code=%s result=%s", code, exc.category)
                failed, _ = stage_record(
                    db,
                    source_name="csres",
                    source_url=f"{SEARCH_URL}?keyword={code}",
                    raw_code=code,
                    raw_name=expected_name,
                    raw_text=f"source error: {exc.category}",
                    sync_run_id=run.id,
                )
                failed.parse_status = "failed"
                failed.parse_error = f"{exc.category}: {exc.__class__.__name__}"
                run.failed += 1
            if not explicit_mode and offset < start + len(regular):
                if checkpoint is None:
                    checkpoint = SyncCheckpointModel(source_name="csres", scope=checkpoint_scope)
                    db.add(checkpoint)
                checkpoint.page_number = offset + 1
                checkpoint.last_record_id = code
                checkpoint.status = "running"
                checkpoint.updated_at = utc_now()
            db.commit()
        run.finished_at = utc_now()
        run.status = "success" if run.failed == 0 else "partial"
        if checkpoint is not None and not explicit_mode:
            checkpoint.status = "complete" if start + len(regular) >= len(codes) else "running"
        db.commit()
        print(
            {
                "run_id": run.id,
                "selected": run.found,
                "inserted": run.inserted,
                "unchanged": run.unchanged,
                "failed": run.failed,
                "ndls_verified": fallback_hits,
                "ndls_supplemental_candidates": len(supplemental),
                "next_offset": start + len(regular),
                "total_candidates": len(codes),
            }
        )
        return 0 if run.status in {"success", "partial"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
