import pytest
from rest_framework.test import APIClient
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType

from tests.factories import (
    UserFactory,
    AdminFactory,
    ArticleFactory,
    PublishedArticleFactory,
    CommentFactory,
    LikeFactory
)
from apps.articles.models import Article

User = get_user_model()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def user():
    return UserFactory()


@pytest.fixture
def user2():
    return UserFactory()


@pytest.fixture
def admin_user():
    return AdminFactory()


@pytest.fixture
def authenticated_client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def admin_authenticated_client(admin_user):
    client = APIClient()
    client.force_authenticate(user=admin_user)
    return client


@pytest.fixture
def article(user):
    return ArticleFactory(author=user)


@pytest.fixture
def published_article(user):
    return PublishedArticleFactory(author=user)


@pytest.fixture
def published_articles(user, user2):
    return [
        PublishedArticleFactory(author=user),
        PublishedArticleFactory(author=user2),
        PublishedArticleFactory(author=user),
    ]


@pytest.fixture
def comment(published_article, user):
    return CommentFactory(article=published_article, author=user)


@pytest.fixture
def article_content_type():
    return ContentType.objects.get_for_model(Article)
