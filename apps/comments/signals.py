from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.db.models import F

from .models import Comment
from apps.articles.models import Article


@receiver(post_save, sender=Comment)
def update_comment_count_on_create(sender, instance, created, **kwargs):
    if created and not instance.is_deleted:
        Article.objects.filter(id=instance.article_id).update(
            comment_count=F("comment_count") + 1
        )


@receiver(post_save, sender=Comment)
def update_comment_count_on_soft_delete(sender, instance, **kwargs):
    if kwargs.get("update_fields"):
        if "is_deleted" in kwargs["update_fields"]:
            if instance.is_deleted:
                Article.objects.filter(id=instance.article_id).update(
                    comment_count=F("comment_count") - 1
                )
            else:
                Article.objects.filter(id=instance.article_id).update(
                    comment_count=F("comment_count") + 1
                )


@receiver(post_delete, sender=Comment)
def update_comment_count_on_delete(sender, instance, **kwargs):
    if not instance.is_deleted:
        Article.objects.filter(id=instance.article_id).update(
            comment_count=F("comment_count") - 1
        )
