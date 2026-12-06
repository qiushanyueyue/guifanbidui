"""Source-attributed bibliographic metadata, separate from status evidence."""

from __future__ import annotations

import json
import re
from datetime import date
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from app.services.standard_normalizer import normalize_standard_code, normalized_name

CACHE = Path(__file__).with_name("standard_detail_metadata.json")
FIELDS = {
    "department": 250, "englishName": 250, "technical_committee": 250,
    "drafting_unit": 250, "publisher": 150, "pages": 15, "ics": 180,
    "ccs": 180, "release_date": 10, "implement_date": 10,
}


def csres_detail_id(url: str | None) -> str | None:
    if url is not None and not isinstance(url, str):
        return None
    try:
        parsed = urlsplit(url or "")
    except ValueError:
        return None
    match = re.fullmatch(r"/detail/([0-9]+)\.html", parsed.path)
    if (parsed.scheme in {"http", "https"} and parsed.netloc.lower() in {"www.csres.com", "csres.com"}
            and match and not parsed.query and not parsed.fragment):
        return match[1]
    return None


def clean_detail_fields(values: dict) -> dict[str, str]:
    result = {}
    if not isinstance(values, dict):
        return result
    for field, maximum in FIELDS.items():
        raw = values.get(field)
        if not isinstance(raw, str):
            continue
        value = " ".join(raw.split()).strip("：:")
        if not value or len(value) > maximum or re.fullmatch(r"[-－—–]+|暂无.*|无|未知|未提供|不详|N/?A", value, re.I):
            continue
        if field in {"release_date", "implement_date"}:
            try:
                value = date.fromisoformat(value).isoformat()
            except ValueError:
                continue
        if field == "pages" and not re.fullmatch(r"[1-9][0-9]{0,4}\s*(?:页|p\.?)?", value, re.I):
            continue
        result[field] = value
    return result


@lru_cache(maxsize=1)
def detail_snapshot() -> dict:
    return json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.is_file() else {}


def matching_fields(code: str, name: str, observed_fields: dict, urls: set[str], *, edition: str | None = None) -> dict[str, str]:
    if not isinstance(observed_fields, dict):
        return {}
    document_id = csres_detail_id(observed_fields.get("source"))
    if not document_id or document_id not in {csres_detail_id(url) for url in urls}:
        return {}
    observed_code, observed_name = observed_fields.get("code"), observed_fields.get("name")
    if not isinstance(observed_code, str) or not isinstance(observed_name, str):
        return {}
    if normalize_standard_code(observed_code) != normalize_standard_code(code):
        return {}
    if not normalized_name(name) or normalized_name(observed_name) != normalized_name(name):
        return {}
    if (observed_fields.get("edition") or None) != (edition or None):
        return {}
    return clean_detail_fields(observed_fields.get("fields", {}))
