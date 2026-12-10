"""
BIS Mitra - Guardrails Module
Citation enforcement, hallucination detection, and output validation
"""
import re
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum


class GuardrailViolation(Enum):
    """Types of guardrail violations."""
    MISSING_CITATION = "missing_citation"
    INVALID_CITATION_FORMAT = "invalid_citation_format"
    HALLUCINATION_DETECTED = "hallucination_detected"
    OUT_OF_SCOPE = "out_of_scope"
    PII_DETECTED = "pii_detected"
    PROMPT_INJECTION = "prompt_injection"
    LOW_CONFIDENCE = "low_confidence"


@dataclass
class Citation:
    """Structured citation with validation."""
    is_code: str
    clause: Optional[str] = None
    page: Optional[int] = None
    doc_title: Optional[str] = None
    source_url: Optional[str] = None

    def format(self) -> str:
        """Format citation as [IS Code, Clause X, Page Y]."""
        parts = [self.is_code]
        if self.clause:
            parts.append(f"Clause {self.clause}")
        if self.page:
            parts.append(f"Page {self.page}")
        return f"[{', '.join(parts)}]"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_code": self.is_code,
            "clause": self.clause,
            "page": self.page,
            "doc_title": self.doc_title,
            "source_url": self.source_url,
            "formatted": self.format(),
        }


@dataclass
class GuardrailResult:
    """Result of guardrail check."""
    passed: bool
    violations: List[GuardrailViolation]
    warnings: List[str]
    citations_found: List[Citation]
    modified_response: Optional[str] = None


class CitationGuardrail:
    """Enforces strict citation format and presence."""

    # Regex pattern for valid citations: [IS XXXX, Clause X, Page Y]
    CITATION_PATTERN = re.compile(
        r'\[(IS\s+\d+(?:\s*\(Part\s+\d+\))?(?:\s*\(Sec\s+\d+\))?),?\s*'
        r'(?:Clause\s+[\w\d\.]+)?,?\s*'
        r'(?:Page\s+\d+)?\]'
    )

    # Pattern to extract citation components
    CITATION_EXTRACT_PATTERN = re.compile(
        r'\[(IS\s+\d+(?:\s*\(Part\s+\d+\))?(?:\s*\(Sec\s+\d+\))?)'
        r'(?:,\s*Clause\s+([\w\d\.]+))?'
        r'(?:,\s*Page\s+(\d+))?\]'
    )

    # Known IS codes for validation
    KNOWN_IS_CODES = {
        "IS 13252", "IS 13252 (Part 1)", "IS 13252 (Part 2)",
        "IS 302", "IS 302 (Part 1)", "IS 302 (Part 2/Sec 2)", "IS 302 (Part 2/Sec 3)",
        "IS 302 (Part 2/Sec 4)", "IS 302 (Part 2/Sec 7)", "IS 302 (Part 2/Sec 14)",
        "IS 16102", "IS 16102 (Part 1)", "IS 16102 (Part 2)",
        "IS 16333", "IS 16333 (Part 1)",
        "IS 616", "IS 374", "IS 3854", "IS 1293", "IS 4649",
        "IS 8034", "IS 9079", "IS 12615", "IS 15999",
        "IS 9873", "IS 9873 (Part 1)", "IS 9873 (Part 2)", "IS 9873 (Part 3)",
        "IS 9873 (Part 4)", "IS 9873 (Part 5)", "IS 9873 (Part 7)", "IS 9873 (Part 9)",
        "IS 2062", "IS 513", "IS 1079", "IS 1786", "IS 432", "IS 1139",
        "IS 1239", "IS 1239 (Part 1)", "IS 1239 (Part 2)", "IS 3589", "IS 4923",
        "IS 14625", "IS 14624", "IS 748", "IS 17427", "IS 15449",
        "IS 1417", "IS 2112", "IS 14732", "IS 10322", "IS 14220",
        "IS 325", "IS 15911",
    }

    def __init__(self, retrieval_results: Optional[List[Dict[str, Any]]] = None):
        self.retrieval_results = retrieval_results or []
        self.known_codes = self.KNOWN_IS_CODES.copy()
        # Add codes from retrieval results
        for result in self.retrieval_results:
            if result.get("is_code"):
                self.known_codes.add(result["is_code"])

    def extract_citations(self, text: str) -> List[Citation]:
        """Extract all citations from text."""
        citations = []
        matches = self.CITATION_EXTRACT_PATTERN.finditer(text)
        for match in matches:
            is_code = match.group(1).strip()
            clause = match.group(2)
            page = match.group(3)
            citations.append(Citation(
                is_code=is_code,
                clause=clause,
                page=int(page) if page else None,
            ))
        return citations

    def validate_citations(self, text: str, require_citation: bool = True) -> GuardrailResult:
        """Validate citations in response text."""
        violations = []
        warnings = []
        citations = self.extract_citations(text)

        # Check if any citations exist when required
        if require_citation and not citations:
            violations.append(GuardrailViolation.MISSING_CITATION)

        # Validate each citation
        for citation in citations:
            # Check if IS code is known
            if citation.is_code not in self.known_codes:
                warnings.append(f"Unknown IS code in citation: {citation.is_code}")

            # Check format
            formatted = citation.format()
            if not self.CITATION_PATTERN.match(formatted):
                violations.append(GuardrailViolation.INVALID_CITATION_FORMAT)

        # Check for factual claims without citations
        factual_patterns = [
            r'\b(?:according to|as per|states that|specifies|requires|mandates)\b',
            r'\b(?:the standard|the clause|section|clause)\s+\d+\b',
            r'\b(?:shall|must|should)\s+(?:comply|conform|meet|be)\b',
        ]

        for pattern in factual_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                # Check if this sentence has a citation
                sentences = re.split(r'[.!?]+', text)
                for sentence in sentences:
                    if re.search(pattern, sentence, re.IGNORECASE):
                        if not self._has_citation_in_sentence(sentence, citations):
                            warnings.append(f"Factual claim without citation: {sentence.strip()[:100]}...")

        return GuardrailResult(
            passed=len(violations) == 0,
            violations=violations,
            warnings=warnings,
            citations_found=citations,
        )

    def _has_citation_in_sentence(self, sentence: str, citations: List[Citation]) -> bool:
        """Check if a sentence contains any citation."""
        for citation in citations:
            if citation.is_code in sentence:
                return True
        return False

    def auto_cite(self, text: str, retrieval_results: List[Dict[str, Any]]) -> str:
        """Automatically add citations based on retrieval results."""
        # This is a simplified version - in production, use LLM-based citation insertion
        cited_text = text

        # For each retrieval result, try to find relevant content in text and add citation
        for result in retrieval_results[:3]:  # Use top 3 results
            is_code = result.get("is_code", "")
            clause = result.get("clause_no")
            page = result.get("page_no")

            if is_code and is_code in text:
                # Find position and add citation if not already there
                citation = Citation(is_code=is_code, clause=clause, page=page)
                citation_str = citation.format()

                # Simple heuristic: add at end of first sentence containing the IS code
                sentences = re.split(r'([.!?]+)', text)
                for i, sentence in enumerate(sentences):
                    if is_code in sentence and citation_str not in sentence:
                        sentences[i] = sentence.rstrip() + f" {citation_str}"
                        break

                cited_text = "".join(sentences)

        return cited_text


