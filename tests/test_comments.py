import pytest
from django.urls import reverse
from rest_framework import status

from .factories import CommentFactory, PublishedArticleFactory, UserFactory
from apps.comments.models import Comment
from apps.articles.models import Article


@pytest.mark.django_db
class TestCommentPermissions:
    def test_list_comments_anonymous(self, api_client, published_article, user):
        CommentFactory(article=published_article, author=user)
        CommentFactory(article=published_article, author=user)
        
        url = reverse("comment-list")
        response = api_client.get(url, {"article": published_article.id})
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["count"] == 2

    def test_list_comments_by_article(self, api_client, published_article, user, user2):
        other_article = PublishedArticleFactory(author=user2)
        CommentFactory(article=published_article, author=user)
        CommentFactory(article=other_article, author=user2)
        
        url = reverse("comment-list")
        response = api_client.get(url, {"article": published_article.id})
        
        assert response.data["count"] == 1

    def test_retrieve_comment_anonymous(self, api_client, comment):
        url = reverse("comment-detail", args=[comment.id])
        response = api_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["content"] == comment.content

    def test_create_comment_authenticated(self, authenticated_client, published_article):
        url = reverse("comment-list")
        data = {
            "article": published_article.id,
            "content": "Test comment"
        }
        response = authenticated_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["content"] == "Test comment"
        
        published_article.refresh_from_db()
        assert published_article.comment_count == 1

    def test_create_comment_anonymous_forbidden(self, api_client, published_article):
        url = reverse("comment-list")
        data = {
            "article": published_article.id,
            "content": "Test comment"
        }
        response = api_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_update_own_comment(self, authenticated_client, comment):
        url = reverse("comment-detail", args=[comment.id])
        data = {"content": "Updated comment"}
        response = authenticated_client.patch(url, data, format="json")
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["content"] == "Updated comment"

    def test_update_other_user_comment_forbidden(self, api_client, comment, user2):
        client = api_client
        client.force_authenticate(user=user2)
        url = reverse("comment-detail", args=[comment.id])
        data = {"content": "Hacked"}
        response = client.patch(url, data, format="json")
        
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_update_comment_as_admin(self, admin_authenticated_client, comment):
        url = reverse("comment-detail", args=[comment.id])
        data = {"content": "Admin updated"}
        response = admin_authenticated_client.patch(url, data, format="json")
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["content"] == "Admin updated"

    def test_delete_own_comment(self, authenticated_client, comment, published_article):
        url = reverse("comment-detail", args=[comment.id])
        response = authenticated_client.delete(url)
        
        assert response.status_code == status.HTTP_204_NO_CONTENT
        
        comment.refresh_from_db()
        assert comment.is_deleted == True
        
        published_article.refresh_from_db()
        assert published_article.comment_count == 0

    def test_delete_other_user_comment_forbidden(self, api_client, comment, user2):
        client = api_client
        client.force_authenticate(user=user2)
        url = reverse("comment-detail", args=[comment.id])
        response = client.delete(url)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_delete_comment_as_admin(self, admin_authenticated_client, comment):
        url = reverse("comment-detail", args=[comment.id])
        response = admin_authenticated_client.delete(url)
        
        assert response.status_code == status.HTTP_204_NO_CONTENT


@pytest.mark.django_db
class TestCommentNesting:
    def test_create_root_comment(self, authenticated_client, published_article):
        url = reverse("comment-list")
        data = {
            "article": published_article.id,
            "content": "Root comment"
        }
        response = authenticated_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["level"] == 0
        assert response.data["can_have_replies"] == True

    def test_create_reply_to_root_comment(self, authenticated_client, comment):
        url = reverse("comment-list")
        data = {
            "article": comment.article.id,
            "parent": comment.id,
            "content": "Reply to root"
        }
        response = authenticated_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["level"] == 1
        assert response.data["can_have_replies"] == False

    def test_create_reply_to_reply_forbidden(self, authenticated_client, user, published_article):
        root_comment = CommentFactory(article=published_article, author=user, parent=None, level=0)
        reply_comment = CommentFactory(article=published_article, author=user, parent=root_comment, level=1)
        
        url = reverse("comment-list")
        data = {
            "article": published_article.id,
            "parent": reply_comment.id,
            "content": "Reply to reply"
        }
        response = authenticated_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_comments_list_includes_replies(self, authenticated_client, user, published_article):
        root_comment = CommentFactory(article=published_article, author=user, parent=None, level=0)
        reply_comment = CommentFactory(article=published_article, author=user, parent=root_comment, level=1)
        
        url = reverse("comment-list")
        response = authenticated_client.get(url, {"article": published_article.id})
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["count"] == 1
        assert len(response.data["results"]) == 1
        assert len(response.data["results"][0]["replies"]) == 1
        assert response.data["results"][0]["replies"][0]["id"] == reply_comment.id

    def test_deleted_comments_not_in_list(self, authenticated_client, user, published_article):
        CommentFactory(article=published_article, author=user, is_deleted=True)
        CommentFactory(article=published_article, author=user, is_deleted=False)
        
        url = reverse("comment-list")
        response = authenticated_client.get(url, {"article": published_article.id})
        
        assert response.data["count"] == 1


@pytest.mark.django_db
class TestCommentModel:
    def test_comment_model_properties(self, user, published_article):
        root_comment = CommentFactory(article=published_article, author=user, parent=None)
        
        assert root_comment.is_root == True
        assert root_comment.can_have_replies == True

    def test_comment_nesting_limit(self, user, published_article):
        root = CommentFactory(article=published_article, author=user, parent=None, level=0)
        
        with pytest.raises(ValueError):
            CommentFactory(
                article=published_article,
                author=user,
                parent=CommentFactory(
                    article=published_article,
                    author=user,
                    parent=root,
                    level=1
                ),
                level=2
            )

    def test_can_be_edited_by_owner(self, comment, user):
        assert comment.can_be_edited_by(user) == True

    def test_can_be_edited_by_admin(self, comment, admin_user):
        assert comment.can_be_edited_by(admin_user) == True

    def test_cannot_be_edited_by_other_user(self, comment, user2):
        assert comment.can_be_edited_by(user2) == False
