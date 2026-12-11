from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.models.models import StandardV2Model, StagingStandardModel
from app.sources.base import ParseError, SourceRecord
from scripts import discover_csres_new as discovery


def listing(items):
    return "<title>最新入库标准-工标网</title><b>最新入库的标准目录</b>" + "".join(
        f'<a href="/detail/{n}.html">{code}&nbsp;{name}</a>' for n, code, name in items
    )


def test_latest_input_ignores_empty_duplicate_picture_and_external_urls():
    html = listing([(12, "GB/T 22937-2026", "测试规范"), (12, "GB/T 22937-2026", "测试规范")])
    html += '<a href="/detail/12.html"><img src="/icon.gif"></a><a href="http://invalid.test/detail/99.html">GB 9-2026&nbsp;不可信</a>'
    found = discovery.parse_latest_input(html)
    assert [(x.id, x.code, x.name) for x in found] == [("12", "GB/T 22937-2026", "测试规范")]


@pytest.mark.parametrize("body", [
    "验证码", listing([(1, "GB/T 1-2026", "甲"), (1, "GB/T 2-2026", "乙")]), listing([]),
])
def test_missing_or_conflicting_page_is_not_an_empty_success(body):
    with pytest.raises(ParseError):
        discovery.parse_latest_input(body)


@pytest.mark.parametrize("status,implemented,expected", [
    ("现行", "2026-12-01", True), ("现行", "2026-12-31", False),
    ("即将实施", "2026-12-31", True), ("即将实施", "2026-12-01", False), ("", None, False),
])
def test_dates_cannot_contradict_explicit_status(status, implemented, expected):
    record = SourceRecord(source_name="csres", code="GB 1-2026", name="测试规范", source_status=status, implement_date=implemented)
    assert discovery.safe_explicit_status(record, date(2026, 12, 5)) == expected


def test_stage_is_idempotent_and_does_not_publish(monkeypatch):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    item = discovery.Candidate("12", "GB/T 22937-2026", "测试规范")
    detail = SourceRecord(source_name="csres", code=item.code, name=item.name, source_status="现行")
    monkeypatch.setattr(discovery, "validate_candidate", lambda adapter, candidate: detail)
    with sessionmaker(bind=engine)() as db:
        info = discovery.stage_verified(db, [item], limit=10, date=date(2026, 12, 5), adapter=None)
        assert info["staged"] == 1
        assert db.query(StagingStandardModel).one().source_url == item.url
        assert db.query(StandardV2Model).count() == 0
        assert discovery.stage_verified(db, [item], limit=10, date=date(2026, 12, 5), adapter=None)["checked"] == 0


def test_known_base_code_is_left_to_the_existing_review_path(monkeypatch):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    item = discovery.Candidate("12", "GB/T 22937-2026", "测试规范")
    monkeypatch.setattr(discovery, "validate_candidate", lambda *a: pytest.fail("known code not new"))
    with sessionmaker(bind=engine)() as db:
        db.add(StandardV2Model(code=item.code, normalized_code=item.code, base_code=item.code,
                               name=item.name, normalized_name=item.name, standard_prefix="GB/T",
                               standard_number="22937", standard_year="2026"))
        db.commit()
        result = discovery.stage_verified(db, [item], limit=10, date=date(2026, 12, 5), adapter=None)
        assert result["known_codes"] == 1 and result["checked"] == 0
