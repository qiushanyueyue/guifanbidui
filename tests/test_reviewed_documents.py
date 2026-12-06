from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.endpoints import get_standard_detail_endpoint, verify_standard
from app.models.base import Base
from app.models.models import NormativeDocumentModel
from app.models.schemas import DetailRequest, VerifyRequest
from app.services.reviewed_documents import MOT_HIGHWAY_DESIGN, document_number, import_reviewed_documents


def test_official_document_is_available_by_exact_name_and_legacy_document_number(monkeypatch):
    monkeypatch.setenv("STANDARDS_DATASET", "v2")
    monkeypatch.setenv("ENABLE_LIVE_STANDARD_REFRESH", "false")
    assert document_number("交公路发[2007]358号") == MOT_HIGHWAY_DESIGN["document_number"]
    assert document_number("GB 50157-2013") is None
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        name = MOT_HIGHWAY_DESIGN["title"]
        assert import_reviewed_documents(db) == 1
        assert db.query(NormativeDocumentModel).count() == 0
        assert import_reviewed_documents(db, apply=True) == 1
        db.commit()
        assert import_reviewed_documents(db, apply=True) == 0
        for request in (VerifyRequest(name=name), VerifyRequest(code="交公路发[2007]358号")):
            result = verify_standard(request, db)
            assert result.match_type == "document_match" and result.status == "unknown"
            assert result.result and result.result.code == MOT_HIGHWAY_DESIGN["document_number"]
        detail = get_standard_detail_endpoint(DetailRequest(code=MOT_HIGHWAY_DESIGN["document_number"]), db)
        assert detail.implement_date == "2007-10-01"
        assert detail.official_detail_url == MOT_HIGHWAY_DESIGN["source_url"]
        assert verify_standard(VerifyRequest(code="交公路发[1995]1036号", name=name), db).match_type != "document_match"
        assert verify_standard(VerifyRequest(code="GB 55008-2021", name=name), db).match_type != "document_match"


def test_extractor_keeps_the_document_number_when_present():
    from app.services.extractor import extract_standards_from_text

    rows = extract_standards_from_text(
        "参见《公路工程基本建设项目设计文件编制办法》（交公路发[2007]358号）。"
    )
    assert [(r.name, r.code) for r in rows] == [(MOT_HIGHWAY_DESIGN["title"], MOT_HIGHWAY_DESIGN["document_number"])]
