import django_filters
from django.db.models import Q
from .models import Article


class ArticleFilter(django_filters.FilterSet):
    author = django_filters.NumberFilter(field_name="author_id")
    status = django_filters.ChoiceFilter(choices=Article.STATUS_CHOICES)
    created_after = django_filters.DateTimeFilter(field_name="created_at", lookup_expr="gte")
    created_before = django_filters.DateTimeFilter(field_name="created_at", lookup_expr="lte")
    published_after = django_filters.DateTimeFilter(field_name="published_at", lookup_expr="gte")
    published_before = django_filters.DateTimeFilter(field_name="published_at", lookup_expr="lte")
    search = django_filters.CharFilter(method="filter_search")
    is_published = django_filters.BooleanFilter(method="filter_is_published")

    class Meta:
        model = Article
        fields = ["author", "status"]

    def filter_search(self, queryset, name, value):
        return queryset.filter(
            Q(title__icontains=value) |
            Q(content__icontains=value) |
            Q(summary__icontains=value)
        )

    def filter_is_published(self, queryset, name, value):
        if value:
            return queryset.filter(status=Article.PUBLISHED)
        return queryset.exclude(status=Article.PUBLISHED)
