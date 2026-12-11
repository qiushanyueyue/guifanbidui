from html import escape

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.models.models import StandardV2Model, StandardV2SourceModel, StagingStandardModel, SyncRunModel
from app.sources.base import ParseError, SourceUnavailable
from app.sources.ndls import DETAIL_ROOT, DETAIL_IDS, NdlsSource, parse_catalogue_record
from app.sync.v2_pipeline import publish_staging
from scripts import check_sync_health, verify_v2_csres

CODE = "建标 143-2010"
NAME = "社区老年人日间照料中心建设标准"
URL = DETAIL_ROOT + DETAIL_IDS[CODE]


def detail(code=CODE, name=NAME + "（附条文说明）", status="现行"):
    return f"""<div class="info-item-1"><div class="info-item-1-title">
    <span class="label">{escape(status)}</span><span class="title">{escape(code)}</span></div></div>
    <div class="info-item-1-content"><span class="info-item-1-content-title">{escape(name)}</span></div>
    <section>相似规范：现行 建标 143-2010</section>"""


def test_detail_uses_primary_identity_and_status():
    record = parse_catalogue_record(detail(status="废止"), code=CODE, expected_name=NAME, url=URL)
    assert (record.source_name, record.code, record.name, record.source_url, record.source_status) == (
        "ndls", CODE, NAME, URL, "废止",
    )


@pytest.mark.parametrize("html", [
    detail(code="建标 143-2011"), detail(name="另一本标准"), detail(status="状态未知"),
    "<p>现行 建标 143-2010</p>", detail() + detail(),
])
def test_detail_rejects_missing_ambiguous_or_mismatched_evidence(html):
    with pytest.raises(ParseError):
        parse_catalogue_record(html, code=CODE, expected_name=NAME, url=URL)


def test_unregistered_code_or_missing_expected_title_does_not_fetch(monkeypatch):
    src = NdlsSource()
    monkeypatch.setattr(src, "_request", lambda *a, **k: pytest.fail("unexpected network request"))
    assert src.verify_registered("GB 55008-2021", NAME) is None
    assert src.verify_registered(CODE, "") is None


@pytest.mark.parametrize("csres_error,ndls_error,accepted", [
    (False, False, True), (False, True, False), (True, False, False),
])
def test_only_valid_fallback_counts_and_publishes(monkeypatch, csres_error, ndls_error, accepted):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    db.add(StagingStandardModel(source_name="soujianzhu", raw_code=CODE, raw_name=NAME, content_hash="catalogue"))
    db.commit()
    monkeypatch.setattr(verify_v2_csres, "SessionLocal", lambda: db)

    def csres(self, query):
        if csres_error:
            raise SourceUnavailable("timeout", source="csres")
        return []

    def ndls(self, query, name):
        if csres_error:
            pytest.fail("fallback would hide a primary source outage")
        if ndls_error:
            raise ParseError("no explicit status", source="ndls")
        return parse_catalogue_record(detail(), code=query, expected_name=name, url=URL)

    monkeypatch.setattr(verify_v2_csres.CsresSource, "search", csres)
    monkeypatch.setattr(verify_v2_csres.CsresSource, "fetch_detail", lambda *a: pytest.fail("wrong source"))
    monkeypatch.setattr(NdlsSource, "verify_registered", ndls)
    monkeypatch.setattr("sys.argv", ["verify_v2_csres", "--code", CODE, "--ndls-fallback"])

    assert verify_v2_csres.main() == 0
    run = db.query(SyncRunModel).one()
    assert check_sync_health.batch_is_healthy(run, 0.5) == accepted
    publish_staging(db)
    row = db.query(StandardV2Model).one()
    assert row.status == ("current" if accepted else "unknown")
    assert row.verification_level == ("single_source" if accepted else "unverified")
    assert bool(db.query(StandardV2SourceModel).filter_by(source_name="ndls", source_url=URL).first()) == accepted


def test_supplement_is_bounded_and_never_duplicates_regular_selection():
    codes = list(DETAIL_IDS) + ["GB 55008-2021"]
    regular = [CODE, "GB 55008-2021"]
    assert verify_v2_csres.registered_supplement(codes, regular) == list(DETAIL_IDS)[1:]


def test_supplement_does_not_advance_regular_cursor(monkeypatch):
    from app.models.models import SyncCheckpointModel
    from app.sources.base import SourceRecord

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    regular = "GB 55008-2021"
    for i, (code, name) in enumerate(((regular, "混凝土结构通用规范"), (CODE, NAME))):
        db.add(StagingStandardModel(source_name="soujianzhu", raw_code=code, raw_name=name, content_hash=str(i)))
    publish_staging(db)
    monkeypatch.setattr(verify_v2_csres, "SessionLocal", lambda: db)
    processed = []
    monkeypatch.setattr(verify_v2_csres.CsresSource, "search", lambda self, query: processed.append(query) or [])
    monkeypatch.setattr(NdlsSource, "verify_registered", lambda self, code, name: (
        SourceRecord(source_name="ndls", code=code, name=name, source_status="现行", source_url=URL) if code == CODE else None
    ))
    monkeypatch.setattr("sys.argv", ["verify_v2_csres", "--unknown-only", "--resume", "--limit", "1", "--ndls-fallback"])
    assert verify_v2_csres.main() == 0
    assert processed == [regular, CODE]
    checkpoint = db.query(SyncCheckpointModel).one()
    assert (checkpoint.page_number, checkpoint.last_record_id, checkpoint.status) == (1, regular, "running")
