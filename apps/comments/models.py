from django.db import models
from django.contrib.auth import get_user_model

from apps.articles.models import Article

User = get_user_model()


class Comment(models.Model):
    MAX_NESTING_LEVEL = 1

    article = models.ForeignKey(Article, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="comments")
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        related_name="replies",
        null=True,
        blank=True
    )
    content = models.TextField()
    level = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_deleted = models.BooleanField(default=False)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["article"]),
            models.Index(fields=["parent"]),
            models.Index(fields=["-created_at"]),
        ]

    def __str__(self):
        return f"Comment by {self.author.username} on {self.article.title}"

    def save(self, *args, **kwargs):
        if self.parent:
            if self.parent.level >= self.MAX_NESTING_LEVEL:
                raise ValueError(f"Maximum nesting level ({self.MAX_NESTING_LEVEL}) exceeded")
            self.level = self.parent.level + 1
        else:
            self.level = 0
        super().save(*args, **kwargs)

    @property
    def is_root(self):
        return self.parent is None

    @property
    def can_have_replies(self):
        return self.level < self.MAX_NESTING_LEVEL

    def can_be_edited_by(self, user):
        if user.is_staff:
            return True
        return self.author == user
