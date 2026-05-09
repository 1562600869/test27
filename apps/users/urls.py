from django.urls import path

from .views import (
    UserRegistrationView,
    UserListView,
    UserDetailView,
    CurrentUserView
)

urlpatterns = [
    path("register/", UserRegistrationView.as_view(), name="user-register"),
    path("me/", CurrentUserView.as_view(), name="current-user"),
    path("", UserListView.as_view(), name="user-list"),
    path("<int:pk>/", UserDetailView.as_view(), name="user-detail"),
]
