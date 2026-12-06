"""Reviewed administrative document identities, not engineering standard IDs."""

from __future__ import annotations

import re
import unicodedata

from app.models.models import NormativeDocumentModel
from app.services.standard_normalizer import normalized_name

MOT_HIGHWAY_DESIGN = {
    "title": "公路工程基本建设项目设计文件编制办法",
    "document_number": "交公路发〔2007〕358号",
    "document_kind": "method",
    "publish_date": "2007-07-24",
    "implement_date": "2007-10-01",
    "source_name": "mot",
    "source_url": "https://xxgk.mot.gov.cn/2020/jigou/glj/202006/t20200623_3313024.html",
}

# Recognize official serial syntax separately from GB/JGJ standard number syntax.
_DOC_NUMBER = re.compile(r"([\u4e00-\u9fff]{2,18})[〔\[(](\d{4})[〕\])](\d{1,6})号")


def document_number(raw: str | None) -> str | None:
    text = re.sub(r"\s+", "", unicodedata.normalize("NFKC", raw or ""))
    match = _DOC_NUMBER.fullmatch(text)
    return f"{match[1]}〔{match[2]}〕{int(match[3])}号" if match else None


def following_document_number(raw: str) -> str | None:
    text = unicodedata.normalize("NFKC", raw).lstrip(" 　(")
    match = _DOC_NUMBER.match(re.sub(r"\s+", "", text[:80]))
    return document_number(match[0]) if match else None


def find_reviewed_document(db, *, code: str | None = None, name: str | None = None):
    requested = document_number(code) if code else None
    if (code and not requested) or (not code and not name):
        return None
    # Only materialized, official identities with the reviewed exact number
    # are exposed. An old seed name without a number/status is insufficient.
    if requested and requested != MOT_HIGHWAY_DESIGN["document_number"]:
        return None
    title_key = normalized_name(MOT_HIGHWAY_DESIGN["title"])
    if name and normalized_name(name) != title_key:
        return None
    return db.query(NormativeDocumentModel).filter_by(
        source_name=MOT_HIGHWAY_DESIGN["source_name"],
        document_number=MOT_HIGHWAY_DESIGN["document_number"],
        normalized_name=title_key,
        source_url=MOT_HIGHWAY_DESIGN["source_url"],
    ).one_or_none()


def import_reviewed_documents(db, *, apply: bool = False) -> int:
    row = find_reviewed_document(db, code=MOT_HIGHWAY_DESIGN["document_number"])
    if row is not None:
        return 0
    if apply:
        db.add(NormativeDocumentModel(
            **MOT_HIGHWAY_DESIGN, normalized_name=normalized_name(MOT_HIGHWAY_DESIGN["title"]),
            status="unknown", verification_level="unverified",
        ))
    return 1
