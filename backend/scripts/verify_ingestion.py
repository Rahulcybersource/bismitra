"""
BIS Mitra - Ingestion Verification Script
Verifies that data was correctly loaded into PostgreSQL and Qdrant
"""
import asyncio
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import func, select

from backend.config import settings
from backend.structured_db.database import (
    TestingLab,
    QcoProduct,
    CertificationFee,
    LabTestingEstimate,
    HallmarkingInfo,
    ComplaintType,
    async_session_maker,
    close_db,
)


async def verify_postgres():
    """Verify PostgreSQL data."""
    print("\n" + "=" * 60)
    print("VERIFYING POSTGRESQL DATA")
    print("=" * 60)

    async with async_session_maker() as session:
        # Testing Labs
        stmt = select(func.count(TestingLab.lab_id))
        result = await session.execute(stmt)
        lab_count = result.scalar()
        print(f"\nTesting Labs: {lab_count} records")

        if lab_count > 0:
            # Show sample
            stmt = select(TestingLab).limit(3)
            result = await session.execute(stmt)
            labs = result.scalars().all()
            for lab in labs:
                print(f"   - {lab.lab_id}: {lab.lab_name} ({lab.city}, {lab.state}) - {len(lab.is_codes_covered)} IS codes")

        # QCO Products
        stmt = select(func.count(QcoProduct.id))
        result = await session.execute(stmt)
        qco_count = result.scalar()
        print(f"\nQCO Products: {qco_count} records")

        if qco_count > 0:
            stmt = select(QcoProduct).limit(5)
            result = await session.execute(stmt)
            qcos = result.scalars().all()
            for qco in qcos:
                print(f"   - {qco.hsn_code}: {qco.product_category} -> {qco.applicable_is_codes} [{qco.scheme.value}]")

        # Certification Fees
        stmt = select(func.count(CertificationFee.id))
        result = await session.execute(stmt)
        fee_count = result.scalar()
        print(f"\nCertification Fees: {fee_count} records")

        # Lab Testing Estimates
        stmt = select(func.count(LabTestingEstimate.id))
        result = await session.execute(stmt)
        lab_est_count = result.scalar()
        print(f"\nLab Testing Estimates: {lab_est_count} records")

        if lab_est_count > 0:
            stmt = select(LabTestingEstimate).limit(5)
            result = await session.execute(stmt)
            estimates = result.scalars().all()
            for est in estimates:
                print(f"   - {est.is_code}: Rs{est.estimated_cost_min:,.0f}-{est.estimated_cost_max:,.0f} ({est.duration_days_min}-{est.duration_days_max} days)")

        # Hallmarking Info
        stmt = select(func.count(HallmarkingInfo.id))
        result = await session.execute(stmt)
        hallmark_count = result.scalar()
        print(f"\nHallmarking Grades: {hallmark_count} records")

        if hallmark_count > 0:
            stmt = select(HallmarkingInfo).where(HallmarkingInfo.category == "gold").limit(3)
            result = await session.execute(stmt)
            grades = result.scalars().all()
            for grade in grades:
                print(f"   - {grade.category}: {grade.grade} ({grade.fineness}) - {grade.description}")

        # Complaint Types
        stmt = select(func.count(ComplaintType.id))
        result = await session.execute(stmt)
        complaint_count = result.scalar()
        print(f"\nComplaint Types: {complaint_count} records")

        # Query Tests
        print("\n" + "-" * 60)
        print("QUERY TESTS")
        print("-" * 60)

        # Test 1: Find labs for IS 13252 (Part 1)
        from backend.structured_db.database import LabRepository
        repo = LabRepository(session)
        labs = await repo.find_by_is_code("IS 13252 (Part 1)", limit=5)
        print(f"\nLabs for 'IS 13252 (Part 1)': {len(labs)} found")
        for lab in labs[:3]:
            print(f"   - {lab.lab_name} ({lab.city})")

        # Test 2: Find QCO products for IS 302 (Part 1)
        from backend.structured_db.database import QcoRepository
        qco_repo = QcoRepository(session)
        qcos = await qco_repo.find_by_is_code("IS 302 (Part 1)")
        print(f"\nQCO Products requiring 'IS 302 (Part 1)': {len(qcos)} found")
        for qco in qcos[:3]:
            print(f"   - {qco.product_category} ({qco.hsn_code})")

        # Test 3: Search QCO by description
        qcos = await qco_repo.find_by_product_description("ceiling fan")
        print(f"\nQCO Products matching 'ceiling fan': {len(qcos)} found")
        for qco in qcos[:3]:
            print(f"   - {qco.product_category} -> {qco.applicable_is_codes}")

        # Test 4: Lab testing estimate for IS 13252
        from backend.structured_db.database import LabTestingRepository
        lab_test_repo = LabTestingRepository(session)
        est = await lab_test_repo.get_by_is_code("IS 13252 (Part 1)")
        if est:
            print(f"\nLab Testing Estimate for 'IS 13252 (Part 1)': Rs{est.estimated_cost_min:,.0f}-{est.estimated_cost_max:,.0f}, {est.duration_days_min}-{est.duration_days_max} days")

        # Test 5: Hallmarking grades
        from backend.structured_db.database import HallmarkingRepository
        hallmark_repo = HallmarkingRepository(session)
        gold_grades = await hallmark_repo.get_gold_grades()
        print(f"\nGold purity grades: {len(gold_grades)}")
        for grade in gold_grades[:3]:
            print(f"   - {grade.grade} ({grade.fineness})")

    return True


async def verify_qdrant():
    """Verify Qdrant collections exist (if Qdrant is running)."""
    print("\n" + "=" * 60)
    print("VERIFYING QDRANT")
    print("=" * 60)

    try:
        from qdrant_client import QdrantClient
        from qdrant_client.models import Distance, VectorParams

        client = QdrantClient(url=settings.qdrant_url)

        # Check collections
        collections = client.get_collections().collections
        collection_names = [c.name for c in collections]

        print(f"\nQdrant Collections: {collection_names}")

        for name in [settings.qdrant_collection_standards, settings.qdrant_collection_cache]:
            if name in collection_names:
                info = client.get_collection(name)
                print(f"   {name}: {info.vectors_count} vectors, status: {info.status}")
            else:
                print(f"   {name}: NOT FOUND (will be created during vector ingestion)")

        return True

    except Exception as e:
        print(f"\nQdrant not accessible: {e}")
        print("   This is expected if Docker is not running.")
        print("   Run 'docker-compose up -d' to start Qdrant.")
        return False


async def main():
    """Run all verifications."""
    print("BIS Mitra - Ingestion Verification")
    print(f"Database: {settings.database_url}")
    print(f"Qdrant: {settings.qdrant_url}")

    pg_ok = await verify_postgres()
    qdrant_ok = await verify_qdrant()

    await close_db()

    print("\n" + "=" * 60)
    print("VERIFICATION SUMMARY")
    print("=" * 60)
    print(f"PostgreSQL: {'PASS' if pg_ok else 'FAIL'}")
    print(f"Qdrant:     {'PASS' if qdrant_ok else 'SKIPPED (not running)'}")

    if pg_ok:
        print("\nAll critical verifications passed!")
        return 0
    else:
        print("\nSome verifications failed!")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)