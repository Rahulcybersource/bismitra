"""
BIS Mitra - Hallmarking & Consumer Guide Tool
"""
from typing import Dict, Any, List
from backend.structured_db.database import get_session, HallmarkingRepository, ComplaintRepository
from backend.observability.logging import get_logger

logger = get_logger(__name__)

HALLMARKING_INFO = {
    "huid_verification": {
        "steps": [
            "Download BIS Care app from Play Store / App Store or visit https://www.biscare.gov.in",
            "Tap 'Verify HUID' on the home screen",
            "Scan the QR code on the hallmark tag OR enter the 6-digit HUID manually",
            "Verify the displayed details match your purchase:"
        ],
        "check_items": [
            "Jeweller name matches where you purchased",
            "Purity grade matches what was sold (e.g., 22K916 for 22 carat)",
            "AHC (Assaying & Hallmarking Centre) name is BIS-recognized",
            "Date of hallmarking is recent"
        ],
        "huid_format": "6-character alphanumeric code (e.g., A1B2C3)",
    },
    "purity_grades": {
        "gold": [
            {"grade": "24K", "fineness": "999", "description": "99.9% pure (bullion, not jewellery)"},
            {"grade": "23K", "fineness": "958", "description": "95.8% pure"},
            {"grade": "22K", "fineness": "916", "description": "91.6% pure (most common in India)"},
            {"grade": "21K", "fineness": "875", "description": "87.5% pure"},
            {"grade": "18K", "fineness": "750", "description": "75% pure"},
            {"grade": "14K", "fineness": "585", "description": "58.5% pure"},
        ],
        "silver": [
            {"grade": "Fine Silver", "fineness": "999", "description": "99.9% pure"},
            {"grade": "Sterling Silver", "fineness": "925", "description": "92.5% pure (most common)"},
            {"grade": "Silver 800", "fineness": "800", "description": "80% pure"},
        ],
    },
    "hallmark_components": [
        "BIS Logo",
        "Purity Grade (e.g., 22K916)",
        "HUID (6-digit alphanumeric)",
        "AHC Logo/Code",
        "Jeweller's Identification Mark"
    ],
    "mandatory_products": [
        "Gold jewellery (14K, 18K, 22K)",
        "Gold coins and medallions (up to 20g)",
        "Silver jewellery (999, 925, 800 fineness)",
        "Silver artefacts"
    ],
    "exempted_products": [
        "Gold jewellery below 2g",
        "Gold thread/articles",
        "Jewellery for export",
        "Antique jewellery (over 100 years)",
        "Special orders with purity certificate"
    ],
}

COMPLAINT_GUIDE = {
    "types": [
        {
            "type": "Non-Hallmarked Jewellery",
            "description": "Jeweller selling gold/silver jewellery without hallmark",
            "evidence": ["Bill/Invoice", "Photos of jewellery", "Jeweller details"]
        },
        {
            "type": "Misdeclared Purity",
            "description": "Hallmark shows different purity than claimed/sold",
            "evidence": ["Bill/Invoice", "HUID verification screenshot", "Photos", "Jeweller details"]
        },
        {
            "type": "Fake HUID",
            "description": "HUID not found in BIS database or duplicate",
            "evidence": ["Bill/Invoice", "HUID verification screenshot showing invalid", "Photos"]
        },
        {
            "type": "ISI Mark Misuse",
            "description": "Product bearing fake ISI mark or not conforming to standard",
            "evidence": ["Bill/Invoice", "Product photos", "Mark photos", "Test report if available"]
        },
        {
            "type": "CRS Registration Violation",
            "description": "Electronics product sold without valid CRS registration",
            "evidence": ["Bill/Invoice", "Product photos", "Model number", "CRS portal check screenshot"]
        },
    ],
    "process": [
        "Register on BIS Care (biscare.gov.in or mobile app) with mobile/email OTP",
        "Select complaint type, fill details, upload evidence (bill, photos, HUID screenshot)",
        "Complaint registered with unique Complaint ID, SMS/Email confirmation",
        "BIS officer investigates - may visit premises, draw samples, test at lab (30-60 days)",
        "Resolution - penalty, license cancellation, consumer compensation, product recall (60-90 days)"
    ],
    "helpline": {
        "toll_free": "1800-11-2500",
        "email": "complaints@bis.gov.in",
        "portal": "https://www.biscare.gov.in"
    },
}


