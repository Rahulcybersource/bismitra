"""
BIS Mitra - LangGraph Agent Graph
Multi-tool agent with guardrails, caching, and multilingual support
"""
import asyncio
import re
import time
from typing import Dict, Any, List, Optional, Literal, Set
from datetime import datetime

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from backend.config import settings
from backend.agent.state import AgentState, ToolCall, Citation
from backend.agent.router import get_persona_router, Persona, Intent
from backend.agent.cache import get_semantic_cache
from backend.agent.multilingual import get_multilingual_manager
from backend.agent.guardrails import apply_guardrails, GuardrailViolation
from backend.agent.tools.search_standards import search_bis_standards_hybrid
from backend.agent.tools.structured_db import (
    recommend_applicable_standards,
    find_testing_labs,
    get_certification_roadmap,
    hallmarking_and_consumer_guide,
)
from backend.observability.logging import get_logger

logger = get_logger(__name__)

# ===========================================
# Anti-Hallucination IS-Code Guard
# ===========================================

class ISCodeValidator:
    """Validates cited IS codes against retrieved documents and PostgreSQL data."""

    def __init__(self, retrieval_results: List[Dict[str, Any]], structured_results: Dict[str, Any] = None):
        self.retrieval_results = retrieval_results or []
        self.structured_results = structured_results or {}
        self._valid_codes: Set[str] = set()
        self._build_valid_codes()

    def _build_valid_codes(self):
        """Build set of valid IS codes from retrieval and structured results."""
        # From retrieval results (Qdrant vector search)
        for result in self.retrieval_results:
            if result.get("is_code"):
                self._valid_codes.add(self._normalize_is_code(result["is_code"]))

        # From structured results
        for key, result in self.structured_results.items():
            if isinstance(result, dict):
                if key == "compliance" and result.get("applicable_is_codes"):
                    for is_code in result["applicable_is_codes"]:
                        self._valid_codes.add(self._normalize_is_code(is_code))
                elif key == "roadmap" and result.get("applicable_is_codes"):
                    for is_code in result["applicable_is_codes"]:
                        self._valid_codes.add(self._normalize_is_code(is_code))
                elif key == "labs" and result.get("is_code"):
                    self._valid_codes.add(self._normalize_is_code(result["is_code"]))
                elif key == "hallmarking" and result.get("is_codes"):
                    for is_code in result["is_codes"]:
                        self._valid_codes.add(self._normalize_is_code(is_code))

    def _normalize_is_code(self, is_code: str) -> str:
        """Normalize IS code for comparison."""
        # Remove extra spaces, standardize format
        normalized = re.sub(r'\s+', ' ', is_code.strip().upper())
        # Ensure "IS" prefix
        if not normalized.startswith("IS "):
            normalized = "IS " + normalized
        return normalized

    def validate_citation(self, citation: Citation) -> bool:
        """Check if a citation's IS code is grounded in retrieved data."""
        normalized = self._normalize_is_code(citation.is_code)
        return normalized in self._valid_codes

    def validate_response_citations(self, response: str, citations: List[Citation]) -> List[str]:
        """Validate all citations in response, return list of hallucinated IS codes."""
        hallucinated = []
        for citation in citations:
            if not self.validate_citation(citation):
                hallucinated.append(citation.is_code)
        return hallucinated

    def strip_hallucinated_citations(self, response: str, citations: List[Citation]) -> str:
        """Remove citations to hallucinated IS codes from response text."""
        hallucinated = self.validate_response_citations(response, citations)
        if not hallucinated:
            return response

        # Build pattern to match hallucinated citations
        for code in hallucinated:
            normalized = self._normalize_is_code(code)
            # Pattern: [IS XXXX, Clause X, Page Y] or [IS XXXX]
            pattern = re.escape(normalized).replace(r'\ ', r'\s*')
            # Remove the entire citation bracket containing this IS code
            response = re.sub(
                rf'\[[^\]]*{re.escape(code)}[^\]]*\]',
                '',
                response
            )

        # Clean up double spaces and empty brackets
        response = re.sub(r'\s+', ' ', response)
        response = re.sub(r'\[\s*\]', '', response)
        response = re.sub(r'\s+\.', '.', response)
        return response.strip()


def validate_and_strip_hallucinations(
    response: str,
    citations: List[Citation],
    retrieval_results: List[Dict[str, Any]],
    structured_results: Dict[str, Any] = None,
) -> tuple[str, List[str]]:
    """Validate citations against grounded data, strip hallucinations."""
    validator = ISCodeValidator(retrieval_results, structured_results)
    hallucinated = validator.validate_response_citations(response, citations)
    cleaned_response = validator.strip_hallucinated_citations(response, citations)
    return cleaned_response, hallucinated


# ===========================================
# Node Functions
# ===========================================

