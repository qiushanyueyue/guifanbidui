from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.endpoints import verification_coverage
from app.models.base import Base
from app.models.models import StandardV2Model, StandardV2SourceModel, StagingStandardModel


def test_coverage_counts_distinct_published_identities_and_separates_conflicts(monkeypatch):
    monkeypatch.setenv("STANDARDS_DATASET", "v2")
    engine=create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as db:
        def make(n, status):
            code=f"GB {n}-2026"
            row=StandardV2Model(code=code,base_code=code,normalized_code=code,
                                standard_prefix="GB",standard_number=str(n),standard_year="2026",status=status)
            db.add(row)
            db.flush()
            return row

        a,b,c = make(11,"current"),make(12,"unknown"),make(13,"conflict")
        def evidence(row, site, raw, day):
            raw_row=StagingStandardModel(source_name=site,raw_code=row.code,content_hash=f"{row.id}-{site}-{day}")
            db.add(raw_row);db.flush()
            db.add(StandardV2SourceModel(standard_id=row.id,staging_id=raw_row.id,source_name=site,
                                        source_url="https://example.test/one",observed_status=raw,
                                        fetched_at=datetime(2026,12,day)))
        evidence(a,"csres","现行",3)
        evidence(a,"csres","现行",4)
        evidence(a,"ndls","现行",5)
        evidence(b,"soujianzhu","",5)
        evidence(c,"csres","现行",5)
        hidden = make(14, "current")
        hidden.data_quality_status = "quarantined"
        evidence(hidden, "csres", "现行", 5)
        db.commit()
        coverage=verification_coverage(db)
        assert coverage["verified_total"]==1
        assert coverage["reference_only"]==1 and coverage["conflicts"]==1
        assert [(s["count"],s["last_checked"][:10]) for s in coverage["sites"]]==[(1,"2026-12-04"),(1,"2026-12-05")]
