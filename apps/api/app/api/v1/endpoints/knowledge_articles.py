from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.dependencies import get_db
from app.models.knowledge_article import KnowledgeArticle
from app.models.user import User
from app.schemas.knowledge_article import (
    KnowledgeArticleCreate,
    KnowledgeArticleResponse,
    KnowledgeArticleUpdate,
)

router = APIRouter(prefix="/knowledge-base", tags=["Knowledge Base"])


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


@router.get("", response_model=list[KnowledgeArticleResponse])
def list_articles(
    published_only: bool = True,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = select(KnowledgeArticle).where(
        KnowledgeArticle.tenant_id == current_user.tenant_id
    )

    # Agents can view published articles only.
    if current_user.role != "admin":
        published_only = True

    if published_only:
        statement = statement.where(KnowledgeArticle.is_published.is_(True))

    statement = statement.order_by(KnowledgeArticle.created_at.desc())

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
        db.commit()
        db.refresh(article)
    except Exception:
        db.rollback()
        raise

    return article


@router.get("/{article_id}", response_model=KnowledgeArticleResponse)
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

    if not article.is_published and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Knowledge article not found",
        )

    return article


@router.patch("/{article_id}", response_model=KnowledgeArticleResponse)
def update_article(
    article_id: int,
    payload: KnowledgeArticleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_admin(current_user)

    article = get_article_for_tenant(
        article_id,
        current_user.tenant_id,
        db,
    )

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

    try:
        db.commit()
        db.refresh(article)
    except Exception:
        db.rollback()
        raise

    return article
