
from collections import defaultdict

from sentence_transformers import SentenceTransformer
from sqlalchemy import Integer, func, literal_column, select
from sqlalchemy.orm import Session

from app.models.knowledge_article import KnowledgeArticle
from app.models.rag import (
    EMBEDDING_DIMENSIONS,
    EMBEDDING_MODEL,
    RagChunk,
    RagDocument,
    RagSource,
)
from app.services.rag_ingestion import get_embedding_model

RRF_K = 60
MAX_TENANT_ID = 2_147_483_647


def _validate_tenant_id(tenant_id: int) -> None:
    """Validate tenant ID before using it in database queries."""
    if isinstance(tenant_id, bool) or not isinstance(tenant_id, int):
        raise ValueError("tenant_id must be an integer")

    if not 1 <= tenant_id <= MAX_TENANT_ID:
        raise ValueError(
            "tenant_id must be a positive 32-bit integer"
        )


def _base_filters(tenant_id: int):
    """Apply tenant, freshness, publication, and embedding filters."""
    return (
        RagChunk.tenant_id == tenant_id,
        RagChunk.embedding.is_not(None),
        RagChunk.embedding_model == EMBEDDING_MODEL,
        RagDocument.tenant_id == tenant_id,
        RagDocument.is_current.is_(True),
        RagDocument.status == "indexed",
        RagSource.tenant_id == tenant_id,
        RagSource.is_active.is_(True),
        RagSource.source_type == "knowledge_article",
        KnowledgeArticle.tenant_id == tenant_id,
        KnowledgeArticle.is_published.is_(True),
    )


def _search_statement(tenant_id: int):
    """Build the authorized search query for knowledge articles."""
    return (
        select(RagChunk, RagDocument, RagSource)
        .join(
            RagDocument,
            RagDocument.id == RagChunk.document_id,
        )
        .join(
            RagSource,
            RagSource.id == RagDocument.source_id,
        )
        .join(
            KnowledgeArticle,
            KnowledgeArticle.id == RagDocument.external_id.cast(Integer),
        )
        .where(*_base_filters(tenant_id))
    )


def _result_payload(chunk, document, source):
    """Return a retrieval result with citation metadata."""
    return {
        "chunk_id": chunk.id,
        "document_id": document.id,
        "document_version": document.version,
        "source_id": source.id,
        "source_type": source.source_type,
        "title": document.title,
        "content": chunk.content,
        "chunk_index": chunk.chunk_index,
        "metadata": chunk.metadata_json,
        "citation": {
            "title": document.title,
            "document_id": document.id,
            "version": document.version,
            "chunk_id": chunk.id,
        },
    }


def hybrid_search(
    db: Session,
    query: str,
    tenant_id: int,
    top_k: int = 5,
    candidate_k: int = 20,
) -> dict:
    """
    Retrieve published knowledge articles using dense vector search
    and PostgreSQL full-text search, then combine rankings using RRF.
    """
    if not isinstance(query, str):
        raise ValueError("query must be a string")

    query = query.strip()

    if not query:
        raise ValueError("query cannot be empty")

    _validate_tenant_id(tenant_id)

    if isinstance(top_k, bool) or not isinstance(top_k, int):
        raise ValueError("top_k must be an integer")

    if not 1 <= top_k <= 20:
        raise ValueError("top_k must be between 1 and 20")

    if isinstance(candidate_k, bool) or not isinstance(candidate_k, int):
        raise ValueError("candidate_k must be an integer")

    if not top_k <= candidate_k <= 100:
        raise ValueError("candidate_k must be between top_k and 100")

    model: SentenceTransformer = get_embedding_model()

    if model.get_embedding_dimension() != EMBEDDING_DIMENSIONS:
        raise RuntimeError("Embedding model dimension mismatch")

    query_vector = model.encode(
        query,
        normalize_embeddings=True,
        convert_to_numpy=True,
    ).tolist()

    base = _search_statement(tenant_id)

    # Branch A: dense vector retrieval.
    distance = RagChunk.embedding.cosine_distance(query_vector)

    dense_rows = db.execute(
        base.where(RagChunk.embedding.is_not(None))
        .order_by(distance.asc())
        .limit(candidate_k)
    ).all()

    # Branch B: PostgreSQL full-text retrieval.
    ts_query = func.websearch_to_tsquery("english", query)

    # Keep this expression identical to the GIN index definition.
    document_vector = func.to_tsvector(
        literal_column("'english'::regconfig"),
        RagChunk.content,
    )

    lexical_rank = func.ts_rank_cd(document_vector, ts_query)

    lexical_rows = db.execute(
        base.where(document_vector.bool_op("@@")(ts_query))
        .order_by(lexical_rank.desc())
        .limit(candidate_k)
    ).all()

    # Reciprocal Rank Fusion.
    fused_scores = defaultdict(float)
    row_by_chunk_id = {}

    for rank, row in enumerate(dense_rows, start=1):
        chunk, document, source = row
        fused_scores[chunk.id] += 1.0 / (RRF_K + rank)
        row_by_chunk_id[chunk.id] = row

    for rank, row in enumerate(lexical_rows, start=1):
        chunk, document, source = row
        fused_scores[chunk.id] += 1.0 / (RRF_K + rank)
        row_by_chunk_id[chunk.id] = row

    ranked_ids = sorted(
        fused_scores,
        key=fused_scores.get,
        reverse=True,
    )[:top_k]

    results = []

    for chunk_id in ranked_ids:
        chunk, document, source = row_by_chunk_id[chunk_id]
        result = _result_payload(chunk, document, source)
        result["rrf_score"] = fused_scores[chunk_id]
        results.append(result)

    return {
        "query": query,
        "tenant_id": tenant_id,
        "retrieval": "dense+full_text+rrf",
        "embedding_model": EMBEDDING_MODEL,
        "dense_candidates": len(dense_rows),
        "lexical_candidates": len(lexical_rows),
        "result_count": len(results),
        "results": results,
    }
