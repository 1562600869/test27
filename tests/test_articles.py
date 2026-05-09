import pytest
from django.urls import reverse
from rest_framework import status
from unittest.mock import patch
import responses
from django.utils import timezone
from datetime import timedelta

from .factories import (
    ArticleFactory,
    PublishedArticleFactory,
    UserFactory,
    AdminFactory
)
from apps.articles.models import Article
from apps.common.moderation import ModerationService, ModerationTimeoutError


@pytest.mark.django_db
class TestArticlePermissions:
    def test_list_articles_anonymous(self, api_client, published_articles):
        url = reverse("article-list")
        response = api_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == len(published_articles)

    def test_list_articles_includes_own_drafts(self, authenticated_client, user):
        draft = ArticleFactory(author=user, status=Article.DRAFT)
        published = PublishedArticleFactory(author=user)
        other_published = PublishedArticleFactory()
        
        url = reverse("article-list")
        response = authenticated_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        result_ids = [r["id"] for r in response.data["results"]]
        assert draft.id in result_ids
        assert published.id in result_ids
        assert other_published.id in result_ids

    def test_list_articles_admin_sees_all(self, admin_authenticated_client, user):
        draft = ArticleFactory(author=user, status=Article.DRAFT)
        published = PublishedArticleFactory(author=user)
        rejected = ArticleFactory(author=user, status=Article.REJECTED)
        
        url = reverse("article-list")
        response = admin_authenticated_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        result_ids = [r["id"] for r in response.data["results"]]
        assert draft.id in result_ids
        assert published.id in result_ids
        assert rejected.id in result_ids

    def test_retrieve_published_article_anonymous(self, api_client, published_article):
        url = reverse("article-detail", args=[published_article.id])
        response = api_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["title"] == published_article.title

    def test_retrieve_draft_article_anonymous_forbidden(self, api_client, article):
        url = reverse("article-detail", args=[article.id])
        response = api_client.get(url)
        
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_retrieve_draft_article_owner(self, authenticated_client, article):
        url = reverse("article-detail", args=[article.id])
        response = authenticated_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK

    def test_create_article_authenticated(self, authenticated_client):
        url = reverse("article-list")
        data = {
            "title": "Test Article",
            "content": "Test content",
            "status": Article.DRAFT
        }
        response = authenticated_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["title"] == "Test Article"

    def test_create_article_anonymous_forbidden(self, api_client):
        url = reverse("article-list")
        data = {"title": "Test", "content": "Test", "status": Article.DRAFT}
        response = api_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_create_article_with_published_status_forbidden(self, authenticated_client):
        url = reverse("article-list")
        data = {
            "title": "Test Article",
            "content": "Test content",
            "status": Article.PUBLISHED
        }
        response = authenticated_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_update_own_article(self, authenticated_client, article):
        url = reverse("article-detail", args=[article.id])
        data = {"title": "Updated Title"}
        response = authenticated_client.patch(url, data, format="json")
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["title"] == "Updated Title"

    def test_update_other_user_article_forbidden(self, api_client, article, user2):
        client = api_client
        client.force_authenticate(user=user2)
        url = reverse("article-detail", args=[article.id])
        data = {"title": "Hacked"}
        response = client.patch(url, data, format="json")
        
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_update_article_as_admin(self, admin_authenticated_client, article):
        url = reverse("article-detail", args=[article.id])
        data = {"title": "Admin Updated"}
        response = admin_authenticated_client.patch(url, data, format="json")
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["title"] == "Admin Updated"

    def test_delete_own_article(self, authenticated_client, article):
        url = reverse("article-detail", args=[article.id])
        response = authenticated_client.delete(url)
        
        assert response.status_code == status.HTTP_204_NO_CONTENT

    def test_delete_other_user_article_forbidden(self, api_client, article, user2):
        client = api_client
        client.force_authenticate(user=user2)
        url = reverse("article-detail", args=[article.id])
        response = client.delete(url)
        
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_delete_article_as_admin(self, admin_authenticated_client, article):
        url = reverse("article-detail", args=[article.id])
        response = admin_authenticated_client.delete(url)
        
        assert response.status_code == status.HTTP_204_NO_CONTENT


@pytest.mark.django_db
class TestArticlePagination:
    def test_pagination_default_page_size(self, api_client, user):
        for i in range(25):
            PublishedArticleFactory(author=user)
        
        url = reverse("article-list")
        response = api_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == 10
        assert response.data["count"] == 25
        assert "next" in response.data
        assert "previous" in response.data

    def test_pagination_custom_page_size(self, api_client, user):
        for i in range(25):
            PublishedArticleFactory(author=user)
        
        url = reverse("article-list")
        response = api_client.get(url, {"page_size": 5})
        
        assert len(response.data["results"]) == 5

    def test_pagination_second_page(self, api_client, user):
        for i in range(15):
            PublishedArticleFactory(author=user)
        
        url = reverse("article-list")
        response = api_client.get(url, {"page": 2})
        
        assert len(response.data["results"]) == 5

    def test_pagination_out_of_range(self, api_client, user):
        for i in range(5):
            PublishedArticleFactory(author=user)
        
        url = reverse("article-list")
        response = api_client.get(url, {"page": 10})
        
        assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
