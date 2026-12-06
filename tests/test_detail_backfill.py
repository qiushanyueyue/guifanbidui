from app.services.detail_metadata import csres_detail_id, matching_fields
from app.sources.csres import parse_csres_detail_html


def test_detail_enrichment_checks_code_title_url_and_edition():
    url = "http://www.csres.com/detail/1234.html"
    html = """<title>GB 50157-2013 地铁设计规范 - 工标网</title>
      <table><tr><td>标准编号：</td><td>GB 50157-2013</td><td>标准状态：</td><td>现行</td></tr>
      <tr><td>英文名称：</td><td>Code for design of metro</td></tr>
      <tr><td>页数：</td><td>183页</td></tr>
      <tr><td>发布日期：</td><td>2013-08-08</td></tr>
      <tr><td>实施日期：</td><td>—</td></tr>
      <tr><td>出版日期：</td><td>never trust as issue date</td></tr>
      </table>"""
    parsed = parse_csres_detail_html(html, url=url)
    detail = parsed.raw_payload["detail_metadata"]
    assert matching_fields(parsed.code, "地铁设计规范", detail, {url}) == {
        "englishName": "Code for design of metro", "pages": "183页", "release_date": "2013-08-08"
    }
    assert matching_fields(parsed.code, "错误名称", detail, {url}) == {}
    assert matching_fields("GB 50157-2003", "地铁设计规范", detail, {url}) == {}
    assert matching_fields(parsed.code, "地铁设计规范", detail, {"http://www.csres.com/detail/4321.html"}) == {}
    assert matching_fields(parsed.code, "地铁设计规范", detail, {url}, edition="2024年版") == {}
    assert csres_detail_id("http://www.csres.com@example.org/detail/1234.html") is None
