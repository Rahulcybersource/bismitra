"""
BIS Mitra - Embedding Models: Dense (sentence-transformers) + Sparse (fastembed BM25) + Cross-Encoder Reranker
"""
from typing import List, Optional
try:
    from sentence_transformers import SentenceTransformer, CrossEncoder
    _HAS_SENTENCE_TRANSFORMERS = True
except ImportError:
    SentenceTransformer = None
    CrossEncoder = None
    _HAS_SENTENCE_TRANSFORMERS = False
from fastembed import SparseTextEmbedding
from qdrant_client import models
import numpy as np
from backend.config import settings
from backend.observability.logging import get_logger

logger = get_logger(__name__)

_dense_embedder: Optional[SentenceTransformer] = None
_sparse_embedder: Optional[SparseTextEmbedding] = None
_reranker: Optional[CrossEncoder] = None


def get_dense_embedder() -> SentenceTransformer:
    """Get or create dense embedding model (sentence-transformers)."""
    global _dense_embedder
    if _dense_embedder is None:
        logger.info("Loading dense embedding model", model=settings.embedding_model)
        _dense_embedder = SentenceTransformer(settings.embedding_model)
        actual_dim = _dense_embedder.get_sentence_embedding_dimension()
        logger.info("Dense embedding model loaded", dim=actual_dim)
        if actual_dim != settings.embedding_dim:
            logger.warning(
                "Embedding dimension mismatch",
                expected=settings.embedding_dim,
                actual=actual_dim,
            )
    return _dense_embedder


def get_sparse_embedder() -> SparseTextEmbedding:
    """Get or create sparse embedding model (fastembed BM25)."""
    global _sparse_embedder
    if _sparse_embedder is None:
        logger.info("Loading sparse embedding model", model="Qdrant/bm25")
        _sparse_embedder = SparseTextEmbedding(model_name="Qdrant/bm25")
        logger.info("Sparse embedding model (BM25) loaded")
    return _sparse_embedder


def get_reranker() -> CrossEncoder:
    """Get or create cross-encoder reranker."""
    global _reranker
    if _reranker is None:
        logger.info("Loading reranker model", model=settings.reranker_model)
        _reranker = CrossEncoder(settings.reranker_model)
        logger.info("Reranker model loaded")
    return _reranker


def embed_dense(texts: List[str]) -> List[List[float]]:
    """Generate dense embeddings for a list of texts."""
    embedder = get_dense_embedder()
    vectors = embedder.encode(texts, show_progress_bar=False, convert_to_numpy=True)
    return vectors.tolist()


def embed_dense_single(text: str) -> List[float]:
    """Generate dense embedding for a single text."""
    return embed_dense([text])[0]


def embed_sparse(texts: List[str]) -> List[models.SparseVector]:
    """Generate sparse (BM25) embeddings for a list of texts."""
    embedder = get_sparse_embedder()
    sparse_vectors = list(embedder.embed(texts))
    # Convert to Qdrant SparseVector format
    return [models.SparseVector(indices=v.indices.tolist(), values=v.values.tolist()) for v in sparse_vectors]


def embed_sparse_single(text: str) -> models.SparseVector:
    """Generate sparse embedding for a single text."""
    embedder = get_sparse_embedder()
    sparse_vec = list(embedder.embed([text]))[0]
    return models.SparseVector(indices=sparse_vec.indices.tolist(), values=sparse_vec.values.tolist())


def rerank(query: str, documents: List[str], top_k: int = None) -> List[tuple]:
    """
    Rerank documents using cross-encoder.
    Returns list of (index, score) sorted by score descending.
    """
    if top_k is None:
        top_k = settings.rerank_top_k

    if not documents:
        return []

    reranker = get_reranker()
    pairs = [(query, doc) for doc in documents]
    scores = reranker.predict(pairs, show_progress_bar=False)

    # Get top-k indices sorted by score
    indexed_scores = list(enumerate(scores))
    indexed_scores.sort(key=lambda x: x[1], reverse=True)

    return indexed_scores[:top_k]


class EmbeddingManager:
    """Manager for all embedding models."""

    def __init__(
        self,
        dense_model_name: str = None,
        sparse_model_name: str = "Qdrant/bm25",
        reranker_model_name: str = None,
    ):
        self.dense_model_name = dense_model_name or settings.embedding_model
        self.sparse_model_name = sparse_model_name
        self.reranker_model_name = reranker_model_name or settings.reranker_model
        self._initialized = False

    async def initialize(self):
        """Initialize all models."""
        # Pre-load models
        get_dense_embedder()
        get_sparse_embedder()
        get_reranker()
        self._initialized = True

    async def get_dense_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate dense embeddings."""
        return embed_dense(texts)

    async def get_sparse_embeddings(self, texts: List[str]) -> List[models.SparseVector]:
        """Generate sparse embeddings."""
        return embed_sparse(texts)

    async def rerank(self, query: str, documents: List[str], top_k: int = None) -> List[tuple]:
        """Rerank documents."""
        return rerank(query, documents, top_k)

    def close(self):
        """Close models."""
        close_models()


def close_models():
    """Clear model references to free memory."""
    global _dense_embedder, _sparse_embedder, _reranker
    _dense_embedder = None
    _sparse_embedder = None
    _reranker = None
    import gc
    gc.collect()