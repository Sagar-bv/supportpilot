
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.dependencies import get_db
from app.models.knowledge_article import KnowledgeArticle
from app.models.rag import RagChunk, RagDocument, RagSource
from app.models.user import User
from app.schemas.knowledge_article import (
    KnowledgeArticleCreate,
    KnowledgeArticleResponse,
    KnowledgeArticleUpdate,
)
from app.services.outbox_service import enqueue_outbox_event


router = APIRouter(prefix="/knowledge-base", tags=["Knowledge Base"])

OUTBOX_TOPIC = "knowledge.article.events"


def require_admin(current_user: User) -> None:
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator permission required",
        )


def get_article_for_tenant(
    article_id: int,
    tenant_id: int,
    db: Session,
) -> KnowledgeArticle:
    article = db.scalar(
        select(KnowledgeArticle).where(
            KnowledgeArticle.id == article_id,
            KnowledgeArticle.tenant_id == tenant_id,
        )
    )

    if article is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Knowledge article not found",
        )

    return article


def enqueue_article_event(
    db: Session,
    *,
    tenant_id: int,
    article_id: int,
    event_type: str,
) -> None:
    """
    Add a knowledge article lifecycle event to the current transaction.

    The caller is responsible for committing the article change
    and outbox event together.
    """
    enqueue_outbox_event(
        db,
        tenant_id=tenant_id,
        event_type=event_type,
        topic=OUTBOX_TOPIC,
        aggregate_type="knowledge_article",
        aggregate_id=str(article_id),
        payload={"article_id": article_id},
    )


@router.get("", response_model=list[KnowledgeArticleResponse])
def list_articles(
    published_only: bool = True,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = select(KnowledgeArticle).where(
        KnowledgeArticle.tenant_id == current_user.tenant_id
    )

    # Non-admin users can view published articles only.
    if current_user.role != "admin":
        published_only = True

    if published_only:
        statement = statement.where(
            KnowledgeArticle.is_published.is_(True)
        )

    statement = statement.order_by(
        KnowledgeArticle.created_at.desc()
    )

    return list(db.scalars(statement).all())


@router.post(
    "",
    response_model=KnowledgeArticleResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_article(
    payload: KnowledgeArticleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_admin(current_user)

    title = payload.title.strip()
    content = payload.content.strip()

    if not title or not content:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Article title and content cannot be empty",
        )

    article = KnowledgeArticle(
        tenant_id=current_user.tenant_id,
        title=title,
        content=content,
        is_published=payload.is_published,
    )

    db.add(article)

    try:
        # Generate article ID without committing.
        db.flush()

        # Only published articles need an ingestion event.
        if article.is_published:
            enqueue_article_event(
                db,
                tenant_id=current_user.tenant_id,
                article_id=article.id,
                event_type="knowledge_article.created",
            )

        # Article and outbox event commit atomically.
        db.commit()
        db.refresh(article)

    except Exception:
        db.rollback()
        raise

    return article


@router.get(
    "/{article_id}",
    response_model=KnowledgeArticleResponse,
)
def get_article(
    article_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    article = get_article_for_tenant(
        article_id,
        current_user.tenant_id,
        db,
    )

    if (
        not article.is_published
        and current_user.role != "admin"
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Knowledge article not found",
        )

    return article


@router.patch(
    "/{article_id}",
    response_model=KnowledgeArticleResponse,
)
def update_article(
    article_id: int,
    payload: KnowledgeArticleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_admin(current_user)

    try:
        # Lock the tenant-owned article to serialize concurrent updates.
        article = db.scalar(
            select(KnowledgeArticle)
            .where(
                KnowledgeArticle.id == article_id,
                KnowledgeArticle.tenant_id == current_user.tenant_id,
            )
            .with_for_update()
        )

        if article is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Knowledge article not found",
            )

        was_published = article.is_published

        changes = payload.model_dump(exclude_unset=True)

        for field, value in changes.items():
            if field in {"title", "content"} and value is not None:
                value = value.strip()

                if not value:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"{field.capitalize()} cannot be empty",
                    )

            setattr(article, field, value)

        is_published = article.is_published

        event_type = None

        if was_published and not is_published:
            event_type = "knowledge_article.unpublished"

        elif is_published and changes:
            event_type = "knowledge_article.updated"

        if event_type is not None:
            enqueue_article_event(
                db,
                tenant_id=current_user.tenant_id,
                article_id=article.id,
                event_type=event_type,
            )

        # Article update and outbox event commit atomically.
        db.commit()
        db.refresh(article)

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise

    return article


@router.delete(
    "/{article_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_article(
    article_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_admin(current_user)

    try:
        # Lock the article and verify tenant ownership.
        article = db.scalar(
            select(KnowledgeArticle)
            .where(
                KnowledgeArticle.id == article_id,
                KnowledgeArticle.tenant_id == current_user.tenant_id,
            )
            .with_for_update()
        )

        if article is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Knowledge article not found",
            )

        # Enqueue deletion event in the same transaction.
        enqueue_article_event(
            db,
            tenant_id=current_user.tenant_id,
            article_id=article.id,
            event_type="knowledge_article.deleted",
        )

        # Find this tenant's knowledge article source.
        source = db.scalar(
            select(RagSource).where(
                RagSource.tenant_id == current_user.tenant_id,
                RagSource.source_type == "knowledge_article",
                RagSource.source_key == "knowledge_articles",
            )
        )

        if source is not None:
            # Lock and retrieve every version of this article.
            article_documents = db.scalars(
                select(RagDocument)
                .where(
                    RagDocument.tenant_id == current_user.tenant_id,
                    RagDocument.source_id == source.id,
                    RagDocument.external_id == str(article.id),
                )
                .with_for_update()
            ).all()

            for document in article_documents:
                # Retire the current version.
                if document.is_current:
                    document.is_current = False
                    document.status = "deleted"

                # Remove searchable chunks from every version,
                # including historical versions.
                db.query(RagChunk).filter(
                    RagChunk.tenant_id == current_user.tenant_id,
                    RagChunk.document_id == document.id,
                ).delete(synchronize_session=False)

        # Delete article in the same transaction.
        db.delete(article)

        # Article deletion, RAG cleanup and event commit atomically.
        db.commit()

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise
