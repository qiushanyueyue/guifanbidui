from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.endpoints import get_standard_by_code, get_standard_detail_endpoint
from app.models.base import Base
from app.models.models import (
    StandardV2Model, StandardV2RelationModel, StandardV2SourceModel, StagingStandardModel,
)
from app.models.schemas import DetailRequest


def test_detail_surfaces_known_metadata_and_keeps_partial_repeal_separate(monkeypatch):
    monkeypatch.setenv("STANDARDS_DATASET", "v2")
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)

    with Session(engine) as db:
        def add(code, number, year, name, **fields):
            row = StandardV2Model(
                code=code, normalized_code=code, base_code=code, name=name,
                standard_prefix="GB", standard_number=number, standard_year=year,
                data_quality_status="publishable", **fields,
            )
            db.add(row)
            db.flush()
            return row

        sample = add("GB 50763-2012", "50763", "2012", "无障碍设计规范",
                     status="current", mandatory_clause_status="partially_repealed",
                     publish_date="2012-03-30", implement_date="2012-09-01")
        old = add("GB 50157-2003", "50157", "2003", "地铁设计规范", status="abolished")
        new = add("GB 50157-2013", "50157", "2013", "地铁设计规范", status="current")
        db.add_all([
            StandardV2RelationModel(source_standard_id=old.id, target_standard_id=new.id, relation_type="replaced_by"),
            StandardV2RelationModel(source_standard_id=new.id, target_standard_id=old.id, relation_type="replaces"),
        ])
        db.flush()

        detail = get_standard_detail_endpoint(DetailRequest(code=sample.code, id=sample.id), db)
        assert detail.release_date == "2012-03-30"
        assert detail.implement_date == "2012-09-01"
        assert detail.replaces is None and detail.replaced_by is None
        assert detail.mandatory_clause_status == "partially_repealed"
        assert detail.summary is None
        assert get_standard_by_code(old.code, db).replaced_by == new.code
        assert get_standard_by_code(new.code, db).replaces == old.code

        url = "http://www.csres.com/detail/226752.html"
        raw = StagingStandardModel(source_name="csres", source_url=url, raw_code=sample.code, content_hash="reviewed")
        db.add(raw)
        db.flush()
        db.add(StandardV2SourceModel(standard_id=sample.id, staging_id=raw.id, source_name="csres", source_url=url))
        db.flush()
        enriched = get_standard_by_code(sample.code, db)
        assert enriched.englishName == "Codes for accessibility design"
        assert enriched.department == "中华人民共和国住房和城乡建设部"
        assert enriched.summary and "无障碍设计" in enriched.summary
        assert enriched.replaces is None and enriched.replaced_by is None

        sample.source_conflict = True
        db.flush()
        assert get_standard_by_code(sample.code, db).summary is None


def test_detail_materialization_uses_stored_metadata_and_does_not_change_status(monkeypatch):
    import app.api.endpoints as endpoints
    from app.models.models import StandardV2DetailModel
    from app.services.detail_store import materialize

    monkeypatch.setenv("STANDARDS_DATASET", "v2")
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        row = StandardV2Model(
            code="GB 55008-2021", base_code="GB 55008-2021", normalized_code="GB 55008-2021",
            name="混凝土结构通用规范", standard_prefix="GB", standard_number="55008",
            standard_year="2021", status="unknown", data_quality_status="publishable",
        )
        db.add(row)
        db.flush()
        assert materialize(db)["inserted"] == 1
        assert db.query(StandardV2DetailModel).count() == 0
        assert materialize(db, apply=True)["inserted"] == 1
        db.commit()
        assert materialize(db, apply=True)["unchanged"] == 1
        monkeypatch.setattr(endpoints, "source_records", lambda *_: (_ for _ in ()).throw(
            AssertionError("should read database first")
        ))
        result = get_standard_by_code(row.code, db)
        assert result.publisher == "中国建筑出版传媒有限公司"
        assert result.official_detail_url
        assert result.status == "unknown" and row.last_verified_at is None
        assert row.publish_date is None and row.implement_date is None
        row.source_conflict = True
        db.flush()
        assert not get_standard_by_code(row.code, db).official_detail_url
