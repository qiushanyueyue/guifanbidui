"""Identity-only duplicates fold into the status-bearing record they duplicate.

Production had 39 of 120 ``unknown`` rows that were the same document as an
already verified record: Soujianzhu omits the edition, keeps the pre-2017 GB
prefix, or prints a two-digit year. Another 30 never matched CSRES because of
those code spellings or a revision note in the CSRES title.
"""

from types import SimpleNamespace

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.models.models import StandardV2Model, StandardV2RelationModel, StandardV2SourceModel
from app.repositories.standard_v2_repo import StandardV2Repo
from app.services.standard_matcher import assess_standard_match
from app.services.standard_normalizer import (
    code_identity,
    code_year_aliases,
    names_compatible,
    normalize_standard_code,
)
from app.sources.base import SourceRecord
from app.sync.v2_pipeline import publish_staging, stage_record
from scripts import verify_v2_csres


def _db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def _stage(db, *, source, code, name, status=None, edition=None, url=None):
    row, _ = stage_record(
        db,
        source_name=source,
        source_url=url or f"https://example.test/{source}/{code}",
        raw_code=code,
        raw_name=name,
        raw_edition=edition,
        raw_status=status,
        raw_text="公开目录元数据",
    )
    return row


def _rows(db):
    return sorted(
        ((row.base_code, row.edition, row.status) for row in db.query(StandardV2Model).all()),
        key=lambda item: (item[0], item[1] or ""),
    )


# --- normalizer -----------------------------------------------------------


def test_provincial_codes_with_space_after_slash_parse_whole():
    assert normalize_standard_code("DB11/ 1026-2013") == "DB 11/1026-2013"
    assert normalize_standard_code("DBJ61/T 93-2014") == "DBJ 61/T93-2014"
    assert normalize_standard_code("GB/T 50001-2017") == "GB/T 50001-2017"


def test_two_digit_years_alias_only_the_1900s():
    assert code_year_aliases("CJJ 46-91") == {"CJJ 46-91", "CJJ 46-1991"}
    assert code_year_aliases("CJJ 46-1991") == {"CJJ 46-91", "CJJ 46-1991"}
    assert code_year_aliases("GB 50016-2014") == {"GB 50016-2014"}


def test_code_identity_groups_recommended_prefixes_but_not_other_families():
    assert code_identity("GB 50193-93") == code_identity("GB/T 50193-1993")
    assert code_identity("JGT 313-2014") == code_identity("JG/T 313-2014")
    assert code_identity("DB 29-20-2017") == code_identity("DB/T 29-20-2017")
    assert code_identity("JG/T 411-2017") != code_identity("JGJ/T 411-2017")


def test_names_compatible_accepts_catalogue_spellings_and_rejects_other_titles():
    assert names_compatible("铁路工程设计防火规范", "铁路工程设计防火规范（2026年局部修订）")
    assert names_compatible("气瓶安全技术规程", "气瓶安全技术规程（2025修订版）")
    assert names_compatible("分级和要求 第1部分：阻燃电缆", "分级和要求 第1部分:阻燃电缆")
    assert names_compatible("岩土工程技术规范", "天津市岩土工程技术规范")
    assert names_compatible("消防员高空心理训练设施技术要求", "消防员高空心理训练装置技术要求")
    assert names_compatible("综合医院建筑设计规范", "综合医院建筑设计标准（2024年版）")
    assert not names_compatible("城市道路工程设计规范", "城市桥梁设计规范")
    assert not names_compatible("规范", "标准")
    assert not names_compatible("建筑设计防火规范", "民用建筑供暖通风与空气调节设计规范")


# --- publication ----------------------------------------------------------


def test_editionless_unknown_row_folds_into_the_only_verified_edition():
    db = _db()
    _stage(db, source="soujianzhu", code="GB 50038-2005", name="人民防空地下室设计规范")
    publish_staging(db)
    assert _rows(db) == [("GB 50038-2005", None, "unknown")]

    _stage(db, source="csres", code="GB 50038-2005", name="人民防空地下室设计规范（2023年版）", status="现行")
    report = publish_staging(db)

    assert _rows(db) == [("GB 50038-2005", "2023年版", "current")]
    assert report.merged_duplicates == 1
    survivor = db.query(StandardV2Model).one()
    assert survivor.revision_year == "2023"
    # The Soujianzhu row stays attached as identity-only evidence.
    assert {row.source_name for row in db.query(StandardV2SourceModel).filter_by(standard_id=survivor.id)} == {
        "soujianzhu",
        "csres",
    }


def test_old_gb_prefix_folds_into_verified_gbt_record():
    db = _db()
    _stage(db, source="soujianzhu", code="GB 50720-2011", name="建设工程施工现场消防安全技术规范")
    _stage(db, source="csres", code="GB/T 50720-2011", name="建设工程施工现场消防安全技术规范", status="现行")
    publish_staging(db)
    assert _rows(db) == [("GB/T 50720-2011", None, "current")]


def test_two_digit_year_folds_into_four_digit_record_and_stays_findable():
    db = _db()
    _stage(db, source="soujianzhu", code="CJJ 46-91", name="城市用地分类代码")
    _stage(db, source="csres", code="CJJ 46-1991", name="城市用地分类代码", status="废止")
    publish_staging(db)

    assert _rows(db) == [("CJJ 46-1991", None, "abolished")]
    found = StandardV2Repo.get_by_code(db, "CJJ 46-91")
    assert found is not None and found.base_code == "CJJ 46-1991"


