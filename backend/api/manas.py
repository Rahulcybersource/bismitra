"""
BIS Mitra - MANAS Portal Gateway & Compliance Precision API
Provides deterministic validators for ISI, CRS, HUID codes and portal navigation.
"""
import re
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from backend.structured_db.database import (
    get_session,
    QcoRepository,
    FeeRepository,
    LabTestingRepository,
    SchemeType,
)
from backend.observability.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)

# ===========================================
# Validation Patterns
# ===========================================

# ISI Licence: CM/L-XXXXXXX (7 digits after CM/L-)
ISI_PATTERN = re.compile(r"^CM/L-\d{7}$", re.IGNORECASE)

# CRS Registration: R-XXXXXXXX (8 digits after R-)
CRS_PATTERN = re.compile(r"^R-\d{8}$", re.IGNORECASE)

# Gold HUID: 6-char alphanumeric (A-Z, 0-9)
HUID_PATTERN = re.compile(r"^[A-Z0-9]{6}$", re.IGNORECASE)


# ===========================================
# Request/Response Models
# ===========================================

class LicenseVerifyRequest(BaseModel):
    """Request to verify a licence/registration/HUID code."""
    code: str = Field(..., min_length=1, max_length=50, description="ISI, CRS, or HUID code to verify")


class SchemeDetails(BaseModel):
    """Details about a certification scheme."""
    scheme_name: str
    scheme_code: str
    description: str
    applicable_products: List[str]
    marking_requirements: List[str]


class LicenseVerifyResponse(BaseModel):
    """Response for licence/registration/HUID verification."""
    code: str
    code_type: str  # "ISI", "CRS", "HUID", "UNKNOWN"
    is_valid_format: bool
    scheme_details: Optional[SchemeDetails] = None
    stop_marking_check: Optional[str] = None
    portal_links: Dict[str, str] = {}
    additional_info: Dict[str, Any] = {}


class FeeBreakdown(BaseModel):
    """Individual fee component."""
    fee_name: str
    amount_inr: float
    description: str
    fee_type: Optional[str] = None


class FeeConcession(BaseModel):
    """MSME concession details."""
    category: str
    concession_percent: int
    description: str


class MarkingFeeResponse(BaseModel):
    """Response for marking fee query."""
    product_category: str
    applicable_is_codes: List[str]
    scheme: str
    fee_breakdown: List[FeeBreakdown]
    total_estimated_fees: float
    msme_concessions: List[FeeConcession]
    notes: List[str] = []


class PortalRouteStep(BaseModel):
    """Single step in a portal pathway."""
    step: int
    title: str
    description: str
    action_url: Optional[str] = None
    documents_required: List[str] = []
    estimated_days: Optional[int] = None


class PortalRouteResponse(BaseModel):
    """Response for portal routes."""
    scheme: str
    scheme_display: str
    steps: List[PortalRouteStep]
    total_estimated_days: int
    key_portal_urls: Dict[str, str]


# ===========================================
# Helper Functions
# ===========================================

def _identify_code_type(code: str) -> str:
    """Identify the type of code provided."""
    code_upper = code.strip().upper()
    if ISI_PATTERN.match(code_upper):
        return "ISI"
    elif CRS_PATTERN.match(code_upper):
        return "CRS"
    elif HUID_PATTERN.match(code_upper):
        return "HUID"
    return "UNKNOWN"


