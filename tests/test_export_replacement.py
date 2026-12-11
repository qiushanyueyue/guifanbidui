import io

from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.endpoints import export_standards
from app.models.base import Base
from app.models.models import StandardV2Model, StandardV2RelationModel
from app.models.schemas import ExportRequest


async def _rows(response):
    data = b"".join([chunk async for chunk in response.body_iterator])
    return load_workbook(io.BytesIO(data), read_only=True)


def test_export_single_current_successor_is_opt_in_and_preserves_review(monkeypatch):
    import asyncio

    monkeypatch.setenv("STANDARDS_DATASET", "v2")
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        def add(number, year, name, status, **kw):
            code = f"GB {number}-{year}"
            row = StandardV2Model(code=code, normalized_code=code, base_code=code, name=name,
                                  standard_prefix="GB", standard_number=number, standard_year=year,
                                  status=status, data_quality_status="publishable", **kw)
            db.add(row)
            db.flush()
            return row

        old = add("50157", "2003", "旧地铁规范", "abolished")
        new = add("50157", "2013", "新版地铁规范", "current", amendment="局部修订")
        other = add("55001", "2021", "未来规范", "upcoming")
        inactive = add("50001", "2001", "另一旧规范", "abolished")
        no_edge = add("50003", "2001", "无替代的规范", "abolished")
        multiple = add("50004", "2001", "多个替代的规范", "abolished")
        def edge(a, b, kind="replaced_by"):
            db.add(StandardV2RelationModel(source_standard_id=a.id, target_standard_id=b.id, relation_type=kind))
        edge(old, new)
        edge(inactive, other)
        edge(no_edge, new, "replaces")
        edge(multiple, new)
        edge(multiple, other)
        db.flush()
        inputs = [{"code": s.code, "name": s.name} for s in (old, inactive, no_edge, multiple)]
        inputs += [{"code": "UNKNOWN 999-2020", "name": '=1+1'}]
        normal = asyncio.run(_rows(export_standards(ExportRequest(standards=inputs), db)))
        checked = asyncio.run(_rows(export_standards(ExportRequest(standards=inputs, replace_obsolete=True), db)))
        assert normal.sheetnames == ["规范查新结果"]
        assert checked.sheetnames == ["规范查新结果", "新版引用清单"]
        assert list(normal.active.values) == list(checked.active.values)
        assert checked.active["A6"].data_type == "s"
        rows = list(checked["新版引用清单"].values)
        assert rows[1:] == [(old.code, new.name, new.code, "局部修订", "采用明确替代标准")]
