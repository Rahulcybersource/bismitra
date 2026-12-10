"""
BIS Mitra - Compliance Checker API
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional

from backend.agent.tools.recommend_standards import recommend_applicable_standards
from backend.agent.tools.find_labs import find_testing_labs
from backend.agent.tools.get_roadmap import get_certification_roadmap
from backend.observability.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)


class ComplianceRequest(BaseModel):
    product_description: str = Field(..., min_length=5, max_length=2000)
    persona: str = Field(..., pattern="^(msme|consumer|student)$")
    language: str = Field(..., pattern="^(en|hi|ta|bn|mr)$")


class ApplicableStandard(BaseModel):
    is_code: str
    title: str
    scheme: str
    mandatory: bool
    clause_summary: str


class FeeEstimate(BaseModel):
    fee_name: str
    amount_inr: float
    description: str


class TestingLabSummary(BaseModel):
    lab_id: str
    lab_name: str
    city: str
    state: str
    is_codes_covered: List[str]
    nabl_accredited: bool
    distance_km: Optional[float] = None


class ComplianceResponse(BaseModel):
    product_summary: str
    applicable_standards: List[ApplicableStandard]
    certification_scheme: str
    mandatory_status: bool
    estimated_fees: List[FeeEstimate]
    testing_labs: List[TestingLabSummary]
    timeline_days: int
    next_steps: List[str]


def _sanitize_text(text: str) -> str:
    """Fix UTF-8 encoding issues like â¹ -> ₹ and strip internal prompt hints."""
    if not text:
        return text
    # Fix common UTF-8 mojibake for rupee symbol
    text = text.replace('â€¹', '₹')  # â¹ -> ₹
    text = text.replace('â\u0082¹', '₹')  # alternative encoding
    text = text.replace('â¹', '₹')
    text = text.replace('Rs.', '₹')
    text = text.replace('INR', '₹')
    # Strip internal prompt hints
    text = text.replace('[Note: This response should include citations in format [IS Code, Clause X, Page Y]]', '')
    text = text.strip()
    return text


@router.post("/compliance-check", response_model=ComplianceResponse)
async def compliance_check(request: ComplianceRequest):
    """Generate product compliance report."""
    try:
        logger.info("Compliance check requested",
                   product=request.product_description[:100],
                   persona=request.persona,
                   language=request.language)

        # Step 1: Get applicable standards
        standards_result = await recommend_applicable_standards(
            product_description=request.product_description,
            persona=request.persona,
        )

        applicable_standards = []
        is_codes = []

        for std in standards_result.get("standards", []):
            # Ensure title matches is_code and fix encoding
            is_code = std["is_code"]
            title = _sanitize_text(std["title"])
            # If title doesn't match is_code, use is_code as title fallback
            if not title or title.lower() == "unknown":
                title = is_code
            applicable_standards.append(ApplicableStandard(
                is_code=is_code,
                title=title,
                scheme=std["scheme"],
                mandatory=std["mandatory"],
                clause_summary=_sanitize_text(std.get("clause_summary", "")),
            ))
            is_codes.append(is_code)

        # Step 2: Get certification roadmap
        roadmap = await get_certification_roadmap(
            is_codes=is_codes,
            persona=request.persona,
        )

        # Step 3: Find testing labs
        labs_result = await find_testing_labs(
            is_codes=is_codes,
            limit=15,
        )

        testing_labs = [
            TestingLabSummary(
                lab_id=lab["lab_id"],
                lab_name=lab["lab_name"],
                city=lab["city"],
                state=lab["state"],
                is_codes_covered=lab["is_codes_covered"],
                nabl_accredited=lab["nabl_accredited"],
            )
            for lab in labs_result.get("labs", [])
        ]

        # Step 4: Build fee estimates
        fee_estimates = []
        for fee in roadmap.get("fees", []):
            fee_estimates.append(FeeEstimate(
                fee_name=_sanitize_text(fee["fee_name"]),
                amount_inr=fee.get("amount_inr", 0),
                description=_sanitize_text(fee.get("description", "")),
            ))

        # Determine overall mandatory status
        mandatory_status = any(s.mandatory for s in applicable_standards)

        # Build response with sanitized next_steps
        next_steps = [_sanitize_text(step) for step in roadmap.get("next_steps", [])]

        response = ComplianceResponse(
            product_summary=_sanitize_text(standards_result.get("summary", "")),
            applicable_standards=applicable_standards,
            certification_scheme=roadmap.get("scheme", "Unknown"),
            mandatory_status=mandatory_status,
            estimated_fees=fee_estimates,
            testing_labs=testing_labs,
            timeline_days=roadmap.get("total_timeline_days", 0),
            next_steps=next_steps,
        )

        logger.info("Compliance check completed",
                   standards_count=len(applicable_standards),
                   labs_count=len(testing_labs),
                   mandatory=mandatory_status)

        return response

    except Exception as e:
        logger.error("Compliance check error", error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to generate compliance report")