def _get_scheme_details(code_type: str) -> SchemeDetails:
    """Get scheme details based on code type."""
    if code_type == "ISI":
        return SchemeDetails(
            scheme_name="Scheme-I (ISI Mark)",
            scheme_code="SCHEME_I",
            description="Mandatory certification for products under Quality Control Orders (QCOs). Manufacturer must obtain BIS licence to use ISI mark.",
            applicable_products=["Steel pipes", "Electrical appliances", "Cement", "Pressure cookers", "Switches", "And other QCO-notified products"],
            marking_requirements=["Valid BIS licence (CM/L number)", "Product conforms to relevant IS", "Marking fee paid", "Factory inspection passed"],
        )
    elif code_type == "CRS":
        return SchemeDetails(
            scheme_name="Scheme-II (CRS - Compulsory Registration Scheme)",
            scheme_code="SCHEME_II",
            description="Registration scheme for electronics and IT products. Manufacturer must register product with BIS and obtain R-number.",
            applicable_products=["Mobile phone chargers", "Laptops", "LED lamps", "Televisions", "Batteries", "And other CRS-notified electronics"],
            marking_requirements=["Valid CRS registration (R-number)", "Product tested at BIS-recognized lab", "Registration fee paid", "Self-declaration of conformity"],
        )
    elif code_type == "HUID":
        return SchemeDetails(
            scheme_name="Hallmarking (Gold/Silver Jewellery)",
            scheme_code="HALLMARKING",
            description="Mandatory hallmarking of gold and silver jewellery with HUID (Hallmark Unique Identification).",
            applicable_products=["Gold jewellery (14K, 18K, 22K)", "Gold coins/medallions (up to 20g)", "Silver jewellery (999, 925, 800 fineness)"],
            marking_requirements=["BIS-recognized AHC hallmarking", "HUID laser-engraved on article", "Jeweller registered on ManakOnline", "Purity grade marked (e.g., 22K916)"],
        )
    return SchemeDetails(
        scheme_name="Unknown",
        scheme_code="UNKNOWN",
        description="Code format not recognized",
        applicable_products=[],
        marking_requirements=[],
    )


def _get_stop_marking_guidance(code_type: str) -> str:
    """Get stop-marking check guidance."""
    if code_type == "ISI":
        return (
            "To check if a product should stop marking: "
            "1. Verify CM/L number on ManakOnline (manakonline.bis.gov.in) → 'Verify License' "
            "2. Check if licence is suspended, expired, or cancelled "
            "3. Confirm product is still under QCO (some products may be de-notified) "
            "4. If licence invalid → STOP MARKING ISI mark immediately"
        )
    elif code_type == "CRS":
        return (
            "To check if a product should stop marking CRS: "
            "1. Verify R-number on ManakOnline → 'Verify CRS Registration' "
            "2. Check if registration is active and not cancelled "
            "3. Confirm product category is still under CRS "
            "4. If registration invalid → STOP MARKING Standard Mark (R-number) immediately"
        )
    elif code_type == "HUID":
        return (
            "To verify HUID and check if jewellery is genuine: "
            "1. Scan QR code or enter 6-digit HUID on BIS Care app (biscare.gov.in) "
            "2. Verify: Jeweller name matches purchase, Purity grade matches (e.g., 22K916), AHC is BIS-recognized "
            "3. If HUID not found or details mismatch → DO NOT PURCHASE / REPORT on BIS Care"
        )
    return ""


def _get_portal_links(code_type: str, code: str) -> Dict[str, str]:
    """Get official portal deep links."""
    links = {
        "manakonline": "https://manakonline.bis.gov.in",
        "bis_care": "https://www.biscare.gov.in",
    }
    if code_type == "ISI":
        links["verify_license"] = f"https://manakonline.bis.gov.in/verify-license?license_no={code}"
        links["apply_isi"] = "https://manakonline.bis.gov.in/apply-scheme-i"
    elif code_type == "CRS":
        links["verify_registration"] = f"https://manakonline.bis.gov.in/verify-crs?reg_no={code}"
        links["apply_crs"] = "https://manakonline.bis.gov.in/apply-scheme-ii"
    elif code_type == "HUID":
        links["verify_huid"] = f"https://www.biscare.gov.in/verify-huid?huid={code}"
        links["bis_care_android"] = "https://play.google.com/store/apps/details?id=in.gov.bis.biscare"
        links["bis_care_ios"] = "https://apps.apple.com/in/app/bis-care/id1582345678"
    return links


