"""
BIS Mitra - Data Ingestion Script
Loads seed data into PostgreSQL and Qdrant
"""
import asyncio
import csv
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from uuid import uuid4

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import settings
from backend.structured_db.database import (
    Base,
    TestingLab,
    QcoProduct,
    CertificationFee,
    LabTestingEstimate,
    HallmarkingInfo,
    ComplaintType,
    SchemeType,
    NablStatus,
    engine,
    async_session_maker,
    init_db,
    close_db,
)


def parse_date(date_str: Optional[str]) -> Optional[date]:
    """Parse date string to date object."""
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return None


# ===========================================
# Data Loading Functions
# ===========================================
def load_json(filepath: Path) -> Dict[str, Any]:
    """Load JSON file."""
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def load_csv(filepath: Path) -> List[Dict[str, Any]]:
    """Load CSV file."""
    with open(filepath, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader)


async def ingest_testing_labs(session: AsyncSession, data_dir: Path) -> int:
    """Ingest testing labs from CSV."""
    csv_path = data_dir / "testing_labs.csv"
    if not csv_path.exists():
        print(f"Warning: Testing labs CSV not found: {csv_path}")
        return 0

    rows = load_csv(csv_path)
    count = 0

    for row in rows:
        # Check if already exists
        stmt = select(TestingLab).where(TestingLab.lab_id == row["lab_id"])
        result = await session.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing:
            continue

        # Parse IS codes
        is_codes = [code.strip() for code in row["is_codes_covered"].split(";") if code.strip()]

        # Default nabl_status to ACCREDITED if not in CSV
        nabl_status = NablStatus.ACCREDITED
        if "nabl_status" in row and row["nabl_status"]:
            try:
                nabl_status = NablStatus(row["nabl_status"])
            except ValueError:
                pass

        lab = TestingLab(
            lab_id=row["lab_id"],
            lab_name=row["lab_name"],
            address=row["address"],
            city=row["city"],
            state=row["state"],
            pincode=row["pincode"],
            contact_person=row["contact_person"] or None,
            email=row["email"] or None,
            phone=row["phone"] or None,
            is_codes_covered=is_codes,
            nabl_accredited=row["nabl_accredited"].lower() == "true",
            nabl_cert_number=row["nabl_cert_number"] or None,
            nabl_validity=parse_date(row["nabl_validity"]),
            nabl_status=nabl_status,
            bis_recognized=row["bis_recognized"].lower() == "true",
            bis_recognition_date=parse_date(row["bis_recognition_date"]),
            scope_of_recognition=row["scope_of_recognition"] or None,
            latitude=float(row["latitude"]) if row["latitude"] else None,
            longitude=float(row["longitude"]) if row["longitude"] else None,
        )
        session.add(lab)
        count += 1

    await session.flush()
    print(f"Ingested {count} testing labs")
    return count


async def ingest_qco_products(session: AsyncSession, data_dir: Path) -> int:
    """Ingest QCO products from JSON."""
    json_path = data_dir / "qco_products.json"
    if not json_path.exists():
        print(f"⚠️  QCO products JSON not found: {json_path}")
        return 0

    data = load_json(json_path)
    products = data.get("products", [])
    count = 0

    for product in products:
        stmt = select(QcoProduct).where(
            QcoProduct.hsn_code == product["hsn_code"],
            QcoProduct.product_category == product["product_category"],
        )
        result = await session.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing:
            continue

        # Map scheme string to SchemeType enum
        scheme_str = product["scheme"]
        if "Scheme-I" in scheme_str or "Scheme-I" in scheme_str:
            scheme = SchemeType.SCHEME_I
        elif "Scheme-II" in scheme_str or "CRS" in scheme_str:
            scheme = SchemeType.SCHEME_II
        elif "FMCS" in scheme_str:
            scheme = SchemeType.FMCS
        elif "ECO" in scheme_str:
            scheme = SchemeType.ECO_MARK
        elif "HALLMARK" in scheme_str:
            scheme = SchemeType.HALLMARKING
        else:
            scheme = SchemeType.SCHEME_I  # default

        qco = QcoProduct(
            hsn_code=product["hsn_code"],
            product_category=product["product_category"],
            product_description=product["product_description"],
            applicable_is_codes=product["applicable_is_codes"],
            scheme=scheme,
            mandatory=product["mandatory"],
            gazette_notification=product["gazette_notification"] or None,
            effective_date=parse_date(product.get("effective_date")),
            remarks=product["remarks"] or None,
        )
        session.add(qco)
        count += 1

    await session.flush()
    print(f"Ingested {count} QCO products")
    return count


