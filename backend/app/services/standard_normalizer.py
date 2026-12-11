"""Normalization of Chinese engineering-standard references.

The normalizer intentionally applies OCR corrections only inside numeric
segments.  Replacing every ``O`` in a string would corrupt identifiers such as
``ISO`` and is not acceptable for source reconciliation.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Iterable


_CERT_RULE_RE = re.compile(
    r"(?<![A-Z0-9])(?P<family>CCCF\s*-\s*CPRZ|CNCA\s*-\s*C\d{2})"
    r"\s*-\s*(?P<serial>\d{2})\s*[:：]\s*(?P<year>\d{4})(?![A-Z0-9])",
    re.IGNORECASE,
)


def _build_cert_rule(match):
    family = re.sub(r"\s+", "", match.group("family")).upper()
    serial, year = match.group("serial", "year")
    return ParsedStandardCode(match.group(0), f"{family}-{serial}:{year}", family, serial, year)


_PREFIX = (
    r"(?:GB(?:\s*/?\s*T)?|JGJ(?:\s*/?\s*T)?|CJJ(?:\s*/?\s*T)?|"
    r"CJ(?:\s*/?\s*T)?|DBJ(?:\s*/?\s*T)?|DB(?:\s*/?\s*T)?|\u5efa\u6807|"
    r"T\s*/\s*[A-Z]{2,12}|[A-Z]{1,8}(?:\s*/\s*[A-Z]{1,8})?)"
)
_CODE_WITH_YEAR_RE = re.compile(
    rf"(?P<prefix>{_PREFIX})\s*(?P<serial>[A-Z0-9IOl()/.]+(?:\s*[-.]\s*[A-Z0-9IOl()/.]+)*)\s*-\s*(?P<year>[0-9IOl]{{2}}(?:[0-9IOl]{{2}})?)",
    re.IGNORECASE,
)
_CODE_WITHOUT_YEAR_RE = re.compile(
    rf"(?P<prefix>{_PREFIX})\s*(?P<serial>[A-Z0-9IOl()/.]+(?:\s*[-.]\s*[A-Z0-9IOl()/.]+)*)",
    re.IGNORECASE,
)
_ATLAS_CODE_RE = re.compile(
    r"(?<![A-Za-z0-9])(?P<prefix>[0-9]{2,4}[A-Z]{1,4})"
    r"(?P<serial>[0-9]{3,}(?:\s*[-.]\s*[0-9]+)+)(?![A-Za-z0-9])",
    re.IGNORECASE,
)
_EDITION_RE = re.compile(
    r"[（(]\s*(?P<year>\d{4})\s*年?\s*版\s*[)）]|(?P<year2>\d{4})\s*年?\s*版"
)


@dataclass(frozen=True)
class ParsedStandardCode:
    raw: str
    normalized: str
    prefix: str
    serial: str
    year: str | None = None

    @property
    def base_code(self) -> str:
        return self.normalized


@dataclass(frozen=True)
class ParsedEdition:
    edition: str | None
    revision_year: str | None
    amendment: str | None


def _numeric_ocr_fix(value: str) -> str:
    """Fix common OCR glyphs only in a segment known to be numeric."""

    return value.translate(str.maketrans({"l": "1", "I": "1", "O": "0", "o": "0"}))


def _normalize_code_punctuation(value: str) -> str:
    value = value.translate(
        str.maketrans({"／": "/", "－": "-", "–": "-", "—": "-", "﹣": "-", "　": " "})
    )
    # Provincial codes are printed as "DB11/ 1026-2013" or "DBJ61/T 93-2014";
    # a space after the province slash must not split the code.
    value = re.sub(r"(?<=\d)/\s*T\s+(?=\d)", "/T", value, flags=re.IGNORECASE)
    return re.sub(r"(?<=\d)/\s+(?=\d)", "/", value)


def _format_prefix(value: str) -> str:
    prefix = re.sub(r"\s+", "", value).upper()
    compact_recommendations = {
        "GBT": "GB/T",
        "JGJT": "JGJ/T",
        "CJJT": "CJJ/T",
        "CJT": "CJ/T",
        "DBT": "DB/T",
        "DBJT": "DBJ/T",
    }
    prefix = compact_recommendations.get(prefix, prefix)
    return prefix


def _build_match(match: re.Match[str]) -> ParsedStandardCode:
    prefix = _format_prefix(match.group("prefix"))
    serial = _numeric_ocr_fix(re.sub(r"\s+", "", match.group("serial"))).upper().lstrip("/")
    year = match.groupdict().get("year")
    if year:
        year = _numeric_ocr_fix(year)
    normalized = f"{prefix}{serial}" if prefix == "T/" else f"{prefix} {serial}"
    if year:
        normalized += f"-{year}"
    return ParsedStandardCode(
        raw=match.group(0),
        normalized=normalized,
        prefix=prefix,
        serial=serial,
        year=year,
    )


def _build_atlas_match(match: re.Match[str]) -> ParsedStandardCode:
    prefix = re.sub(r"\s+", "", match.group("prefix")).upper()
    serial = _numeric_ocr_fix(re.sub(r"\s+", "", match.group("serial"))).upper()
    return ParsedStandardCode(
        raw=match.group(0),
        normalized=f"{prefix}{serial}",
        prefix=prefix,
        serial=serial,
    )


def _has_numeric_serial(parsed: ParsedStandardCode) -> bool:
    return bool(re.search(r"\d", parsed.serial))


def _is_spurious_isolated_prefix(parsed: ParsedStandardCode) -> bool:
    """Reject a bare prefix such as ``GB`` parsed as ``G B``."""

    return not _has_numeric_serial(parsed) and parsed.prefix.isalpha() and len(parsed.prefix) == 1


def parse_standard_code(value: str | None) -> ParsedStandardCode | None:
    """Parse one code from a string, returning ``None`` for non-standard text."""

    if not value:
        return None
    text = _normalize_code_punctuation(str(value)).strip().replace("（", "(").replace("）", ")")
    match = _CODE_WITH_YEAR_RE.search(text)
    cert_match = _CERT_RULE_RE.search(text)
    if cert_match and (not match or cert_match.start() <= match.start()):
        return _build_cert_rule(cert_match)
    if match:
        parsed = _build_match(match)
        return None if _is_spurious_isolated_prefix(parsed) else parsed
    atlas_match = _ATLAS_CODE_RE.search(text)
    if atlas_match:
        return _build_atlas_match(atlas_match)
    if re.fullmatch(r"T/[A-Z]+", text, re.IGNORECASE):
        return None
    match = _CODE_WITHOUT_YEAR_RE.search(text)
    if match:
        parsed = _build_match(match)
        return None if _is_spurious_isolated_prefix(parsed) else parsed
    return None


def extract_standard_codes(text: str | None) -> list[ParsedStandardCode]:
    """Extract ordered, de-duplicated standard codes from arbitrary text."""

    if not text:
        return []
    text = _normalize_code_punctuation(str(text))
    found: list[ParsedStandardCode] = []
    seen: set[str] = set()
    occupied: list[tuple[int, int]] = []
    cert_matches = list(_CERT_RULE_RE.finditer(text))
    candidates = [(m.start(), m, _build_cert_rule(m)) for m in cert_matches]
    cert_spans = [m.span() for m in cert_matches]
    for match in _CODE_WITH_YEAR_RE.finditer(text):
        if any(start < match.end() and match.start() < end for start, end in cert_spans):
            continue
        candidates.append((match.start(), match, _build_match(match)))
    for _, match, parsed in sorted(candidates, key=lambda item: item[0]):
        if _is_spurious_isolated_prefix(parsed):
            continue
        if parsed.normalized not in seen:
            seen.add(parsed.normalized)
            found.append(parsed)
        occupied.append(match.span())
    for match in _ATLAS_CODE_RE.finditer(text):
        if any(start < match.end() and match.start() < end for start, end in occupied):
            continue
        parsed = _build_atlas_match(match)
        if parsed.normalized not in seen:
            seen.add(parsed.normalized)
            found.append(parsed)
        occupied.append(match.span())
    for match in _CODE_WITHOUT_YEAR_RE.finditer(text):
        if any(start <= match.start() < end for start, end in occupied):
            continue
        parsed = _build_match(match)
        if _is_spurious_isolated_prefix(parsed):
            continue
        if parsed.normalized not in seen:
            seen.add(parsed.normalized)
            found.append(parsed)
    return found


def normalize_standard_code(code: str | None) -> str:
    """Return a canonical display code without global OCR substitutions."""

    parsed = parse_standard_code(code)
    if parsed:
        return parsed.normalized
    if not code:
        return ""
    # Non-Chinese identifiers (for example ISO 9001) are preserved apart from
    # harmless whitespace/case normalization; no O->0 conversion is applied.
    return re.sub(r"\s+", " ", str(code).strip()).upper()


def parse_edition(text: str | None) -> ParsedEdition:
    if not text:
        return ParsedEdition(None, None, None)
    match = _EDITION_RE.search(str(text))
    revision_year = (match.group("year") or match.group("year2")) if match else None
    edition = f"{revision_year}年版" if revision_year else None
    lower = str(text)
    amendment: str | None = None
    for marker in ("局部修订", "部分修订", "修改单", "修订版"):
        if marker in lower:
            amendment = marker
            break
    return ParsedEdition(edition, revision_year, amendment)


def parse_standard_edition(code: str | None, text: str | None) -> ParsedEdition:
    """Parse an edition without borrowing a year from an older cited standard.

    Source detail pages often mention the document they replace. A revision of
    a standard cannot predate the year in that standard's own code, so treating
    such a year as the current edition would create an impossible identity (for
    example ``GB 50009-2012（2006年版）``).
    """

    edition = parse_edition(text)
    parsed = parse_standard_code(code)
    if not parsed or not parsed.year or not edition.revision_year:
        return edition
    if len(parsed.year) == 4 and int(edition.revision_year) < int(parsed.year):
        return ParsedEdition(None, None, None)
    return edition


def split_standard_reference(text: str | None) -> tuple[str, ParsedStandardCode | None, ParsedEdition]:
    """Extract a best-effort name, code, and edition from one source cell."""

    raw = str(text or "").strip()
    parsed_codes = extract_standard_codes(raw)
    parsed = parsed_codes[0] if parsed_codes else None
    edition = parse_edition(raw)
    name_match = re.search(r"《(?P<name>[^》]{1,500})》", raw)
    if name_match:
        name = name_match.group("name")
    elif parsed:
        name = raw[: raw.find(parsed.raw)].strip(" ,，;；:-—")
    else:
        name = raw
    name = clean_standard_name(name)
    return name, parsed, edition


def clean_standard_name(name: str | None) -> str:
    if not name:
        return ""
    value = str(name)
    value = value.replace("《", "").replace("》", "")
    value = re.sub(r"[(（]\s*\d{4}\s*年?版\s*[)）]", "", value)
    value = re.sub(r"[(（]\s*[含附]条文说明\s*[)）]", "", value)
    value = re.sub(r"[(（].*?附.*?说明.*?[)）]", "", value)
    value = re.sub(r"[\[【].*?[\]】]", "", value)
    value = re.sub(r"[(（]共.*?[册分卷][)）]", "", value)
    for code in extract_standard_codes(value):
        value = value.replace(code.raw, "")
    return re.sub(r"\s+", " ", value).strip(" ,，;；")


def normalized_name(name: str | None) -> str:
    return re.sub(r"\s+", "", clean_standard_name(name)).casefold()


def codes_equal(left: str | None, right: str | None) -> bool:
    return normalize_standard_code(left) == normalize_standard_code(right)


def iter_reference_parts(text: str | None) -> Iterable[tuple[str, ParsedStandardCode, ParsedEdition]]:
    """Yield nearby quoted names for each code in a text block."""

    raw = str(text or "")
    for code in extract_standard_codes(raw):
        position = raw.find(code.raw)
        before = raw[max(0, position - 180) : position]
        name_match = list(re.finditer(r"《(?P<name>[^》]{1,500})》", before))
        name = clean_standard_name(name_match[-1].group("name")) if name_match else ""
        edition = parse_edition(raw[max(0, position - 40) : position + len(code.raw) + 80])
        yield name, code, edition


def expand_year(year: str | None) -> str | None:
    """Older catalogues print 1990s editions as two digits (CJJ 46-91)."""

    if year and len(year) == 2 and year.isdigit():
        return f"19{year}"
    return year


def code_year_aliases(code: str | None) -> set[str]:
    """Return the code plus its conservative two/four-digit 19xx year alias."""

    normalized = normalize_standard_code(code)
    aliases = {normalized} if normalized else set()
    parsed = parse_standard_code(code)
    if parsed is None or parsed.year is None:
        return aliases
    if len(parsed.year) == 4 and parsed.year.startswith("19"):
        aliases.add(f"{parsed.prefix} {parsed.serial}-{parsed.year[2:]}")
    elif len(parsed.year) == 2:
        aliases.add(f"{parsed.prefix} {parsed.serial}-19{parsed.year}")
    return aliases


def prefix_family(prefix: str | None) -> str:
    """Group a mandatory prefix with its recommended form (GB, GB/T; JGT, JG/T)."""

    value = (prefix or "").upper()
    value = value.replace("/T", "")
    if len(value) >= 3 and value.endswith("T") and "/" not in value:
        value = value[:-1]
    return value


def code_identity(code: str | None) -> tuple[str, str, str | None] | None:
    """Prefix family, serial and four-digit year; None when unparsable."""

    parsed = parse_standard_code(code)
    if parsed is None:
        return None
    return prefix_family(parsed.prefix), parsed.serial, expand_year(parsed.year)


_REVISION_NOTE_RE = re.compile(r"[(（][^()（）]*(?:修订|修改|版)[^()（）]*[)）]")


def comparable_name(name: str | None) -> str:
    """Name key for cross-source identity checks, not for storage or search.

    Revision notes such as （2026年局部修订）, full/half-width punctuation,
    whitespace and the 规范/标准/规程 suffix differ between catalogues for the
    same document.
    """

    value = _REVISION_NOTE_RE.sub("", clean_standard_name(name))
    value = unicodedata.normalize("NFKC", value)
    value = "".join(char for char in value if char.isalnum()).casefold()
    # Revisions routinely rename “规范” to “标准” (or “规程”) under one code.
    return re.sub(r"(?<=.{2})(?:规范|标准|规程)$", "", value)


def names_compatible(left: str | None, right: str | None) -> bool:
    """True when two catalogue titles plausibly name the same document.

    Only used once the code identity already matches: equal keys, one title
    containing the other (a region prefix or part title), or a near-identical
    spelling (设施/装置, 泄漏/泄露).
    """

    a, b = comparable_name(left), comparable_name(right)
    if not a or not b:
        return False
    if a == b:
        return True
    shorter, longer = sorted((a, b), key=len)
    if len(shorter) >= 4 and shorter in longer:
        return True
    return min(len(a), len(b)) >= 6 and SequenceMatcher(None, a, b).ratio() >= 0.85
