
import pytest
from pydantic import ValidationError

from app.schemas.knowledge_article import (
    KnowledgeArticleCreate,
    KnowledgeArticleUpdate,
)


def test_create_article_accepts_valid_data():
    article = KnowledgeArticleCreate(
        title="Password Reset",
        content="Use the reset link.",
        is_published=True,
    )

    assert article.title == "Password Reset"
    assert article.is_published is True


@pytest.mark.parametrize(
    "payload",
    [
        {
            "title": "Article",
            "content": "Content",
            "tenant_id": 999,
        },
        {
            "title": "Article",
            "content": "Content",
            "id": 100,
        },
    ],
)
def test_create_article_rejects_unexpected_fields(payload):
    with pytest.raises(ValidationError):
        KnowledgeArticleCreate(**payload)


def test_update_article_accepts_partial_data():
    article = KnowledgeArticleUpdate(title="Updated title")

    assert article.model_dump(exclude_unset=True) == {
        "title": "Updated title"
    }


def test_update_article_rejects_tenant_id():
    with pytest.raises(ValidationError):
        KnowledgeArticleUpdate(tenant_id=999)


@pytest.mark.parametrize("field", ["title", "content"])
def test_update_article_rejects_explicit_null(field):
    with pytest.raises(ValidationError):
        KnowledgeArticleUpdate(**{field: None})


def test_update_article_rejects_empty_title():
    with pytest.raises(ValidationError):
        KnowledgeArticleUpdate(title="")


def test_update_article_rejects_empty_content():
    with pytest.raises(ValidationError):
        KnowledgeArticleUpdate(content="")
