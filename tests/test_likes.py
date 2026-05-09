import pytest
from django.urls import reverse
from rest_framework import status
from django.contrib.contenttypes.models import ContentType

from .factories import (
    LikeFactory,
    PublishedArticleFactory,
    ArticleFactory,
    CommentFactory,
    UserFactory
)
from apps.likes.models import Like
from apps.articles.models import Article


@pytest.mark.django_db
class TestLikePermissions:
    def test_list_likes_anonymous(self, api_client, user, published_article, article_content_type):
        LikeFactory(user=user, content_object=published_article)
        
        url = reverse("like-list")
        response = api_client.get(url, {"content_type": "articles.article", "object_id": published_article.id})
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["count"] == 1

    def test_retrieve_like_anonymous(self, api_client, user, published_article):
        like = LikeFactory(user=user, content_object=published_article)
        
        url = reverse("like-detail", args=[like.id])
        response = api_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK

    def test_create_like_authenticated(self, authenticated_client, published_article):
        url = reverse("like-list")
        data = {
            "content_type": "articles.article",
            "object_id": published_article.id
        }
        response = authenticated_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_201_CREATED
        
        published_article.refresh_from_db()
        assert published_article.like_count == 1

    def test_create_like_anonymous_forbidden(self, api_client, published_article):
        url = reverse("like-list")
        data = {
            "content_type": "articles.article",
            "object_id": published_article.id
        }
        response = api_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_create_duplicate_like_forbidden(self, authenticated_client, user, published_article):
        LikeFactory(user=user, content_object=published_article)
        
        url = reverse("like-list")
        data = {
            "content_type": "articles.article",
            "object_id": published_article.id
        }
        response = authenticated_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_delete_own_like(self, authenticated_client, user, published_article):
        like = LikeFactory(user=user, content_object=published_article)
        
        url = reverse("like-detail", args=[like.id])
        response = authenticated_client.delete(url)
        
        assert response.status_code == status.HTTP_204_NO_CONTENT
        
        published_article.refresh_from_db()
        assert published_article.like_count == 0

    def test_delete_other_user_like_forbidden(self, api_client, user2, user, published_article):
        like = LikeFactory(user=user, content_object=published_article)
        client = api_client
        client.force_authenticate(user=user2)
        
        url = reverse("like-detail", args=[like.id])
        response = client.delete(url)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_delete_like_as_admin(self, admin_authenticated_client, user, published_article):
        like = LikeFactory(user=user, content_object=published_article)
        
        url = reverse("like-detail", args=[like.id])
        response = admin_authenticated_client.delete(url)
        
        assert response.status_code == status.HTTP_204_NO_CONTENT


@pytest.mark.django_db
class TestLikeFiltering:
    def test_filter_by_content_type_and_object_id(self, api_client, user, user2, published_article):
        other_article = PublishedArticleFactory()
        LikeFactory(user=user, content_object=published_article)
        LikeFactory(user=user2, content_object=published_article)
        LikeFactory(user=user, content_object=other_article)
        
        url = reverse("like-list")
        response = api_client.get(url, {"content_type": "articles.article", "object_id": published_article.id})
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["count"] == 2

    def test_filter_by_user(self, api_client, user, user2, published_article):
        other_article = PublishedArticleFactory()
        LikeFactory(user=user, content_object=published_article)
        LikeFactory(user=user2, content_object=published_article)
        
        url = reverse("like-list")
        response = api_client.get(url, {"user": user.id})
        
        assert response.data["count"] == 1

    def test_filter_invalid_content_type(self, api_client, published_article):
        url = reverse("like-list")
        response = api_client.get(url, {"content_type": "invalid.type", "object_id": published_article.id})
        
        assert response.status_code == status.HTTP_200_OK


@pytest.mark.django_db
class TestLikeValidation:
    def test_like_unpublished_article_forbidden(self, authenticated_client, article):
        url = reverse("like-list")
        data = {
            "content_type": "articles.article",
            "object_id": article.id
        }
        response = authenticated_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_like_nonexistent_object(self, authenticated_client):
        url = reverse("like-list")
        data = {
            "content_type": "articles.article",
            "object_id": 999999
        }
        response = authenticated_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_like_invalid_content_type_format(self, authenticated_client, published_article):
        url = reverse("like-list")
        data = {
            "content_type": "invalidformat",
            "object_id": published_article.id
        }
        response = authenticated_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_like_invalid_content_type_model(self, authenticated_client, published_article):
        url = reverse("like-list")
        data = {
            "content_type": "articles.invalidmodel",
            "object_id": published_article.id
        }
        response = authenticated_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestLikeCheckAction:
    def test_check_like_authenticated_liked(self, authenticated_client, user, published_article):
        LikeFactory(user=user, content_object=published_article)
        
        url = reverse("like-check")
        response = authenticated_client.get(
            url,
            {"content_type": "articles.article", "object_id": published_article.id}
        )
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["liked"] == True

    def test_check_like_authenticated_not_liked(self, authenticated_client, published_article):
        url = reverse("like-check")
        response = authenticated_client.get(
            url,
            {"content_type": "articles.article", "object_id": published_article.id}
        )
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["liked"] == False

    def test_check_like_anonymous(self, api_client, published_article):
        url = reverse("like-check")
        response = api_client.get(
            url,
            {"content_type": "articles.article", "object_id": published_article.id}
        )
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["liked"] == False

    def test_check_like_missing_params(self, authenticated_client):
        url = reverse("like-check")
        response = authenticated_client.get(url)
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_check_like_invalid_content_type(self, authenticated_client, published_article):
        url = reverse("like-check")
        response = authenticated_client.get(
            url,
            {"content_type": "invalid", "object_id": published_article.id}
        )
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestLikeModel:
    def test_like_unique_constraint(self, user, published_article):
        LikeFactory(user=user, content_object=published_article)
        
        with pytest.raises(Exception):
            LikeFactory(user=user, content_object=published_article)
