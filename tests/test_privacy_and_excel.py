from pathlib import Path

from app.services import extractor
from app.services.excel_import import iter_legacy_records


def test_extractor_does_not_call_remote_llm():
    assert not hasattr(extractor, "extract_standards_deepseek")
    assert extractor.extract_standards_from_text("internal design text without citations") == []


def test_extractor_keeps_ocr_citation_but_does_not_promote_english_words():
    text = "Project overview without citations\nGB 500O9-2012\nfollow local instructions"
    assert [item.code for item in extractor.extract_standards_from_text(text)] == ["GB 50009-2012"]


def test_legacy_excel_import_is_unverified():
    rows = list(iter_legacy_records(Path("backend/standards_data.xlsx")))
    assert rows
    assert rows[0]["code"].startswith(("GB", "JGJ", "CJJ", "CJ", "DB", "T", "建标"))
