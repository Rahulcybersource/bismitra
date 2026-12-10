"""
BIS Mitra - Qdrant Vector Database Client with Hybrid Search
Uses named dense vectors + sparse BM25 vectors with Universal Query API
"""
from typing import List, Dict, Any, Optional
from qdrant_client import QdrantClient, models
from qdrant_client.models import (
    Distance,
    VectorParams,
    SparseVectorParams,
    SparseIndexParams,
    Modifier,
    Prefetch,
    FusionQuery,
    Fusion,
    Filter,
    FieldCondition,
    MatchValue,
    MatchAny,
)
from backend.config import settings
from backend.observability.logging import get_logger
from backend.vector_store.embeddings import EmbeddingManager

logger = get_logger(__name__)

_qdrant_client: Optional[QdrantClient] = None

# Vector names
DENSE_VECTOR_NAME = "dense"
SPARSE_VECTOR_NAME = "sparse"


def get_qdrant_client() -> QdrantClient:
    """Get or create Qdrant client singleton."""
    global _qdrant_client
    if _qdrant_client is None:
        _qdrant_client = QdrantClient(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key,
            timeout=30,
            prefer_grpc=False,
        )
        logger.info("Qdrant client initialized", url=settings.qdrant_url)
    return _qdrant_client


def close_qdrant_client():
    """Close Qdrant client."""
    global _qdrant_client
    if _qdrant_client:
        _qdrant_client.close()
        _qdrant_client = None
        logger.info("Qdrant client closed")


def init_collections(force_recreate: bool = False) -> bool:
    """
    Initialize Qdrant collections with hybrid search support.
    Creates collections with named dense + sparse vectors.
    """
    client = get_qdrant_client()

    # Collection configurations
    collections_config = {
        settings.qdrant_collection_standards: {
            "description": "BIS Standards with hybrid search",
            "vectors_config": {
                DENSE_VECTOR_NAME: VectorParams(
                    size=settings.embedding_dim,
                    distance=Distance.COSINE,
                ),
            },
            "sparse_vectors_config": {
                SPARSE_VECTOR_NAME: SparseVectorParams(
                    index=SparseIndexParams(
                        on_disk=False,
                        full_scan_threshold=10000,
                    ),
                    modifier=Modifier.IDF,  # Critical for exact code matching
                ),
            },
        },
        settings.qdrant_collection_cache: {
            "description": "Semantic cache for frequent queries",
            "vectors_config": {
                DENSE_VECTOR_NAME: VectorParams(
                    size=settings.embedding_dim,
                    distance=Distance.COSINE,
                ),
            },
            "sparse_vectors_config": {
                SPARSE_VECTOR_NAME: SparseVectorParams(
                    index=SparseIndexParams(on_disk=False),
                    modifier=Modifier.IDF,
                ),
            },
        },
    }

    for collection_name, config in collections_config.items():
        try:
            if force_recreate:
                client.delete_collection(collection_name)
                logger.info("Deleted existing collection", collection=collection_name)
        except Exception:
            pass  # Collection doesn't exist

        try:
            client.get_collection(collection_name)
            logger.info("Collection exists", collection=collection_name)
        except Exception:
            client.create_collection(
                collection_name=collection_name,
                vectors_config=config["vectors_config"],
                sparse_vectors_config=config["sparse_vectors_config"],
            )
            logger.info("Created collection", collection=collection_name, config=config)

    return True


def get_local_qdrant_client() -> QdrantClient:
    """
    Get Qdrant client for local on-disk storage (fallback when Docker unavailable).
    """
    return QdrantClient(
        path="./qdrant_data",
        timeout=30,
    )


def init_local_collections(force_recreate: bool = False) -> bool:
    """Initialize collections using local Qdrant storage."""
    client = get_local_qdrant_client()
    return init_collections(force_recreate=force_recreate)


# ===========================================
# Hybrid Search Functions
# ===========================================

