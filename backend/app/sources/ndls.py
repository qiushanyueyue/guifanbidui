"""Bounded, exact-ID fallback for selected construction standards in the NDLS catalogue."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from app.services.standard_normalizer import normalize_standard_code, normalized_name
from app.sources.base import HttpSource, ParseError, SourceRecord

DETAIL_ROOT = "https://ndls.cnis.ac.cn/standard/detail/"
# Reviewed public catalogue records. Never construct a target from input text.
DETAIL_IDS = {
    "建标 143-2010": "45bf89d53ce30758f6c8263f13719b84",
    "建标 144-2010": "a1c679ada10a75d0277fba9f14e898fc",
    "建标 145-2010": "beedc38115d1ba400d7ee210058fea7e",
    "建标 165-2013": "4b25045580b81baf19899e78c7b16a5a",
    "建标 166-2013": "da77437627d7fb79fb5f6ca20ddf8bce",
    "建标 172-2016": "cc3f372a3582304146afeec5bfe20354",
}
STATUSES = {"现行", "废止", "即将实施", "被替代", "局部修订"}


def _title_key(value: str) -> str:
    return normalized_name(re.sub(r"\s*[（(]附条文说明[）)]\s*$", "", value))


def parse_catalogue_record(html: str, *, code: str, expected_name: str, url: str) -> SourceRecord:
    soup = BeautifulSoup(html, "html.parser")
    headers = soup.select(".info-item-1 > .info-item-1-title")
    titles = soup.select(".info-item-1-content > .info-item-1-content-title")
    if len(headers) != 1 or len(titles) != 1:
        raise ParseError("NDLS primary detail structure missing or ambiguous", source="ndls", url=url)
    status_node = headers[0].select_one(":scope > .label")
    code_node = headers[0].select_one(":scope > .title")
    status = status_node.get_text(strip=True) if status_node else ""
    observed_code = normalize_standard_code(code_node.get_text(strip=True)) if code_node else None
    title = titles[0].get_text(strip=True)
    if observed_code != code or not _title_key(expected_name) or _title_key(title) != _title_key(expected_name):
        raise ParseError("NDLS primary detail identity mismatch", source="ndls", url=url)
    if status not in STATUSES:
        raise ParseError("NDLS primary detail has no recognized explicit status", source="ndls", url=url)
    # Catalogue metadata is supplemental evidence, not an issuing authority.
    return SourceRecord(source_name="ndls", code=code, name=expected_name,
                        source_status=status, source_url=url, raw_payload={"catalogue_title": title, "status": status})


class NdlsSource(HttpSource):
    name = "ndls"

    def verify_registered(self, code: str, expected_name: str) -> SourceRecord | None:
        detail_id = DETAIL_IDS.get(code)
        if not detail_id or not _title_key(expected_name):
            return None
        url = DETAIL_ROOT + detail_id
        response = self._request("GET", url, max_retries=0, allow_redirects=False)
        if response.status_code != 200 or urlsplit(response.url) != urlsplit(url):
            raise ParseError("NDLS detail returned a redirect or unexpected page", source=self.name, url=url)
        return parse_catalogue_record(self.response_text(response), code=code, expected_name=expected_name, url=url)
