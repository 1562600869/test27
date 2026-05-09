from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter

from .models import Article
from .serializers import (
    ArticleSerializer,
    ArticleCreateSerializer,
    ArticleUpdateSerializer,
    ArticlePublishSerializer
)
from .filters import ArticleFilter
from apps.common.moderation import ModerationService, ModerationError


class IsAuthorOrAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user.is_authenticated

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        if request.user.is_staff:
            return True
        return obj.author == request.user


class CanPublish(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.user.is_staff:
            return True
        return obj.author == request.user


class ArticlePagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100


class ArticleViewSet(viewsets.ModelViewSet):
    queryset = Article.objects.all()
    serializer_class = ArticleSerializer
    pagination_class = ArticlePagination
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_class = ArticleFilter
    ordering_fields = ["created_at", "updated_at", "published_at", "view_count", "like_count", "comment_count", "title"]
    ordering = ["-created_at"]

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user

        if user.is_staff:
            return queryset

        if user.is_authenticated:
            return queryset.filter(
                status=Article.PUBLISHED
            ) | queryset.filter(
                author=user
            )

        return queryset.filter(status=Article.PUBLISHED)

    def get_permissions(self):
        if self.action == "list":
            permission_classes = [permissions.AllowAny]
        elif self.action == "retrieve":
            permission_classes = [permissions.AllowAny]
        elif self.action == "create":
            permission_classes = [permissions.IsAuthenticated]
        elif self.action in ["update", "partial_update", "destroy"]:
            permission_classes = [IsAuthorOrAdmin]
        elif self.action == "publish":
            permission_classes = [CanPublish]
        else:
            permission_classes = [permissions.IsAuthenticated]
        return [permission() for permission in permission_classes]

    def get_serializer_class(self):
        if self.action == "create":
            return ArticleCreateSerializer
        elif self.action in ["update", "partial_update"]:
            return ArticleUpdateSerializer
        elif self.action == "publish":
            return ArticlePublishSerializer
        return ArticleSerializer

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.status == Article.PUBLISHED:
            instance.view_count += 1
            instance.save(update_fields=["view_count"])
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    @action(detail=True, methods=["post"], serializer_class=ArticlePublishSerializer)
    def publish(self, request, pk=None):
        article = self.get_object()

        if article.status == Article.PUBLISHED:
            return Response(
                {"detail": "Article is already published."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if article.status == Article.REJECTED:
            return Response(
                {"detail": "Rejected articles cannot be published."},
                status=status.HTTP_400_BAD_REQUEST
            )

        moderation_service = ModerationService()
        text_to_moderate = f"{article.title}\n{article.summary or ''}\n{article.content}"

        try:
            result = moderation_service.moderate(text_to_moderate)
        except ModerationError as e:
            article.status = Article.PENDING
            article.moderation_result = str(e)
            article.save()
            return Response(
                {"detail": f"Moderation failed: {str(e)}", "status": Article.PENDING},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )

        if result == ModerationService.APPROVED:
            article.status = Article.PUBLISHED
            article.published_at = timezone.now()
            article.moderation_result = "Approved"
        else:
            article.status = Article.REJECTED
            article.moderation_result = "Rejected by moderation"

        article.save()
        serializer = self.get_serializer_class()
        return Response(
            {
                "detail": f"Article {article.status}",
                "status": article.status
            },
            status=status.HTTP_200_OK
        )
