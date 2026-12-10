"""
BIS Mitra - LangGraph Agent State
"""
from typing import List, Dict, Any, Optional, Literal
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class ToolCall:
    """Represents a tool call in the conversation."""
    tool_name: str
    arguments: Dict[str, Any]
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())


@dataclass
class Citation:
    """Structured citation."""
    is_code: str
    clause: Optional[str] = None
    page: Optional[int] = None
    doc_title: Optional[str] = None
    source_url: Optional[str] = None

    def format(self) -> str:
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
class AgentState:
    """LangGraph agent state."""
    # Input
    query: str
    persona: str = "consumer"
    language: str = "en"
    session_id: Optional[str] = None
    user_id: Optional[str] = None
    bypass_cache: bool = False

    # Routing
    route_result: Optional[Dict[str, Any]] = None
    detected_intent: Optional[str] = None

    # Tool calls
    tool_calls: List[ToolCall] = field(default_factory=list)
    pending_tool: Optional[str] = None
    pending_args: Optional[Dict[str, Any]] = None

    # Retrieval
    retrieval_results: List[Dict[str, Any]] = field(default_factory=list)
    structured_results: Dict[str, Any] = field(default_factory=dict)

    # Response generation
    draft_response: str = ""
    final_response: str = ""
    citations: List[Citation] = field(default_factory=list)

    # Guardrails
    guardrail_violations: List[str] = field(default_factory=list)
    guardrail_warnings: List[str] = field(default_factory=list)
    requires_refusal: bool = False
    refusal_reason: Optional[str] = None

    # Cache
    cache_hit: bool = False
    cache_similarity: Optional[float] = None

    # Translation
    translated_query: Optional[str] = None
    translated_response: Optional[str] = None

    # Metadata
    processing_time_ms: float = 0.0
    tokens_used: int = 0
    model_used: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert state to dictionary for serialization."""
        return {
            "query": self.query,
            "persona": self.persona,
            "language": self.language,
            "session_id": self.session_id,
            "user_id": self.user_id,
            "route_result": self.route_result,
            "detected_intent": self.detected_intent,
            "tool_calls": [
                {
                    "tool_name": tc.tool_name,
                    "arguments": tc.arguments,
                    "result": tc.result,
                    "error": tc.error,
                    "timestamp": tc.timestamp,
                }
                for tc in self.tool_calls
            ],
            "pending_tool": self.pending_tool,
            "pending_args": self.pending_args,
            "retrieval_results": self.retrieval_results,
            "structured_results": self.structured_results,
            "draft_response": self.draft_response,
            "final_response": self.final_response,
            "citations": [c.to_dict() for c in self.citations],
            "guardrail_violations": self.guardrail_violations,
            "guardrail_warnings": self.guardrail_warnings,
            "requires_refusal": self.requires_refusal,
            "refusal_reason": self.refusal_reason,
            "cache_hit": self.cache_hit,
            "cache_similarity": self.cache_similarity,
            "translated_query": self.translated_query,
            "translated_response": self.translated_response,
            "processing_time_ms": self.processing_time_ms,
            "tokens_used": self.tokens_used,
            "model_used": self.model_used,
        }