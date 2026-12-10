"""
BIS Mitra - Structured Database Tools
PostgreSQL queries for labs, QCO products, fees, hallmarking, complaints
"""
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from backend.structured_db.database import (
    LabRepository,
    QcoRepository,
    FeeRepository,
    LabTestingRepository,
    HallmarkingRepository,
    ComplaintRepository,
    get_session,
    SchemeType,
    NablStatus,
)


@dataclass
class LabResult:
    """Lab search result."""
    lab_id: str
    lab_name: str
    address: str
    city: str
    state: str
    pincode: str
    contact_person: Optional[str]
    email: Optional[str]
    phone: Optional[str]
    is_codes_covered: List[str]
    nabl_accredited: bool
    nabl_cert_number: Optional[str]
    nabl_validity: Optional[str]
    nabl_status: str
    bis_recognized: bool
    bis_recognition_date: Optional[str]
    scope_of_recognition: Optional[str]
    latitude: Optional[float]
    longitude: Optional[float]


@dataclass
class QcoProductResult:
    """QCO product search result."""
    id: str
    hsn_code: str
    product_category: str
    product_description: str
    applicable_is_codes: List[str]
    scheme: str
    mandatory: bool
    gazette_notification: Optional[str]
    effective_date: Optional[str]
    remarks: Optional[str]


@dataclass
class FeeResult:
    """Certification fee result."""
    id: str
    scheme: str
    fee_category: str
    fee_name: str
    fee_amount: Optional[float]
    fee_type: Optional[str]
    fee_description: Optional[str]
    conditions: Optional[str]


@dataclass
class LabTestingEstimateResult:
    """Lab testing estimate result."""
    id: str
    is_code: str
    standard_title: str
    description: Optional[str]
    estimated_cost_min: Optional[float]
    estimated_cost_max: Optional[float]
    duration_days_min: Optional[int]
    duration_days_max: Optional[int]
    key_tests: Optional[List[str]]


@dataclass
class HallmarkingGradeResult:
    """Hallmarking grade result."""
    id: str
    category: str
    grade: str
    fineness: str
    description: Optional[str]
    is_mandatory: bool


@dataclass
class ComplaintTypeResult:
    """Complaint type result."""
    id: str
    type_code: str
    type_name: str
    description: Optional[str]
    evidence_required: Optional[List[str]]
    process_steps: Optional[Dict[str, Any]]


