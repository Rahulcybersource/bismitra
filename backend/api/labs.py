"""
BIS Mitra - Testing Labs API
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional

from backend.agent.tools.find_labs import find_testing_labs
from backend.observability.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)


class LabsRequest(BaseModel):
    is_codes: List[str] = Field(..., min_length=1)
    city: Optional[str] = None
    state: Optional[str] = None
    nabl_only: bool = True
    limit: int = Field(default=20, ge=1, le=100)


class LabResponse(BaseModel):
    lab_id: str
    lab_name: str
    address: str
    city: str
    state: str
    pincode: str
    contact_person: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    is_codes_covered: List[str]
    nabl_accredited: bool
    nabl_cert_number: Optional[str] = None
    nabl_validity: Optional[str] = None
    bis_recognized: bool
    scope_of_recognition: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class LabsResponse(BaseModel):
    labs: List[LabResponse]
    total: int


@router.post("/labs", response_model=LabsResponse)
async def search_labs(request: LabsRequest):
    """Search BIS-recognized testing labs by IS code and location."""
    try:
        logger.info("Lab search requested",
                   is_codes=request.is_codes,
                   city=request.city,
                   state=request.state,
                   nabl_only=request.nabl_only)

        result = await find_testing_labs(
            is_codes=request.is_codes,
            city=request.city,
            state=request.state,
            nabl_only=request.nabl_only,
            limit=request.limit,
        )

        labs = [
            LabResponse(
                lab_id=lab["lab_id"],
                lab_name=lab["lab_name"],
                address=lab["address"],
                city=lab["city"],
                state=lab["state"],
                pincode=lab["pincode"],
                contact_person=lab.get("contact_person"),
                email=lab.get("email"),
                phone=lab.get("phone"),
                is_codes_covered=lab["is_codes_covered"],
                nabl_accredited=lab["nabl_accredited"],
                nabl_cert_number=lab.get("nabl_cert_number"),
                nabl_validity=lab.get("nabl_validity"),
                bis_recognized=lab["bis_recognized"],
                scope_of_recognition=lab.get("scope_of_recognition"),
                latitude=lab.get("latitude"),
                longitude=lab.get("longitude"),
            )
            for lab in result.get("labs", [])
        ]

        return LabsResponse(labs=labs, total=result.get("total", len(labs)))

    except Exception as e:
        logger.error("Lab search error", error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to search labs")


@router.get("/labs/{lab_id}", response_model=LabResponse)
async def get_lab(lab_id: str):
    """Get detailed information about a specific lab."""
    try:
        # Search with the lab_id to get full details
        result = await find_testing_labs(
            is_codes=[],  # Empty to get all, but we'll filter
            limit=1,
        )

        # Find the specific lab
        lab = next((l for l in result.get("labs", []) if l["lab_id"] == lab_id), None)

        if not lab:
            raise HTTPException(status_code=404, detail="Lab not found")

        return LabResponse(**lab)

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Get lab error", error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get lab details")