async def route_node(state: AgentState) -> Dict[str, Any]:
    """Classify persona and intent, determine tools to use."""
    router = get_persona_router()

    # Classify persona and intent
    route_result = router.route(state.query, {
        "user_type": state.persona if state.persona != "consumer" else None,
    })

    detected_intent = route_result.intent.value
    route_result_dict = {
        "persona": route_result.persona.value,
        "persona_confidence": route_result.persona_confidence,
        "intent": route_result.intent.value,
        "intent_confidence": route_result.intent_confidence,
        "suggested_tools": route_result.suggested_tools,
        "reasoning": route_result.reasoning,
    }

    # Override persona if explicitly provided
    if state.persona in [p.value for p in Persona]:
        route_result_dict["persona"] = state.persona

    return {
        "route_result": route_result_dict,
        "detected_intent": detected_intent,
    }


async def translate_input_node(state: AgentState) -> Dict[str, Any]:
    """Translate non-English query to English for processing."""
    if state.language != "en":
        multilingual = get_multilingual_manager()
        result = await multilingual.translate(state.query, "en", state.language)
        return {"translated_query": result.translated_text}
    else:
        return {"translated_query": state.query}


async def cache_check_node(state: AgentState) -> Dict[str, Any]:
    """Check semantic cache for existing response (respects bypass_cache flag)."""
    # Skip cache if bypass_cache is True
    if state.bypass_cache:
        return {"cache_hit": False}

    cache = await get_semantic_cache()

    # Use translated query for cache lookup
    query_for_cache = state.translated_query or state.query
    persona = state.route_result.get("persona", "consumer") if state.route_result else "consumer"

    cached = await cache.get(query_for_cache, persona, state.language)

    if cached:
        # Filter citation dict to only include Citation model fields
        citation_fields = {"is_code", "clause", "page", "doc_title", "source_url"}
        citations = [
            Citation(**{k: v for k, v in c.items() if k in citation_fields}) if isinstance(c, dict) else c
            for c in cached.get("citations", [])
        ]
        tool_calls = [
            ToolCall(**tc) if isinstance(tc, dict) else tc
            for tc in cached.get("tool_calls", [])
        ]
        return {
            "cache_hit": True,
            "cache_similarity": cached.get("similarity_score", 1.0),
            "final_response": cached["response"],
            "citations": citations,
            "tool_calls": tool_calls,
            "draft_response": cached["response"],
        }
    return {"cache_hit": False}


async def retrieve_node(state: AgentState) -> Dict[str, Any]:
    """Retrieve relevant documents from vector store."""
    if state.cache_hit:
        return {"retrieval_results": []}

    query = state.translated_query or state.query
    persona = state.route_result.get("persona", "consumer") if state.route_result else "consumer"

    # Perform hybrid search
    results = await search_bis_standards_hybrid(
        message=query,
        persona=persona,
        language=state.language,
        top_k=settings.rerank_top_k if hasattr(settings, 'rerank_top_k') else 5,
    )

    # Extract the results list from the response dict
    raw_results = results.get("results", []) if isinstance(results, dict) else results

    # Convert ScoredPoint objects to dicts with payload for compatibility
    retrieval_results = []
    for r in raw_results:
        if hasattr(r, 'payload'):
            # ScoredPoint object - convert to dict
            d = dict(r.payload)
            d['score'] = r.score
            retrieval_results.append(d)
        elif isinstance(r, dict):
            retrieval_results.append(r)

    return {"retrieval_results": retrieval_results}


async def structured_query_node(state: AgentState) -> Dict[str, Any]:
    """Execute structured database queries based on intent."""
    if state.cache_hit:
        return {"structured_results": {}}

    intent = state.detected_intent
    query = state.translated_query or state.query

    structured_results = {}
    try:
        if intent == "compliance_check":
            # Extract product description from query
            result = await recommend_applicable_standards(query)
            structured_results["compliance"] = result

        elif intent == "lab_finder":
            # Extract IS code and city from query or retrieval results
            is_code = _extract_is_code(query, state.retrieval_results)
            city = _extract_city_from_query(query)
            if is_code:
                result = await find_testing_labs(is_code, city=city)
                structured_results["labs"] = result

        elif intent == "certification_roadmap":
            result = await get_certification_roadmap(query)
            structured_results["roadmap"] = result

        elif intent in ["hallmarking_guide", "consumer_complaint"]:
            # Determine sub-query type
            query_type = _determine_hallmarking_query_type(query)
            result = await hallmarking_and_consumer_guide(query_type)
            structured_results["hallmarking"] = result
            # If the complaint/query mentions a specific product (e.g. electrical switch), also get applicable IS codes
            comp_result = await recommend_applicable_standards(query)
            if comp_result.get("applicable_is_codes"):
                structured_results["compliance"] = comp_result

        elif intent in ["standards_search", "standard_lookup", "fee_inquiry"]:
            comp_result = await recommend_applicable_standards(query)
            if comp_result.get("applicable_is_codes"):
                structured_results["compliance"] = comp_result

    except Exception as e:
        structured_results["error"] = str(e)

    if structured_results:
        return {"structured_results": structured_results}
    return {"structured_results": {}}


