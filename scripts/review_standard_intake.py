#!/usr/bin/env python3
"""Work through the intake queue. Only send counts to public job logs."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.models.base import SessionLocal, database_is_configured  # noqa: E402
from app.models.models import StandardIntakeModel, StandardV2Model  # noqa: E402
from app.services.standard_intake import approve, process_one  # noqa: E402
from app.sources.csres import CsresSource  # noqa: E402
from app.sources.ndls import NdlsSource  # noqa: E402


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("process", "has-staged", "finish", "pending", "approve", "reject"))
    cli.add_argument("--id", type=int)
    cli.add_argument("--limit", type=int, choices=range(1, 21), default=10)
    args = cli.parse_args()
    if not database_is_configured():
        cli.error("configured database required")
    with SessionLocal() as db:
        if args.action == "pending":
            rows = db.query(StandardIntakeModel).filter_by(status="review").order_by(StandardIntakeModel.id).limit(args.limit)
            print(json.dumps([{"id": i.id, "code": i.code, "name": i.name, "reason": i.reason} for i in rows], ensure_ascii=False))
        elif args.action in ("approve", "reject"):
            item = db.query(StandardIntakeModel).filter_by(id=args.id, status="review").with_for_update().first()
            if item is None:
                cli.error("request not pending")
            try:
                if args.action == "approve":
                    approve(db, item)
                else:
                    item.status, item.reason = "rejected", "owner_rejected"
                db.commit()
            except ValueError as exc:
                cli.error(str(exc))
        elif args.action == "has-staged":
            print("true" if db.query(StandardIntakeModel.id).filter_by(status="staged").first() else "false")
        elif args.action == "finish":
            for item in db.query(StandardIntakeModel).filter_by(status="staged"):
                if db.query(StandardV2Model.id).filter_by(base_code=item.code, normalized_name=item.name_key).first():
                    item.status = "listed"
            db.commit()
        else:
            source = CsresSource(min_interval=1.5, timeout=8)
            source.max_retries = 0
            fallback = NdlsSource(min_interval=1.5, timeout=10)
            logging.disable(logging.CRITICAL)
            queue = db.query(StandardIntakeModel).filter_by(status="queued").order_by(
                StandardIntakeModel.attempts, StandardIntakeModel.id
            ).limit(args.limit).with_for_update(skip_locked=True).all()
            for item in queue:
                process_one(db, item, source, fallback)
            db.commit()
            print(json.dumps({"processed": len(queue)}))


if __name__ == "__main__":
    main()
