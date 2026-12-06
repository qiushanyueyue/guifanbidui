#!/usr/bin/env python3
"""Plan or persist existing verified detail fields; never requests external pages."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.models.base import SessionLocal
from app.services.detail_store import materialize
from app.services.reviewed_documents import import_reviewed_documents


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="write only the supplemental detail table")
    parser.add_argument("--snapshot", type=Path, help="a separately prepared detail batch to validate against database identities")
    parser.add_argument("--reviewed-only", action="store_true", help="limit to the reviewed batch committed in this release")
    args = parser.parse_args()
    extra_snapshot = json.loads(args.snapshot.read_text(encoding="utf-8")) if args.snapshot else None
    if extra_snapshot is not None and not isinstance(extra_snapshot, dict):
        parser.error("snapshot must be a JSON object keyed by exact standard code")
    with SessionLocal() as db:
        outcome = materialize(db, apply=args.apply, extra_snapshot=extra_snapshot, reviewed_only=args.reviewed_only)
        outcome["reviewed_document_inserts"] = import_reviewed_documents(db, apply=args.apply)
        if args.apply:
            db.commit()
    print(json.dumps(outcome, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