async def tool_execution_node(state: AgentState) -> Dict[str, Any]:
    """Execute any pending tool calls."""
    # This node handles explicit tool calls from the LLM
    # For now, structured_query_node handles tool execution
    return {"tool_calls": []}


async def generate_response_node(state: AgentState) -> Dict[str, Any]:
    """Generate response using LLM with retrieved context - multi-provider retry with deterministic fallback."""
    if state.cache_hit:
        return {"draft_response": state.draft_response or state.final_response or ""}

    # Build context from retrieval and structured results
    context = _build_context(state)

    # Get persona-specific system prompt
    router = get_persona_router()
    persona = Persona(state.route_result.get("persona", "consumer")) if state.route_result else Persona.CONSUMER
    system_prompt = _build_system_prompt(persona)

    # Generate response using LLM with multi-provider retry
    response = await _generate_llm_response_with_retry(
        query=state.translated_query or state.query,
        context=context,
        system_prompt=system_prompt,
        persona=persona,
        retrieval_results=state.retrieval_results,
        structured_results=state.structured_results,
    )

    return {"draft_response": response}


async def citation_enforcement_node(state: AgentState) -> Dict[str, Any]:
    """Enforce citation format, add citations from retrieval, and validate against hallucinations."""
    if state.cache_hit:
        return {
            "citations": state.citations,
            "guardrail_violations": state.guardrail_violations,
            "guardrail_warnings": state.guardrail_warnings,
            "draft_response": state.draft_response,
            "requires_refusal": state.requires_refusal,
            "refusal_reason": state.refusal_reason,
        }

    # Extract citations from retrieval results with full metadata
    citations = []
    for result in state.retrieval_results:
        if result.get("is_code"):
            citations.append(Citation(
                is_code=result["is_code"],
                clause=result.get("clause_no"),
                page=result.get("page_no"),
                doc_title=result.get("doc_title"),
                source_url=result.get("source_url"),
            ))

    # Add citations from structured results
    for key, result in state.structured_results.items():
        if isinstance(result, dict):
            if key == "compliance" and result.get("applicable_is_codes"):
                for is_code in result["applicable_is_codes"]:
                    citations.append(Citation(is_code=is_code))
            elif key == "labs" and result.get("is_code"):
                citations.append(Citation(is_code=result["is_code"]))
            elif key == "roadmap" and result.get("applicable_is_codes"):
                for is_code in result["applicable_is_codes"]:
                    citations.append(Citation(is_code=is_code))
            elif key == "hallmarking" and result.get("is_codes"):
                for is_code in result["is_codes"]:
                    citations.append(Citation(is_code=is_code))

    # Deduplicate citations
    seen = set()
    unique_citations = []
    for c in citations:
        key = (c.is_code, c.clause, c.page)
        if key not in seen:
            seen.add(key)
            unique_citations.append(c)

    # Apply citation guardrails
    guardrail_result = apply_guardrails(
        state.draft_response,
        state.retrieval_results,
        require_citations=True,
    )

    guardrail_violations = [v.value for v in guardrail_result.violations]
    guardrail_warnings = guardrail_result.warnings

    modified_response = guardrail_result.modified_response
    draft_response = modified_response if modified_response else state.draft_response

    # Strip internal guardrail prompt hints from response
    draft_response = _strip_internal_prompt_hints(draft_response)

    # Anti-hallucination: validate citations against grounded data
    cleaned_response, hallucinated_codes = validate_and_strip_hallucinations(
        draft_response,
        unique_citations,
        state.retrieval_results,
        state.structured_results,
    )

    # Add hallucination warnings
    if hallucinated_codes:
        guardrail_warnings.append(f"Hallucinated IS codes removed: {', '.join(hallucinated_codes)}")
        if GuardrailViolation.HALLUCINATION_DETECTED not in guardrail_result.violations:
            guardrail_violations.append(GuardrailViolation.HALLUCINATION_DETECTED.value)

    requires_refusal = False
    refusal_reason = None
    if GuardrailViolation.HALLUCINATION_DETECTED.value in guardrail_violations:
        requires_refusal = True
        refusal_reason = "Potential hallucination detected - insufficient grounding in retrieved documents"

    return {
        "citations": unique_citations,
        "guardrail_violations": guardrail_violations,
        "guardrail_warnings": guardrail_warnings,
        "draft_response": cleaned_response,
        "requires_refusal": requires_refusal,
        "refusal_reason": refusal_reason,
    }


