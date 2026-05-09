from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.db.models import F

from .models import Like
from apps.articles.models import Article


@receiver(post_save, sender=Like)
def update_like_count_on_create(sender, instance, created, **kwargs):
    if created:
        model_class = instance.content_type.model_class()
        if model_class == Article:
            Article.objects.filter(id=instance.object_id).update(
                like_count=F("like_count") + 1
            )


@receiver(post_delete, sender=Like)
def update_like_count_on_delete(sender, instance, **kwargs):
    model_class = instance.content_type.model_class()
    if model_class == Article:
        Article.objects.filter(id=instance.object_id).update(
            like_count=F("like_count") - 1
        )