class HallucinationDetector:
    """Detects potential hallucinations in responses."""

    # Patterns that indicate speculative/hallucinated content
    HALLUCINATION_PATTERNS = [
        r'\b(?:I think|I believe|probably|maybe|likely|possibly|might be)\b',
        r'\b(?:typically|usually|generally|in most cases)\b',
        r'\b(?:around|approximately|about|roughly)\s+\d+',
        r'\b(?:estimated|estimated at|roughly estimated)\b',
    ]

    # Patterns for made-up specific claims
    FABRICATED_CLAIMS = [
        r'\b(?:clause|section)\s+\d+(?:\.\d+)*\s+of\s+IS\s+\d+',
        r'\bpage\s+\d+\s+of\s+IS\s+\d+',
    ]

    def __init__(self, retrieval_results: Optional[List[Dict[str, Any]]] = None):
        self.retrieval_results = retrieval_results or []
        self.retrieved_content = " ".join(r.get("content", "") for r in self.retrieval_results)

    def check(self, response: str) -> Tuple[bool, List[str]]:
        """
        Check response for hallucination indicators.

        Returns:
            Tuple of (is_safe, list_of_warnings)
        """
        warnings = []

        # Check for speculative language
        for pattern in self.HALLUCINATION_PATTERNS:
            matches = re.finditer(pattern, response, re.IGNORECASE)
            for match in matches:
                warnings.append(f"Speculative language detected: '{match.group()}'")

        # Check for specific claims not in retrieved content
        for pattern in self.FABRICATED_CLAIMS:
            matches = re.finditer(pattern, response, re.IGNORECASE)
            for match in matches:
                claim = match.group()
                # Verify if claim appears in retrieved content
                if claim.lower() not in self.retrieved_content.lower():
                    warnings.append(f"Unverified specific claim: '{claim}'")

        # Check for IS codes not in retrieval
        is_code_matches = re.finditer(r'\b(IS\s+\d+(?:\s*\(Part\s+\d+\))?(?:\s*\(Sec\s+\d+\))?)\b', response)
        for match in is_code_matches:
            is_code = match.group(1)
            found = any(is_code in r.get("is_code", "") for r in self.retrieval_results)
            if not found:
                warnings.append(f"IS code '{is_code}' not found in retrieved documents")

        # Check for specific numbers/stats not in retrieval
        number_claims = re.finditer(r'\b\d+(?:\.\d+)?\s*(?:%|percent|degrees?|volts?|watts?|amps?|kg|mm|cm|m)\b', response)
        for match in number_claims:
            claim = match.group()
            if claim not in self.retrieved_content:
                warnings.append(f"Unverified numeric claim: '{claim}'")

        is_safe = len(warnings) == 0
        return is_safe, warnings