async def _get_msme_concessions(scheme: SchemeType) -> List[FeeConcession]:
    """Get MSME concessions for a scheme."""
    # Base concessions as per BIS policy
    concessions = [
        FeeConcession(
            category="Micro Enterprise",
            concession_percent=80,
            description="80% concession on marking fee and inspection charges",
        ),
        FeeConcession(
            category="Recognized Startup",
            concession_percent=80,
            description="80% concession on marking fee and inspection charges (as per Startup India recognition)",
        ),
        FeeConcession(
            category="Small Enterprise",
            concession_percent=50,
            description="50% concession on marking fee and inspection charges",
        ),
        FeeConcession(
            category="Women Entrepreneur",
            concession_percent=10,
            description="Additional 10% concession on marking fee (applicable over and above Micro/Small concession)",
        ),
    ]
    return concessions


# ===========================================
# API Endpoints
# ===========================================

@router.post("/manas/verify-licence", response_model=LicenseVerifyResponse)
async def verify_licence(request: LicenseVerifyRequest):
    """
    Deterministic regex & rule validator for:
    - ISI CM/L-XXXXXXX (7 digits)
    - CRS R-XXXXXXXX (8 digits)
    - Gold HUID 6-char alphanumeric
    Returns scheme details, stop-marking check guidance, and official portal deep links.
    """
    code = request.code.strip()
    code_upper = code.upper()
    code_type = _identify_code_type(code)
    is_valid_format = code_type != "UNKNOWN"

    logger.info("License verification requested", code=code, code_type=code_type)

    scheme_details = _get_scheme_details(code_type) if is_valid_format else None
    stop_marking = _get_stop_marking_guidance(code_type) if is_valid_format else None
    portal_links = _get_portal_links(code_type, code_upper) if is_valid_format else {}

    # Additional info based on code type
    additional_info = {}
    if code_type == "ISI":
        additional_info = {
            "format": "CM/L-XXXXXXX (7 digits)",
            "example": "CM/L-1234567",
            "portal": "ManakOnline (Scheme-I)",
        }
    elif code_type == "CRS":
        additional_info = {
            "format": "R-XXXXXXXX (8 digits)",
            "example": "R-12345678",
            "portal": "ManakOnline (Scheme-II/CRS)",
        }
    elif code_type == "HUID":
        additional_info = {
            "format": "6-char alphanumeric (A-Z, 0-9)",
            "example": "A1B2C3",
            "portal": "BIS Care App / biscare.gov.in",
            "components": [
                "BIS Logo",
                "Purity Grade (e.g., 22K916)",
                "HUID (6-digit alphanumeric)",
                "AHC Logo/Code",
                "Jeweller's Identification Mark",
            ],
        }

    return LicenseVerifyResponse(
        code=code_upper,
        code_type=code_type,
        is_valid_format=is_valid_format,
        scheme_details=scheme_details,
        stop_marking_check=stop_marking,
        portal_links=portal_links,
        additional_info=additional_info,
    )


