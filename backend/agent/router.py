"""
BIS Mitra - Persona & Intent Router
Classifies user persona and routes to appropriate tools
"""
import re
from enum import Enum
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
from abc import ABC, abstractmethod

from backend.config import settings


class Persona(str, Enum):
    """User personas."""
    MSME = "msme"
    CONSUMER = "consumer"
    STUDENT = "student"


class Intent(str, Enum):
    """Query intents."""
    STANDARDS_SEARCH = "standards_search"
    COMPLIANCE_CHECK = "compliance_check"
    LAB_FINDER = "lab_finder"
    CERTIFICATION_ROADMAP = "certification_roadmap"
    HALLMARKING_GUIDE = "hallmarking_guide"
    CONSUMER_COMPLAINT = "consumer_complaint"
    FEE_INQUIRY = "fee_inquiry"
    GENERAL_QA = "general_qa"


PERSONA_DESCRIPTIONS = {
    Persona.MSME: {
        "name": "MSME / Manufacturer",
        "description": "Business owner, manufacturer, or compliance officer seeking certification guidance",
        "keywords": [
            "manufacturer", "factory", "production", "certification", "license", "scheme",
            "isi mark", "crs", "fmcs", "eco mark", "qco", "mandatory", "compliance",
            "application", "documents", "fees", "timeline", "manakonline", "roadmap",
            "msme", "startup", "business", "export", "import", "license", "renewal",
        ],
        "focus_areas": ["certification", "schemes", "fees", "testing", "compliance", "roadmap"],
    },
    Persona.CONSUMER: {
        "name": "Consumer / Buyer",
        "description": "Individual consumer buying products, verifying quality, or filing complaints",
        "keywords": [
            "buy", "purchase", "consumer", "customer", "hallmark", "huid", "verify",
            "complaint", "fake", "substandard", "warranty", "refund", "return",
            "jewellery", "gold", "silver", "purity", "carat", "fineness",
            "bis care", "app", "scan", "qr code", "rights", "protection",
            "isi mark", "quality", "safe", "defective", "damaged",
            "check", "valid", "genuine", "authentic", "original", "where to",
            "consumer forum", "consumer protection", "biscare",
        ],
        "focus_areas": ["hallmarking", "huid", "complaints", "verification", "consumer_rights"],
    },
    Persona.STUDENT: {
        "name": "Student / Researcher",
        "description": "Student, academic, or researcher studying Indian standards",
        "keywords": [
            "study", "research", "project", "thesis", "paper", "academic", "student",
            "learn", "understand", "explain", "what is", "how does", "difference",
            "compare", "standard", "specification", "clause", "requirement",
            "history", "evolution", "development", "international", "iso", "iec",
        ],
        "focus_areas": ["standards", "technical_details", "comparisons", "explanations"],
    },
}

