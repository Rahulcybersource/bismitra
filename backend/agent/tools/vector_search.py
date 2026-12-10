"""
BIS Mitra - Vector Search Tool
Hybrid search using Qdrant (dense + sparse BM25 + cross-encoder reranker)
"""
import asyncio
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from backend.config import settings
from backend.vector_store.client import QdrantHybridClient
from backend.vector_store.embeddings import EmbeddingManager


@dataclass
class SearchResult:
    """Represents a search result with citation metadata."""
    content: str
    score: float
    is_code: str
    doc_title: str
    clause_no: Optional[str] = None
    page_no: Optional[int] = None
    scheme: Optional[str] = None
    source_url: Optional[str] = None


class VectorSearchTool:
    """Hybrid vector search for BIS standards using Qdrant."""

    def __init__(self):
        self.client: Optional[QdrantHybridClient] = None
        self.embedding_manager: Optional[EmbeddingManager] = None
        self._initialized = False

    async def initialize(self):
        """Initialize the search tool."""
        if self._initialized:
            return

        self.client = QdrantHybridClient(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key,
            collection_name=settings.qdrant_collection_standards,
            dense_vector_name="dense",
            sparse_vector_name="sparse",
        )

        self.embedding_manager = EmbeddingManager(
            dense_model_name=settings.embedding_model,
            sparse_model_name="Qdrant/bm25",
            reranker_model_name=settings.reranker_model,
        )

        await self.client.connect()
        await self.embedding_manager.initialize()
        self._initialized = True

    async def search(
        self,
        query: str,
        top_k: int = 5,
        is_code_filter: Optional[str] = None,
        scheme_filter: Optional[str] = None,
    ) -> List[SearchResult]:
        """
        Perform hybrid search for BIS standards.

        Args:
            query: Search query (natural language or IS code)
            top_k: Number of results to return
            is_code_filter: Optional IS code to filter by (e.g., "IS 13252")
            scheme_filter: Optional scheme to filter by (e.g., "SCHEME_I", "SCHEME_II")

        Returns:
            List of SearchResult objects with citation metadata
        """
        if not self._initialized:
            await self.initialize()

        # Build filter conditions
        filter_conditions = {}
        if is_code_filter:
            filter_conditions["is_code"] = is_code_filter
        if scheme_filter:
            filter_conditions["scheme"] = scheme_filter

        # Perform hybrid search
        results = await self.client.hybrid_search(
            query=query,
            top_k=top_k,
            filter_conditions=filter_conditions,
            embedding_manager=self.embedding_manager,
        )

        # Convert to SearchResult objects
        search_results = []
        for result in results:
            payload = result.payload
            search_results.append(SearchResult(
                content=payload.get("content") or payload.get("text", ""),
                score=result.score,
                is_code=payload.get("is_code", ""),
                doc_title=payload.get("doc_title", ""),
                clause_no=payload.get("clause_no"),
                page_no=payload.get("page_no"),
                scheme=payload.get("scheme"),
                source_url=payload.get("source_url"),
            ))

        return search_results

    async def close(self):
        """Close connections."""
        if self.client:
            await self.client.close()


# Global instance
_vector_search_tool: Optional[VectorSearchTool] = None


async def get_vector_search_tool() -> VectorSearchTool:
    """Get or create the global vector search tool instance."""
    global _vector_search_tool
    if _vector_search_tool is None:
        _vector_search_tool = VectorSearchTool()
        await _vector_search_tool.initialize()
    return _vector_search_tool


async def search_bis_standards_hybrid(
    query: str,
    top_k: int = 5,
    is_code: Optional[str] = None,
    scheme: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Tool: Search BIS standards using hybrid vector search.

    Args:
        query: Natural language query or IS code (e.g., "safety requirements for LED lamps", "IS 16102")
        top_k: Number of results to return (default: 5)
        is_code: Optional IS code filter (e.g., "IS 13252")
        scheme: Optional scheme filter (e.g., "SCHEME_I", "SCHEME_II")

    Returns:
        List of results with citations: [{content, score, is_code, doc_title, clause_no, page_no, scheme, source_url}]
    """
    tool = await get_vector_search_tool()
    results = await tool.search(query, top_k, is_code, scheme)

    return [
        {
            "content": r.content,
            "score": r.score,
            "is_code": r.is_code,
            "doc_title": r.doc_title,
            "clause_no": r.clause_no,
            "page_no": r.page_no,
            "scheme": r.scheme,
            "source_url": r.source_url,
        }
        for r in results
    ]