from app.services.extractor import extract_standards_from_text


def test_drawing_quantities_and_grades_are_not_standards():
    text = ("底板 800 mm、重要性系数 1.10、消防车 35 kPa。混凝土 C35、钢筋 HRB400E，"
            "钢材 Q355B，公称直径 DN100，板 B1。依据《混凝土结构通用规范》GB 55008-2021。")
    assert [row.code for row in extract_standards_from_text(text)] == ["GB 55008-2021"]


def test_code_without_year_and_atlas_still_extract():
    assert [row.code for row in extract_standards_from_text("GB 50016；详见 22G101-1")] == ["GB 50016","22G101-1"]