INTENT_PATTERNS = {
    Intent.STANDARDS_SEARCH: [
        r'\b(?:find|search|look up|get|show)\s+(?:me\s+)?(?:the\s+)?(?:standard|is code|specification)',
        r'\b(?:what|which)\s+(?:is|are)\s+(?:the\s+)?(?:standard|is code|specification)',
        r'\b(?:standard|is code|specification)\s+(?:for|of|on)\b',
        r'\bIS\s+\d+',
        r'\b(?:indian standard|bis standard)\b',
    ],
    Intent.COMPLIANCE_CHECK: [
        r'\b(?:compliance|comply|conform|meet)\s+(?:requirements?|standards?|regulations?)',
        r'\b(?:mandatory|voluntary|required|applicable)\s+(?:standard|is code|certification)',
        r'\b(?:qco|quality control order)\b',
        r'\b(?:product|item)\s+(?:description|category|type)\b',
        r'\b(?:need|require)\s+(?:certification|license|mark)\b',
        r'\b(?:what|which)\s+standard[s]?\s+(?:apply|applies)\s+to\b',
        r'\bstandard[s]?\s+(?:for|applicable to)\b',
        # Mandatory standards patterns
        r'\bmandatory\s+(?:standards?|is codes?)\b',
        r'\b(?:what|which)\s+(?:are|is)\s+(?:the\s+)?mandatory\s+(?:standards?|is codes?)\b',
        r'\bmandatory\s+(?:toy|product)\s+(?:standards?|safety)\b',
        r'\bmandatory\s+\w+\s+(?:standards?|safety)\b',  # mandatory X standards/safety
    ],
    Intent.LAB_FINDER: [
        r'\b(?:find|search|locate|where)\s+(?:me\s+)?(?:lab|laboratory|testing\s+(?:lab|laboratory))',
        r'\b(?:testing\s+(?:lab|laboratory)|lab|laboratory)\s+(?:lab|laboratory|facility|center)',
        r'\b(?:nabl|accredited|recognized)\s+(?:lab|laboratory)',
        r'\b(?:test|testing)\s+(?:my|our|the)\s+(?:product|sample)',
        r'\b(?:find|search|locate)\s+(?:.*?)\s+(?:testing\s+(?:lab|laboratory))',
        r'\btesting\s+(?:lab|laboratory)\s+(?:for|in|near)\b',
        r'\b(?:find|search|locate|where)\s+.*\b(?:testing\s+(?:lab|laboratory))\b',
        r'\blabs?\s+(?:for|in)\s+(?:IS|indian\s+standard)',
        r'\b(?:testing\s+(?:lab|laboratory))\s+(?:for|in)\s+IS\s+\d+',
    ],
    Intent.CERTIFICATION_ROADMAP: [
        r'\b(?:roadmap|steps|process|procedure|how to)\s+(?:get|obtain|apply for)\s+(?:certif|license|mark)',
        r'\b(?:certification|licensing)\s+(?:process|steps|roadmap|timeline)',
        r'\b(?:apply|application)\s+(?:for|to)\s+(?:certif|license|isi|crs)',
        r'\b(?:timeline|duration|how long)\s+(?:to get|for)\s+(?:certif|license)',
        r'\b(?:documents?|papers?)\s+(?:required|needed)\s+(?:for|to)\s+(?:certif|license)',
        r'\bhow to\s+(?:get|obtain)\s+isi\s+mark\b',
        r'\b(?:get|obtain)\s+isi\s+(?:mark|certification)\b',
        r'\bhow to\s+(?:get|obtain)\s+bis\s+certification\b',
        r'\b(?:get|obtain)\s+bis\s+certification\b',
        # CRS-specific patterns
        r'\bcrs\s+(?:registration|process|roadmap|steps)\b',
        r'\b(?:registration|process)\s+(?:for|under)\s+crs\b',
        r'\bscheme[-\s]?ii\s+(?:registration|process|roadmap)\b',
        r'\bcompulsory registration scheme\b',
    ],
    Intent.HALLMARKING_GUIDE: [
        r'\b(?:hallmark|huid|purity|carat|fineness)\b',
        r'\b(?:gold|silver)\s+(?:jewellery|jewelry|ornament|article)',
        r'\b(?:22k|24k|18k|14k|916|958|750|585|925|999)\b',
        r'\b(?:verify|check|scan)\s+(?:huid|hallmark)',
        r'\b(?:ahc|assaying|hallmarking centre)\b',
    ],
    Intent.CONSUMER_COMPLAINT: [
        r'\b(?:complaint|complain|report|file)\b',
        r'\b(?:fake|substandard|defective|misdeclared)\b',
        r'\b(?:bis care|consumer protection|consumer forum)\b',
        r'\b(?:refund|replacement|compensation)\b',
        r'\b(?:helpline|toll free|contact)\b',
    ],
    Intent.FEE_INQUIRY: [
        r'\b(?:fee|fees|cost|price|charge|expense)\b',
        r'\b(?:how much|what.*cost|estimate)\b',
        r'\b(?:marking fee|license fee|inspection fee|testing fee)\b',
        r'\b(?:budget|afford|expensive|cheap)\b',
    ],
    Intent.GENERAL_QA: [
        r'\b(?:what|how|why|when|where|who)\s+(?:is|are|does|do|can|will)',
        r'\b(?:explain|describe|tell me about)\b',
        r'\b(?:difference|compare|versus|vs)\b',
    ],
}


@dataclass
class RouteResult:
    """Result of persona and intent classification."""
    persona: Persona
    persona_confidence: float
    intent: Intent
    intent_confidence: float
    suggested_tools: List[str]
    reasoning: str


