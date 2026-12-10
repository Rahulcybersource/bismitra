"""
BIS Mitra - Document Ingestion Pipeline
Clause-aware PDF parsing with metadata preservation
Supports hybrid search with dense (sentence-transformers) + sparse (BM25) vectors
"""
import json
import re
import uuid
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass

from backend.config import settings
from backend.vector_store.client import (
    get_qdrant_client,
    init_collections,
    upsert_points,
    models,
)
from backend.vector_store.embeddings import (
    get_dense_embedder,
    get_sparse_embedder,
    embed_dense,
    embed_sparse,
)
from backend.observability.logging import get_logger

logger = get_logger(__name__)

# Try to import docling, fallback to pymupdf4llm
try:
    from docling.document_converter import DocumentConverter
    DOCLING_AVAILABLE = True
except ImportError:
    DOCLING_AVAILABLE = False

try:
    import pymupdf4llm
    PYMUPDF4LLM_AVAILABLE = True
except ImportError:
    PYMUPDF4LLM_AVAILABLE = False


@dataclass
class ClauseChunk:
    """Represents a clause-aware chunk from a BIS standard."""
    chunk_id: str
    doc_title: str
    is_code: str
    scheme: str
    category: str
    clause_no: str
    page_no: int
    text: str
    source_url: str
    metadata: Dict[str, Any]


def extract_is_code_from_filename(filename: str) -> Optional[str]:
    """Extract IS code from filename."""
    # Pattern: IS XXXXX, IS XXXXX (Part X), etc.
    patterns = [
        r'IS[_\s]?(\d{4,5})(?:\s*[\(\[](Part\s*\d+)[\)\]])?',
        r'IS[_\s]?(\d{4,5})[_\s]?(Part[_\s]?\d+)?',
    ]
    for pattern in patterns:
        match = re.search(pattern, filename, re.IGNORECASE)
        if match:
            is_num = match.group(1)
            part = match.group(2) if len(match.groups()) > 1 else None
            if part:
                return f"IS {is_num} ({part})"
            return f"IS {is_num}"
    return None


def parse_pdf_with_docling(pdf_path: Path) -> List[Dict[str, Any]]:
    """Parse PDF using docling for clause-aware extraction."""
    if not DOCLING_AVAILABLE:
        raise RuntimeError("docling not available")

    converter = DocumentConverter()
    result = converter.convert(str(pdf_path))

    # Extract structured content
    chunks = []
    for element in result.document.iterate_elements():
        if hasattr(element, 'text') and element.text.strip():
            chunks.append({
                "text": element.text,
                "page": getattr(element, 'page_no', 0),
                "type": element.__class__.__name__,
            })

    return chunks


def parse_pdf_with_pymupdf4llm(pdf_path: Path) -> List[Dict[str, Any]]:
    """Parse PDF using pymupdf4llm for markdown extraction."""
    if not PYMUPDF4LLM_AVAILABLE:
        raise RuntimeError("pymupdf4llm not available")

    md_text = pymupdf4llm.to_markdown(str(pdf_path))

    # Split by headers/pages
    chunks = []
    current_page = 1
    for section in md_text.split('\n# '):
        if section.strip():
            chunks.append({
                "text": section.strip(),
                "page": current_page,
                "type": "section",
            })
            current_page += 1

    return chunks


def extract_clauses(text: str, page_no: int) -> List[Dict[str, Any]]:
    """Extract clause references from text."""
    clauses = []

    # Pattern for clause numbers: 4.1, 4.1.2, etc.
    clause_pattern = re.compile(r'(?:Clause|Section)\s+(\d+(?:\.\d+)*)', re.IGNORECASE)
    # Pattern for numbered sections: 4.1 Title
    section_pattern = re.compile(r'^(\d+(?:\.\d+)+)\s+(.+)$', re.MULTILINE)

    for match in clause_pattern.finditer(text):
        clauses.append({
            "clause_no": match.group(1),
            "context": text[max(0, match.start()-100):match.end()+100],
            "page": page_no,
        })

    for match in section_pattern.finditer(text):
        clauses.append({
            "clause_no": match.group(1),
            "title": match.group(2).strip(),
            "page": page_no,
        })

    return clauses


