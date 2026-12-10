"""
BIS Mitra - Product to Standards Recommendation Tool
"""
from typing import Dict, Any, List
from backend.structured_db.database import get_session, QcoRepository
from backend.vector_store.client import get_qdrant_client
from backend.vector_store.embeddings import get_dense_embedder
from backend.config import settings
from backend.observability.logging import get_logger
from qdrant_client import models

logger = get_logger(__name__)

# Vector names for named vectors in Qdrant
DENSE_VECTOR_NAME = "dense"
SPARSE_VECTOR_NAME = "sparse"


async def recommend_applicable_standards(
    product_description: str,
    persona: str,
    language: str = "en",
) -> Dict[str, Any]:
    """
    Map plain-language product description to applicable IS codes with QCO status.
    """
    try:
        async with get_session() as session:
            repo = QcoRepository(session)

            # Search QCO products by description
            qco_products = await repo.find_by_product_description(product_description, limit=10)

            # Also search by IS codes mentioned in query
            # Extract potential IS codes from query
            import re
            is_codes_in_query = re.findall(r'IS\s+\d{4,5}(?:\s*\(Part\s+\d+\))?', product_description, re.IGNORECASE)

            qco_by_is = []
            for is_code in is_codes_in_query:
                products = await repo.find_by_is_code(is_code.upper())
                qco_by_is.extend(products)

            # Combine and deduplicate
            all_qco = {q.id: q for q in qco_products}
            for q in qco_by_is:
                all_qco[q.id] = q

            # Get detailed standard info from vector DB for each IS code
            client = get_qdrant_client()
            embedder = get_dense_embedder()

            standards = []
            for qco in all_qco.values():
                for is_code in qco.applicable_is_codes:
                    # Search for standard details using named vector
                    query_vector = embedder.encode(f"{is_code} {qco.product_category}").tolist()
                    results = client.search(
                        collection_name=settings.qdrant_collection_standards,
                        query_vector=models.NamedVector(name=DENSE_VECTOR_NAME, vector=query_vector),
                        limit=2,
                        with_payload=True,
                    )

                    clause_summary = ""
                    title = is_code
                    if results:
                        payload = results[0].payload
                        title = payload.get("doc_title", is_code)
                        clause_summary = payload.get("text", "")[:300]

                    standards.append({
                        "is_code": is_code,
                        "title": title,
                        "scheme": qco.scheme.value.replace("_", "-").replace("SCHEME", "Scheme").replace("FMCS", "FMCS").replace("ECO_MARK", "Eco-Mark").replace("HALLMARKING", "Hallmarking"),
                        "mandatory": qco.mandatory,
                        "clause_summary": clause_summary,
                        "hsn_code": qco.hsn_code,
                        "product_category": qco.product_category,
                        "gazette_notification": qco.gazette_notification,
                        "effective_date": str(qco.effective_date) if qco.effective_date else None,
                    })

            # Deduplicate by IS code
            seen = set()
            unique_standards = []
            for s in standards:
                if s["is_code"] not in seen:
                    seen.add(s["is_code"])
                    unique_standards.append(s)

            # Build summary
            mandatory_count = sum(1 for s in unique_standards if s["mandatory"])
            schemes = list(set(s["scheme"] for s in unique_standards))

            summary = f"For '{product_description}', found {len(unique_standards)} applicable IS codes across {len(schemes)} scheme(s) ({', '.join(schemes)}). {mandatory_count} are mandatory under QCO."

            return {
                "summary": summary,
                "standards": unique_standards,
                "mandatory_count": mandatory_count,
                "schemes": schemes,
            }

    except Exception as e:
        logger.error("Recommend standards failed", error=str(e))
        return {
            "summary": "Unable to retrieve applicable standards at this time.",
            "standards": [],
            "error": str(e),
        }