class TestArticleFiltering:
    def test_filter_by_author(self, api_client, user, user2):
        articles_user = [PublishedArticleFactory(author=user) for _ in range(3)]
        articles_user2 = [PublishedArticleFactory(author=user2) for _ in range(2)]
        
        url = reverse("article-list")
        response = api_client.get(url, {"author": user.id})
        
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == 3

    def test_filter_by_status(self, api_client, user, admin_authenticated_client):
        draft = ArticleFactory(author=user, status=Article.DRAFT)
        published = PublishedArticleFactory(author=user)
        pending = ArticleFactory(author=user, status=Article.PENDING)
        
        url = reverse("article-list")
        response = admin_authenticated_client.get(url, {"status": Article.DRAFT})
        
        assert len(response.data["results"]) == 1
        assert response.data["results"][0]["status"] == Article.DRAFT

    def test_filter_is_published(self, api_client, user):
        PublishedArticleFactory(author=user)
        ArticleFactory(author=user, status=Article.DRAFT)
        
        url = reverse("article-list")
        response = api_client.get(url, {"is_published": True})
        
        for result in response.data["results"]:
            assert result["status"] == Article.PUBLISHED

    def test_filter_search_title(self, api_client, user):
        PublishedArticleFactory(author=user, title="Django REST Framework Tutorial")
        PublishedArticleFactory(author=user, title="FastAPI Guide")
        PublishedArticleFactory(author=user, title="Django Models Deep Dive")
        
        url = reverse("article-list")
        response = api_client.get(url, {"search": "Django"})
        
        assert len(response.data["results"]) == 2

    def test_filter_combined_author_and_search(self, api_client, user, user2):
        PublishedArticleFactory(author=user, title="Django Guide")
        PublishedArticleFactory(author=user, title="FastAPI Guide")
        PublishedArticleFactory(author=user2, title="Django Tips")
        
        url = reverse("article-list")
        response = api_client.get(url, {"author": user.id, "search": "Django"})
        
        assert len(response.data["results"]) == 1


@pytest.mark.django_db
class TestArticleOrdering:
    def test_order_by_created_at_asc(self, api_client, user):
        article1 = PublishedArticleFactory(author=user)
        article2 = PublishedArticleFactory(author=user)
        article3 = PublishedArticleFactory(author=user)
        
        url = reverse("article-list")
        response = api_client.get(url, {"ordering": "created_at"})
        
        ids = [r["id"] for r in response.data["results"]]
        assert ids == [article1.id, article2.id, article3.id]

    def test_order_by_created_at_desc(self, api_client, user):
        article1 = PublishedArticleFactory(author=user)
        article2 = PublishedArticleFactory(author=user)
        article3 = PublishedArticleFactory(author=user)
        
        url = reverse("article-list")
        response = api_client.get(url, {"ordering": "-created_at"})
        
        ids = [r["id"] for r in response.data["results"]]
        assert ids == [article3.id, article2.id, article1.id]

    def test_order_by_view_count(self, api_client, user):
        PublishedArticleFactory(author=user, view_count=5)
        PublishedArticleFactory(author=user, view_count=10)
        PublishedArticleFactory(author=user, view_count=1)
        
        url = reverse("article-list")
        response = api_client.get(url, {"ordering": "-view_count"})
        
        view_counts = [r["view_count"] for r in response.data["results"]]
        assert view_counts == [10, 5, 1]

    def test_order_by_like_count(self, api_client, user):
        PublishedArticleFactory(author=user, like_count=100)
        PublishedArticleFactory(author=user, like_count=50)
        PublishedArticleFactory(author=user, like_count=200)
        
        url = reverse("article-list")
        response = api_client.get(url, {"ordering": "-like_count"})
        
        like_counts = [r["like_count"] for r in response.data["results"]]
        assert like_counts == [200, 100, 50]

    def test_order_by_title(self, api_client, user):
        PublishedArticleFactory(author=user, title="C Article")
        PublishedArticleFactory(author=user, title="A Article")
        PublishedArticleFactory(author=user, title="B Article")
        
        url = reverse("article-list")
        response = api_client.get(url, {"ordering": "title"})
        
        titles = [r["title"] for r in response.data["results"]]
        assert titles == ["A Article", "B Article", "C Article"]


@pytest.mark.django_db
class TestArticleViewCount:
    def test_view_count_increments_on_retrieve(self, api_client, published_article):
        initial_count = published_article.view_count
        
        url = reverse("article-detail", args=[published_article.id])
        response = api_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        
        published_article.refresh_from_db()
        assert published_article.view_count == initial_count + 1

    def test_view_count_does_not_increment_for_draft(self, authenticated_client, article):
        initial_count = article.view_count
        
        url = reverse("article-detail", args=[article.id])
        response = authenticated_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        
        article.refresh_from_db()
        assert article.view_count == initial_count
