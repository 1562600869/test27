from rest_framework import serializers

from .models import Comment
from apps.users.serializers import UserSerializer


class CommentReplySerializer(serializers.ModelSerializer):
    author = UserSerializer(read_only=True)
    can_edit = serializers.SerializerMethodField()

    class Meta:
        model = Comment
        fields = (
            "id", "article", "author", "content", "level",
            "created_at", "updated_at", "is_deleted", "can_edit"
        )
        read_only_fields = (
            "id", "article", "author", "level",
            "created_at", "updated_at", "is_deleted"
        )

    def get_can_edit(self, obj):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            return obj.can_be_edited_by(request.user)
        return False


class CommentSerializer(serializers.ModelSerializer):
    author = UserSerializer(read_only=True)
    replies = serializers.SerializerMethodField()
    can_edit = serializers.SerializerMethodField()
    can_have_replies = serializers.ReadOnlyField()

    class Meta:
        model = Comment
        fields = (
            "id", "article", "parent", "author", "content", "level",
            "created_at", "updated_at", "is_deleted", "can_edit",
            "can_have_replies", "replies"
        )
        read_only_fields = (
            "id", "author", "level",
            "created_at", "updated_at", "is_deleted"
        )

    def get_replies(self, obj):
        if obj.is_root and obj.replies.exists():
            replies = obj.replies.filter(is_deleted=False).order_by("created_at")
            return CommentReplySerializer(
                replies,
                many=True,
                context=self.context
            ).data
        return []

    def get_can_edit(self, obj):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            return obj.can_be_edited_by(request.user)
        return False

    def validate_parent(self, value):
        if value:
            if not value.can_have_replies:
                raise serializers.ValidationError(
                    f"Maximum nesting level ({Comment.MAX_NESTING_LEVEL}) exceeded"
                )
        return value


class CommentUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Comment
        fields = ("content",)
