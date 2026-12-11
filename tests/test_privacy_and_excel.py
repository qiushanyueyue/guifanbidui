from pathlib import Path

from app.services import extractor
from app.services.excel_import import iter_legacy_records


def test_extractor_does_not_call_remote_llm():
    assert not hasattr(extractor, "extract_standards_deepseek")
    assert extractor.extract_standards_from_text("internal design text without citations") == []


def test_legacy_excel_import_is_unverified():
    rows = list(iter_legacy_records(Path("backend/standards_data.xlsx")))
    assert rows
    assert rows[0]["code"].startswith(("GB", "JGJ", "CJJ", "CJ", "DB", "T", "建标"))
