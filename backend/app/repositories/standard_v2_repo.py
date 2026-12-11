"""Read-only repository for the published V2 standards dataset."""

from __future__ import annotations

from difflib import SequenceMatcher

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models.enums import StandardStatus, normalize_status
from app.models.models import StandardV2Model, StandardV2SourceModel
from app.repositories.standard_repo import contains_pattern
from app.services.standard_normalizer import (
    code_year_aliases,
    expand_year,
    normalize_standard_code,
    normalized_name,
    parse_edition,
    parse_standard_code,
)


class StandardV2Repo:
    @staticmethod
    def _published(db: Session):
        return db.query(StandardV2Model).filter(
            StandardV2Model.data_quality_status != "quarantined",
            or_(
                StandardV2Model.revision_year.is_(None),
                StandardV2Model.standard_year.is_(None),
                func.length(StandardV2Model.standard_year) != 4,
                StandardV2Model.revision_year >= StandardV2Model.standard_year,
            ),
        )

    @classmethod
    def get_by_id(cls, db: Session, standard_id: int) -> StandardV2Model | None:
        return cls._published(db).filter(StandardV2Model.id == standard_id).first()

    @classmethod
    def get_by_code(cls, db: Session, code: str) -> StandardV2Model | None:
        matches = cls._code_matches(db, code, limit=20)
        if not matches:
            return None
        parsed = parse_standard_code(code)
        # A citation without a year names a series, not a version: pick it only
        # when the library holds exactly one standard of that series.
        if parsed is not None and not parsed.year and len({row.base_code for row in matches}) > 1:
            return None
        return matches[0]

    @classmethod
    def code_candidates(cls, db: Session, code: str) -> list[StandardV2Model]:
        """One row per standard for a year-less code; empty when the code has a year."""
        parsed = parse_standard_code(code)
        if parsed is None or parsed.year:
            return []
        candidates: dict[str, StandardV2Model] = {}
        for row in cls._code_matches(db, code, limit=50):
            candidates.setdefault(row.base_code, row)
        return sorted(candidates.values(), key=lambda row: row.standard_year or "", reverse=True)

    @classmethod
    def _code_matches(cls, db: Session, code: str, limit: int) -> list[StandardV2Model]:
        """Share exact/GB alias ordering and edition preference across read paths."""
        normalized = normalize_standard_code(code)
        queries = [cls._published(db).filter(StandardV2Model.normalized_code == normalized)]
        year_aliases = code_year_aliases(code) - {normalized}
        if year_aliases:
            # CJJ 46-91 and CJJ 46-1991 are the same edition.
            queries.append(cls._published(db).filter(StandardV2Model.normalized_code.in_(year_aliases)))
        parsed = parse_standard_code(code)
        if parsed is not None and parsed.year and parsed.prefix in {"GB", "GB/T"}:
            years = {parsed.year, expand_year(parsed.year)}
            if len(parsed.year) == 4 and parsed.year.startswith("19"):
                years.add(parsed.year[2:])
            queries.append(cls._published(db).filter(
                StandardV2Model.standard_prefix == ("GB/T" if parsed.prefix == "GB" else "GB"),
                StandardV2Model.standard_number == parsed.serial,
                StandardV2Model.standard_year.in_(years),
            ))
        if parsed is not None and not parsed.year:
            # Year-less citations ("GB 55015") match the series by prefix and
            # serial; callers decide whether the series is unambiguous.
            prefixes = {parsed.prefix}
            if parsed.prefix in {"GB", "GB/T"}:
                prefixes |= {"GB", "GB/T"}
            queries.append(cls._published(db).filter(
                StandardV2Model.standard_prefix.in_(prefixes),
                StandardV2Model.standard_number == parsed.serial,
            ))
        queries = [query.order_by(
            StandardV2Model.last_verified_at.desc().nullslast(),
            StandardV2Model.edition.desc().nullslast(),
            StandardV2Model.id,
        ) for query in queries]
        edition = parse_edition(code)
        if edition.revision_year:
            for query in queries:
                requested = query.filter(or_(
                    StandardV2Model.edition == edition.edition,
                    StandardV2Model.revision_year == edition.revision_year,
                )).limit(limit).all()
                if requested:
                    return requested
        for query in queries:
            matches = query.limit(limit).all()
            if matches:
                return matches
        return []

    @classmethod
    def get_by_source_url(cls, db: Session, source_url: str) -> StandardV2Model | None:
        return (
            cls._published(db)
            .join(StandardV2SourceModel, StandardV2SourceModel.standard_id == StandardV2Model.id)
            .filter(StandardV2SourceModel.source_url == source_url)
            .first()
        )

    @classmethod
    def search(cls, db: Session, keyword: str, limit: int = 20) -> list[StandardV2Model]:
        exact = cls._code_matches(db, keyword, limit)
        if exact:
            return exact
        wanted_name = normalized_name(keyword)
        exact_name = (
            cls._published(db)
            .filter(StandardV2Model.normalized_name == wanted_name)
            .order_by(StandardV2Model.last_verified_at.desc().nullslast(), StandardV2Model.id)
            .limit(limit)
            .all()
        )
        if exact_name:
            return exact_name
        candidates = (
            cls._published(db)
            .filter(
                or_(
                    StandardV2Model.name.ilike(contains_pattern(keyword.strip()), escape="\\"),
                    StandardV2Model.normalized_name.ilike(contains_pattern(wanted_name), escape="\\"),
                )
            )
            .limit(max(limit * 5, 50))
            .all()
        )
        scored = [
            (SequenceMatcher(None, wanted_name, item.normalized_name).ratio(), item)
            for item in candidates
            if item.normalized_name
        ]
        return [item for score, item in sorted(scored, key=lambda row: (-row[0], row[1].id)) if score >= 0.86][:limit]

    @staticmethod
    def sources_for(db: Session, standard_id: int) -> list[StandardV2SourceModel]:
        return (
            db.query(StandardV2SourceModel)
            .filter(StandardV2SourceModel.standard_id == standard_id)
            .order_by(StandardV2SourceModel.source_name)
            .all()
        )

    @classmethod
    def published_identities(cls, db: Session):
        return cls._published(db).with_entities(
            StandardV2Model.id, StandardV2Model.status, StandardV2Model.source_conflict,
        )

    @classmethod
    def count_by_status(cls, db: Session) -> dict[str, int]:
        counts = {status.value: 0 for status in StandardStatus}
        rows = cls._published(db).with_entities(
            StandardV2Model.status, func.count(StandardV2Model.id)
        ).group_by(StandardV2Model.status).all()
        for status, count in rows:
            counts[normalize_status(status).value] += int(count)
        return counts

    @staticmethod
    def has_data(db: Session) -> bool:
        return db.query(StandardV2Model.id).limit(1).first() is not None
