import factory
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.articles.models import Article
from apps.comments.models import Comment
from apps.likes.models import Like

User = get_user_model()


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User

    username = factory.Sequence(lambda n: f"user{n}")
    email = factory.LazyAttribute(lambda obj: f"{obj.username}@example.com")
    password = factory.PostGenerationMethodCall("set_password", "testpass123")
    first_name = factory.Faker("first_name")
    last_name = factory.Faker("last_name")
    is_staff = False
    is_active = True


class AdminFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User

    username = factory.Sequence(lambda n: f"admin{n}")
    email = factory.LazyAttribute(lambda obj: f"{obj.username}@example.com")
    password = factory.PostGenerationMethodCall("set_password", "adminpass123")
    first_name = factory.Faker("first_name")
    last_name = factory.Faker("last_name")
    is_staff = True
    is_superuser = True
    is_active = True


class ArticleFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Article

    title = factory.Faker("sentence", nb_words=10)
    content = factory.Faker("paragraph", nb_sentences=20)
    summary = factory.Faker("sentence", nb_words=20)
    author = factory.SubFactory(UserFactory)
    status = Article.DRAFT
    view_count = 0
    like_count = 0
    comment_count = 0


class PublishedArticleFactory(ArticleFactory):
    status = Article.PUBLISHED
    published_at = factory.LazyFunction(timezone.now)


class CommentFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Comment

    article = factory.SubFactory(PublishedArticleFactory)
    author = factory.SubFactory(UserFactory)
    parent = None
    content = factory.Faker("paragraph", nb_sentences=3)
    is_deleted = False


class LikeFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Like

    user = factory.SubFactory(UserFactory)
    content_object = factory.SubFactory(PublishedArticleFactory)