def chunk_by_clauses(
    raw_chunks: List[Dict[str, Any]],
    is_code: str,
    doc_title: str,
    scheme: str,
    category: str,
    source_url: str,
) -> List[ClauseChunk]:
    """Create clause-aware chunks from raw parsed content."""
    clause_chunks = []

    for raw in raw_chunks:
        text = raw.get("text", "").strip()
        page = raw.get("page", 1)

        if len(text) < 50:
            continue

        # Extract clauses from this chunk
        clauses = extract_clauses(text, page)

        if clauses:
            # Create separate chunk for each clause
            for clause in clauses:
                clause_text = f"Clause {clause['clause_no']}: {text[:1000]}"
                chunk = ClauseChunk(
                    chunk_id=str(uuid.uuid4()),
                    doc_title=doc_title,
                    is_code=is_code,
                    scheme=scheme,
                    category=category,
                    clause_no=clause.get("clause_no", "N/A"),
                    page_no=page,
                    text=clause_text,
                    source_url=source_url,
                    metadata={
                        "extracted_clause": clause.get("clause_no"),
                        "clause_title": clause.get("title", ""),
                        "parser": raw.get("type", "unknown"),
                    }
                )
                clause_chunks.append(chunk)
        else:
            # No explicit clauses, create chunk with page reference
            chunk = ClauseChunk(
                chunk_id=str(uuid.uuid4()),
                doc_title=doc_title,
                is_code=is_code,
                scheme=scheme,
                category=category,
                clause_no="General",
                page_no=page,
                text=text[:2000],
                source_url=source_url,
                metadata={"parser": raw.get("type", "unknown")}
            )
            clause_chunks.append(chunk)

    return clause_chunks


async def ingest_standard_pdf(
    pdf_path: Path,
    metadata: Dict[str, Any],
) -> int:
    """
    Ingest a single BIS standard PDF into Qdrant with hybrid vectors.
    Returns number of chunks ingested.
    """
    try:
        is_code = metadata.get("is_code") or extract_is_code_from_filename(pdf_path.name)
        if not is_code:
            logger.warning("Could not determine IS code", file=pdf_path.name)
            return 0

        doc_title = metadata.get("title", pdf_path.stem)
        scheme = metadata.get("scheme", "Unknown")
        category = metadata.get("category", "General")
        source_url = metadata.get("source_url", "")

        logger.info("Ingesting standard", is_code=is_code, file=pdf_path.name)

        # Parse PDF
        raw_chunks = []
        if DOCLING_AVAILABLE:
            try:
                raw_chunks = parse_pdf_with_docling(pdf_path)
            except Exception as e:
                logger.warning("Docling failed, trying pymupdf4llm", error=str(e))
                if PYMUPDF4LLM_AVAILABLE:
                    raw_chunks = parse_pdf_with_pymupdf4llm(pdf_path)
        elif PYMUPDF4LLM_AVAILABLE:
            raw_chunks = parse_pdf_with_pymupdf4llm(pdf_path)
        else:
            raise RuntimeError("No PDF parser available (need docling or pymupdf4llm)")

        if not raw_chunks:
            logger.warning("No content extracted", file=pdf_path.name)
            return 0

        # Create clause-aware chunks
        clause_chunks = chunk_by_clauses(
            raw_chunks=raw_chunks,
            is_code=is_code,
            doc_title=doc_title,
            scheme=scheme,
            category=category,
            source_url=source_url,
        )

        if not clause_chunks:
            logger.warning("No clause chunks created", file=pdf_path.name)
            return 0

        # Generate hybrid embeddings (dense + sparse)
        texts = [c.text for c in clause_chunks]

        logger.info("Generating dense embeddings", count=len(texts))
        dense_vectors = embed_dense(texts)

        logger.info("Generating sparse (BM25) embeddings", count=len(texts))
        sparse_vectors = embed_sparse(texts)

        # Prepare points with both dense and sparse vectors
        points = []
        for chunk, dense_vec, sparse_vec in zip(clause_chunks, dense_vectors, sparse_vectors):
            points.append(models.PointStruct(
                id=chunk.chunk_id,
                vector={
                    "dense": dense_vec,
                    "sparse": sparse_vec,
                },
                payload={
                    "chunk_id": chunk.chunk_id,
                    "doc_title": chunk.doc_title,
                    "is_code": chunk.is_code,
                    "scheme": chunk.scheme,
                    "category": chunk.category,
                    "clause_no": chunk.clause_no,
                    "page_no": chunk.page_no,
                    "text": chunk.text,
                    "source_url": chunk.source_url,
                    "metadata": chunk.metadata,
                }
            ))

        # Upsert in batches
        success = upsert_points(
            collection_name=settings.qdrant_collection_standards,
            points=points,
            batch_size=100,
        )

        if success:
            logger.info("Ingested standard", is_code=is_code, chunks=len(clause_chunks))
            return len(clause_chunks)
        else:
            logger.error("Failed to upsert points", is_code=is_code)
            return 0

    except Exception as e:
        logger.error("Ingestion failed", file=pdf_path.name, error=str(e))
        raise


