"""Rule-based extraction of standard references from design text."""

from __future__ import annotations

import re
from typing import List, Optional

from app.models.schemas import StandardInfo
from app.services.reviewed_documents import following_document_number
from app.services.standard_normalizer import (
    clean_standard_name,
    extract_standard_codes,
    normalize_standard_code,
    parse_edition,
)


_LOGICAL_ITEM_BOUNDARY_RE = re.compile(
    r"\r?\n|(?=[（(]\s*\d{1,3}\s*[)）])"
)
_INLINE_ANNOTATION_RE = re.compile(
    r"^\s*(?:[,，;；:：、]\s*)?[）)]?\s*"
    r"(?P<annotation>[（(][^）)]{0,120}[）)]|\d{4}\s*年?\s*版)"
)
_CODE_SEARCH_TRANSLATION = str.maketrans(
    {"／": "/", "－": "-", "–": "-", "—": "-", "﹣": "-", "　": " "}
)


def _iter_logical_segments(raw: str) -> list[str]:
    """Split references at lines and numbered list items, not editions."""

    boundaries = [0]
    for match in _LOGICAL_ITEM_BOUNDARY_RE.finditer(raw):
        boundary = match.end() if match.group(0) else match.start()
        if boundary > boundaries[-1]:
            boundaries.append(boundary)
    boundaries.append(len(raw))
    return [
        raw[start:end]
        for start, end in zip(boundaries, boundaries[1:])
        if raw[start:end].strip()
    ]


_DRAWING_LABEL_RE = re.compile(
    r"(?ix)^(?:C\s*\d{2,3}|HRB\s*\d{3}E?|HPB\s*\d{3}|"
    r"Q\s*\d{3}[A-Z]?|DN\s*\d{1,4}|[BLKZP]\s*\d{1,3})$"
)


def _is_drawing_label(code) -> bool:
    # A drawing dimension, strength grade or element tag is not a standard.
    # Do not let OCR normalization turn ordinary letters into the only digits.
    if not re.search(r"\d", code.raw):
        return True
    if not re.search(r"\d", code.serial):
        return True
    if code.year is None and _DRAWING_LABEL_RE.fullmatch(code.raw):
        return True
    return False


def _locate_segment_codes(segment: str) -> list[tuple[object, int]]:
    """Pair extracted codes with positions in the same logical segment."""

    searchable = segment.translate(_CODE_SEARCH_TRANSLATION)
    located: list[tuple[object, int]] = []
    search_from = 0
    for code in extract_standard_codes(segment):
        if _is_drawing_label(code):
            continue
        position = searchable.find(code.raw, search_from)
        if position < 0:
            position = searchable.find(code.raw)
        if position < 0:
            continue
        located.append((code, position))
        search_from = position + len(code.raw)
    located.sort(key=lambda item: item[1])
    return located


def _parse_inline_edition(text: str):
    match = _INLINE_ANNOTATION_RE.match(text)
    return parse_edition(match.group("annotation")) if match else parse_edition("")


def extract_standards_from_text(text: str) -> List[StandardInfo]:
    """Extract standard references purely with deterministic local rules."""

    if not text or not text.strip():
        return []

    raw = str(text)
    standards: list[StandardInfo] = []
    seen: set[tuple[str, str, str | None]] = set()
    for segment in _iter_logical_segments(raw):
        quoted_names = list(re.finditer(r"《(?P<name>[^》]{1,500})》", segment))
        located_codes = _locate_segment_codes(segment)
        associated_quotes: set[int] = set()

        for index, (code, position) in enumerate(located_codes):
            name = ""
            candidates = [item for item in quoted_names if item.end() <= position]
            selected = candidates[-1] if candidates and position - candidates[-1].end() <= 180 else None
            if selected:
                between = segment[selected.end() : position]
                if not extract_standard_codes(between):
                    name = clean_standard_name(selected.group("name"))
                    associated_quotes.add(selected.start())

            next_position = (
                located_codes[index + 1][1] if index + 1 < len(located_codes) else len(segment)
            )
            edition_info = _parse_inline_edition(
                segment[position + len(code.raw) : next_position]
            )
            key = (code.normalized, name, edition_info.edition)
            if key in seen:
                continue
            seen.add(key)
            standards.append(
                StandardInfo(
                    code=code.normalized,
                    base_code=code.base_code,
                    normalized_code=code.normalized,
                    name=name or None,
                    year=code.year,
                    edition=edition_info.edition,
                    revision_year=edition_info.revision_year,
                    amendment=edition_info.amendment,
                )
            )

        # Preserve quoted, name-only references within this logical item.
        for match in quoted_names:
            if match.start() in associated_quotes:
                continue
            name = clean_standard_name(match.group("name"))
            if not name:
                continue
            edition_info = _parse_inline_edition(segment[match.end() :])
            doc_number = following_document_number(segment[match.end() :]) or ""
            key = (doc_number, name, edition_info.edition)
            if key in seen:
                continue
            seen.add(key)
            standards.append(
                StandardInfo(
                    code=doc_number,
                    name=name,
                    year=None,
                    edition=edition_info.edition,
                    revision_year=edition_info.revision_year,
                    amendment=edition_info.amendment,
                )
            )

    return standards


def clean_name(name: str) -> str:
    return clean_standard_name(name)


def clean_code(code: str) -> str:
    """Backward-compatible alias for context-aware code normalization."""

    return normalize_standard_code(code)


def extract_year(code: str) -> Optional[str]:
    parsed = next(iter(extract_standard_codes(code)), None)
    return parsed.year if parsed else None