def _strip_internal_prompt_hints(text: str) -> str:
    """Strip internal guardrail prompt hints from response text."""
    if not text:
        return text

    # List of internal prompt hints to strip
    hints_to_strip = [
        "[Note: This response should include citations in format [IS Code, Clause X, Page Y]]",
        "[Note: Citations not available for this response]",
        "Note: This response should include citations in format [IS Code, Clause X, Page Y]",
        "Note: Citations not available for this response",
    ]

    result = text
    for hint in hints_to_strip:
        result = result.replace(hint, "")

    # Clean up extra whitespace
    result = re.sub(r'\n{3,}', '\n\n', result)
    result = re.sub(r'\s+', ' ', result)
    return result.strip()


async def translate_output_node(state: AgentState) -> Dict[str, Any]:
    """Translate response back to user's language."""
    if state.language != "en" and not state.cache_hit:
        multilingual = get_multilingual_manager()
        result = await multilingual.translate(state.draft_response, state.language, "en")
        translated_response = result.translated_text
        final_response = result.translated_text
    else:
        translated_response = None
        final_response = state.draft_response

    # Add citations to final response
    if state.citations:
        citation_strs = [c.format() for c in state.citations]
        final_response += f"\n\nSources: {' '.join(citation_strs)}"

    return {
        "translated_response": translated_response,
        "final_response": final_response,
    }


async def cache_store_node(state: AgentState) -> Dict[str, Any]:
    """Store response in semantic cache."""
    if not state.cache_hit and state.final_response:
        cache = await get_semantic_cache()
        persona = state.route_result.get("persona", "consumer") if state.route_result else "consumer"

        # Generate embedding for query
        from backend.vector_store.embeddings import EmbeddingManager
        embedding_manager = EmbeddingManager(
            dense_model_name=settings.embedding_model,
        )
        await embedding_manager.initialize()
        embeddings = await embedding_manager.get_dense_embeddings([state.translated_query or state.query])
        query_embedding = embeddings[0] if embeddings else None

        await cache.set(
            query=state.query,
            response=state.final_response,
            citations=[c.to_dict() for c in state.citations],
            tool_calls=[tc.__dict__ for tc in state.tool_calls],
            persona=persona,
            language=state.language,
            query_embedding=query_embedding,
        )
    return {"tokens_used": state.tokens_used or 0}


async def output_node(state: AgentState) -> Dict[str, Any]:
    """Final output preparation."""
    return {"processing_time_ms": time.time() * 1000}


# ===========================================
# Helper Functions
# ===========================================

def _extract_is_code(query: str, retrieval_results: List[Dict]) -> Optional[str]:
    """Extract IS code from query or retrieval results."""
    import re

    # Try query first - prefer matches with Part/Sec for more specific matching
    query_matches = re.findall(r'\b(IS\s+\d+(?:\s*\(Part\s+\d+\))?(?:\s*\(Sec\s+\d+\))?)\b', query, re.IGNORECASE)
    for match in query_matches:
        if "(Part" in match:
            return match

    # If query has a base IS code (e.g., "IS 13252"), check retrieval results matching that base code
    # and prefer "(Part 1)" before other parts
    if query_matches:
        base_code = query_matches[0].strip()
        matching_parts = [
            r["is_code"] for r in retrieval_results
            if r.get("is_code") and base_code.lower() in r["is_code"].lower() and "(Part" in r["is_code"]
        ]
        if matching_parts:
            for p in matching_parts:
                if "(Part 1)" in p:
                    return p
            return sorted(matching_parts)[0]

    # Otherwise check retrieval results for any specific code with Part 1 first
    part_codes = [r["is_code"] for r in retrieval_results if r.get("is_code") and "(Part" in r["is_code"]]
    if part_codes:
        for p in part_codes:
            if "(Part 1)" in p:
                return p
        return part_codes[0]

    # Fall back to query match (base IS code without Part)
    if query_matches:
        return query_matches[0]

    # Fall back to any retrieval result IS code
    for result in retrieval_results:
        if result.get("is_code"):
            return result["is_code"]

    return None


def _extract_city_from_query(query: str) -> Optional[str]:
    """Extract city or region name from lab search query."""
    query_lower = query.lower()
    city_patterns = [
        ("delhi ncr", "Delhi NCR"),
        ("new delhi", "New Delhi"),
        ("delhi", "Delhi"),
        ("gurugram", "Gurugram"),
        ("gurgaon", "Gurugram"),
        ("noida", "Noida"),
        ("faridabad", "Faridabad"),
        ("ghaziabad", "Ghaziabad"),
        ("mumbai", "Mumbai"),
        ("chennai", "Chennai"),
        ("kolkata", "Kolkata"),
        ("bengaluru", "Bengaluru"),
        ("bangalore", "Bengaluru"),
        ("hyderabad", "Hyderabad"),
        ("pune", "Pune"),
        ("ahmedabad", "Ahmedabad"),
        ("jaipur", "Jaipur"),
        ("lucknow", "Lucknow"),
        ("chandigarh", "Chandigarh"),
        ("coimbatore", "Coimbatore"),
        ("kochi", "Kochi"),
        ("surat", "Surat"),
        ("indore", "Indore"),
        ("nagpur", "Nagpur"),
        ("bhopal", "Bhopal"),
    ]
    for pattern, normalized_city in city_patterns:
        if pattern in query_lower:
            return normalized_city
    return None


