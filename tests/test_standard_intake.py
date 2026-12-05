from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.models.models import StandardIntakeModel, StandardV2Model, StagingStandardModel
from app.services.standard_intake import approve, process_one, submit
from app.sources.base import SourceRecord, SourceUnavailable
from app.sync.v2_pipeline import publish_staging

CODE = "GB 55008-2021"
NAME = "混凝土结构通用规范"
URL = "http://www.csres.com/detail/10.html"


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as session:
        yield session


def test_duplicate_and_submission_minimization(db):
    assert submit(db, raw_code=CODE, raw_name=NAME) == "queued"
    assert submit(db, raw_code=CODE, raw_name=NAME) == "already_requested"
    with pytest.raises(ValueError):
        submit(db, raw_code=CODE, raw_name="内部文件\n完整说明")
    assert db.query(StandardIntakeModel).count() == 1
    assert db.query(StandardV2Model).count() == 0


@pytest.mark.parametrize("other,accepted", [(CODE,True),("GB 55008-2020",False)])
def test_auto_intake_checks_detail_identity(db, other, accepted):
    submit(db, raw_code=CODE, raw_name=NAME)
    item=db.query(StandardIntakeModel).one()
    search=SourceRecord(source_name="csres",code=CODE,name=NAME,source_status="现行",source_url=URL)
    detail=SourceRecord(source_name="csres",code=other,name=NAME,source_status="现行",source_url=URL)
    process_one(db,item,SimpleNamespace(search=lambda _: [search], fetch_detail=lambda _: detail))
    assert item.status == ("staged" if accepted else "review")
    assert db.query(StagingStandardModel).count() == int(accepted)


def test_outage_retries_and_manual_approval_does_not_mark_current(db):
    submit(db, raw_code=CODE, raw_name=NAME)
    item=db.query(StandardIntakeModel).one()
    def down(_):
        raise SourceUnavailable("failed",source="csres")
    for attempt in range(3):
        process_one(db,item,SimpleNamespace(search=down))
        assert item.status == ("review" if attempt == 2 else "queued")
    approve(db,item)
    publish_staging(db)
    assert db.query(StandardV2Model).one().status == "unknown"
    assert db.query(StagingStandardModel).one().source_name == "manual_upload"


def test_supplemental_evidence_only_after_normal_primary_miss(db):
    submit(db, raw_code=CODE, raw_name=NAME)
    item=db.query(StandardIntakeModel).one()
    fallback=SimpleNamespace(verify_registered=lambda c,n: SourceRecord(
        source_name="ndls",code=c,name=n,source_status="现行",source_url="https://ndls.cnis.ac.cn/standard/detail/123"))
    process_one(db,item,SimpleNamespace(search=lambda _: []),fallback)
    assert item.status == "staged"
    assert db.query(StagingStandardModel).one().source_name == "ndls"