async def hybrid_search(
    query_text: str,
    dense_vector: List[float],
    sparse_vector: models.SparseVector,
    collection_name: str = None,
    limit: int = None,
    filter_conditions: Optional[Filter] = None,
    score_threshold: float = None,
) -> List[models.ScoredPoint]:
    """
    Perform hybrid search using Qdrant's Universal Query API.
    Uses prefetch (dense + sparse) + FusionQuery with RRF.
    """
    if collection_name is None:
        collection_name = settings.qdrant_collection_standards
    if limit is None:
        limit = settings.top_k_hybrid
    if score_threshold is None:
        score_threshold = settings.retrieval_confidence_threshold

    client = get_qdrant_client()

    # Build prefetch queries for dense and sparse
    prefetches = [
        Prefetch(
            query=dense_vector,
            using=DENSE_VECTOR_NAME,
            limit=settings.top_k_dense,
            filter=filter_conditions,
        ),
        Prefetch(
            query=sparse_vector,
            using=SPARSE_VECTOR_NAME,
            limit=settings.top_k_sparse,
            filter=filter_conditions,
        ),
    ]

    # Execute hybrid search with Reciprocal Rank Fusion
    try:
        results = client.query_points(
            collection_name=collection_name,
            prefetch=prefetches,
            query=FusionQuery(fusion=Fusion.RRF),
            limit=limit,
            with_payload=True,
            with_vectors=False,
            score_threshold=score_threshold,
        )
        return results.points
    except Exception as e:
        logger.error("Hybrid search failed", error=str(e), collection=collection_name)
        # Fallback to dense-only search
        return dense_search_fallback(query_text, dense_vector, collection_name, limit, filter_conditions, score_threshold)


def dense_search_fallback(
    query_text: str,
    dense_vector: List[float],
    collection_name: str,
    limit: int,
    filter_conditions: Optional[Filter],
    score_threshold: float,
) -> List[models.ScoredPoint]:
    """Fallback to dense vector search only."""
    client = get_qdrant_client()
    try:
        results = client.search(
            collection_name=collection_name,
            query_vector=(DENSE_VECTOR_NAME, dense_vector),
            limit=limit,
            query_filter=filter_conditions,
            score_threshold=score_threshold,
            with_payload=True,
            with_vectors=False,
        )
        return results
    except Exception as e:
        logger.error("Dense fallback search failed", error=str(e))
        return []


def sparse_search_only(
    query_text: str,
    sparse_vector: models.SparseVector,
    collection_name: str,
    limit: int,
    filter_conditions: Optional[Filter],
    score_threshold: float,
) -> List[models.ScoredPoint]:
    """Sparse vector search only (BM25)."""
    client = get_qdrant_client()
    try:
        results = client.search(
            collection_name=collection_name,
            query_vector=models.NamedSparseVector(name=SPARSE_VECTOR_NAME, vector=sparse_vector),
            limit=limit,
            query_filter=filter_conditions,
            score_threshold=score_threshold,
            with_payload=True,
            with_vectors=False,
        )
        return results
    except Exception as e:
        logger.error("Sparse search failed", error=str(e))
        return []


def search_by_is_code(
    is_codes: List[str],
    collection_name: str = None,
    limit: int = 50,
) -> List[models.ScoredPoint]:
    """Exact match search for IS codes using sparse vector (BM25)."""
    if collection_name is None:
        collection_name = settings.qdrant_collection_standards

    client = get_qdrant_client()

    # Build filter for exact IS code matches
    filter_cond = Filter(
        should=[
            FieldCondition(key="is_code", match=MatchValue(value=code))
            for code in is_codes
        ]
    )

    # Use a dummy sparse vector - the filter will do the work
    # We still need a vector for the API
    from fastembed import SparseTextEmbedding
    sparse_embedder = SparseTextEmbedding(model_name="Qdrant/bm25")
    sparse_vec = list(sparse_embedder.embed([" ".join(is_codes)]))[0]

    try:
        sparse_qdrant = models.SparseVector(
            indices=sparse_vec.indices.tolist(),
            values=sparse_vec.values.tolist(),
        )
        results = client.search(
            collection_name=collection_name,
            query_vector=models.NamedSparseVector(name=SPARSE_VECTOR_NAME, vector=sparse_qdrant),
            query_filter=filter_cond,
            limit=limit,
            with_payload=True,
            with_vectors=False,
        )
        return results
    except Exception as e:
        logger.error("IS code search failed", error=str(e))
        return []


def upsert_points(
    collection_name: str,
    points: List[models.PointStruct],
    batch_size: int = 100,
) -> bool:
    """Upsert points in batches."""
    client = get_qdrant_client()
    try:
        for i in range(0, len(points), batch_size):
            batch = points[i:i + batch_size]
            client.upsert(collection_name=collection_name, points=batch, wait=True)
        return True
    except Exception as e:
        logger.error("Upsert failed", error=str(e), collection=collection_name)
        return False


def delete_points(collection_name: str, point_ids: List[str]) -> bool:
    """Delete points by IDs."""
    client = get_qdrant_client()
    try:
        client.delete(
            collection_name=collection_name,
            points_selector=models.PointIdsList(points=point_ids),
            wait=True,
        )
        return True
    except Exception as e:
        logger.error("Delete failed", error=str(e), collection=collection_name)
        return False