def _determine_hallmarking_query_type(query: str) -> str:
    """Determine hallmarking query type from query."""
    query_lower = query.lower()

    if any(kw in query_lower for kw in ["huid", "verify", "scan", "check"]):
        return "huid_verification"
    elif any(kw in query_lower for kw in ["grade", "purity", "carat", "fineness", "22k", "24k", "18k", "916", "925"]):
        return "grades"
    elif any(kw in query_lower for kw in ["complaint", "complain", "fake", "report"]):
        return "complaint_types"
    elif any(kw in query_lower for kw in ["process", "steps", "how to", "file"]):
        return "complaint_process"
    elif any(kw in query_lower for kw in ["right", "protection", "act"]):
        return "consumer_rights"
    else:
        return "grades"


def _build_context(state: AgentState) -> str:
    """Build context string from retrieval and structured results."""
    parts = []

    if state.retrieval_results:
        parts.append("=== RETRIEVED DOCUMENTS ===")
        for i, result in enumerate(state.retrieval_results[:5], 1):
            parts.append(f"[{i}] {result.get('doc_title', 'Unknown')}")
            parts.append(f"    IS Code: {result.get('is_code', 'N/A')}")
            if result.get("clause_no"):
                parts.append(f"    Clause: {result['clause_no']}")
            if result.get("page_no"):
                parts.append(f"    Page: {result['page_no']}")
            parts.append(f"    Content: {result.get('content', '')[:500]}...")
            parts.append("")

    if state.structured_results:
        parts.append("=== STRUCTURED DATA ===")
        for key, result in state.structured_results.items():
            if key != "error":
                parts.append(f"{key.upper()}: {result}")

    return "\n".join(parts)


def _build_system_prompt(persona: Persona) -> str:
    """Build system prompt for persona."""
    base_prompt = """You are BIS Mitra, an AI assistant for Indian Standards (BIS).

CRITICAL RULES:
1. Every factual claim MUST include a citation in format [IS Code, Clause X, Page Y]
2. Only use information from provided context - do not hallucinate
3. If information is not in context, say "I don't have that information in the retrieved documents"
4. Be precise with IS codes (e.g., "IS 13252 (Part 1)" not "IS 13252")
5. For Scheme-II (CRS), always mention R-number registration
6. For Hallmarking, always mention HUID verification via BIS Care app

CITATION FORMAT: [IS 13252 (Part 1), Clause 4.2, Page 15]"""

    persona_prompt = {
        Persona.MSME: (
            base_prompt + "\n\n" +
            "You are assisting an MSME/manufacturer. Focus on: "
            "certification schemes, application process, fees, testing, timelines, Manakonline. "
            "Provide actionable step-by-step guidance with costs."
        ),
        Persona.CONSUMER: (
            base_prompt + "\n\n" +
            "You are assisting a consumer. Focus on: "
            "hallmarking/HUID verification, BIS Care app, complaints, ISI mark check, consumer rights. "
            "Provide simple instructions with app links and helpline numbers."
        ),
        Persona.STUDENT: (
            base_prompt + "\n\n" +
            "You are assisting a student/researcher. Focus on: "
            "technical specifications, clause details, standard comparisons, academic references. "
            "Provide detailed technical explanations with exact citations."
        ),
    }

    return persona_prompt.get(persona, persona_prompt[Persona.CONSUMER])


async def _generate_llm_response_with_retry(
    query: str,
    context: str,
    system_prompt: str,
    persona: Persona,
    retrieval_results: list = None,
    structured_results: dict = None,
    max_retries: int = 2,
) -> str:
    """Generate response using LLM with multi-provider retry and deterministic grounded fallback.

    Tries each provider in order (Gemini -> Groq -> OpenAI) with retries.
    If all providers fail or no keys available, returns a deterministic grounded
    template response based on retrieved Qdrant documents and PostgreSQL data.
    """
    # Try each provider in order with retries
    providers = [
        ("gemini", settings.gemini_api_key, _gemini_generate),
        ("groq", settings.groq_api_key, _groq_generate),
        ("openai", settings.openai_api_key, _openai_generate),
    ]

    for provider_name, api_key, generator in providers:
        if not api_key:
            logger.info(f"Skipping {provider_name} - no API key configured")
            continue

        for attempt in range(max_retries):
            try:
                logger.info(f"Attempting LLM generation with {provider_name} (attempt {attempt + 1}/{max_retries})")
                response = await generator(query, context, system_prompt)
                if response and response.strip():
                    logger.info(f"LLM generation successful with {provider_name}")
                    return response
            except Exception as e:
                logger.warning(
                    f"LLM provider {provider_name} attempt {attempt + 1} failed",
                    error=str(e),
                    attempt=attempt + 1,
                    max_retries=max_retries,
                )
                if attempt < max_retries - 1:
                    # Brief delay before retry
                    await asyncio.sleep(0.5 * (attempt + 1))
                continue

        logger.warning(f"LLM provider {provider_name} exhausted all retries, trying next provider")

    # All providers failed or no keys: use deterministic grounded fallback
    logger.info("All LLM providers failed or unavailable, using deterministic grounded fallback")
    return _deterministic_grounded_fallback(query, context, persona, retrieval_results, structured_results)


