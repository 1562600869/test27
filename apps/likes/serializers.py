from rest_framework import serializers
from django.contrib.contenttypes.models import ContentType

from .models import Like
from apps.users.serializers import UserSerializer


class LikeSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    content_type = serializers.CharField(write_only=True)
    object_id = serializers.IntegerField(write_only=True)

    class Meta:
        model = Like
        fields = ("id", "user", "content_type", "object_id", "created_at")
        read_only_fields = ("id", "user", "created_at")

    def validate(self, attrs):
        content_type_str = attrs.get("content_type")
        object_id = attrs.get("object_id")

        try:
            app_label, model = content_type_str.split(".")
            content_type = ContentType.objects.get(app_label=app_label, model=model)
        except ValueError:
            raise serializers.ValidationError(
                "Invalid content_type format. Use 'app_label.model' format."
            )
        except ContentType.DoesNotExist:
            raise serializers.ValidationError("Invalid content_type.")

        model_class = content_type.model_class()
        try:
            obj = model_class.objects.get(id=object_id)
        except model_class.DoesNotExist:
            raise serializers.ValidationError(f"{model_class.__name__} with id {object_id} does not exist.")

        if hasattr(model_class, "status"):
            from apps.articles.models import Article
            if model_class == Article and obj.status != Article.PUBLISHED:
                raise serializers.ValidationError("Cannot like unpublished articles.")

        user = self.context["request"].user
        if user.is_authenticated:
            if Like.objects.filter(
                user=user,
                content_type=content_type,
                object_id=object_id
            ).exists():
                raise serializers.ValidationError("You have already liked this object.")

        attrs["content_type"] = content_type
        return attrs

    def create(self, validated_data):
        validated_data["user"] = self.context["request"].user
        return super().create(validated_data)
