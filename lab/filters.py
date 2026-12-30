from django.db.models import Exists, OuterRef, Q
from django_filters import rest_framework as filters

from .models import (
    Album,
    Artist,
    ArtistProfile,
    Customer,
    Genre,
    Label,
    Order,
    OrderItem,
    Playlist,
    PlaylistTrack,
    Review,
    Tag,
    Track,
)


def filter_exists(queryset, related, value):
    """Mantém as linhas que têm (value=True) ou não têm registros relacionados."""
    condition = Exists(related)
    return queryset.filter(condition if value else ~condition)


class LabelFilter(filters.FilterSet):
    country = filters.CharFilter(lookup_expr="iexact")
    founded_year_min = filters.NumberFilter(field_name="founded_year", lookup_expr="gte")
    founded_year_max = filters.NumberFilter(field_name="founded_year", lookup_expr="lte")

    class Meta:
        model = Label
        fields = ["country", "is_active"]


class GenreFilter(filters.FilterSet):
    is_root = filters.BooleanFilter(field_name="parent", lookup_expr="isnull")
    parent_slug = filters.CharFilter(field_name="parent__slug")

    class Meta:
        model = Genre
        fields = ["parent", "slug"]


class TagFilter(filters.FilterSet):
    class Meta:
        model = Tag
        fields = ["slug"]


class ArtistFilter(filters.FilterSet):
    country = filters.CharFilter(lookup_expr="iexact")
    formed_year_min = filters.NumberFilter(field_name="formed_year", lookup_expr="gte")
    formed_year_max = filters.NumberFilter(field_name="formed_year", lookup_expr="lte")
    has_label = filters.BooleanFilter(field_name="label", lookup_expr="isnull", exclude=True)
    has_profile = filters.BooleanFilter(field_name="profile", lookup_expr="isnull", exclude=True)
    has_albums = filters.BooleanFilter(method="filter_has_albums")

    class Meta:
        model = Artist
        fields = ["country", "is_active", "label"]

    def filter_has_albums(self, queryset, name, value):
        return filter_exists(queryset, Album.objects.filter(artist=OuterRef("pk")), value)


class ArtistProfileFilter(filters.FilterSet):
    members_min = filters.NumberFilter(field_name="members_count", lookup_expr="gte")
    members_max = filters.NumberFilter(field_name="members_count", lookup_expr="lte")
    # Lookup dentro do JSONField.
    city = filters.CharFilter(field_name="metadata__origin_city", lookup_expr="icontains")
    has_website = filters.BooleanFilter(method="filter_has_website")

    class Meta:
        model = ArtistProfile
        fields = ["artist"]

    def filter_has_website(self, queryset, name, value):
        return queryset.exclude(website="") if value else queryset.filter(website="")


class AlbumFilter(filters.FilterSet):
    price_min = filters.NumberFilter(field_name="price", lookup_expr="gte")
    price_max = filters.NumberFilter(field_name="price", lookup_expr="lte")
    year_min = filters.NumberFilter(field_name="year", lookup_expr="gte")
    year_max = filters.NumberFilter(field_name="year", lookup_expr="lte")
    rating_min = filters.NumberFilter(field_name="average_rating", lookup_expr="gte")
    genre = filters.CharFilter(method="filter_genre", label="Gênero (slug, com subgêneros)")
    tag = filters.CharFilter(field_name="tags__slug")
    in_stock = filters.BooleanFilter(method="filter_in_stock")
    has_reviews = filters.BooleanFilter(method="filter_has_reviews")

    class Meta:
        model = Album
        fields = ["format", "artist", "label"]

    def filter_genre(self, queryset, name, value):
        # Um álbum pode casar por vários gêneros da árvore: distinct() evita repetição.
        return queryset.filter(genres__in=Genre.objects.with_descendants(value)).distinct()

    def filter_in_stock(self, queryset, name, value):
        return queryset.filter(Q(stock__gt=0) if value else Q(stock=0))

    def filter_has_reviews(self, queryset, name, value):
        return filter_exists(queryset, Review.objects.filter(album=OuterRef("pk")), value)


class TrackFilter(filters.FilterSet):
    artist = filters.NumberFilter(field_name="album__artist")
    duration_min = filters.NumberFilter(field_name="duration_seconds", lookup_expr="gte")
    duration_max = filters.NumberFilter(field_name="duration_seconds", lookup_expr="lte")
    plays_min = filters.NumberFilter(field_name="plays_count", lookup_expr="gte")

    class Meta:
        model = Track
        fields = ["album", "is_explicit"]


class PlaylistFilter(filters.FilterSet):
    is_empty = filters.BooleanFilter(method="filter_is_empty")

    class Meta:
        model = Playlist
        fields = []

    def filter_is_empty(self, queryset, name, value):
        entries = PlaylistTrack.objects.filter(playlist=OuterRef("pk"))
        return filter_exists(queryset, entries, not value)


class PlaylistTrackFilter(filters.FilterSet):
    class Meta:
        model = PlaylistTrack
        fields = ["playlist", "track"]


class CustomerFilter(filters.FilterSet):
    city = filters.CharFilter(lookup_expr="icontains")
    country = filters.CharFilter(lookup_expr="iexact")
    registered_after = filters.DateFilter(field_name="registered_at", lookup_expr="date__gte")
    registered_before = filters.DateFilter(field_name="registered_at", lookup_expr="date__lte")
    has_orders = filters.BooleanFilter(method="filter_has_orders")

    class Meta:
        model = Customer
        fields = ["is_vip"]

    def filter_has_orders(self, queryset, name, value):
        return filter_exists(queryset, Order.objects.filter(customer=OuterRef("pk")), value)


class OrderFilter(filters.FilterSet):
    # ?status=paid&status=shipped
    status = filters.MultipleChoiceFilter(choices=Order.Status.choices)
    created_after = filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    created_before = filters.DateFilter(field_name="created_at", lookup_expr="date__lte")
    has_coupon = filters.BooleanFilter(field_name="coupon", lookup_expr="isnull", exclude=True)

    class Meta:
        model = Order
        fields = ["customer"]


class OrderItemFilter(filters.FilterSet):
    status = filters.ChoiceFilter(field_name="order__status", choices=Order.Status.choices)

    class Meta:
        model = OrderItem
        fields = ["order", "album"]


class ReviewFilter(filters.FilterSet):
    rating_min = filters.NumberFilter(field_name="rating", lookup_expr="gte")
    rating_max = filters.NumberFilter(field_name="rating", lookup_expr="lte")
    has_comment = filters.BooleanFilter(method="filter_has_comment")

    class Meta:
        model = Review
        fields = ["album", "customer", "rating"]

    def filter_has_comment(self, queryset, name, value):
        empty = Q(comment__isnull=True) | Q(comment="")
        return queryset.exclude(empty) if value else queryset.filter(empty)
