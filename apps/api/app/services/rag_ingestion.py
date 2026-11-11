import hashlib
import logging
import re
from functools import lru_cache

from sentence_transformers import SentenceTransformer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.knowledge_article import KnowledgeArticle
from app.models.rag import (
    EMBEDDING_DIMENSIONS,
    EMBEDDING_MODEL,
    RagChunk,
    RagDocument,
    RagIngestionJob,
    RagSource,
)

logger = logging.getLogger(__name__)

# all-MiniLM-L6-v2 supports a maximum sequence length of 256 tokens.
CHUNK_TOKENS = 220
CHUNK_OVERLAP = 40


@lru_cache(maxsize=1)
def get_embedding_model() -> SentenceTransformer:
    """Load the local embedding model once and validate its dimensions."""
    model = SentenceTransformer(EMBEDDING_MODEL)

    if model.get_embedding_dimension() != EMBEDDING_DIMENSIONS:
        raise RuntimeError(
            f"Expected {EMBEDDING_DIMENSIONS} embedding dimensions, "
            f"but model returned {model.get_embedding_dimension()}"
        )

    return model


def content_hash(title: str, content: str) -> str:
    """Return a deterministic hash of the document's searchable content."""
    normalized = f"{title.strip()}\n\n{content.strip()}"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def split_into_chunks(text: str, tokenizer) -> list[str]:
    """
    Split by document structure first, then use token windows
    for oversized sections. Preserve heading context in each chunk.
    """
    text = text.strip()
    if not text:
        return []

    # Keep Markdown headings with their following section.
    sections = re.split(r"(?m)(?=^#{1,6}\s+)", text)
    chunks: list[str] = []
    current_parts: list[str] = []
    current_tokens = 0

    def add_windowed_text(section: str) -> None:
        token_ids = tokenizer.encode(
            section,
            add_special_tokens=False,
        )

        start = 0
        while start < len(token_ids):
            end = min(start + CHUNK_TOKENS, len(token_ids))
            piece = tokenizer.decode(
                token_ids[start:end],
                skip_special_tokens=True,
            ).strip()

            if piece:
                chunks.append(piece)

            if end >= len(token_ids):
                break

            start = end - CHUNK_OVERLAP

    for section in sections:
        section = section.strip()
        if not section:
            continue

        section_tokens = tokenizer.encode(
            section,
            add_special_tokens=False,
        )

        # An oversized section is chunked independently.
        if len(section_tokens) > CHUNK_TOKENS:
            if current_parts:
                chunks.append("\n\n".join(current_parts))
                current_parts = []
                current_tokens = 0

            add_windowed_text(section)
            continue

        # Preserve paragraph boundaries where possible.
        if current_parts and (current_tokens + len(section_tokens) > CHUNK_TOKENS):
            chunks.append("\n\n".join(current_parts))
            current_parts = []
            current_tokens = 0

        current_parts.append(section)
        current_tokens += len(section_tokens)

    if current_parts:
        chunks.append("\n\n".join(current_parts))

    return chunks


def _get_or_create_source(
    db: Session,
    tenant_id: int,
) -> RagSource:
    source = db.scalar(
        select(RagSource).where(
            RagSource.tenant_id == tenant_id,
            RagSource.source_type == "knowledge_article",
            RagSource.source_key == "knowledge_articles",
        )
    )

    if source is None:
        source = RagSource(
            tenant_id=tenant_id,
            source_type="knowledge_article",
            source_key="knowledge_articles",
            name="SupportPilot Knowledge Base",
            is_active=True,
        )
        db.add(source)
        db.flush()

    return source