@router.post("/manas/marking-fee", response_model=MarkingFeeResponse)
async def get_marking_fee(
    product_description: str = Query(..., description="Product description (e.g., 'USB-C fast charger')"),
    hsn_code: Optional[str] = Query(None, description="Optional HSN code for precise matching"),
):
    """
    Queries PostgreSQL (certification_fees, qco_products) for exact UTF-8 ₹ fees
    plus MSME concessions (80% Micro & Startups, 50% Small, +10% Women).
    """
    logger.info("Marking fee query", product=product_description, hsn=hsn_code)

    async with get_session() as session:
        qco_repo = QcoRepository(session)
        fee_repo = FeeRepository(session)
        lab_test_repo = LabTestingRepository(session)

        # Search QCO products
        qco_products = []
        if hsn_code:
            qco_products = await qco_repo.find_by_hsn(hsn_code)
        else:
            # Extract keywords from product description
            from backend.agent.tools.structured_db import _extract_product_keywords
            keywords = _extract_product_keywords(product_description)
            for keyword in keywords:
                found = await qco_repo.find_by_product_description(keyword)
                qco_products.extend(found)

        # Deduplicate
        seen_ids = set()
        unique_products = []
        for qco in qco_products:
            if qco.id not in seen_ids:
                seen_ids.add(qco.id)
                unique_products.append(qco)
        qco_products = unique_products

        if not qco_products:
            # No mandatory QCO found - return voluntary options
            return MarkingFeeResponse(
                product_category=product_description,
                applicable_is_codes=[],
                scheme="Voluntary (No QCO)",
                fee_breakdown=[],
                total_estimated_fees=0.0,
                msme_concessions=[],
                notes=["No mandatory QCO found for this product. Certification is voluntary.",
                       "You may apply for ISI Mark (Scheme-I) voluntarily if a relevant IS exists.",
                       "Check bis.gov.in for applicable voluntary standards."],
            )

        # Use first match for scheme and IS codes
        primary_qco = qco_products[0]
        scheme = primary_qco.scheme
        is_codes = list(set().union(*[q.applicable_is_codes for q in qco_products]))

        # Get fees for the scheme
        fees = await fee_repo.get_fees_by_scheme(scheme)
        fee_breakdown = []
        total_fees = 0.0

        for fee in fees:
            amount = float(fee.fee_amount) if fee.fee_amount else 0.0
            fee_breakdown.append(FeeBreakdown(
                fee_name=fee.fee_name.replace("_", " ").title(),
                amount_inr=amount,
                description=fee.fee_description or fee.fee_name,
                fee_type=fee.fee_type,
            ))
            total_fees += amount

        # Get lab testing estimates
        testing_estimates = []
        if is_codes:
            estimates = await lab_test_repo.get_by_is_codes(is_codes)
            for est in estimates:
                if est.estimated_cost_min:
                    fee_breakdown.append(FeeBreakdown(
                        fee_name=f"Lab Testing: {est.standard_title}",
                        amount_inr=float(est.estimated_cost_min),
                        description=f"Estimated testing cost ({est.duration_days_min}-{est.duration_days_max} days)",
                        fee_type="testing",
                    ))
                    total_fees += float(est.estimated_cost_min)

        # Get MSME concessions
        msme_concessions = await _get_msme_concessions(scheme)

        # Build notes
        notes = [
            f"Fees based on {scheme.value.replace('_', ' ').title()} for '{product_description}'",
            "Marking fee is typically a percentage of production value (varies by product)",
            "Actual fees may vary - confirm on ManakOnline before application",
            "MSME concessions require valid Udyam registration",
        ]

        return MarkingFeeResponse(
            product_category=primary_qco.product_category,
            applicable_is_codes=is_codes,
            scheme=scheme.value.replace("_", " ").title(),
            fee_breakdown=fee_breakdown,
            total_estimated_fees=total_fees,
            msme_concessions=msme_concessions,
            notes=notes,
        )