class PersonaRouter:
    """Routes queries to appropriate persona and tools."""

    def __init__(self):
        self.persona_keywords = {
            persona: data["keywords"]
            for persona, data in PERSONA_DESCRIPTIONS.items()
        }
        self.intent_patterns = INTENT_PATTERNS

        # Tool mapping per intent
        self.intent_tools = {
            Intent.STANDARDS_SEARCH: ["search_bis_standards_hybrid"],
            Intent.COMPLIANCE_CHECK: ["recommend_applicable_standards", "search_bis_standards_hybrid"],
            Intent.LAB_FINDER: ["find_testing_labs", "search_bis_standards_hybrid"],
            Intent.CERTIFICATION_ROADMAP: ["get_certification_roadmap", "recommend_applicable_standards"],
            Intent.HALLMARKING_GUIDE: ["hallmarking_and_consumer_guide", "search_bis_standards_hybrid"],
            Intent.CONSUMER_COMPLAINT: ["hallmarking_and_consumer_guide", "search_bis_standards_hybrid"],
            Intent.FEE_INQUIRY: ["get_certification_roadmap", "recommend_applicable_standards"],
            Intent.GENERAL_QA: ["search_bis_standards_hybrid"],
        }

    def classify_persona(self, query: str, context: Optional[Dict] = None) -> Tuple[Persona, float]:
        """Classify user persona from query."""
        query_lower = query.lower()
        scores = {persona: 0.0 for persona in Persona}

        # Keyword matching
        for persona, keywords in self.persona_keywords.items():
            for keyword in keywords:
                if keyword.lower() in query_lower:
                    scores[persona] += 1.0

        # Context hints
        if context:
            if context.get("user_type"):
                try:
                    hint_persona = Persona(context["user_type"])
                    scores[hint_persona] += 2.0
                except ValueError:
                    pass

        # Normalize scores
        total = sum(scores.values())
        if total == 0:
            return Persona.CONSUMER, 0.5  # Default

        normalized = {p: s / total for p, s in scores.items()}
        best_persona = max(normalized, key=normalized.get)
        confidence = normalized[best_persona]

        return best_persona, confidence

    def classify_intent(self, query: str) -> Tuple[Intent, float]:
        """Classify query intent."""
        query_lower = query.lower()
        scores = {intent: 0.0 for intent in Intent}

        # Pattern matching
        for intent, patterns in self.intent_patterns.items():
            for pattern in patterns:
                matches = len(re.findall(pattern, query_lower, re.IGNORECASE))
                scores[intent] += matches

        # Normalize
        total = sum(scores.values())
        if total == 0:
            return Intent.GENERAL_QA, 0.5

        normalized = {i: s / total for i, s in scores.items()}
        best_intent = max(normalized, key=normalized.get)
        confidence = normalized[best_intent]

        return best_intent, confidence

    def route(self, query: str, context: Optional[Dict] = None) -> RouteResult:
        """Route query to persona and intent."""
        persona, persona_conf = self.classify_persona(query, context)
        intent, intent_conf = self.classify_intent(query)

        suggested_tools = self.intent_tools.get(intent, ["search_bis_standards_hybrid"])

        reasoning = (
            f"Persona: {persona.value} ({persona_conf:.0%}) - "
            f"Intent: {intent.value} ({intent_conf:.0%}) - "
            f"Tools: {', '.join(suggested_tools)}"
        )

        return RouteResult(
            persona=persona,
            persona_confidence=persona_conf,
            intent=intent,
            intent_confidence=intent_conf,
            suggested_tools=suggested_tools,
            reasoning=reasoning,
        )

    def get_persona_system_prompt(self, persona: Persona) -> str:
        """Get system prompt additions for persona."""
        prompts = {
            Persona.MSME: (
                "You are assisting an MSME/manufacturer with BIS certification. "
                "Focus on: certification schemes (Scheme-I ISI, Scheme-II CRS, FMCS, Eco Mark), "
                "application process, required documents, fee structures, testing requirements, "
                "timelines, and Manakonline portal guidance. "
                "Provide actionable, step-by-step guidance with specific form references and costs."
            ),
            Persona.CONSUMER: (
                "You are assisting a consumer with product quality verification and complaints. "
                "Focus on: hallmarking (HUID verification, gold/silver purity grades), "
                "BIS Care app usage, consumer complaint filing process, ISI mark verification, "
                "CRS registration checks, and consumer rights under Consumer Protection Act 2019. "
                "Provide clear, simple instructions with app/portal links and helpline numbers."
            ),
            Persona.STUDENT: (
                "You are assisting a student/researcher studying Indian standards. "
                "Focus on: technical specifications, clause-level details, standard comparisons, "
                "historical context, international harmonization (ISO/IEC), and academic references. "
                "Provide detailed technical explanations with exact clause/page citations."
            ),
        }
        return prompts.get(persona, prompts[Persona.CONSUMER])


# Global instance
_persona_router: Optional[PersonaRouter] = None


def get_persona_router() -> PersonaRouter:
    """Get global persona router instance."""
    global _persona_router
    if _persona_router is None:
        _persona_router = PersonaRouter()
    return _persona_router