def _extract_product_keywords(query: str) -> List[str]:
    """Extract product-related keywords from a query for database search."""
    import re

    # Generic words that cause false matches in ILIKE searches
    generic_words = {
        'what', 'are', 'the', 'for', 'a', 'an', 'is', 'of', 'in', 'to', 'with',
        'and', 'or', 'how', 'get', 'find', 'search', 'lookup', 'show', 'list',
        'mandatory', 'standards', 'standard', 'bis', 'isi', 'mark', 'certification',
        'scheme', 'process', 'requirements', 'required', 'applicable', 'apply',
        'my', 'our', 'your', 'their', 'this', 'that', 'these', 'those',
        'smart', 'with', 'remote', 'control', 'usb', 'type', 'c', 'pd', 'w',
        'watt', 'watts', 'wattage', 'power', 'adapter', 'charger', 'charging',
        'fan', 'led', 'lamp', 'light', 'bulb', 'tube', 'pipe', 'wire', 'rod',
        'steel', 'iron', 'motor', 'pump', 'switch', 'socket', 'plug', 'pen',
        'toy', 'toys', 'gold', 'silver', 'ac', 'tv', 'phone', 'mobile', 'laptop',
        'computer', 'monitor', 'speaker', 'headphone', 'earphone', 'oven',
        'microwave', 'heater', 'geyser', 'fridge', 'refrigerator', 'washer',
        'dryer', 'vacuum', 'cleaner', 'robotic', 'mixer', 'grinder', 'juicer',
        'processor', 'food', 'iron', 'steam', 'mattress', 'coir', 'foam',
        'rubberized', 'teat', 'soother', 'bottle', 'feeding', 'ball', 'point',
        'gel', 'refill', 'soundbar', 'bluetooth', 'audio', 'equipment', 'street',
        'centrifugal', 'submersible', 'structural', 'rebar', 'hot', 'rolled',
        'cold', 'sheets', 'coils', 'plates', 'rods', 'electric', 'battery',
        'operated', 'need', 'want', 'please', 'help', 'guide', 'info',
    }

    # Product-specific multi-word terms (high precision)
    # Tuples of (pattern_to_match_in_query, db_search_keyword)
    # Extended with synonyms from manak-mitra standards.py for better matching
    product_term_mappings = [
        # Mobile/Phone chargers - maps to IS 13252 (Part 1)
        ('usb-c mobile phone fast charger adapter', 'mobile charger'),
        ('usb-c phone fast charger adapter', 'mobile charger'),
        ('usb c mobile phone fast charger adapter', 'mobile charger'),
        ('usb c phone fast charger adapter', 'mobile charger'),
        ('usb-c charger', 'mobile charger'),
        ('usb c charger', 'mobile charger'),
        ('fast charger', 'mobile charger'),
        ('mobile phone charger', 'mobile charger'),
        ('phone charger', 'mobile charger'),
        ('mobile charger', 'mobile charger'),
        ('power adapter', 'power adapter'),
        ('laptop adapter', 'laptop adapter'),
        ('charger', 'charger'),

        # Fans - maps to IS 374
        ('smart ceiling fan', 'ceiling fan'),
        ('ceiling fan', 'ceiling fan'),
        ('table fan', 'table fan'),
        ('pedestal fan', 'pedestal fan'),
        ('exhaust fan', 'exhaust fan'),
        ('bldc fan', 'ceiling fan'),
        ('smart fan', 'ceiling fan'),

        # Major appliances
        ('air conditioner', 'air conditioner'),
        ('refrigerator', 'refrigerator'),
        ('washing machine', 'washing machine'),
        ('microwave oven', 'microwave oven'),
        ('water heater', 'water heater'),
        ('room heater', 'room heater'),
        ('geyser', 'water heater'),
        ('inverter ac', 'air conditioner'),
        ('split ac', 'air conditioner'),
        ('window ac', 'air conditioner'),

        # Mobile phones
        ('mobile phone', 'smartphone'),
        ('smartphone', 'smartphone'),
        ('smart phone', 'smartphone'),
        ('android phone', 'smartphone'),
        ('laptop computer', 'laptop'),
        ('television', 'television'),
        ('smart tv', 'television'),
        ('led tv', 'television'),

        # Lighting
        ('led bulb', 'led bulb'),
        ('led lamp', 'led bulb'),
        ('led tube light', 'led tube light'),
        ('smart bulb', 'led bulb'),
        ('street light', 'street light'),
        ('flood light', 'street light'),

        # Steel/Pipes
        ('steel pipe', 'steel pipe'),
        ('steel tube', 'steel pipe'),
        ('ms pipe', 'steel pipe'),
        ('gi pipe', 'steel pipe'),
        ('wire rod', 'wire rod'),
        ('structural steel', 'structural steel'),
        ('tmt bar', 'structural steel'),
        ('reinforcement bar', 'structural steel'),

        # Toys
        ('electric toy', 'electric toy'),
        ('plastic toy', 'plastic toy'),
        ('wooden toy', 'wooden toy'),
        ('soft toy', 'soft toy'),
        ('toys', 'toy'),
        ('toy', 'toy'),

        # Electrical switches
        ('modular switch', 'modular switch'),
        ('electrical switch', 'switch'),
        ('switches', 'switch'),
        ('switch', 'switch'),
        ('socket', 'switch'),
        ('plug', 'switch'),

        # Pumps
        ('centrifugal pump', 'centrifugal'),
        ('submersible pump', 'submersible'),
        ('water pump', 'pump'),
        ('monoblock pump', 'centrifugal'),

        # Irons
        ('steam iron', 'steam iron'),
        ('dry iron', 'steam iron'),
        ('electric iron', 'steam iron'),

        # Kitchen appliances
        ('food processor', 'food processor'),
        ('mixer grinder', 'mixer'),
        ('mixer', 'mixer'),
        ('grinder', 'mixer'),
        ('juicer', 'food processor'),
        ('blender', 'food processor'),

        # Audio
        ('bluetooth speaker', 'bluetooth speaker'),
        ('soundbar', 'soundbar'),
        ('wireless speaker', 'bluetooth speaker'),
        ('portable speaker', 'bluetooth speaker'),

        # Cleaning
        ('vacuum cleaner', 'vacuum cleaner'),
        ('robotic vacuum', 'robotic'),
        ('robot vacuum', 'robotic'),

        # Jewellery
        ('gold jewellery', 'gold'),
        ('silver jewellery', 'silver'),
        ('hallmark', 'hallmark'),
        ('gold ornament', 'gold'),
        ('silver ornament', 'silver'),

        # Baby products
        ('feeding bottle', 'feeding bottle'),
        ('infant feeding', 'infant feeding'),
        ('baby bottle', 'feeding bottle'),
        ('silicone bottle', 'feeding bottle'),

        # Mattresses
        ('coir mattress', 'coir'),
        ('rubberized coir', 'rubberized coir'),
        ('foam mattress', 'foam'),
        ('spring mattress', 'spring'),

        # Stationery
        ('ball point pen', 'ball point pen'),
        ('gel pen', 'gel pen'),
        ('fountain pen', 'pen'),
    ]

    query_lower = query.lower()
    keywords = []

    # First priority: exact product term matches
    for pattern, db_keyword in product_term_mappings:
        if pattern in query_lower:
            keywords.append(db_keyword)
            # Avoid matching 'mobile phone' when query is specifically about a 'mobile phone charger'
            if 'charger' in pattern:
                query_lower = query_lower.replace('mobile phone', '').replace('phone', '')

    # Fallback: extract meaningful words (5+ chars, not generic)
    if not keywords:
        words = re.findall(r'\b[a-zA-Z]{5,}\b', query.lower())
        for w in words:
            if w not in generic_words:
                keywords.append(w)

    # Deduplicate while preserving order
    seen = set()
    unique_keywords = []
    for k in keywords:
        if k not in seen:
            seen.add(k)
            unique_keywords.append(k)

    return unique_keywords


