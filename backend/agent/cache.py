"""
BIS Mitra - Semantic Cache Module
Qdrant/Redis-based semantic caching with similarity threshold >= 0.94
"""
import asyncio
import hashlib
import json
import time
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, asdict

import redis.asyncio as redis
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
    Filter,
    FieldCondition,
    MatchValue,
    SearchRequest,
)

from backend.config import settings
from backend.vector_store.embeddings import EmbeddingManager


@dataclass
class CacheEntry:
    """Semantic cache entry."""
    query: str
    query_embedding: List[float]
    response: str
    citations: List[Dict[str, Any]]
    tool_calls: List[Dict[str, Any]]
    persona: str
    language: str
    timestamp: float
    ttl: int


class SemanticCache:
    """
    Semantic cache using Qdrant for vector similarity search
    and Redis for fast exact-match lookups.
    """

    def __init__(
        self,
        similarity_threshold: float = 0.94,
        ttl_seconds: int = 86400,
        redis_url: str = "redis://localhost:6379/0",
        qdrant_url: str = "http://localhost:6333",
        qdrant_api_key: Optional[str] = None,
        collection_name: str = "bis_cache",
    ):
        self.similarity_threshold = similarity_threshold
        self.ttl_seconds = ttl_seconds
        self.collection_name = collection_name

        self._redis: Optional[redis.Redis] = None
        self._qdrant: Optional[AsyncQdrantClient] = None
        self._embedding_manager: Optional[EmbeddingManager] = None
        self._initialized = False

    async def initialize(self):
        """Initialize cache connections."""
        if self._initialized:
            return

        # Initialize Redis
        self._redis = redis.from_url(settings.redis_url, decode_responses=True)
        await self._redis.ping()

        # Initialize Qdrant
        self._qdrant = AsyncQdrantClient(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key,
        )

        # Initialize embedding manager
        self._embedding_manager = EmbeddingManager(
            dense_model_name=settings.embedding_model,
            sparse_model_name="Qdrant/bm25",
            reranker_model_name=settings.reranker_model,
        )
        await self._embedding_manager.initialize()

        # Ensure collection exists
        await self._ensure_collection()

        self._initialized = True

    async def _ensure_collection(self):
        """Create cache collection if it doesn't exist."""
        try:
            collections = await self._qdrant.get_collections()
            names = [c.name for c in collections.collections]

            if self.collection_name not in names:
                await self._qdrant.create_collection(
                    collection_name=self.collection_name,
                    vectors_config={
                        "dense": VectorParams(
                            size=settings.embedding_dim,
                            distance=Distance.COSINE,
                        ),
                    },
                    # No sparse vectors for cache - use dense only for speed
                )
                # Create payload index for persona and language filtering
                await self._qdrant.create_payload_index(
                    collection_name=self.collection_name,
                    field_name="persona",
                    field_schema="keyword",
                )
                await self._qdrant.create_payload_index(
                    collection_name=self.collection_name,
                    field_name="language",
                    field_schema="keyword",
                )
        except Exception as e:
            # Collection might already exist
            pass

    def _generate_query_hash(self, query: str, persona: str, language: str) -> str:
        """Generate deterministic hash for exact-match lookup."""
        content = f"{query}|{persona}|{language}"
        return hashlib.sha256(content.encode()).hexdigest()[:32]

    async def get(self, query: str, persona: str = "msme", language: str = "en") -> Optional[Dict[str, Any]]:
        """
        Get cached response for query.

        Returns cached response if similarity >= threshold, else None.
        """
        if not self._initialized:
            await self.initialize()

        # Try exact match in Redis first (fastest)
        query_hash = self._generate_query_hash(query, persona, language)
        cached = await self._redis.get(f"cache:{query_hash}")
        if cached:
            entry = json.loads(cached)
            entry["cache_hit"] = True
            entry["hit_type"] = "exact"
            return entry

        # Try semantic match in Qdrant
        try:
            # Generate embedding for query
            embeddings = await self._embedding_manager.get_dense_embeddings([query])
            if not embeddings:
                return None
            query_embedding = embeddings[0]

            # Search for similar queries
            search_result = await self._qdrant.search(
                collection_name=self.collection_name,
                query_vector=("dense", query_embedding),
                query_filter=Filter(
                    must=[
                        FieldCondition(key="persona", match=MatchValue(value=persona)),
                        FieldCondition(key="language", match=MatchValue(value=language)),
                    ]
                ),
                limit=3,
                score_threshold=self.similarity_threshold,
                with_payload=True,
            )

            if search_result:
                best_match = search_result[0]
                if best_match.score >= self.similarity_threshold:
                    payload = best_match.payload
                    payload["cache_hit"] = True
                    payload["hit_type"] = "semantic"
                    payload["similarity_score"] = best_match.score

                    # Update Redis for faster future lookups
                    await self._redis.setex(
                        f"cache:{query_hash}",
                        self.ttl_seconds,
                        json.dumps(payload),
                    )

                    return payload

        except Exception:
            # Fallback: try Redis scan for similar keys (less accurate but fast)
            pass

        return None

    async def set(
        self,
        query: str,
        response: str,
        citations: List[Dict[str, Any]],
        tool_calls: List[Dict[str, Any]],
        persona: str = "msme",
        language: str = "en",
        query_embedding: Optional[List[float]] = None,
    ):
        """Store response in cache."""
        if not self._initialized:
            await self.initialize()

        # Generate embedding if not provided
        if query_embedding is None:
            embeddings = await self._embedding_manager.get_dense_embeddings([query])
            query_embedding = embeddings[0] if embeddings else [0.0] * settings.embedding_dim

        # Create cache entry
        entry = CacheEntry(
            query=query,
            query_embedding=query_embedding,
            response=response,
            citations=citations,
            tool_calls=tool_calls,
            persona=persona,
            language=language,
            timestamp=time.time(),
            ttl=self.ttl_seconds,
        )

        entry_dict = asdict(entry)

        # Store in Redis (exact match)
        query_hash = self._generate_query_hash(query, persona, language)
        await self._redis.setex(
            f"cache:{query_hash}",
            self.ttl_seconds,
            json.dumps(entry_dict),
        )

        # Store in Qdrant (semantic match)
        try:
            point = PointStruct(
                id=query_hash,  # Use hash as ID
                vector={"dense": query_embedding},
                payload=entry_dict,
            )
            await self._qdrant.upsert(
                collection_name=self.collection_name,
                points=[point],
            )
        except Exception:
            # Qdrant upsert failed, but Redis has it
            pass

    async def invalidate(self, query: str, persona: str = "msme", language: str = "en"):
        """Invalidate cache entry."""
        if not self._initialized:
            await self.initialize()

        query_hash = self._generate_query_hash(query, persona, language)

        # Remove from Redis
        await self._redis.delete(f"cache:{query_hash}")

        # Remove from Qdrant
        try:
            await self._qdrant.delete(
                collection_name=self.collection_name,
                points_selector=[query_hash],
            )
        except Exception:
            pass

    async def clear(self):
        """Clear all cache entries."""
        if not self._initialized:
            await self.initialize()

        # Clear Redis
        keys = await self._redis.keys("cache:*")
        if keys:
            await self._redis.delete(*keys)

        # Clear Qdrant collection
        try:
            await self._qdrant.delete_collection(self.collection_name)
            await self._ensure_collection()
        except Exception:
            pass

    async def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        if not self._initialized:
            await self.initialize()

        redis_keys = await self._redis.keys("cache:*")
        qdrant_info = await self._qdrant.get_collection(self.collection_name)

        return {
            "redis_entries": len(redis_keys),
            "qdrant_vectors": qdrant_info.vectors_count,
            "similarity_threshold": self.similarity_threshold,
            "ttl_seconds": self.ttl_seconds,
        }

    async def close(self):
        """Close connections."""
        if self._redis:
            await self._redis.close()
        if self._qdrant:
            await self._qdrant.close()


# Global cache instance
_semantic_cache: Optional[SemanticCache] = None


async def get_semantic_cache() -> SemanticCache:
    """Get or create global semantic cache instance."""
    global _semantic_cache
    if _semantic_cache is None:
        _semantic_cache = SemanticCache(
            similarity_threshold=settings.cache_similarity_threshold,
            ttl_seconds=settings.cache_ttl_seconds,
        )
        await _semantic_cache.initialize()
    return _semantic_cache