async def hallmarking_and_consumer_guide(
    message: str,
    persona: str,
    language: str = "en",
    intent: str = None,
    context: Dict[str, Any] = None,
) -> Dict[str, Any]:
    """
    Provide hallmarking guidance, HUID verification steps, and consumer complaint help.
    """
    try:
        message_lower = message.lower()

        # Determine specific topic
        if any(kw in message_lower for kw in ["huid", "verify", "verify huid", "check gold", "check hallmark"]):
            topic = "huid_verification"
        elif any(kw in message_lower for kw in ["purity", "carat", "karat", "22k", "18k", "916", "750"]):
            topic = "purity_grades"
        elif any(kw in message_lower for kw in ["complaint", "complain", "fake", "counterfeit", "fraud", "cheated"]):
            topic = "complaint"
        elif any(kw in message_lower for kw in ["mandatory", "exempt", "which product", "what product"]):
            topic = "products"
        else:
            topic = "general"

        # Build response based on topic
        response_parts = []
        citations = []

        if topic == "huid_verification":
            info = HALLMARKING_INFO["huid_verification"]
            response_parts.append("**HUID Verification Steps:**")
            for i, step in enumerate(info["steps"], 1):
                response_parts.append(f"{i}. {step}")
            response_parts.append("\n**What to Check:**")
            for item in info["check_items"]:
                response_parts.append(f"• {item}")
            response_parts.append(f"\nHUID Format: {info['huid_format']}")

        elif topic == "purity_grades":
            response_parts.append("**Gold Purity Grades:**")
            for g in HALLMARKING_INFO["purity_grades"]["gold"]:
                response_parts.append(f"• {g['grade']} ({g['fineness']}): {g['description']}")
            response_parts.append("\n**Silver Purity Grades:**")
            for g in HALLMARKING_INFO["purity_grades"]["silver"]:
                response_parts.append(f"• {g['grade']} ({g['fineness']}): {g['description']}")

        elif topic == "complaint":
            response_parts.append("**Consumer Complaint Process (BIS Care):**")
            for i, step in enumerate(COMPLAINT_GUIDE["process"], 1):
                response_parts.append(f"{i}. {step}")
            response_parts.append("\n**Complaint Types:**")
            for ct in COMPLAINT_GUIDE["types"]:
                response_parts.append(f"\n• **{ct['type']}**: {ct['description']}")
                response_parts.append(f"  Evidence needed: {', '.join(ct['evidence'])}")
            response_parts.append(f"\n**Helpline**: {COMPLAINT_GUIDE['helpline']['toll_free']} | {COMPLAINT_GUIDE['helpline']['email']}")

        elif topic == "products":
            response_parts.append("**Mandatory Hallmarked Products:**")
            for p in HALLMARKING_INFO["mandatory_products"]:
                response_parts.append(f"• {p}")
            response_parts.append("\n**Exempted Products:**")
            for p in HALLMARKING_INFO["exempted_products"]:
                response_parts.append(f"• {p}")

        else:
            # General hallmarking info
            response_parts.append("**BIS Hallmarking Overview:**")
            response_parts.append("Hallmarking is mandatory for gold and silver jewellery in India under the BIS Hallmarking Regulations, 2018.")
            response_parts.append("\n**Hallmark Components:**")
            for c in HALLMARKING_INFO["hallmark_components"]:
                response_parts.append(f"• {c}")
            response_parts.append("\n**Verify HUID**: Use BIS Care app or visit biscare.gov.in")
            response_parts.append("**File Complaint**: Visit biscare.gov.in or call 1800-11-2500")

        # Add citations
        citations.append({
            "doc_title": "BIS Hallmarking Regulations, 2018",
            "is_code": "IS 1417",
            "clause_no": "Multiple",
            "page_no": 1,
            "source_url": "https://www.bis.gov.in/images/Hallmarking-Regulations-2018.pdf",
            "snippet": "Mandatory hallmarking of gold and silver jewellery with HUID",
            "score": 0.95,
            "scheme": "Hallmarking",
            "metadata": {},
        })

        return {
            "response": "\n".join(response_parts),
            "citations": citations,
            "topic": topic,
        }

    except Exception as e:
        logger.error("Hallmarking guide failed", error=str(e))
        return {
            "response": "Unable to retrieve hallmarking information at this time.",
            "citations": [],
            "error": str(e),
        }