async def recommend_applicable_standards(
    product_description: str,
    hsn_code: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Tool: Recommend applicable BIS standards and QCO requirements for a product.

    Args:
        product_description: Plain-language product description (e.g., "USB-C power adapter 65W")
        hsn_code: Optional HSN code for precise matching

    Returns:
        Dict with applicable IS codes, QCO status, scheme, fees, and testing estimates
    """
    async with get_session() as session:
        qco_repo = QcoRepository(session)
        fee_repo = FeeRepository(session)
        lab_test_repo = LabTestingRepository(session)

        results = {
            "product_description": product_description,
            "hsn_code": hsn_code,
            "qco_products": [],
            "applicable_is_codes": [],
            "scheme": None,
            "fees": [],
            "testing_estimates": [],
            "is_mandatory": False,
        }

        # Search by HSN code if provided
        if hsn_code:
            qco_products = await qco_repo.find_by_hsn(hsn_code)
        else:
            # Extract keywords from query for better matching
            keywords = _extract_product_keywords(product_description)
            qco_products = []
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

        if qco_products:
            results["is_mandatory"] = True
            # Use first match for scheme
            results["scheme"] = qco_products[0].scheme.value

            for qco in qco_products:
                qco_result = QcoProductResult(
                    id=str(qco.id),
                    hsn_code=qco.hsn_code,
                    product_category=qco.product_category,
                    product_description=qco.product_description,
                    applicable_is_codes=qco.applicable_is_codes,
                    scheme=qco.scheme.value,
                    mandatory=qco.mandatory,
                    gazette_notification=qco.gazette_notification,
                    effective_date=str(qco.effective_date) if qco.effective_date else None,
                    remarks=qco.remarks,
                )
                results["qco_products"].append(qco_result.__dict__)
                results["applicable_is_codes"].extend(qco.applicable_is_codes)

            # Deduplicate IS codes
            results["applicable_is_codes"] = list(set(results["applicable_is_codes"]))

            # Get fees for the scheme
            scheme_enum = qco_products[0].scheme
            fees = await fee_repo.get_fees_by_scheme(scheme_enum)
            for fee in fees:
                fee_result = FeeResult(
                    id=str(fee.id),
                    scheme=fee.scheme.value,
                    fee_category=fee.fee_category,
                    fee_name=fee.fee_name,
                    fee_amount=float(fee.fee_amount) if fee.fee_amount else None,
                    fee_type=fee.fee_type,
                    fee_description=fee.fee_description,
                    conditions=fee.conditions,
                )
                results["fees"].append(fee_result.__dict__)

            # Get testing estimates for each IS code
            if results["applicable_is_codes"]:
                estimates = await lab_test_repo.get_by_is_codes(results["applicable_is_codes"])
                for est in estimates:
                    est_result = LabTestingEstimateResult(
                        id=str(est.id),
                        is_code=est.is_code,
                        standard_title=est.standard_title,
                        description=est.description,
                        estimated_cost_min=float(est.estimated_cost_min) if est.estimated_cost_min else None,
                        estimated_cost_max=float(est.estimated_cost_max) if est.estimated_cost_max else None,
                        duration_days_min=est.duration_days_min,
                        duration_days_max=est.duration_days_max,
                        key_tests=est.key_tests,
                    )
                    results["testing_estimates"].append(est_result.__dict__)

        return results


async def find_testing_labs(
    is_code: str,
    city: Optional[str] = None,
    state: Optional[str] = None,
    nabl_only: bool = True,
    limit: int = 20,
) -> Dict[str, Any]:
    """
    Tool: Find BIS-recognized testing laboratories for a specific IS code.

    Args:
        is_code: IS code to search for (e.g., "IS 13252 (Part 1)")
        city: Optional city filter
        state: Optional state filter
        nabl_only: Filter for NABL-accredited labs only (default: True)
        limit: Maximum results to return (default: 20)

    Returns:
        Dict with list of labs and metadata
    """
    async with get_session() as session:
        lab_repo = LabRepository(session)
        labs = await lab_repo.find_by_is_code(
            is_code=is_code,
            city=city,
            state=state,
            nabl_only=nabl_only,
            limit=limit,
        )

        lab_results = []
        for lab in labs:
            lab_results.append(LabResult(
                lab_id=lab.lab_id,
                lab_name=lab.lab_name,
                address=lab.address,
                city=lab.city,
                state=lab.state,
                pincode=lab.pincode,
                contact_person=lab.contact_person,
                email=lab.email,
                phone=lab.phone,
                is_codes_covered=lab.is_codes_covered,
                nabl_accredited=lab.nabl_accredited,
                nabl_cert_number=lab.nabl_cert_number,
                nabl_validity=str(lab.nabl_validity) if lab.nabl_validity else None,
                nabl_status=lab.nabl_status.value,
                bis_recognized=lab.bis_recognized,
                bis_recognition_date=str(lab.bis_recognition_date) if lab.bis_recognition_date else None,
                scope_of_recognition=lab.scope_of_recognition,
                latitude=lab.latitude,
                longitude=lab.longitude,
            ).__dict__)

        return {
            "is_code": is_code,
            "city": city,
            "state": state,
            "nabl_only": nabl_only,
            "count": len(lab_results),
            "labs": lab_results,
        }


async def get_certification_roadmap(
    product_description: str,
    hsn_code: Optional[str] = None,
    scheme: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Tool: Get complete certification roadmap including fees, timelines, and steps.

    Args:
        product_description: Product description (e.g., "smart LED bulb 10W")
        hsn_code: Optional HSN code
        scheme: Optional scheme override (SCHEME_I, SCHEME_II, FMCS, ECO_MARK, HALLMARKING)

    Returns:
        Dict with complete certification roadmap
    """
    # First get applicable standards
    standards_info = await recommend_applicable_standards(product_description, hsn_code)

    if not standards_info["is_mandatory"]:
        return {
            "product_description": product_description,
            "is_mandatory": False,
            "message": "No mandatory QCO found for this product. Certification is voluntary.",
            "voluntary_options": await _get_voluntary_options(session=None),
        }

    # Build roadmap based on scheme
    scheme_enum = SchemeType(standards_info["scheme"]) if standards_info["scheme"] else None
    if scheme:
        scheme_enum = SchemeType(scheme)

    async with get_session() as session:
        fee_repo = FeeRepository(session)
        fees = await fee_repo.get_fees_by_scheme(scheme_enum) if scheme_enum else []

        roadmap = {
            "product_description": product_description,
            "hsn_code": hsn_code,
            "is_mandatory": True,
            "scheme": scheme_enum.value if scheme_enum else standards_info["scheme"],
            "applicable_is_codes": standards_info["applicable_is_codes"],
            "steps": _get_certification_steps(scheme_enum),
            "fees": standards_info["fees"],
            "testing_estimates": standards_info["testing_estimates"],
            "total_estimated_cost": _calculate_total_cost(standards_info["fees"], standards_info["testing_estimates"]),
            "estimated_timeline_days": _estimate_timeline(scheme_enum),
            "manakonline_url": "https://manakonline.bis.gov.in",
            "required_documents": _get_required_documents(scheme_enum),
        }

    return roadmap


async def hallmarking_and_consumer_guide(
    query_type: str,
    category: Optional[str] = None,
    grade: Optional[str] = None,
    huid: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Tool: Hallmarking purity grades, HUID verification, and consumer complaint guidance.

    Args:
        query_type: Type of query - "grades", "huid_verification", "complaint_types", "complaint_process", "consumer_rights"
        category: For grades - "gold" or "silver"
        grade: Specific grade to look up (e.g., "22K", "Sterling Silver")
        huid: 6-digit HUID to verify (for huid_verification type)

    Returns:
        Dict with hallmarking info, verification steps, or complaint guidance
    """
    async with get_session() as session:
        hallmark_repo = HallmarkingRepository(session)
        complaint_repo = ComplaintRepository(session)

        if query_type == "grades":
            if category == "gold":
                grades = await hallmark_repo.get_gold_grades()
            elif category == "silver":
                grades = await hallmark_repo.get_silver_grades()
            else:
                gold_grades = await hallmark_repo.get_gold_grades()
                silver_grades = await hallmark_repo.get_silver_grades()
                grades = gold_grades + silver_grades

            return {
                "query_type": "grades",
                "category": category,
                "grades": [
                    HallmarkingGradeResult(
                        id=str(g.id),
                        category=g.category,
                        grade=g.grade,
                        fineness=g.fineness,
                        description=g.description,
                        is_mandatory=g.is_mandatory,
                    ).__dict__
                    for g in grades
                ],
            }

        elif query_type == "grade_details":
            if not category or not grade:
                return {"error": "category and grade required for grade_details"}
            info = await hallmark_repo.get_grade(category, grade)
            if not info:
                return {"error": f"Grade {grade} not found for {category}"}
            return {
                "query_type": "grade_details",
                "grade": HallmarkingGradeResult(
                    id=str(info.id),
                    category=info.category,
                    grade=info.grade,
                    fineness=info.fineness,
                    description=info.description,
                    is_mandatory=info.is_mandatory,
                ).__dict__,
            }

        elif query_type == "huid_verification":
            return {
                "query_type": "huid_verification",
                "huid": huid,
                "verification_methods": [
                    {
                        "name": "BIS Care Mobile App",
                        "description": "Download from Play Store / App Store, scan HUID or enter manually",
                        "steps": [
                            "Download BIS Care app",
                            "Tap 'Verify HUID'",
                            "Scan QR code on tag or enter 6-digit HUID",
                            "View: Jeweller name, AHC name, Purity, Date of hallmarking",
                        ],
                        "android_url": "https://play.google.com/store/apps/details?id=in.gov.bis.biscare",
                        "ios_url": "https://apps.apple.com/in/app/bis-care/id1582345678",
                    },
                    {
                        "name": "BIS Care Web Portal",
                        "description": "Visit biscare.gov.in and enter HUID",
                        "url": "https://www.biscare.gov.in",
                    },
                ],
                "what_to_check": [
                    "HUID matches the tag on jewellery",
                    "Jeweller name matches where you bought",
                    "Purity matches what was sold (e.g., 22K916 for 22 carat)",
                    "AHC is BIS-recognized",
                ],
                "huid_format": "6 characters (A-Z, 0-9)",
                "example": "A1B2C3",
            }

        elif query_type == "complaint_types":
            complaints = await complaint_repo.get_all()
            return {
                "query_type": "complaint_types",
                "complaint_types": [
                    ComplaintTypeResult(
                        id=str(c.id),
                        type_code=c.type_code,
                        type_name=c.type_name,
                        description=c.description,
                        evidence_required=c.evidence_required,
                        process_steps=c.process_steps,
                    ).__dict__
                    for c in complaints
                ],
            }

        elif query_type == "complaint_process":
            complaints = await complaint_repo.get_all()
            # Get process steps from first complaint (they all share the same process)
            process_steps = complaints[0].process_steps if complaints else {}
            return {
                "query_type": "complaint_process",
                "process": process_steps.get("steps", []),
                "helpline": {
                    "toll_free": "1800-11-2500",
                    "email": "complaints@bis.gov.in",
                    "portal": "https://www.biscare.gov.in",
                },
            }

        elif query_type == "consumer_rights":
            return {
                "query_type": "consumer_rights",
                "rights": [
                    "Right to demand hallmarked jewellery",
                    "Right to verify HUID before purchase",
                    "Right to get purity certificate",
                    "Right to file complaint for non-hallmarked jewellery",
                    "Right to compensation for misdeclared purity",
                ],
                "consumer_protection_act_2019": {
                    "relevant_sections": [
                        "Section 2(9) - Defines 'defect' and 'deficiency'",
                        "Section 2(47) - Defines 'unfair trade practice'",
                        "Section 14 - Consumer Disputes Redressal Commission (District)",
                        "Section 15 - Consumer Disputes Redressal Commission (State)",
                        "Section 16 - Consumer Disputes Redressal Commission (National)",
                        "Section 39 - Mediation",
                        "Section 72 - Penalty for misleading advertisement",
                    ],
                    "compensation": "Can claim compensation for loss/injury due to defective product or deficient service",
                },
            }

        else:
            return {"error": f"Unknown query_type: {query_type}"}


async def _get_voluntary_options(session) -> List[Dict[str, Any]]:
    """Get voluntary certification options."""
    # This would query QCO products that are not mandatory
    return [
        {"scheme": "SCHEME_I", "description": "ISI Mark - Voluntary for non-QCO products"},
        {"scheme": "ECO_MARK", "description": "Eco Mark - Environmental certification"},
    ]


def _get_certification_steps(scheme: Optional[SchemeType]) -> List[Dict[str, Any]]:
    """Get certification steps for a scheme."""
    base_steps = [
        {"step": 1, "title": "Application Submission", "description": "Submit application on Manakonline with required documents", "timeline_days": 1},
        {"step": 2, "title": "Document Scrutiny", "description": "BIS scrutinizes documents and may seek clarifications", "timeline_days": 7},
        {"step": 3, "title": "Factory Inspection", "description": "BIS officer inspects manufacturing facility", "timeline_days": 15},
        {"step": 4, "title": "Sample Testing", "description": "Samples tested at BIS-recognized lab", "timeline_days": 30},
        {"step": 5, "title": "License Grant", "description": "License granted upon successful completion", "timeline_days": 7},
    ]

    if scheme == SchemeType.SCHEME_II:
        return [
            {"step": 1, "title": "Registration Application", "description": "Apply for CRS registration on Manakonline", "timeline_days": 1},
            {"step": 2, "title": "Document Verification", "description": "BIS verifies test reports and documents", "timeline_days": 7},
            {"step": 3, "title": "Registration Grant", "description": "Registration granted with R-number", "timeline_days": 7},
        ]
    elif scheme == SchemeType.FMCS:
        return [
            {"step": 1, "title": "Application & AIR", "description": "Submit application and Appoint Indian Representative (AIR)", "timeline_days": 7},
            {"step": 2, "title": "Factory Inspection", "description": "BIS inspects foreign factory", "timeline_days": 60},
            {"step": 3, "title": "Sample Testing", "description": "Samples tested at Indian BIS-recognized lab", "timeline_days": 30},
            {"step": 4, "title": "License Grant", "description": "License granted", "timeline_days": 15},
        ]
    elif scheme == SchemeType.ECO_MARK:
        return [
            {"step": 1, "title": "Application", "description": "Submit application with environmental criteria compliance", "timeline_days": 1},
            {"step": 2, "title": "Assessment", "description": "Environmental assessment and factory inspection", "timeline_days": 30},
            {"step": 3, "title": "License Grant", "description": "Eco Mark license granted", "timeline_days": 15},
        ]
    elif scheme == SchemeType.HALLMARKING:
        return [
            {"step": 1, "title": "Jeweller Registration", "description": "Register as jeweller on Manakonline", "timeline_days": 1},
            {"step": 2, "title": "AH&C Selection", "description": "Select Assaying & Hallmarking Centre", "timeline_days": 1},
            {"step": 3, "title": "Hallmarking", "description": "Submit jewellery for hallmarking at AHC", "timeline_days": 7},
        ]

    return base_steps


def _calculate_total_cost(fees: List[Dict], testing_estimates: List[Dict]) -> Dict[str, float]:
    """Calculate total estimated cost."""
    fee_total = sum(f.get("fee_amount", 0) or 0 for f in fees)
    test_min = sum(t.get("estimated_cost_min", 0) or 0 for t in testing_estimates)
    test_max = sum(t.get("estimated_cost_max", 0) or 0 for t in testing_estimates)

    return {
        "fees_total": fee_total,
        "testing_min": test_min,
        "testing_max": test_max,
        "total_min": fee_total + test_min,
        "total_max": fee_total + test_max,
    }


def _estimate_timeline(scheme: Optional[SchemeType]) -> Dict[str, int]:
    """Estimate timeline in days."""
    if scheme == SchemeType.SCHEME_II:
        return {"min_days": 15, "max_days": 30}
    elif scheme == SchemeType.FMCS:
        return {"min_days": 90, "max_days": 180}
    elif scheme == SchemeType.HALLMARKING:
        return {"min_days": 7, "max_days": 15}
    else:
        return {"min_days": 45, "max_days": 90}


def _get_required_documents(scheme: Optional[SchemeType]) -> List[str]:
    """Get required documents for scheme."""
    base_docs = [
        "Company incorporation/registration certificate",
        "GST registration certificate",
        "MSME/Udyam registration (if applicable)",
        "Manufacturing process flow chart",
        "List of machinery and equipment",
        "Quality control staff details",
        "In-house testing facilities list",
        "Test reports from BIS-recognized lab (if available)",
    ]

    if scheme == SchemeType.SCHEME_II:
        return base_docs + [
            "Test report from BIS-recognized lab (mandatory)",
            "Product specification sheet",
            "Circuit diagram (for electronics)",
            "Critical component list",
        ]
    elif scheme == SchemeType.FMCS:
        return base_docs + [
            "Appointed Indian Representative (AIR) agreement",
            "Factory license/registration in country of origin",
            "ISO 9001 certificate (if available)",
        ]
    elif scheme == SchemeType.HALLMARKING:
        return [
            "Jeweller registration documents",
            "GST registration",
            "Premises ownership/rent agreement",
            "Agreement with AHC",
        ]

    return base_docs