"""Reviewed, source-attributed display fields; never used to decide status."""

# CSRES detail 226752, identity and metadata checked on 2026-12-06.
# The scope below is a short paraphrase, not a copy of the source text.
REVIEWED_DETAIL_METADATA = {
    "GB 50763-2012": {
        "source": "http://www.csres.com/detail/226752.html",
        "fields": {
            "englishName": "Codes for accessibility design",
            "department": "中华人民共和国住房和城乡建设部",
            "drafting_unit": "北京市建筑设计研究院",
            "publisher": "中国建筑工业出版社",
            "pages": "94页",
            "ics": "93.080.99 有关道路工程的其他标准",
            "ccs": "P51 城市交通工程",
            "summary": "适用于城市道路、广场、绿地、居住区、居住建筑、公共建筑及历史文物保护建筑等的无障碍设计。",
        },
    },
}


# Reviewed publisher notices, use the dated notice rather than the later
# website posting timestamp. These supply metadata only, not status.
REVIEWED_OFFICIAL_DETAIL = {
    "GB 55008-2021": {
        "name": "混凝土结构通用规范",
        "source": "https://www.mohurd.gov.cn/gongkai/zc/wjk/art/2021/art_17339_762454.html",
        "fields": {
            "department": "中华人民共和国住房和城乡建设部",
            "publisher": "中国建筑出版传媒有限公司",
            "release_date": "2021-09-08", "implement_date": "2022-04-01",
        },
    },
    "GB 55002-2021": {
        "name": "建筑与市政工程抗震通用规范",
        "source": "https://www.mohurd.gov.cn/gongkai/zc/wjk/art/2021/art_17339_761174.html",
        "fields": {
            "department": "中华人民共和国住房和城乡建设部",
            "release_date": "2021-04-09", "implement_date": "2022-01-01",
        },
    },
    "GB 55019-2021": {
        "name": "建筑与市政工程无障碍通用规范",
        "source": "https://www.mohurd.gov.cn/gongkai/zc/wjk/art/2021/art_17339_762461.html",
        "fields": {
            "department": "中华人民共和国住房和城乡建设部",
            "release_date": "2021-09-08", "implement_date": "2022-04-01",
        },
    },
}
