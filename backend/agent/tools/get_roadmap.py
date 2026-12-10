"""
BIS Mitra - Certification Roadmap Tool
"""
from typing import Dict, Any, List
from backend.structured_db.database import get_session, FeeRepository, LabTestingRepository, LabTestingEstimate
from backend.agent.tools.recommend_standards import recommend_applicable_standards
from backend.config import settings
from backend.observability.logging import get_logger

logger = get_logger(__name__)

# Scheme descriptions
SCHEME_DESCRIPTIONS = {
    "SCHEME_I": "Scheme-I (ISI Mark) - Product certification for domestic manufacturers. Requires factory inspection and sample testing.",
    "SCHEME_II": "Scheme-II (CRS) - Compulsory Registration Scheme for electronics & IT products. Based on test reports from BIS-recognized labs, no factory inspection.",
    "FMCS": "Foreign Manufacturers Certification Scheme - For foreign manufacturers exporting to India. Requires Authorized Indian Representative (AIR) and foreign factory inspection.",
    "ECO_MARK": "Eco-Mark Scheme - Voluntary environmental certification for eco-friendly products.",
    "HALLMARKING": "Hallmarking Scheme - Mandatory hallmarking of gold/silver jewellery with HUID.",
}


async def get_certification_roadmap(
    is_codes: List[str],
    persona: str,
) -> Dict[str, Any]:
    """
    Generate step-by-step certification roadmap with fees and timeline.
    """
    try:
        # Determine primary scheme from IS codes by looking up QCO products
        from backend.structured_db.database import get_session, QcoRepository

        scheme = "SCHEME_I"  # Default
        product_category = None
        async with get_session() as session:
            repo = QcoRepository(session)
            # Find QCO products matching any of the IS codes
            for is_code in is_codes:
                products = await repo.find_by_is_code(is_code)
                if products:
                    scheme = products[0].scheme.value
                    product_category = products[0].product_category
                    break

        async with get_session() as session:
            fee_repo = FeeRepository(session)
            lab_test_repo = LabTestingRepository(session)

            # Get fees for the scheme
            fees = await fee_repo.get_fees_by_scheme(scheme)

            # Get lab testing estimates
            lab_estimates = await lab_test_repo.get_by_is_codes(is_codes)

            # Build fee list - deduplicate by fee_name (keep first occurrence per fee_name)
            # For marking fees, only include the one matching the product category
            fee_list = []
            seen_fee_names = set()
            total_testing_cost = 0

            for fee in fees:
                if fee.fee_name not in seen_fee_names:
                    # For marking fees, check if it matches the product category
                    if fee.fee_name.startswith("marking_fee_"):
                        # Extract category from fee_name (e.g., "marking_fee_domestic_appliances" -> "domestic_appliances")
                        fee_category = fee.fee_name.replace("marking_fee_", "")
                        if product_category and fee_category not in product_category.lower().replace(" ", "_").replace("-", "_"):
                            continue  # Skip irrelevant marking fee
                    seen_fee_names.add(fee.fee_name)
                    # Fix UTF-8 encoding for rupee symbol
                    desc = (fee.fee_description or "").replace('₹', 'Rs. ').replace('â¹', 'Rs. ')
                    fee_list.append({
                        "fee_name": fee.fee_name,
                        "amount_inr": float(fee.fee_amount) if fee.fee_amount else 0,
                        "description": desc,
                        "fee_type": fee.fee_type,
                    })

            # Add testing costs
            for est in lab_estimates:
                if est.estimated_cost_min:
                    fee_list.append({
                        "fee_name": f"testing_{est.is_code}",
                        "amount_inr": (est.estimated_cost_min + est.estimated_cost_max) / 2,
                        "description": f"Lab testing for {est.is_code}: {est.standard_title}",
                        "fee_type": "testing",
                    })
                    total_testing_cost += (est.estimated_cost_min + est.estimated_cost_max) / 2

            # Build timeline
            timeline = {
                "SCHEME_I": 83,
                "SCHEME_II": 36,
                "FMCS": 128,
                "ECO_MARK": 76,
                "HALLMARKING": 9,
            }.get(scheme, 60)

            # Next steps based on scheme
            next_steps = {
                "SCHEME_I": [
                    "Prepare application (Form-I) with all required documents on ManakOnline",
                    "Submit test reports from BIS-recognized lab (not older than 90 days)",
                    "Pay application fee (₹1,000) and processing fee",
                    "Schedule factory inspection with BIS officer",
                    "Address any non-conformities from inspection",
                    "Pay license fee (₹10,000/year) and marking fee upon grant",
                    "Maintain compliance for annual surveillance",
                ],
                "SCHEME_II": [
                    "Get product tested at BIS-recognized lab for applicable IS standard",
                    "Register on CRS portal (crs.bis.gov.in)",
                    "Submit Form-II with test report and documents",
                    "Pay registration fee (₹10,000 per product)",
                    "Receive registration number and use Standard Mark",
                    "Renew every 2 years (₹5,000 per product)",
                ],
                "FMCS": [
                    "Appoint Authorized Indian Representative (AIR) in India",
                    "AIR submits application on ManakOnline with foreign factory details",
                    "Pay AIR registration fee (₹5,000) and application fee",
                    "Coordinate BIS officer visit to foreign factory",
                    "Pay travel/inspection expenses for BIS officer",
                    "Submit samples for testing in India",
                    "Pay license fee and marking fee upon grant",
                ],
            }.get(scheme, [
                "Consult BIS portal for scheme-specific requirements",
                "Prepare application with required documents",
                "Submit test reports from recognized lab",
                "Pay applicable fees",
                "Complete inspection/testing process",
            ])

            return {
                "scheme": SCHEME_DESCRIPTIONS.get(scheme, scheme),
                "scheme_code": scheme,
                "fees": fee_list,
                "total_testing_cost_estimate": round(total_testing_cost, 2),
                "total_timeline_days": timeline,
                "next_steps": next_steps,
            }

    except Exception as e:
        logger.error("Get roadmap failed", error=str(e))
        return {
            "scheme": "Unable to determine scheme",
            "fees": [],
            "total_timeline_days": 0,
            "next_steps": ["Contact BIS for guidance"],
            "error": str(e),
        }