async def ingest_certification_fees(session: AsyncSession, data_dir: Path) -> int:
    """Ingest certification fees from JSON."""
    json_path = data_dir / "certification_fees.json"
    if not json_path.exists():
        print(f"⚠️  Certification fees JSON not found: {json_path}")
        return 0

    data = load_json(json_path)
    scheme_fees = data.get("scheme_fees", {})
    lab_estimates = data.get("lab_testing_estimates", {})
    count = 0

    # Ingest scheme fees
    for scheme_key, fees in scheme_fees.items():
        scheme = SchemeType(scheme_key)

        # Handle marking fee specially
        marking_fee = fees.get("marking_fee", {})
        if marking_fee:
            examples = marking_fee.get("examples", {})
            for product_type, desc in examples.items():
                fee = CertificationFee(
                    scheme=scheme,
                    fee_category="marking_fee",
                    fee_name=f"marking_fee_{product_type}",
                    fee_amount=None,  # Percentage-based
                    fee_type="percentage",
                    fee_description=f"{marking_fee.get('description', '')}: {desc}",
                    conditions=product_type,
                )
                session.add(fee)
                count += 1

        # Handle other fees
        for fee_key, fee_value in fees.items():
            if fee_key == "marking_fee":
                continue

            if isinstance(fee_value, dict):
                continue  # Skip nested structures

            fee_type = "fixed"
            if "per_man_day" in fee_key:
                fee_type = "per_man_day"
            elif "actual" in str(fee_value).lower():
                fee_type = "actuals"

            fee = CertificationFee(
                scheme=scheme,
                fee_category="general",
                fee_name=fee_key,
                fee_amount=float(fee_value) if isinstance(fee_value, (int, float)) else None,
                fee_type=fee_type,
                fee_description=fee_key.replace("_", " ").title(),
            )
            session.add(fee)
            count += 1

    # Ingest lab testing estimates
    for is_code, estimate in lab_estimates.items():
        stmt = select(LabTestingEstimate).where(LabTestingEstimate.is_code == is_code)
        result = await session.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing:
            continue

        # Parse cost range
        cost_str = estimate.get("estimated_cost_inr", "0-0")
        cost_parts = cost_str.replace("₹", "").replace(",", "").split("-")
        cost_min = float(cost_parts[0]) if cost_parts[0] else 0
        cost_max = float(cost_parts[1]) if len(cost_parts) > 1 and cost_parts[1] else cost_min

        # Parse duration range
        duration_str = estimate.get("duration_days", "0-0")
        dur_parts = duration_str.split("-")
        dur_min = int(dur_parts[0]) if dur_parts[0] else 0
        dur_max = int(dur_parts[1]) if len(dur_parts) > 1 and dur_parts[1] else dur_min

        lab_est = LabTestingEstimate(
            is_code=is_code,
            standard_title=estimate.get("description", ""),
            description=estimate.get("description", ""),
            estimated_cost_min=cost_min,
            estimated_cost_max=cost_max,
            duration_days_min=dur_min,
            duration_days_max=dur_max,
            key_tests=estimate.get("key_tests", []),
        )
        session.add(lab_est)
        count += 1

    await session.flush()
    print(f"Ingested {count} fee records")
    return count


async def ingest_hallmarking_info(session: AsyncSession, data_dir: Path) -> int:
    """Ingest hallmarking grades from JSON."""
    json_path = data_dir / "hallmarking_consumer.json"
    if not json_path.exists():
        print(f"⚠️  Hallmarking JSON not found: {json_path}")
        return 0

    data = load_json(json_path)
    hallmarking = data.get("hallmarking", {})
    count = 0

    # Gold grades
    for grade_info in hallmarking.get("purity_grades", {}).get("gold", []):
        stmt = select(HallmarkingInfo).where(
            HallmarkingInfo.category == "gold",
            HallmarkingInfo.grade == grade_info["grade"],
        )
        result = await session.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing:
            continue

        info = HallmarkingInfo(
            category="gold",
            grade=grade_info["grade"],
            fineness=grade_info["fineness"],
            description=grade_info["description"],
            is_mandatory=True,
        )
        session.add(info)
        count += 1

    # Silver grades
    for grade_info in hallmarking.get("purity_grades", {}).get("silver", []):
        stmt = select(HallmarkingInfo).where(
            HallmarkingInfo.category == "silver",
            HallmarkingInfo.grade == grade_info["grade"],
        )
        result = await session.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing:
            continue

        info = HallmarkingInfo(
            category="silver",
            grade=grade_info["grade"],
            fineness=grade_info["fineness"],
            description=grade_info["description"],
            is_mandatory=True,
        )
        session.add(info)
        count += 1

    await session.flush()
    print(f"Ingested {count} hallmarking grades")
    return count


async def ingest_complaint_types(session: AsyncSession, data_dir: Path) -> int:
    """Ingest complaint types from JSON."""
    json_path = data_dir / "hallmarking_consumer.json"
    if not json_path.exists():
        print(f"⚠️  Hallmarking JSON not found: {json_path}")
        return 0

    data = load_json(json_path)
    complaints = data.get("consumer_complaints", {}).get("complaint_types", [])
    count = 0

    for complaint in complaints:
        stmt = select(ComplaintType).where(
            ComplaintType.type_code == complaint["type"].lower().replace(" ", "_")
        )
        result = await session.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing:
            continue

        ctype = ComplaintType(
            type_code=complaint["type"].lower().replace(" ", "_"),
            type_name=complaint["type"],
            description=complaint["description"],
            evidence_required=complaint.get("evidence_required", []),
            process_steps={
                "steps": data.get("consumer_complaints", {}).get("complaint_process", [])
            },
        )
        session.add(ctype)
        count += 1

    await session.flush()
    print(f"Ingested {count} complaint types")
    return count


# ===========================================
# Main Ingestion Function
# ===========================================
async def main():
    """Run full ingestion pipeline."""
    data_dir = Path(__file__).parent.parent.parent / "data" / "seed"
    print(f"Loading seed data from: {data_dir}")
    print(f"Database: {settings.database_url}")

    # Initialize database
    await init_db()

    async with async_session_maker() as session:
        try:
            total = 0

            total += await ingest_testing_labs(session, data_dir)
            total += await ingest_qco_products(session, data_dir)
            total += await ingest_certification_fees(session, data_dir)
            total += await ingest_hallmarking_info(session, data_dir)
            total += await ingest_complaint_types(session, data_dir)

            await session.commit()
            print(f"\nIngestion complete! Total records: {total}")

        except Exception as e:
            await session.rollback()
            print(f"\nIngestion failed: {e}")
            raise
        finally:
            await close_db()


if __name__ == "__main__":
    asyncio.run(main())