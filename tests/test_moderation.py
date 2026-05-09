import pytest
import responses
from django.urls import reverse
from rest_framework import status
from unittest.mock import patch

from .factories import ArticleFactory
from apps.articles.models import Article
from apps.common.moderation import (
    ModerationService,
    ModerationTimeoutError,
    ModerationAPIError
)


@pytest.mark.django_db
class TestArticlePublish:
    @responses.activate
    def test_publish_article_approved(self, authenticated_client, article):
        responses.add(
            responses.POST,
            "https://api.example.com/moderate",
            json={"status": "approved"},
            status=200
        )
        
        url = reverse("article-publish", args=[article.id])
        response = authenticated_client.post(url, format="json")
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == Article.PUBLISHED
        
        article.refresh_from_db()
        assert article.status == Article.PUBLISHED
        assert article.published_at is not None

    @responses.activate
    def test_publish_article_rejected(self, authenticated_client, article):
        responses.add(
            responses.POST,
            "https://api.example.com/moderate",
            json={"status": "rejected"},
            status=200
        )
        
        url = reverse("article-publish", args=[article.id])
        response = authenticated_client.post(url, format="json")
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == Article.REJECTED
        
        article.refresh_from_db()
        assert article.status == Article.REJECTED

    def test_publish_already_published_article(self, authenticated_client, published_article):
        url = reverse("article-publish", args=[published_article.id])
        response = authenticated_client.post(url, format="json")
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_publish_rejected_article(self, authenticated_client, user):
        rejected_article = ArticleFactory(author=user, status=Article.REJECTED)
        
        url = reverse("article-publish", args=[rejected_article.id])
        response = authenticated_client.post(url, format="json")
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_publish_other_user_article_forbidden(self, api_client, article, user2):
        client = api_client
        client.force_authenticate(user=user2)
        
        url = reverse("article-publish", args=[article.id])
        response = client.post(url, format="json")
        
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_publish_as_admin(self, admin_authenticated_client, article):
        with patch("apps.articles.views.ModerationService") as mock_service:
            instance = mock_service.return_value
            instance.moderate.return_value = ModerationService.APPROVED
            
            url = reverse("article-publish", args=[article.id])
            response = admin_authenticated_client.post(url, format="json")
            
            assert response.status_code == status.HTTP_200_OK


class TestModerationService:
    @responses.activate
    def test_moderation_approved(self):
        responses.add(
            responses.POST,
            "https://api.example.com/moderate",
            json={"status": "approved"},
            status=200
        )
        
        service = ModerationService()
        result = service.moderate("Test content")
        
        assert result == ModerationService.APPROVED

    @responses.activate
    def test_moderation_rejected(self):
        responses.add(
            responses.POST,
            "https://api.example.com/moderate",
            json={"status": "rejected"},
            status=200
        )
        
        service = ModerationService()
        result = service.moderate("Bad content")
        
        assert result == ModerationService.REJECTED

    @responses.activate
    def test_moderation_400_rejected(self):
        responses.add(
            responses.POST,
            "https://api.example.com/moderate",
            json={"error": "Invalid content"},
            status=400
        )
        
        service = ModerationService()
        result = service.moderate("Bad content")
        
        assert result == ModerationService.REJECTED

    @responses.activate
    def test_moderation_timeout(self):
        def request_callback(request):
            raise Exception("Timeout")
        
        responses.add(
            responses.POST,
            "https://api.example.com/moderate",
            body=request_callback
        )
        
        with patch("requests.post") as mock_post:
            mock_post.side_effect = __import__("requests").exceptions.Timeout
            
            service = ModerationService()
            with pytest.raises(ModerationTimeoutError):
                service.moderate("Test content")

    @responses.activate
    def test_moderation_api_error(self):
        with patch("requests.post") as mock_post:
            mock_post.side_effect = __import__("requests").exceptions.ConnectionError("Connection failed")
            
            service = ModerationService()
            with pytest.raises(ModerationAPIError):
                service.moderate("Test content")

    @responses.activate
    def test_moderation_500_error(self):
        responses.add(
            responses.POST,
            "https://api.example.com/moderate",
            json={"error": "Internal server error"},
            status=500
        )
        
        service = ModerationService()
        with pytest.raises(ModerationAPIError):
            service.moderate("Test content")

    def test_moderation_empty_text_approved(self):
        service = ModerationService()
        result = service.moderate("")
        
        assert result == ModerationService.APPROVED

    @responses.activate
    def test_moderation_custom_url_and_key(self):
        responses.add(
            responses.POST,
            "https://custom-api.com/moderate",
            json={"status": "approved"},
            status=200
        )
        
        service = ModerationService(
            url="https://custom-api.com/moderate",
            api_key="custom-key",
            timeout=10
        )
        result = service.moderate("Test content")
        
        assert result == ModerationService.APPROVED