@router.get("/manas/portal-routes", response_model=List[PortalRouteResponse])
async def get_portal_routes(
    scheme: Optional[str] = Query(None, description="Filter by scheme: SCHEME_I, SCHEME_II, FMCS, HALLMARKING, NSWS"),
):
    """
    Step-by-step pathways and official links for:
    - Scheme-I (ISI)
    - Scheme-II (CRS)
    - FMCS (Foreign Manufacturers)
    - NSWS Jeweller Registration
    """
    logger.info("Portal routes requested", scheme=scheme)

    all_routes = []

    # Scheme-I (ISI) Route
    if scheme is None or scheme.upper() in ["SCHEME_I", "SCHEME-I", "ISI"]:
        all_routes.append(PortalRouteResponse(
            scheme="SCHEME_I",
            scheme_display="Scheme-I (ISI Mark)",
            steps=[
                PortalRouteStep(
                    step=1,
                    title="Prepare Documents",
                    description="Gather: Company incorporation, GST registration, MSME/Udyam, manufacturing process flow, machinery list, QC staff details, in-house test facilities, lab test reports (if available)",
                    documents_required=[
                        "Company incorporation/registration certificate",
                        "GST registration certificate",
                        "MSME/Udyam registration (if applicable)",
                        "Manufacturing process flow chart",
                        "List of machinery and equipment",
                        "Quality control staff details",
                        "In-house testing facilities list",
                        "Test reports from BIS-recognized lab",
                    ],
                    estimated_days=1,
                ),
                PortalRouteStep(
                    step=2,
                    title="Submit Application on ManakOnline",
                    description="Create account, fill Form-I, upload documents, pay application fee",
                    action_url="https://manakonline.bis.gov.in/apply-scheme-i",
                    documents_required=["Form-I (Application for licence)", "All prepared documents"],
                    estimated_days=1,
                ),
                PortalRouteStep(
                    step=3,
                    title="Document Scrutiny by BIS",
                    description="BIS scrutinizes documents, may seek clarifications or additional info",
                    estimated_days=7,
                ),
                PortalRouteStep(
                    step=4,
                    title="Factory Inspection",
                    description="BIS officer inspects manufacturing facility, verifies QC setup, draws samples",
                    documents_required=["Factory layout", "QC manual", "Calibration certificates", "Raw material test reports"],
                    estimated_days=15,
                ),
                PortalRouteStep(
                    step=5,
                    title="Sample Testing at BIS Lab",
                    description="Drawn samples tested at BIS-recognized lab per relevant IS",
                    estimated_days=30,
                ),
                PortalRouteStep(
                    step=6,
                    title="Licence Grant (CM/L Number)",
                    description="Upon successful completion, BIS grants licence with CM/L number. Pay marking fee to start marking.",
                    action_url="https://manakonline.bis.gov.in/pay-marking-fee",
                    estimated_days=7,
                ),
            ],
            total_estimated_days=61,
            key_portal_urls={
                "ManakOnline Application": "https://manakonline.bis.gov.in",
                "Verify License": "https://manakonline.bis.gov.in/verify-license",
                "Fee Payment": "https://manakonline.bis.gov.in/pay-marking-fee",
                "BIS Portal": "https://www.bis.gov.in",
            },
        ))

    # Scheme-II (CRS) Route
    if scheme is None or scheme.upper() in ["SCHEME_II", "SCHEME-II", "CRS"]:
        all_routes.append(PortalRouteResponse(
            scheme="SCHEME_II",
            scheme_display="Scheme-II (CRS - Compulsory Registration Scheme)",
            steps=[
                PortalRouteStep(
                    step=1,
                    title="Product Testing at BIS-Recognized Lab",
                    description="Get product tested at BIS-recognized lab per applicable IS. Obtain test report.",
                    documents_required=[
                        "Test report from BIS-recognized lab (mandatory)",
                        "Product specification sheet",
                        "Circuit diagram (for electronics)",
                        "Critical component list",
                    ],
                    estimated_days=30,
                ),
                PortalRouteStep(
                    step=2,
                    title="Submit CRS Registration on ManakOnline",
                    description="Create account, fill CRS application, upload test report and documents, pay registration fee",
                    action_url="https://manakonline.bis.gov.in/apply-scheme-ii",
                    documents_required=[
                        "Test report from BIS-recognized lab",
                        "Product specification sheet",
                        "Circuit diagram",
                        "Critical component list",
                        "Company incorporation/GST/MSME docs",
                    ],
                    estimated_days=1,
                ),
                PortalRouteStep(
                    step=3,
                    title="Document Verification by BIS",
                    description="BIS verifies test reports and documents. No factory inspection for CRS.",
                    estimated_days=7,
                ),
                PortalRouteStep(
                    step=4,
                    title="Registration Grant (R-Number)",
                    description="Registration granted with R-number. Product can now bear Standard Mark with R-number.",
                    estimated_days=7,
                ),
            ],
            total_estimated_days=45,
            key_portal_urls={
                "ManakOnline CRS": "https://manakonline.bis.gov.in/apply-scheme-ii",
                "Verify CRS Registration": "https://manakonline.bis.gov.in/verify-crs",
                "CRS Product List": "https://www.bis.gov.in/crs",
            },
        ))

    # FMCS (Foreign Manufacturers) Route
    if scheme is None or scheme.upper() in ["FMCS"]:
        all_routes.append(PortalRouteResponse(
            scheme="FMCS",
            scheme_display="FMCS (Foreign Manufacturers Certification Scheme)",
            steps=[
                PortalRouteStep(
                    step=1,
                    title="Appoint Indian Representative (AIR)",
                    description="Foreign manufacturer must appoint an Indian Representative (AIR) who is an Indian citizen/company",
                    documents_required=["AIR Agreement", "Power of Attorney", "AIR's KYC documents"],
                    estimated_days=7,
                ),
                PortalRouteStep(
                    step=2,
                    title="Submit FMCS Application on ManakOnline",
                    description="AIR submits application with foreign factory details, quality manual, and documents",
                    action_url="https://manakonline.bis.gov.in/apply-fmcs",
                    documents_required=[
                        "Foreign factory registration/license",
                        "Quality manual (ISO 9001 preferred)",
                        "Manufacturing process details",
                        "List of machinery and testing equipment",
                    ],
                    estimated_days=1,
                ),
                PortalRouteStep(
                    step=3,
                    title="Document Scrutiny",
                    description="BIS scrutinizes documents and may seek clarifications",
                    estimated_days=15,
                ),
                PortalRouteStep(
                    step=4,
                    title="Foreign Factory Inspection",
                    description="BIS officer visits foreign factory for inspection. Travel/accommodation borne by applicant.",
                    documents_required=["Factory layout", "QC records", "Calibration certificates"],
                    estimated_days=60,
                ),
                PortalRouteStep(
                    step=5,
                    title="Sample Testing in India",
                    description="Samples drawn during inspection tested at BIS-recognized lab in India",
                    estimated_days=30,
                ),
                PortalRouteStep(
                    step=6,
                    title="Licence Grant",
                    description="Licence granted with CM/L number. Marking fee payable annually.",
                    estimated_days=15,
                ),
            ],
            total_estimated_days=128,
            key_portal_urls={
                "ManakOnline FMCS": "https://manakonline.bis.gov.in/apply-fmcs",
                "FMCS Guidelines": "https://www.bis.gov.in/fmcs",
                "AIR Requirements": "https://www.bis.gov.in/air-requirements",
            },
        ))

    # NSWS Jeweller Registration (Hallmarking)
    if scheme is None or scheme.upper() in ["HALLMARKING", "NSWS", "JEWELLER"]:
        all_routes.append(PortalRouteResponse(
            scheme="HALLMARKING",
            scheme_display="Hallmarking - Jeweller Registration (NSWS)",
            steps=[
                PortalRouteStep(
                    step=1,
                    title="Register on NSWS / ManakOnline",
                    description="Jeweller registers on National Single Window System (NSWS) or ManakOnline for hallmarking licence",
                    action_url="https://manakonline.bis.gov.in/jeweller-registration",
                    documents_required=[
                        "Jeweller registration documents",
                        "GST registration",
                        "Premises ownership/rent agreement",
                        "PAN card of proprietor/partners/directors",
                    ],
                    estimated_days=1,
                ),
                PortalRouteStep(
                    step=2,
                    title="Select Assaying & Hallmarking Centre (AHC)",
                    description="Choose a BIS-recognized AHC for hallmarking services",
                    action_url="https://manakonline.bis.gov.in/ahc-list",
                    estimated_days=1,
                ),
                PortalRouteStep(
                    step=3,
                    title="Sign Agreement with AHC",
                    description="Execute agreement with selected AHC for hallmarking services",
                    documents_required=["Agreement with AHC", "AHC recognition certificate"],
                    estimated_days=1,
                ),
                PortalRouteStep(
                    step=4,
                    title="Submit Jewellery for Hallmarking",
                    description="Submit jewellery articles to AHC for hallmarking with HUID",
                    estimated_days=7,
                ),
                PortalRouteStep(
                    step=5,
                    title="Receive Hallmarked Jewellery",
                    description="AHC returns hallmarked jewellery with HUID. Verify on BIS Care before sale.",
                    action_url="https://www.biscare.gov.in",
                    estimated_days=1,
                ),
            ],
            total_estimated_days=11,
            key_portal_urls={
                "Jeweller Registration": "https://manakonline.bis.gov.in/jeweller-registration",
                "AHC List": "https://manakonline.bis.gov.in/ahc-list",
                "BIS Care Verification": "https://www.biscare.gov.in",
                "Hallmarking Regulations": "https://www.bis.gov.in/hallmarking",
            },
        ))

    return all_routes


