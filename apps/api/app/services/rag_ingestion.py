import hashlib
import logging
import re
from functools import lru_cache

from sentence_transformers import SentenceTransformer
from sqlalchemy import select, text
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
# Dedicated PostgreSQL advisory-lock namespace for RAG ingestion.
RAG_INGESTION_LOCK_NAMESPACE = 73142


def _validate_tenant_id(tenant_id: int) -> None:
    """Validate a PostgreSQL-compatible positive tenant ID."""
    if (
        isinstance(tenant_id, bool)
        or not isinstance(tenant_id, int)
        or tenant_id <= 0
        or tenant_id > 2_147_483_647
    ):
        raise ValueError("tenant_id must be a positive integer")


def _lock_tenant_ingestion(db: Session, tenant_id: int) -> None:
    """
    Serialize ingestion runs for the same tenant.

    PostgreSQL releases this transaction-level advisory lock automatically
    when the transaction commits or rolls back.
    """
    db.execute(
        text("SELECT pg_advisory_xact_lock(:namespace, :tenant_id)"),
        {
            "namespace": RAG_INGESTION_LOCK_NAMESPACE,
            "tenant_id": tenant_id,
        },
    )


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
    Split documents by Markdown structure, then use token windows
    for oversized sections.

    Preserve original Markdown headings, carry the document title
    into subsequent sections, and enforce the token limit.
    """
    text = text.strip()
    if not text:
        return []

    sections = re.split(r"(?m)(?=^#{1,6}\s+)", text)

    sections = [
        section.strip()
        for section in sections
        if section.strip()
    ]

    if not sections:
        return []

    document_title = ""

    # Extract a standalone leading H1 as shared document context.
    first_heading = re.fullmatch(
        r"(#{1}\s+[^\r\n]+)",
        sections[0],
    )

    if first_heading and len(sections) > 1:
        document_title = first_heading.group(1).strip()
        sections = sections[1:]

    chunks: list[str] = []
    current_parts: list[str] = []

    def build_chunk(parts: list[str]) -> str:
        content = "\n\n".join(parts).strip()

        if document_title:
            return f"{document_title}\n\n{content}".strip()

        return content

    def flush_current() -> None:
        if current_parts:
            chunk = build_chunk(current_parts)

            if chunk:
                chunks.append(chunk)

            current_parts.clear()

    def add_windowed_text(section: str) -> None:
        heading_match = re.match(
            r"^(#{1,6}[ \t]+[^\r\n]+)(?:\r?\n|$)",
            section,
        )

        heading_text = ""
        body_text = section

        if heading_match:
            # Preserve the original Markdown heading.
            heading_text = heading_match.group(1).strip()
            body_text = section[heading_match.end():].strip()

        heading_prefix = "\n".join(
            part
            for part in (document_title, heading_text)
            if part
        )

        prefix_tokens = (
            len(
                tokenizer.encode(
                    heading_prefix,
                    add_special_tokens=False,
                )
            )
            if heading_prefix
            else 0
        )

        body_tokens = tokenizer.encode(
            body_text,
            add_special_tokens=False,
        )

        if not body_tokens:
            # Avoid creating heading-only chunks.
            return

        body_budget = CHUNK_TOKENS - prefix_tokens - 1

        if body_budget <= 0:
            raise ValueError(
                "Insufficient token budget for heading context"
            )

        overlap = min(CHUNK_OVERLAP, body_budget - 1)
        start = 0

        while start < len(body_tokens):
            end = min(start + body_budget, len(body_tokens))

            while end > start:
                body_piece = tokenizer.decode(
                    body_tokens[start:end],
                    skip_special_tokens=True,
                ).strip()

                piece = (
                    f"{heading_prefix}\n{body_piece}"
                    if heading_prefix
                    else body_piece
                )

                actual_token_count = len(
                    tokenizer.encode(
                        piece,
                        add_special_tokens=False,
                    )
                )

                if actual_token_count <= CHUNK_TOKENS:
                    break

                end -= 1

            if end <= start:
                raise ValueError(
                    "Unable to create a chunk within the token limit"
                )

            if piece:
                chunks.append(piece)

            if end >= len(body_tokens):
                break

            start = max(start + 1, end - overlap)

    for section in sections:
        section_tokens = tokenizer.encode(
            section,
            add_special_tokens=False,
        )

        # Split oversized sections independently.
        if len(section_tokens) > CHUNK_TOKENS:
            flush_current()
            add_windowed_text(section)
            continue

        candidate = build_chunk(current_parts + [section])

        candidate_tokens = tokenizer.encode(
            candidate,
            add_special_tokens=False,
        )

        if current_parts and len(candidate_tokens) > CHUNK_TOKENS:
            flush_current()

        # A single section must also fit with its document context.
        candidate = build_chunk([section])

        if len(
            tokenizer.encode(
                candidate,
                add_special_tokens=False,
            )
        ) > CHUNK_TOKENS:
            add_windowed_text(section)
            continue

        current_parts.append(section)

    flush_current()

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
    *,
    commit_transaction: bool = True,
    target_article_ids: set[int] | None = None,
    force_reindex: bool = False,
) -> dict:
    """
    Synchronize published knowledge articles into versioned RAG documents.

    Unchanged documents are skipped. Changed content creates a new version.
    Each article is processed in a savepoint so one failed article does not
    discard successful ingestion work for other articles.

    By default, this function commits its transaction. Set
    commit_transaction=False when the caller needs to include ingestion
    changes in a larger transaction.
    """
    _validate_tenant_id(tenant_id)

    if force_reindex and not target_article_ids:
        raise ValueError(
            "force_reindex requires explicit target_article_ids"
        )

    if target_article_ids is not None:
        if (
            not isinstance(target_article_ids, set)
            or not target_article_ids
            or any(
                isinstance(article_id, bool)
                or not isinstance(article_id, int)
                or article_id <= 0
                for article_id in target_article_ids
            )
        ):
            raise ValueError(
                "target_article_ids must be a non-empty set "
                "of positive integers"
            )

    try:
        # Acquire the lock before source lookup or creation.
        _lock_tenant_ingestion(db, tenant_id)

        source = _get_or_create_source(db, tenant_id)

        # Capture IDs only. Each article is re-read under a row lock below.
        article_query = select(KnowledgeArticle.id).where(
            KnowledgeArticle.tenant_id == tenant_id
        )

        if target_article_ids is not None:
            article_query = article_query.where(
                KnowledgeArticle.id.in_(target_article_ids)
            )

        article_ids = list(
            db.scalars(article_query).all()
        )

    except Exception:
        db.rollback()
        raise

    try:
        model = get_embedding_model()
        tokenizer = model.tokenizer
    except Exception:
        db.rollback()
        raise

    stats = {
        "tenant_id": tenant_id,
        "articles_seen": len(article_ids),
        "documents_created": 0,
        "documents_skipped": 0,
        "articles_unpublished": 0,
        "articles_deleted": 0,
        "chunks_created": 0,
        "failed": 0,
        "errors": [],
    }

    try:
        for article_id in article_ids:
            # Re-fetch the latest committed article and prevent concurrent
            # updates or deletion until this ingestion transaction completes.
            article = db.scalar(
                select(KnowledgeArticle)
                .where(
                    KnowledgeArticle.id == article_id,
                    KnowledgeArticle.tenant_id == tenant_id,
                )
                .with_for_update()
                .execution_options(populate_existing=True)
            )

            # The article may have been deleted since its ID was collected.
            if article is None:
                continue

            current_document = db.scalar(
                select(RagDocument).where(
                    RagDocument.tenant_id == tenant_id,
                    RagDocument.source_id == source.id,
                    RagDocument.external_id == str(article.id),
                    RagDocument.is_current.is_(True),
                )
            )

            if not article.is_published:
                if current_document is not None:
                    current_document.is_current = False
                    current_document.status = "unpublished"

                # Remove chunks from all versions of this article.
                article_document_ids = select(RagDocument.id).where(
                    RagDocument.tenant_id == tenant_id,
                    RagDocument.source_id == source.id,
                    RagDocument.external_id == str(article.id),
                )

                deleted_chunks = (
                    db.query(RagChunk)
                    .filter(
                        RagChunk.tenant_id == tenant_id,
                        RagChunk.document_id.in_(article_document_ids),
                    )
                    .delete(synchronize_session=False)
                )

                if current_document is not None or deleted_chunks:
                    stats["articles_unpublished"] += 1

                continue

            digest = content_hash(article.title, article.content)

            if (
                not force_reindex
                and current_document is not None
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

                    # Reject articles without meaningful searchable body content.
                    content_without_headings = re.sub(
                        r"(?m)^[ \t]{0,3}#{1,6}(?:[ \t]+.*)?$",
                        "",
                        article.content or "",
                    ).strip()

                    if not content_without_headings:
                        raise ValueError(
                            "Article contains no meaningful content")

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

        if target_article_ids is None:
            # Reconcile documents whose source articles have been deleted.
            # Query the live article IDs again because an article may have
            # disappeared after the initial ID collection.
            live_article_ids = {
                str(article_id)
                for article_id in db.scalars(
                    select(KnowledgeArticle.id).where(
                        KnowledgeArticle.tenant_id == tenant_id
                    )
                ).all()
            }

            stale_statement = select(RagDocument).where(
                RagDocument.tenant_id == tenant_id,
                RagDocument.source_id == source.id,
            )

            if live_article_ids:
                stale_statement = stale_statement.where(
                    RagDocument.external_id.notin_(live_article_ids)
                )

            stale_documents = db.scalars(
                stale_statement.with_for_update()
            ).all()

            if stale_documents:
                stale_document_ids = [
                    document.id for document in stale_documents
                ]

                # Find documents that still have searchable chunks.
                chunked_document_ids = set(
                    db.scalars(
                        select(RagChunk.document_id)
                        .where(
                            RagChunk.tenant_id == tenant_id,
                            RagChunk.document_id.in_(stale_document_ids),
                        )
                        .distinct()
                    ).all()
                )

                # Count only articles that actually need reconciliation.
                reconciled_article_ids = {
                    document.external_id
                    for document in stale_documents
                    if (
                        document.is_current
                        or document.id in chunked_document_ids
                    )
                }

                for document in stale_documents:
                    if document.is_current:
                        document.is_current = False
                        document.status = "deleted"

                    # Remove chunks from current and historical versions.
                    db.query(RagChunk).filter(
                        RagChunk.tenant_id == tenant_id,
                        RagChunk.document_id == document.id,
                    ).delete(synchronize_session=False)

                stats["articles_deleted"] = len(reconciled_article_ids)

        if commit_transaction:
            db.commit()

        return stats

    except Exception:
        db.rollback()
        raise
