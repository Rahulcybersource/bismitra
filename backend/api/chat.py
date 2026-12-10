"""
BIS Mitra - Chat API with Streaming
"""
import json
import uuid
from typing import AsyncGenerator
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.agent.graph import run_agent, get_agent_graph
from backend.agent.state import AgentState
from backend.observability.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)


class ChatMessage(BaseModel):
    role: str = Field(..., pattern="^(user|assistant|system)$")
    content: str
    citations: list = []
    tool_calls: list = []


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=5000)
    persona: str = Field(..., pattern="^(msme|consumer|student)$")
    language: str = Field(..., pattern="^(en|hi|ta|bn|mr)$")
    session_id: str = None
    bypass_cache: bool = False


class ChatResponse(BaseModel):
    response: str
    citations: list = []
    tool_calls: list = []
    language: str


def format_sse(data: dict) -> str:
    """Format data as Server-Sent Event."""
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    """Non-streaming chat endpoint."""
    try:
        session_id = request.session_id or str(uuid.uuid4())
        result = await run_agent(
            query=request.query,
            persona=request.persona,
            language=request.language,
            session_id=session_id,
            bypass_cache=request.bypass_cache,
        )

        return ChatResponse(
            response=result.final_response or result.draft_response or "",
            citations=[c.to_dict() if hasattr(c, 'to_dict') else c for c in result.citations],
            tool_calls=[tc.to_dict() if hasattr(tc, 'to_dict') else tc.__dict__ for tc in result.tool_calls],
            language=request.language,
        )
    except Exception as e:
        logger.error("Chat endpoint error", error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to process chat request")


@router.post("/chat/stream")
async def chat_stream_endpoint(request: ChatRequest):
    """Streaming chat endpoint using Server-Sent Events."""
    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            graph = get_agent_graph()

            initial_state = AgentState(
                query=request.query,
                persona=request.persona,
                language=request.language,
                session_id=request.session_id or str(uuid.uuid4()),
                bypass_cache=request.bypass_cache,
            )

            # Stream the agent execution
            config = {"configurable": {"thread_id": initial_state.session_id}}
            async for chunk in graph.astream(initial_state, config=config, stream_mode="updates"):
                # chunk is a dict with node name as key
                for node_name, node_output in chunk.items():
                    if node_output:
                        text_out = node_output.get("final_response") or node_output.get("draft_response")
                        if text_out:
                            raw_citations = node_output.get("citations", [])
                            raw_tools = node_output.get("tool_calls", [])
                            yield format_sse({
                                "response": text_out,
                                "citations": [c.to_dict() if hasattr(c, "to_dict") else c for c in raw_citations],
                                "tool_calls": [tc.to_dict() if hasattr(tc, "to_dict") else tc.__dict__ for tc in raw_tools],
                            })

            # Get final state
            final_state = await graph.aget_state(config)
            final_values = final_state.values if final_state else {}
            raw_citations = final_values.get("citations", [])
            raw_tools = final_values.get("tool_calls", [])

            # Send final response
            yield format_sse({
                "response": final_values.get("final_response") or final_values.get("draft_response") or "",
                "citations": [c.to_dict() if hasattr(c, "to_dict") else c for c in raw_citations],
                "tool_calls": [tc.to_dict() if hasattr(tc, "to_dict") else tc.__dict__ for tc in raw_tools],
                "done": True,
            })

        except Exception as e:
            logger.error("Chat stream error", error=str(e), exc_info=True)
            yield format_sse({
                "error": "Failed to process chat request",
                "done": True,
            })

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )