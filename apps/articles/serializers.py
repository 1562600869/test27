from rest_framework import serializers
from django.utils import timezone

from .models import Article
from apps.users.serializers import UserSerializer


class ArticleSerializer(serializers.ModelSerializer):
    author = UserSerializer(read_only=True)
    author_id = serializers.IntegerField(write_only=True, required=False)
    can_edit = serializers.SerializerMethodField()

    class Meta:
        model = Article
        fields = (
            "id", "title", "content", "summary", "author", "author_id",
            "status", "created_at", "updated_at", "published_at",
            "view_count", "like_count", "comment_count", "can_edit"
        )
        read_only_fields = (
            "id", "author", "created_at", "updated_at", "published_at",
            "view_count", "like_count", "comment_count"
        )

    def get_can_edit(self, obj):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            return obj.can_be_edited_by(request.user)
        return False


class ArticleCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Article
        fields = ("title", "content", "summary", "status")

    def validate_status(self, value):
        if value == Article.PUBLISHED:
            raise serializers.ValidationError(
                "Cannot create article with published status directly. "
                "Use 'publish' action."
            )
        if value == Article.REJECTED:
            raise serializers.ValidationError(
                "Cannot create article with rejected status."
            )
        return value


class ArticleUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Article
        fields = ("title", "content", "summary", "status")

    def validate_status(self, value):
        current_status = self.instance.status if self.instance else None
        if current_status == Article.PUBLISHED and value != Article.PUBLISHED:
            raise serializers.ValidationError(
                "Published articles cannot be changed to draft or pending."
            )
        if value == Article.PUBLISHED:
            raise serializers.ValidationError(
                "Cannot change status to published directly. Use 'publish' action."
            )
        return value


class ArticlePublishSerializer(serializers.Serializer):
    pass