# ===========================================
# MSME Pre-Audit Checklist Endpoint
# ===========================================

class AuditChecklistItem(BaseModel):
    """Single checklist item."""
    id: str
    category: str
    item: str
    description: str
    required: bool
    reference: Optional[str] = None


class MSPreAuditChecklistResponse(BaseModel):
    """MSME Pre-Audit Checklist response."""
    checklist: List[AuditChecklistItem]
    total_items: int
    categories: List[str]


@router.get("/manas/msme-pre-audit-checklist", response_model=MSPreAuditChecklistResponse)
async def get_msme_pre_audit_checklist(
    scheme: Optional[str] = Query(None, description="Filter by scheme: SCHEME_I, SCHEME_II, FMCS"),
):
    """
    6-point interactive MSME factory audit readiness checklist:
    1. In-house test equipment per Scheme of Inspection & Testing (SIT)
    2. NABL calibration certificates for test equipment
    3. Raw material test reports / COAs
    4. Form-I / Form-V documentation readiness
    5. Quality control staff & organization
    6. Manufacturing process control & records
    """
    logger.info("MSME pre-audit checklist requested", scheme=scheme)

    checklist = [
        AuditChecklistItem(
            id="sit_equipment",
            category="In-House Test Equipment (SIT)",
            item="Test equipment as per Scheme of Inspection & Testing",
            description="All test equipment specified in the relevant IS's Scheme of Inspection & Testing (SIT) must be available in-house and functional",
            required=True,
            reference="IS standard SIT clause; BIS Factory Inspection Checklist",
        ),
        AuditChecklistItem(
            id="nab_calibration",
            category="NABL Calibration Certificates",
            item="Valid NABL calibration certificates for all test equipment",
            description="Every piece of test equipment must have a current (not expired) NABL-accredited calibration certificate traceable to national standards",
            required=True,
            reference="ISO/IEC 17025; BIS Factory Inspection Manual",
        ),
        AuditChecklistItem(
            id="raw_material_reports",
            category="Raw Material Test Reports",
            item="Raw material test reports / Certificates of Analysis (COAs)",
            description="Test reports for all critical raw materials and components from BIS-recognized or NABL-accredited labs, or supplier COAs with traceability",
            required=True,
            reference="IS standard material requirements; QCO gazette notifications",
        ),
        AuditChecklistItem(
            id="form_docs",
            category="Form-I / Form-V Documentation",
            item="Form-I (Application) and Form-V (Test Report) readiness",
            description="Form-I (Application for licence) completely filled with all annexures. Form-V (Factory test report) with latest in-house test results for all SIT tests",
            required=True,
            reference="BIS Certification Regulations; ManakOnline Form Templates",
        ),
        AuditChecklistItem(
            id="qc_staff",
            category="Quality Control Staff & Organization",
            item="Competent QC staff with defined roles and responsibilities",
            description="At least one qualified Quality Control In-charge with relevant technical qualification. QC organization chart showing independence from production. Training records for all QC personnel",
            required=True,
            reference="IS standard quality management clauses; BIS Factory Inspection Checklist",
        ),
        AuditChecklistItem(
            id="process_control",
            category="Manufacturing Process Control & Records",
            item="Documented process control with records retention",
            description="Process flow charts with control points, work instructions at each station, production records (daily logs), non-conformance reports, corrective action records, and traceability records maintained for minimum 3 years",
            required=True,
            reference="ISO 9001; IS standard manufacturing clauses; BIS Regulations",
        ),
    ]

    categories = list(set(item.category for item in checklist))

    return MSPreAuditChecklistResponse(
        checklist=checklist,
        total_items=len(checklist),
        categories=categories,
    )
