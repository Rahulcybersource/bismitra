"""
BIS Mitra - Hybrid Search Tool for BIS Standards
Uses Qdrant Universal Query API: Prefetch (dense + sparse) + FusionQuery (RRF) + Cross-Encoder Reranker
"""
from typing import Dict, Any, List, Optional
from backend.config import settings
from backend.vector_store.client import (
    get_qdrant_client,
    hybrid_search,
    search_by_is_code,
    models,
)
from backend.vector_store.embeddings import (
    get_dense_embedder,
    get_sparse_embedder,
    get_reranker,
    rerank,
)
from backend.observability.logging import get_logger

logger = get_logger(__name__)


def _build_filter(
    is_codes: Optional[List[str]] = None,
    scheme: Optional[str] = None,
    category: Optional[str] = None,
) -> Optional[models.Filter]:
    """Build Qdrant filter for metadata filtering."""
    conditions = []

    if is_codes:
        conditions.append(
            models.FieldCondition(
                key="is_code",
                match=models.MatchAny(any=is_codes),
            )
        )

    if scheme:
        conditions.append(
            models.FieldCondition(
                key="scheme",
                match=models.MatchValue(value=scheme),
            )
        )

    if category:
        conditions.append(
            models.FieldCondition(
                key="category",
                match=models.MatchValue(value=category),
            )
        )

    if not conditions:
        return None

    return models.Filter(must=conditions)


async def search_bis_standards_hybrid(
    message: str,
    persona: str,
    language: str,
    intent: str = None,
    context: Dict[str, Any] = None,
    top_k: int = None,
) -> Dict[str, Any]:
    """
    Hybrid search using Qdrant Universal Query API:
    1. Prefetch: dense (sentence-transformers) + sparse (BM25) vectors
    2. Fusion: Reciprocal Rank Fusion (RRF)
    3. Rerank: Cross-Encoder (ms-marco-MiniLM-L-6-v2)
    """
    try:
        # Generate query embeddings
        dense_embedder = get_dense_embedder()
        sparse_embedder = get_sparse_embedder()

        dense_vector = dense_embedder.encode(message).tolist()
        sparse_vector = list(sparse_embedder.embed([message]))[0]

        # Convert sparse to Qdrant format
        from qdrant_client import models
        sparse_qdrant = models.SparseVector(
            indices=sparse_vector.indices.tolist(),
            values=sparse_vector.values.tolist(),
        )

        # Build optional filter based on context
        filter_cond = None
        if context:
            is_codes = context.get("is_codes")
            scheme = context.get("scheme")
            category = context.get("category")
            filter_cond = _build_filter(is_codes, scheme, category)

        # Execute hybrid search (score_threshold applied at Qdrant level)
        results = await hybrid_search(
            query_text=message,
            dense_vector=dense_vector,
            sparse_vector=sparse_qdrant,
            limit=top_k or settings.top_k_hybrid,
            filter_conditions=filter_cond,
            score_threshold=settings.retrieval_confidence_threshold,
        )

        # Rerank with cross-encoder (use only for reordering, keep original scores)
        if results:
            documents = [r.payload.get("text", "") for r in results]
            reranked = rerank(message, documents, top_k=settings.rerank_top_k)

            # Reorder results by rerank scores but keep original scores
            reranked_results = []
            for idx, _ in reranked:
                if idx < len(results):
                    r = results[idx]
                    # Keep original hybrid search score, only reorder
                    reranked_results.append(r)

            results = reranked_results

        # Format citations - use original hybrid search scores (already filtered by threshold)
        citations = []
        for i, result in enumerate(results):
            payload = result.payload
            citations.append({
                "doc_title": payload.get("doc_title", "Unknown"),
                "is_code": payload.get("is_code", "Unknown"),
                "clause_no": payload.get("clause_no", "N/A"),
                "page_no": payload.get("page_no", 0),
                "source_url": payload.get("source_url", ""),
                "snippet": payload.get("text", "")[:500],
                "score": result.score,
                "scheme": payload.get("scheme"),
                "metadata": {
                    "category": payload.get("category"),
                    "year": payload.get("year"),
                },
            })

        logger.info("Hybrid search completed",
                   query=message[:50],
                   results=len(results),
                   citations=len(citations))

        return {
            "response": f"Found {len(citations)} relevant standard sections.",
            "citations": citations,
            "raw_results": len(results),
            "results": results,  # Include raw ScoredPoint objects for template fallback
        }

    except Exception as e:
        logger.error("Hybrid search failed", error=str(e), exc_info=True)
        return {
            "response": "Search encountered an error. Please try again.",
            "citations": [],
            "error": str(e),
        }


async def search_by_exact_is_codes(is_codes: List[str]) -> Dict[str, Any]:
    """Exact match search for specific IS codes using BM25 sparse vectors."""
    try:
        results = search_by_is_code(is_codes, limit=20)

        citations = []
        for result in results:
            payload = result.payload
            citations.append({
                "doc_title": payload.get("doc_title", "Unknown"),
                "is_code": payload.get("is_code", "Unknown"),
                "clause_no": payload.get("clause_no", "N/A"),
                "page_no": payload.get("page_no", 0),
                "source_url": payload.get("source_url", ""),
                "snippet": payload.get("text", "")[:500],
                "score": result.score,
                "scheme": payload.get("scheme"),
                "metadata": {
                    "category": payload.get("category"),
                    "year": payload.get("year"),
                },
            })

        return {
            "response": f"Found {len(citations)} exact matches for IS codes: {', '.join(is_codes)}",
            "citations": citations,
            "raw_results": len(results),
        }

    except Exception as e:
        logger.error("Exact IS code search failed", error=str(e))
        return {
            "response": "Exact search encountered an error.",
            "citations": [],
            "error": str(e),
        }