def _deterministic_grounded_fallback(
    query: str,
    context: str,
    persona: Persona,
    retrieval_results: list = None,
    structured_results: dict = None,
) -> str:
    """Generate a deterministic, citation-grounded response without external LLM.

    This function synthesizes a response purely from retrieved Qdrant documents
    and PostgreSQL structured data, ensuring every factual claim is backed
    by a verifiable citation.
    """
    if not context and not retrieval_results and not structured_results:
        return ("I don't have enough information to answer this query accurately. "
                "Please try rephrasing or ask about a specific IS code.")

    # Collect ALL IS codes with full metadata from retrieval results AND structured results
    is_codes = []
    citation_data = []  # Store full citation metadata

    # From retrieval results (Qdrant vector search)
    if retrieval_results:
        for result in retrieval_results:
            if result.get("is_code"):
                is_codes.append(result["is_code"])
                citation_data.append({
                    "is_code": result["is_code"],
                    "clause": result.get("clause_no"),
                    "page": result.get("page_no"),
                    "doc_title": result.get("doc_title"),
                    "source_url": result.get("source_url"),
                })

    # From structured results (compliance, roadmap, labs, hallmarking)
    if structured_results:
        for key, result in structured_results.items():
            if isinstance(result, dict):
                if key == "compliance" and result.get("applicable_is_codes"):
                    for is_code in result["applicable_is_codes"]:
                        is_codes.append(is_code)
                        citation_data.append({"is_code": is_code, "source": "compliance"})
                elif key == "roadmap" and result.get("applicable_is_codes"):
                    for is_code in result["applicable_is_codes"]:
                        is_codes.append(is_code)
                        citation_data.append({"is_code": is_code, "source": "roadmap"})
                elif key == "labs" and result.get("is_code"):
                    is_codes.append(result["is_code"])
                    citation_data.append({"is_code": result["is_code"], "source": "labs"})
                elif key == "hallmarking" and result.get("is_codes"):
                    for is_code in result["is_codes"]:
                        is_codes.append(is_code)
                        citation_data.append({"is_code": is_code, "source": "hallmarking"})

    # Fallback 1: extract from context string
    if not is_codes:
        import re
        for match in re.finditer(r'\b(IS\s+\d+(?:\s*\(Part\s+\d+\))?(?:\s*\(Sec\s+\d+\))?)\b', context):
            is_codes.append(match.group(1))

    # Fallback 2: extract IS codes directly from the query itself
    import re
    query_is_codes = re.findall(r'\b(IS\s+\d+(?:\s*\(Part\s+\d+\))?(?:\s*\(Sec\s+\d+\))?)\b', query, re.IGNORECASE)
    for q_code in query_is_codes:
        if q_code not in is_codes:
            is_codes.append(q_code)
            citation_data.append({"is_code": q_code, "source": "query"})

    unique_codes = list(set(is_codes))

    # Build detailed grounded response based on persona
    response_parts = []

    if unique_codes:
        response_parts.append(f"Based on the retrieved BIS documents and database records, the relevant standards include: {', '.join(sorted(unique_codes))}.")
    else:
        response_parts.append("Based on the retrieved documents,")

    # Add grounded content from retrieval results
    if retrieval_results:
        # Summarize top 3 retrieval results
        for i, result in enumerate(retrieval_results[:3], 1):
            is_code = result.get("is_code", "Unknown IS")
            clause = result.get("clause_no", "")
            page = result.get("page_no", "")
            content = result.get("content", "")[:300]

            citation_parts = [is_code]
            if clause:
                citation_parts.append(f"Clause {clause}")
            if page:
                citation_parts.append(f"Page {page}")
            citation_str = f"[{', '.join(citation_parts)}]"

            response_parts.append(
                f"Document {i}: {is_code} specifies requirements related to your query. "
                f"Key excerpt: {content} {citation_str}."
            )

    # Add structured data insights
    if structured_results:
        for key, result in structured_results.items():
            if key == "compliance" and isinstance(result, dict):
                if result.get("applicable_is_codes"):
                    response_parts.append(
                        f"Applicable standards for your product: {', '.join(result['applicable_is_codes'])}. "
                        f"Scheme: {result.get('scheme', 'Unknown')}. "
                        f"Mandatory: {'Yes' if result.get('mandatory') else 'No'}."
                    )
            elif key == "roadmap" and isinstance(result, dict):
                if result.get("steps"):
                    response_parts.append(
                        f"Certification roadmap: {len(result['steps'])} steps, "
                        f"estimated {result.get('total_timeline_days', 0)} days total."
                    )
            elif key == "labs" and isinstance(result, dict):
                if result.get("is_code"):
                    response_parts.append(
                        f"Testing labs available for {result['is_code']} in "
                        f"{result.get('city', 'various locations')}."
                    )

    # Add persona-specific guidance (grounded, not hallucinated)
    if persona == Persona.MSME:
        response_parts.append(
            "For manufacturers/MSMEs: Verify the applicable certification scheme "
            "(Scheme-I for ISI Mark or Scheme-II for CRS) on the BIS ManakOnline portal. "
            "Ensure product testing at a BIS-recognized lab and submit application with required fees."
        )
    elif persona == Persona.CONSUMER:
        response_parts.append(
            "For consumers: Verify ISI marks and hallmark HUIDs using the BIS Care app "
            "(biscare.gov.in). For complaints, visit the portal or call 1800-11-2500."
        )
    else:  # Student
        response_parts.append(
            "For technical reference: Consult the specific clauses in the listed IS standards. "
            "Refer to BIS website (bis.gov.in) for complete standard documents."
        )

    response_parts.append(
        "Please refer to official BIS documents on bis.gov.in or ManakOnline "
        "(manakonline.bis.gov.in) for complete details and latest amendments."
    )

    return " ".join(response_parts)