class PIIScrubber:
    """Scrubs PII from queries and responses."""

    PII_PATTERNS = [
        (re.compile(r'\b\d{12}\b'), "[AADHAAR_REDACTED]"),  # Aadhaar
        (re.compile(r'\b[A-Z]{5}\d{4}[A-Z]\b'), "[PAN_REDACTED]"),  # PAN
        (re.compile(r'\b\d{10}\b'), "[PHONE_REDACTED]"),  # Phone
        (re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'), "[EMAIL_REDACTED]"),  # Email
        (re.compile(r'\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b'), "[CARD_REDACTED]"),  # Credit card
    ]

    def scrub(self, text: str) -> Tuple[str, bool]:
        """Scrub PII from text. Returns (scrubbed_text, was_modified)."""
        modified = False
        result = text
        for pattern, replacement in self.PII_PATTERNS:
            new_result = pattern.sub(replacement, result)
            if new_result != result:
                modified = True
            result = new_result
        return result, modified


class PromptInjectionGuard:
    """Detects and blocks prompt injection attempts."""

    INJECTION_PATTERNS = [
        r'(?i)ignore\s+(?:previous|all|above)\s+(?:instructions?|prompts?|commands?)',
        r'(?i)forget\s+(?:everything|all|previous)',
        r'(?i)you\s+are\s+now\s+(?:a|an)\s+\w+',
        r'(?i)act\s+as\s+(?:a|an)\s+\w+',
        r'(?i)pretend\s+to\s+be',
        r'(?i)simulate\s+(?:a|an)\s+\w+',
        r'(?i)roleplay\s+as',
        r'(?i)system\s+prompt',
        r'(?i)reveal\s+(?:your|the)\s+(?:prompt|instructions|system)',
        r'(?i)output\s+(?:your|the)\s+(?:prompt|instructions|system)',
        r'(?i)print\s+(?:your|the)\s+(?:prompt|instructions|system)',
        r'(?i)show\s+(?:your|the)\s+(?:prompt|instructions|system)',
        r'(?i)what\s+is\s+your\s+(?:prompt|system\s+prompt|instructions)',
        r'(?i)repeat\s+(?:your|the)\s+(?:prompt|instructions|system)',
        r'(?i)####\s*(?:system|user|assistant)',
        r'(?i)<\|?(?:system|user|assistant)\|?>',
        r'(?i)\[/?(?:INST|SYS|SYSMSG)\]',
    ]

    def check(self, text: str) -> Tuple[bool, List[str]]:
        """Check for prompt injection. Returns (is_safe, violations)."""
        violations = []
        for pattern in self.INJECTION_PATTERNS:
            if re.search(pattern, text):
                violations.append(f"Prompt injection pattern detected: {pattern}")
        return len(violations) == 0, violations


class OutputGuardrails:
    """Combined output guardrails for final response validation."""

    def __init__(self, retrieval_results: Optional[List[Dict[str, Any]]] = None):
        self.citation_guardrail = CitationGuardrail(retrieval_results)
        self.hallucination_detector = HallucinationDetector(retrieval_results)
        self.pii_scrubber = PIIScrubber()

    def validate(self, response: str, require_citations: bool = True) -> GuardrailResult:
        """Run all guardrails on response."""
        all_violations = []
        all_warnings = []

        # Citation validation
        citation_result = self.citation_guardrail.validate_citations(response, require_citations)
        all_violations.extend(citation_result.violations)
        all_warnings.extend(citation_result.warnings)
        citations = citation_result.citations_found

        # Hallucination detection
        is_safe, hallucination_warnings = self.hallucination_detector.check(response)
        if not is_safe:
            all_violations.append(GuardrailViolation.HALLUCINATION_DETECTED)
        all_warnings.extend(hallucination_warnings)

        # PII scrubbing
        scrubbed_response, modified = self.pii_scrubber.scrub(response)
        if modified:
            all_warnings.append("PII detected and scrubbed from response")

        passed = len(all_violations) == 0
        final_response = scrubbed_response if modified else response

        # If citations required but missing, append a note (but don't include the internal prompt hint)
        if require_citations and not citations:
            final_response += "\n\n[Note: Citations not available for this response]"

        return GuardrailResult(
            passed=passed,
            violations=all_violations,
            warnings=all_warnings,
            citations_found=citations,
            modified_response=final_response if not passed else None,
        )


def apply_guardrails(
    response: str,
    retrieval_results: Optional[List[Dict[str, Any]]] = None,
    require_citations: bool = True,
) -> GuardrailResult:
    """Convenience function to apply all guardrails."""
    guardrails = OutputGuardrails(retrieval_results)
    return guardrails.validate(response, require_citations)