def ingest_knowledge_articles(
    db: Session,
    tenant_id: int,
) -> dict:
    """
    Synchronize published knowledge articles into versioned RAG documents.

    Unchanged documents are skipped. Changed content creates a new version.
    Each article is processed in a savepoint so one failed article does not
    discard successful ingestion work for other articles.
    """
    if tenant_id <= 0:
        raise ValueError("tenant_id must be positive")

    source = _get_or_create_source(db, tenant_id)

    articles = list(
        db.scalars(
            select(KnowledgeArticle).where(KnowledgeArticle.tenant_id == tenant_id)
        ).all()
    )

    model = get_embedding_model()
    tokenizer = model.tokenizer

    stats = {
        "tenant_id": tenant_id,
        "articles_seen": len(articles),
        "documents_created": 0,
        "documents_skipped": 0,
        "articles_unpublished": 0,
        "chunks_created": 0,
        "failed": 0,
        "errors": [],
    }

    try:
        for article in articles:
            current_document = db.scalar(
                select(RagDocument).where(
                    RagDocument.source_id == source.id,
                    RagDocument.external_id == str(article.id),
                    RagDocument.is_current.is_(True),
                )
            )

            if not article.is_published:
                if current_document is not None:
                    current_document.is_current = False
                    current_document.status = "unpublished"

                    # Prevent unpublished content from remaining searchable.
                    db.query(RagChunk).filter(
                        RagChunk.document_id == current_document.id
                    ).delete(synchronize_session=False)

                    stats["articles_unpublished"] += 1

                continue

            digest = content_hash(article.title, article.content)

            if (
                current_document is not None
                and current_document.content_hash == digest
                and current_document.status == "indexed"
            ):
                stats["documents_skipped"] += 1
                continue

            job = RagIngestionJob(
                tenant_id=tenant_id,
                source_id=source.id,
                document_id=None,
                status="processing",
                attempts=1,
            )
            db.add(job)
            db.flush()

            try:
                with db.begin_nested():
                    if current_document is not None:
                        current_document.is_current = False
                        current_document.status = "superseded"

                    previous_versions = list(
                        db.scalars(
                            select(RagDocument.version).where(
                                RagDocument.source_id == source.id,
                                RagDocument.external_id == str(article.id),
                            )
                        ).all()
                    )
                    next_version = max(previous_versions, default=0) + 1

                    document = RagDocument(
                        tenant_id=tenant_id,
                        source_id=source.id,
                        external_id=str(article.id),
                        version=next_version,
                        title=article.title,
                        content=article.content,
                        content_hash=digest,
                        status="processing",
                        is_current=True,
                        metadata_json={
                            "source_kind": "knowledge_article",
                            "article_id": article.id,
                        },
                    )
                    db.add(document)
                    db.flush()

                    job.document_id = document.id

                    # Include the title so chunks retain useful context.
                    full_text = f"# {article.title}\n\n{article.content}"
                    chunk_texts = split_into_chunks(full_text, tokenizer)

                    if not chunk_texts:
                        raise ValueError("Document contains no chunkable text")

                    embeddings = model.encode(
                        chunk_texts,
                        normalize_embeddings=True,
                        convert_to_numpy=True,
                        show_progress_bar=False,
                    )

                    if embeddings.shape != (
                        len(chunk_texts),
                        EMBEDDING_DIMENSIONS,
                    ):
                        raise RuntimeError(
                            f"Unexpected embedding shape: {embeddings.shape}"
                        )

                    for index, (chunk_text, vector) in enumerate(
                        zip(chunk_texts, embeddings)
                    ):
                        token_count = len(
                            tokenizer.encode(
                                chunk_text,
                                add_special_tokens=False,
                            )
                        )

                        db.add(
                            RagChunk(
                                tenant_id=tenant_id,
                                document_id=document.id,
                                parent_chunk_id=None,
                                chunk_index=index,
                                content=chunk_text,
                                token_count=token_count,
                                embedding=vector.tolist(),
                                embedding_model=EMBEDDING_MODEL,
                                metadata_json={
                                    "title": article.title,
                                    "article_id": article.id,
                                    "document_version": next_version,
                                },
                            )
                        )

                    document.status = "indexed"
                    job.status = "completed"
                    stats["documents_created"] += 1
                    stats["chunks_created"] += len(chunk_texts)

            except Exception as exc:
                # The savepoint rolls back the failed document's changes.
                job.status = "failed"
                job.error_message = str(exc)[:4000]
                stats["failed"] += 1
                stats["errors"].append(
                    {
                        "article_id": article.id,
                        "error": str(exc),
                    }
                )
                logger.exception(
                    "RAG ingestion failed for article %s",
                    article.id,
                )

        db.commit()
        return stats

    except Exception:
        db.rollback()
        raise