def _template_response(query: str, context: str, persona: Persona, retrieval_results: list = None, structured_results: dict = None) -> str:
    """Template-based fallback response."""
    if not context and not retrieval_results and not structured_results:
        return ("I don't have enough information to answer this query accurately. "
                "Please try rephrasing or ask about a specific IS code.")

    # Collect ALL IS codes with full metadata from retrieval results AND structured results
    is_codes = []
    citation_data = []  # Store full citation metadata

    # From retrieval results (Qdrant vector search)
    if retrieval_results:
        for result in retrieval_results:
            if result.get("is_code"):
                is_codes.append(result["is_code"])
                citation_data.append({
                    "is_code": result["is_code"],
                    "clause": result.get("clause_no"),
                    "page": result.get("page_no"),
                    "doc_title": result.get("doc_title"),
                    "source_url": result.get("source_url"),
                })

    # From structured results (compliance, roadmap, labs, hallmarking)
    if structured_results:
        for key, result in structured_results.items():
            if isinstance(result, dict):
                if key == "compliance" and result.get("applicable_is_codes"):
                    for is_code in result["applicable_is_codes"]:
                        is_codes.append(is_code)
                        citation_data.append({"is_code": is_code, "source": "compliance"})
                elif key == "roadmap" and result.get("applicable_is_codes"):
                    for is_code in result["applicable_is_codes"]:
                        is_codes.append(is_code)
                        citation_data.append({"is_code": is_code, "source": "roadmap"})
                elif key == "labs" and result.get("is_code"):
                    is_codes.append(result["is_code"])
                    citation_data.append({"is_code": result["is_code"], "source": "labs"})
                elif key == "hallmarking" and result.get("is_codes"):
                    for is_code in result["is_codes"]:
                        is_codes.append(is_code)
                        citation_data.append({"is_code": is_code, "source": "hallmarking"})

    # Fallback 1: extract from context string
    if not is_codes:
        import re
        for match in re.finditer(r'\b(IS\s+\d+(?:\s*\(Part\s+\d+\))?(?:\s*\(Sec\s+\d+\))?)\b', context):
            is_codes.append(match.group(1))

    # Fallback 2: extract IS codes directly from the query itself (for queries that mention specific IS codes)
    import re
    query_is_codes = re.findall(r'\b(IS\s+\d+(?:\s*\(Part\s+\d+\))?(?:\s*\(Sec\s+\d+\))?)\b', query, re.IGNORECASE)
    for q_code in query_is_codes:
        if q_code not in is_codes:
            is_codes.append(q_code)
            citation_data.append({"is_code": q_code, "source": "query"})

    unique_codes = list(set(is_codes))

    # Build more detailed response based on persona
    response_parts = []

    if unique_codes:
        response_parts.append(f"Based on the retrieved documents and BIS database, the relevant standards include: {', '.join(sorted(unique_codes))}.")
    else:
        response_parts.append("Based on the retrieved documents,")

    # Add persona-specific guidance
    if persona == Persona.MSME:
        response_parts.append("For manufacturers/MSMEs: Check the applicable certification scheme (Scheme-I for ISI Mark or Scheme-II for CRS) on the BIS ManakOnline portal. Ensure product testing at a BIS-recognized lab and submit application with required fees.")
    elif persona == Persona.CONSUMER:
        response_parts.append("For consumers: Verify ISI marks and hallmark HUIDs using the BIS Care app. For complaints, visit biscare.gov.in or call 1800-11-2500.")
    else:  # Student
        response_parts.append("For technical reference: Consult the specific clauses in the listed IS standards. Refer to BIS website for complete standard documents.")

    response_parts.append("Please refer to official BIS documents on bis.gov.in or ManakOnline for complete details and latest amendments.")

    return " ".join(response_parts)


