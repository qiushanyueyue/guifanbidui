from app.services.standard_normalizer import extract_standard_codes, normalize_standard_code, parse_standard_code


def test_distinct_certification_rule_editions_are_preserved():
    assert normalize_standard_code("CCCF-CPRZ-31：2019") == "CCCF-CPRZ-31:2019"
    assert normalize_standard_code("CCCF-CPRZ-31:2026") == "CCCF-CPRZ-31:2026"
    assert parse_standard_code("CNCA-C18-01：2024").year == "2024"
    assert normalize_standard_code("CNCA-C18-02:2020") == "CNCA-C18-02:2020"


def test_extraction_does_not_emit_truncated_duplicate():
    text = "GB 55008-2021；CCCF-CPRZ-31：2019、CCCF-CPRZ-31:2026、CNCA-C18-01：2024。"
    assert [r.normalized for r in extract_standard_codes(text)] == [
        "GB 55008-2021", "CCCF-CPRZ-31:2019", "CCCF-CPRZ-31:2026", "CNCA-C18-01:2024"
    ]