def test_no_fold_when_two_verified_editions_could_be_meant():
    db = _db()
    _stage(db, source="soujianzhu", code="GB 50016-2014", name="建筑设计防火规范")
    _stage(db, source="csres", code="GB 50016-2014", name="建筑设计防火规范（2018年版）", status="现行")
    _stage(db, source="csres", code="GB 50016-2014", name="建筑设计防火规范（2023年版）", status="现行",
           url="https://example.test/csres/2023")
    publish_staging(db)
    assert ("GB 50016-2014", None, "unknown") in _rows(db)


def test_no_fold_when_titles_name_different_documents():
    db = _db()
    _stage(db, source="soujianzhu", code="GB 50720-2011", name="城市桥梁设计规范")
    _stage(db, source="csres", code="GB/T 50720-2011", name="建设工程施工现场消防安全技术标准", status="现行")
    publish_staging(db)
    assert ("GB 50720-2011", None, "unknown") in _rows(db)


def test_status_bearing_rows_are_never_folded():
    db = _db()
    _stage(db, source="soujianzhu", code="GB 28009-2011", name="冷库安全规程", status="现行")
    _stage(db, source="csres", code="GB/T 28009-2011", name="冷库安全规程", status="废止")
    publish_staging(db)
    assert _rows(db) == [("GB 28009-2011", None, "current"), ("GB/T 28009-2011", None, "abolished")]


def test_manual_relation_moves_to_the_surviving_record():
    db = _db()
    _stage(db, source="soujianzhu", code="CJJ 46-91", name="城市用地分类代码")
    _stage(db, source="soujianzhu", code="GB 50137-2011", name="城市用地分类与规划建设用地标准", status="现行")
    publish_staging(db)
    old = db.query(StandardV2Model).filter_by(base_code="CJJ 46-91").one()
    newer = db.query(StandardV2Model).filter_by(base_code="GB 50137-2011").one()
    db.add(StandardV2RelationModel(source_standard_id=newer.id, target_standard_id=old.id, relation_type="replaces"))
    db.commit()

    _stage(db, source="csres", code="CJJ 46-1991", name="城市用地分类代码", status="废止")
    publish_staging(db)

    survivor = db.query(StandardV2Model).filter_by(base_code="CJJ 46-1991").one()
    relation = db.query(StandardV2RelationModel).one()
    assert (relation.source_standard_id, relation.target_standard_id) == (newer.id, survivor.id)


# --- name conflicts -------------------------------------------------------


def test_revision_note_in_title_is_not_a_name_conflict():
    db = _db()
    _stage(db, source="soujianzhu", code="TB 10063-2016", name="铁路工程设计防火规范")
    _stage(db, source="csres", code="TB 10063-2016", name="铁路工程设计防火规范（2026年局部修订）", status="现行")
    publish_staging(db)
    row = db.query(StandardV2Model).one()
    assert (row.status, row.data_quality_status) == ("current", "publishable")


def test_near_identical_spelling_publishes_status_for_review():
    db = _db()
    _stage(db, source="soujianzhu", code="XF 943-2011", name="消防员高空心理训练设施技术要求")
    _stage(db, source="csres", code="XF 943-2011", name="消防员高空心理训练装置技术要求", status="现行")
    publish_staging(db)
    row = db.query(StandardV2Model).one()
    assert (row.status, row.data_quality_status) == ("current", "needs_review")
    assert row.name == "消防员高空心理训练装置技术要求"


def test_different_titles_under_one_code_remain_a_conflict():
    db = _db()
    _stage(db, source="soujianzhu", code="XF 943-2011", name="城市桥梁设计规范")
    _stage(db, source="csres", code="XF 943-2011", name="消防员高空心理训练装置技术要求", status="现行")
    publish_staging(db)
    assert db.query(StandardV2Model).count() == 0


# --- CSRES verification and matching --------------------------------------


def _csres(code, name="名称"):
    return SourceRecord(source_name="csres", code=code, name=name, source_status="现行")


def test_best_exact_accepts_four_digit_year_for_two_digit_code():
    row = _csres("CJJ 46-1991", "城市用地分类代码")
    assert verify_v2_csres._best_exact([row], "CJJ 46-91", "城市用地分类代码") is row


def test_best_exact_accepts_gb_prefix_and_year_variant_together():
    row = _csres("GB/T 50193-1993", "二氧化碳灭火系统设计规范(2010年版)")
    assert verify_v2_csres._best_exact([row], "GB 50193-93", "二氧化碳灭火系统设计规范") is row


def test_best_exact_needs_matching_title_outside_the_gb_family():
    row = _csres("JG/T 313-2014", "额定电压0.6/1KV及以下金属护套无机矿物绝缘电缆及终端")
    assert verify_v2_csres._best_exact([row], "JGT 313-2014", "额定电压0.6/1及以下金属护套无机矿物绝缘电缆及终端") is row
    assert verify_v2_csres._best_exact([row], "JGT 313-2014", "城市桥梁设计规范") is None
    other_family = _csres("JGJ/T 411-2017", "冲击回波法检测混凝土缺陷技术规程")
    assert verify_v2_csres._best_exact([other_family], "JG/T 411-2017", "冲击回波法检测混凝土缺陷技术规程") is None


def test_matcher_treats_two_digit_citation_as_the_same_edition():
    standard = SimpleNamespace(
        status="abolished", normalized_code="CJJ 46-1991", name="城市用地分类代码",
        normalized_name="城市用地分类代码", edition=None, revision_year=None, replaced_by=None,
    )
    decision = assess_standard_match(input_code="CJJ 46-91", input_name="城市用地分类代码", standard=standard)
    assert decision.match_type != "code_mismatch"