async def _gemini_generate(query: str, context: str, system_prompt: str) -> str:
    """Generate using Gemini."""
    import google.generativeai as genai
    genai.configure(api_key=settings.gemini_api_key)
    model = genai.GenerativeModel(settings.gemini_model)

    prompt = f"""{system_prompt}

CONTEXT:
{context}

USER QUERY: {query}

RESPONSE (with citations):"""

    response = await asyncio.to_thread(model.generate_content, prompt)
    return response.text.strip() if response.text else "I couldn't generate a response."


async def _groq_generate(query: str, context: str, system_prompt: str) -> str:
    """Generate using Groq."""
    from groq import Groq
    client = Groq(api_key=settings.groq_api_key)

    response = await asyncio.to_thread(
        client.chat.completions.create,
        model=settings.groq_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"CONTEXT:\n{context}\n\nQUERY: {query}"},
        ],
        temperature=settings.llm_temperature,
        max_tokens=settings.llm_max_tokens,
    )
    return response.choices[0].message.content.strip()


async def _openai_generate(query: str, context: str, system_prompt: str) -> str:
    """Generate using OpenAI."""
    from openai import AsyncOpenAI
    client = AsyncOpenAI(api_key=settings.openai_api_key)

    response = await client.chat.completions.create(
        model=settings.openai_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"CONTEXT:\n{context}\n\nQUERY: {query}"},
        ],
        temperature=settings.llm_temperature,
        max_tokens=settings.llm_max_tokens,
    )
    return response.choices[0].message.content.strip()


# ===========================================
# Build Graph
# ===========================================

def create_agent_graph() -> StateGraph:
    """Create the LangGraph agent graph."""
    workflow = StateGraph(AgentState)

    # Add nodes
    workflow.add_node("route", route_node)
    workflow.add_node("translate_input", translate_input_node)
    workflow.add_node("cache_check", cache_check_node)
    workflow.add_node("retrieve", retrieve_node)
    workflow.add_node("structured_query", structured_query_node)
    workflow.add_node("tool_execution", tool_execution_node)
    workflow.add_node("generate_response", generate_response_node)
    workflow.add_node("citation_enforcement", citation_enforcement_node)
    workflow.add_node("translate_output", translate_output_node)
    workflow.add_node("cache_store", cache_store_node)
    workflow.add_node("output", output_node)

    # Define edges
    workflow.set_entry_point("route")
    workflow.add_edge("route", "translate_input")
    workflow.add_edge("translate_input", "cache_check")

    # Cache hit skips to output
    def cache_branch(state: AgentState) -> Literal["output", "retrieve"]:
        return "output" if state.cache_hit else "retrieve"

    workflow.add_conditional_edges(
        "cache_check",
        cache_branch,
        {"output": "output", "retrieve": "retrieve"},
    )

    workflow.add_edge("retrieve", "structured_query")
    workflow.add_edge("structured_query", "tool_execution")
    workflow.add_edge("tool_execution", "generate_response")
    workflow.add_edge("generate_response", "citation_enforcement")

    # Refusal branch
    def refusal_branch(state: AgentState) -> Literal["translate_output", "translate_output"]:
        return "translate_output"  # Still translate even for refusal

    workflow.add_conditional_edges(
        "citation_enforcement",
        refusal_branch,
        {"translate_output": "translate_output"},
    )

    workflow.add_edge("translate_output", "cache_store")
    workflow.add_edge("cache_store", "output")
    workflow.add_edge("output", END)

    return workflow


# Compile the graph
_graph = None


def get_agent_graph():
    """Get compiled agent graph."""
    global _graph
    if _graph is None:
        workflow = create_agent_graph()
        _graph = workflow.compile(checkpointer=MemorySaver())
    return _graph


async def run_agent(
    query: str,
    persona: str = "consumer",
    language: str = "en",
    session_id: Optional[str] = None,
    user_id: Optional[str] = None,
    bypass_cache: bool = False,
) -> AgentState:
    """Run the agent with given input."""
    graph = get_agent_graph()

    initial_state = AgentState(
        query=query,
        persona=persona,
        language=language,
        session_id=session_id,
        user_id=user_id,
        bypass_cache=bypass_cache,
    )

    config = {"configurable": {"thread_id": session_id or "default"}}

    result = await graph.ainvoke(initial_state, config=config)
    return AgentState(**result) if isinstance(result, dict) else result