def get_collection_info(collection_name: str) -> Dict[str, Any]:
    """Get collection statistics."""
    client = get_qdrant_client()
    try:
        info = client.get_collection(collection_name)
        return {
            "name": collection_name,
            "vectors_count": info.vectors_count,
            "points_count": info.points_count,
            "status": info.status,
            "config": info.config.dict() if info.config else {},
        }
    except Exception as e:
        logger.error("Get collection info failed", error=str(e), collection=collection_name)
        return {}


# ===========================================
# QdrantHybridClient Class (for vector_search.py compatibility)
# ===========================================

class QdrantHybridClient:
    """Hybrid search client wrapping Qdrant operations for vector_search.py compatibility."""

    def __init__(
        self,
        url: str,
        api_key: Optional[str],
        collection_name: str,
        dense_vector_name: str = "dense",
        sparse_vector_name: str = "sparse",
    ):
        self.url = url
        self.api_key = api_key
        self.collection_name = collection_name
        self.dense_vector_name = dense_vector_name
        self.sparse_vector_name = sparse_vector_name
        self._client: Optional[QdrantClient] = None
        self._connected = False

    async def connect(self):
        """Initialize the Qdrant client connection."""
        if self._connected:
            return
        self._client = QdrantClient(
            url=self.url,
            api_key=self.api_key,
            timeout=30,
            prefer_grpc=False,
        )
        self._connected = True
        logger.info("QdrantHybridClient connected", url=self.url, collection=self.collection_name)

    async def close(self):
        """Close the Qdrant client connection."""
        if self._client:
            self._client.close()
            self._client = None
            self._connected = False

    async def hybrid_search(
        self,
        query: str,
        top_k: int = None,
        filter_conditions: Optional[Dict] = None,
        embedding_manager: Optional[EmbeddingManager] = None,
    ) -> List[models.ScoredPoint]:
        """
        Perform hybrid search using Qdrant's Universal Query API.

        Args:
            query: Search query text
            top_k: Number of results to return
            filter_conditions: Optional dict with 'is_code' or 'scheme' filters
            embedding_manager: EmbeddingManager instance for generating vectors
        """
        if not self._connected:
            await self.connect()

        if embedding_manager is None:
            from backend.vector_store.embeddings import EmbeddingManager
            embedding_manager = EmbeddingManager()
            await embedding_manager.initialize()

        # Generate embeddings
        dense_vector = await embedding_manager.get_dense_embeddings([query])
        sparse_vector = await embedding_manager.get_sparse_embeddings([query])

        # Build Qdrant filter
        qdrant_filter = None
        if filter_conditions:
            from qdrant_client.models import Filter, FieldCondition, MatchValue
            must_conditions = []
            if filter_conditions.get("is_code"):
                must_conditions.append(FieldCondition(key="is_code", match=MatchValue(value=filter_conditions["is_code"])))
            if filter_conditions.get("scheme"):
                must_conditions.append(FieldCondition(key="scheme", match=MatchValue(value=filter_conditions["scheme"])))
            if must_conditions:
                qdrant_filter = Filter(must=must_conditions)

        # Build prefetch queries for dense and sparse
        from qdrant_client.models import Prefetch, FusionQuery, Fusion
        prefetches = [
            Prefetch(
                query=dense_vector[0],
                using=self.dense_vector_name,
                limit=settings.top_k_dense,
                filter=qdrant_filter,
            ),
            Prefetch(
                query=sparse_vector[0],
                using=self.sparse_vector_name,
                limit=settings.top_k_sparse,
                filter=qdrant_filter,
            ),
        ]

        # Execute hybrid search with Reciprocal Rank Fusion
        try:
            results = self._client.query_points(
                collection_name=self.collection_name,
                prefetch=prefetches,
                query=FusionQuery(fusion=Fusion.RRF),
                limit=top_k or settings.top_k_hybrid,
                with_payload=True,
                with_vectors=False,
                score_threshold=settings.retrieval_confidence_threshold,
            )
            return results.points
        except Exception as e:
            logger.error("Hybrid search failed", error=str(e), collection=self.collection_name)
            # Fallback to dense-only search
            results = self._client.search(
                collection_name=self.collection_name,
                query_vector=(self.dense_vector_name, dense_vector[0]),
                limit=top_k or settings.top_k_hybrid,
                query_filter=qdrant_filter,
                score_threshold=settings.retrieval_confidence_threshold,
                with_payload=True,
                with_vectors=False,
            )
            return results