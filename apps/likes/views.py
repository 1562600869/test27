from rest_framework import viewsets, permissions, status
from rest_framework.response import Response
from rest_framework.decorators import action
from django.contrib.contenttypes.models import ContentType
from django.db.models import F

from .models import Like
from .serializers import LikeSerializer
from apps.articles.models import Article


class IsOwnerOrAdmin(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.user.is_staff:
            return True
        return obj.user == request.user


class LikeViewSet(viewsets.ModelViewSet):
    queryset = Like.objects.all()
    serializer_class = LikeSerializer

    def get_permissions(self):
        if self.action in ["list", "retrieve", "check"]:
            permission_classes = [permissions.AllowAny]
        elif self.action == "create":
            permission_classes = [permissions.IsAuthenticated]
        elif self.action in ["destroy"]:
            permission_classes = [IsOwnerOrAdmin]
        elif self.action in ["update", "partial_update"]:
            permission_classes = [permissions.IsAuthenticated]
        else:
            permission_classes = [permissions.IsAdminUser]
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        queryset = super().get_queryset()
        
        content_type = self.request.query_params.get("content_type")
        object_id = self.request.query_params.get("object_id")
        user_id = self.request.query_params.get("user")

        if content_type:
            try:
                app_label, model = content_type.split(".")
                ct = ContentType.objects.get(app_label=app_label, model=model)
                queryset = queryset.filter(content_type=ct)
            except (ValueError, ContentType.DoesNotExist):
                pass

        if object_id:
            queryset = queryset.filter(object_id=object_id)

        if user_id:
            queryset = queryset.filter(user_id=user_id)

        return queryset

    def perform_create(self, serializer):
        serializer.save()

    def perform_destroy(self, instance):
        instance.delete()

    def update(self, request, *args, **kwargs):
        return Response(
            {"detail": "Method 'PUT' not allowed."},
            status=status.HTTP_405_METHOD_NOT_ALLOWED
        )

    def partial_update(self, request, *args, **kwargs):
        return Response(
            {"detail": "Method 'PATCH' not allowed."},
            status=status.HTTP_405_METHOD_NOT_ALLOWED
        )

    @action(detail=False, methods=["get"])
    def check(self, request):
        content_type = request.query_params.get("content_type")
        object_id = request.query_params.get("object_id")
        
        if not content_type or not object_id:
            return Response(
                {"detail": "content_type and object_id are required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not request.user.is_authenticated:
            return Response({"liked": False})

        try:
            app_label, model = content_type.split(".")
            ct = ContentType.objects.get(app_label=app_label, model=model)
        except (ValueError, ContentType.DoesNotExist):
            return Response(
                {"detail": "Invalid content_type."},
                status=status.HTTP_400_BAD_REQUEST
            )

        liked = Like.objects.filter(
            user=request.user,
            content_type=ct,
            object_id=object_id
        ).exists()

        return Response({"liked": liked})
