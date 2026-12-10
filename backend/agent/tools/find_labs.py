"""
BIS Mitra - Testing Lab Search Tool
"""
from typing import Dict, Any, List
from backend.structured_db.database import get_session, LabRepository
from backend.observability.logging import get_logger

logger = get_logger(__name__)


async def find_testing_labs(
    is_codes: List[str],
    city: str = None,
    state: str = None,
    nabl_only: bool = True,
    limit: int = 20,
) -> Dict[str, Any]:
    """
    Search BIS-recognized testing labs by IS code and location.
    Uses partial matching to find labs covering base IS codes (e.g., IS 13252 matches IS 13252 (Part 1)).
    """
    try:
        async with get_session() as session:
            repo = LabRepository(session)

            all_labs = []
            seen_lab_ids = set()

            # Search for each IS code using partial match
            for is_code in is_codes:
                # Try exact match first
                labs = await repo.find_by_is_code(
                    is_code=is_code,
                    city=city,
                    state=state,
                    nabl_only=nabl_only,
                    limit=limit,
                )

                # If no exact match, try partial match (e.g., "IS 13252" matches "IS 13252 (Part 1)")
                if not labs:
                    labs = await repo.find_by_is_code_partial(
                        is_code=is_code,
                        city=city,
                        state=state,
                        nabl_only=nabl_only,
                        limit=limit,
                    )

                for lab in labs:
                    if lab.lab_id not in seen_lab_ids:
                        seen_lab_ids.add(lab.lab_id)
                        all_labs.append({
                            "lab_id": lab.lab_id,
                            "lab_name": lab.lab_name,
                            "address": lab.address,
                            "city": lab.city,
                            "state": lab.state,
                            "pincode": lab.pincode,
                            "contact_person": lab.contact_person,
                            "email": lab.email,
                            "phone": lab.phone,
                            "is_codes_covered": lab.is_codes_covered,
                            "nabl_accredited": lab.nabl_accredited,
                            "nabl_cert_number": lab.nabl_cert_number,
                            "nabl_validity": str(lab.nabl_validity) if lab.nabl_validity else None,
                            "bis_recognized": lab.bis_recognized,
                            "scope_of_recognition": lab.scope_of_recognition,
                            "latitude": lab.latitude,
                            "longitude": lab.longitude,
                        })

            # Sort by relevance (labs covering more requested IS codes first)
            def relevance_score(lab):
                covered = set(lab["is_codes_covered"])
                requested = set(is_codes)
                # For partial match, check if any requested code is a prefix of covered code
                matches = 0
                for req in requested:
                    for cov in covered:
                        if cov.startswith(req):
                            matches += 1
                return matches

            all_labs.sort(key=relevance_score, reverse=True)
            all_labs = all_labs[:limit]

            return {
                "labs": all_labs,
                "total": len(all_labs),
            }

    except Exception as e:
        logger.error("Find labs failed", error=str(e))
        return {
            "labs": [],
            "total": 0,
            "error": str(e),
        }