async def ingest_from_metadata(metadata_path: Path) -> Dict[str, Any]:
    """Ingest multiple standards from metadata JSON using hybrid vectors."""
    with open(metadata_path) as f:
        data = json.load(f)

    standards = data.get("standards", [])
    results = {"total": 0, "success": 0, "failed": 0, "details": []}

    # Initialize collections with hybrid vectors
    init_collections()

    for std in standards:
        is_code = std.get("is_code")
        if not is_code:
            continue

        results["total"] += 1

        # Create synthetic chunks from key clauses
        points = []
        for clause in std.get("key_clauses", []):
            chunk_id = str(uuid.uuid4())
            text = f"{is_code} - {std.get('title', '')} - Clause {clause.get('clause_no', '')}: {clause.get('title', '')}"

            # Generate hybrid vectors for synthetic content
            dense_vec = embed_dense([text])[0]
            sparse_vec = embed_sparse([text])[0]

            points.append(models.PointStruct(
                id=chunk_id,
                vector={
                    "dense": dense_vec,
                    "sparse": sparse_vec,
                },
                payload={
                    "chunk_id": chunk_id,
                    "doc_title": std.get("title", is_code),
                    "is_code": is_code,
                    "scheme": std.get("scheme", "Unknown"),
                    "category": std.get("category", "General"),
                    "clause_no": clause.get("clause_no", "N/A"),
                    "page_no": clause.get("page", 0),
                    "text": text,
                    "source_url": std.get("source_url", ""),
                    "metadata": {
                        "year": std.get("year"),
                        "status": std.get("status"),
                        "scope": std.get("scope"),
                        "keywords": std.get("keywords", []),
                    }
                }
            ))

        if points:
            success = upsert_points(
                collection_name=settings.qdrant_collection_standards,
                points=points,
            )
            if success:
                results["success"] += 1
                results["details"].append({"is_code": is_code, "clauses": len(points)})
            else:
                results["failed"] += 1
                results["details"].append({"is_code": is_code, "error": "Upsert failed"})
        else:
            results["failed"] += 1
            results["details"].append({"is_code": is_code, "error": "No clauses"})

    logger.info("Metadata ingestion complete", **results)
    return results


async def ingest_raw_pdfs(raw_dir: Path) -> Dict[str, Any]:
    """
    Ingest all PDFs from /data/raw/ directory.
    Expects PDFs with metadata in accompanying .json files or uses filename parsing.
    """
    pdf_files = list(raw_dir.glob("*.pdf"))
    results = {"total": len(pdf_files), "success": 0, "failed": 0, "details": []}

    # Initialize collections
    init_collections()

    for pdf_path in pdf_files:
        # Look for accompanying metadata JSON
        json_path = pdf_path.with_suffix(".json")
        metadata = {}
        if json_path.exists():
            with open(json_path) as f:
                metadata = json.load(f)
        else:
            # Try to extract from filename
            metadata = {"is_code": extract_is_code_from_filename(pdf_path.name)}

        try:
            count = await ingest_standard_pdf(pdf_path, metadata)
            if count > 0:
                results["success"] += 1
                results["details"].append({"file": pdf_path.name, "chunks": count})
            else:
                results["failed"] += 1
                results["details"].append({"file": pdf_path.name, "error": "No chunks created"})
        except Exception as e:
            results["failed"] += 1
            results["details"].append({"file": pdf_path.name, "error": str(e)})

    logger.info("Raw PDF ingestion complete", **results)
    return results