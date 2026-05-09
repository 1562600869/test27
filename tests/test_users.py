import pytest
from django.urls import reverse
from rest_framework import status

from .factories import UserFactory, AdminFactory


@pytest.mark.django_db
class TestUserRegistration:
    def test_register_user_success(self, api_client):
        url = reverse("user-register")
        data = {
            "username": "newuser",
            "email": "newuser@example.com",
            "password": "StrongPass123!",
            "password2": "StrongPass123!",
            "first_name": "New",
            "last_name": "User"
        }
        response = api_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["username"] == "newuser"
        assert "password" not in response.data

    def test_register_user_password_mismatch(self, api_client):
        url = reverse("user-register")
        data = {
            "username": "newuser",
            "email": "newuser@example.com",
            "password": "StrongPass123!",
            "password2": "DifferentPass123!",
        }
        response = api_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_register_user_duplicate_username(self, api_client, user):
        url = reverse("user-register")
        data = {
            "username": user.username,
            "email": "different@example.com",
            "password": "StrongPass123!",
            "password2": "StrongPass123!",
        }
        response = api_client.post(url, data, format="json")
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestCurrentUserView:
    def test_get_current_user_authenticated(self, authenticated_client, user):
        url = reverse("current-user")
        response = authenticated_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["username"] == user.username

    def test_get_current_user_anonymous(self, api_client):
        url = reverse("current-user")
        response = api_client.get(url)
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_update_current_user(self, authenticated_client, user):
        url = reverse("current-user")
        data = {
            "first_name": "Updated",
            "last_name": "Name"
        }
        response = authenticated_client.patch(url, data, format="json")
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["first_name"] == "Updated"


@pytest.mark.django_db
class TestUserListView:
    def test_list_users_as_admin(self, admin_authenticated_client, user, user2):
        url = reverse("user-list")
        response = admin_authenticated_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK

    def test_list_users_as_regular_user_forbidden(self, authenticated_client):
        url = reverse("user-list")
        response = authenticated_client.get(url)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_list_users_as_anonymous_forbidden(self, api_client):
        url = reverse("user-list")
        response = api_client.get(url)
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
class TestUserDetailView:
    def test_retrieve_user_as_owner(self, authenticated_client, user):
        url = reverse("user-detail", args=[user.id])
        response = authenticated_client.get(url)
        
        assert response.status_code == status.HTTP_200_OK
        assert response.data["username"] == user.username

    def test_retrieve_user_as_other_user(self, api_client, user, user2):
        client = api_client
        client.force_authenticate(user=user2)
        url = reverse("user-detail", args=[user.id])
        response = client.get(url)
        
        assert response.status_code == status.HTTP_200_OK

    def test_update_self_as_owner(self, authenticated_client, user):
        url = reverse("user-detail", args=[user.id])
        data = {"bio": "New bio"}
        response = authenticated_client.patch(url, data, format="json")
        
        assert response.status_code == status.HTTP_200_OK

    def test_update_other_user_forbidden(self, api_client, user, user2):
        client = api_client
        client.force_authenticate(user=user2)
        url = reverse("user-detail", args=[user.id])
        data = {"bio": "Hacked bio"}
        response = client.patch(url, data, format="json")
        
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_update_other_user_as_admin(self, admin_authenticated_client, user):
        url = reverse("user-detail", args=[user.id])
        data = {"bio": "Admin updated bio"}
        response = admin_authenticated_client.patch(url, data, format="json")
        
        assert response.status_code == status.HTTP_200_OK
