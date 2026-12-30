from django.contrib import admin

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


class ArtistProfileInline(admin.StackedInline):
    model = ArtistProfile
    extra = 0


class TrackInline(admin.TabularInline):
    model = Track
    extra = 0


class PlaylistTrackInline(admin.TabularInline):
    model = PlaylistTrack
    extra = 0
    autocomplete_fields = ["track"]


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    autocomplete_fields = ["album"]


@admin.register(Label)
class LabelAdmin(admin.ModelAdmin):
    list_display = ["name", "country", "founded_year", "is_active"]
    list_filter = ["is_active", "country"]
    search_fields = ["name", "country"]


@admin.register(Genre)
class GenreAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "parent"]
    list_filter = ["parent"]
    list_select_related = ["parent"]
    search_fields = ["name", "slug"]
    prepopulated_fields = {"slug": ["name"]}


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ["name", "slug"]
    list_filter = [("albums", admin.EmptyFieldListFilter)]
    search_fields = ["name", "slug"]
    prepopulated_fields = {"slug": ["name"]}


@admin.register(Artist)
class ArtistAdmin(admin.ModelAdmin):
    list_display = ["name", "country", "formed_year", "label", "is_active"]
    list_filter = ["is_active", "country", "label"]
    list_select_related = ["label"]
    search_fields = ["name", "country"]
    inlines = [ArtistProfileInline]


@admin.register(ArtistProfile)
class ArtistProfileAdmin(admin.ModelAdmin):
    list_display = ["artist", "members_count", "website"]
    list_filter = ["members_count"]
    list_select_related = ["artist"]
    search_fields = ["artist__name", "bio"]


@admin.register(Album)
class AlbumAdmin(admin.ModelAdmin):
    list_display = [
        "title", "artist", "format", "year", "price", "stock", "average_rating", "label",
    ]
    list_filter = ["format", "genres", "tags", "label"]
    list_select_related = ["artist", "label"]
    search_fields = ["title", "artist__name"]
    autocomplete_fields = ["artist"]
    filter_horizontal = ["genres", "tags"]
    readonly_fields = ["average_rating"]
    inlines = [TrackInline]


@admin.register(Track)
class TrackAdmin(admin.ModelAdmin):
    list_display = [
        "title", "album", "track_number", "duration_seconds", "is_explicit", "plays_count",
    ]
    list_filter = ["is_explicit", "album__format"]
    list_select_related = ["album"]
    search_fields = ["title", "album__title", "album__artist__name"]
    autocomplete_fields = ["album"]


@admin.register(Playlist)
class PlaylistAdmin(admin.ModelAdmin):
    list_display = ["name", "created_at"]
    list_filter = ["created_at"]
    search_fields = ["name", "description"]
    inlines = [PlaylistTrackInline]


@admin.register(PlaylistTrack)
class PlaylistTrackAdmin(admin.ModelAdmin):
    list_display = ["playlist", "position", "track", "added_at"]
    list_filter = ["playlist"]
    list_select_related = ["playlist", "track"]
    search_fields = ["playlist__name", "track__title"]
    autocomplete_fields = ["playlist", "track"]


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ["name", "email", "city", "country", "is_vip", "registered_at"]
    list_filter = ["is_vip", "country", "registered_at"]
    search_fields = ["name", "email", "city"]


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ["id", "customer", "status", "created_at", "coupon", "discount"]
    list_filter = ["status", "created_at", ("coupon", admin.EmptyFieldListFilter)]
    list_select_related = ["customer"]
    search_fields = ["customer__name", "customer__email", "coupon"]
    autocomplete_fields = ["customer"]
    inlines = [OrderItemInline]


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ["id", "order", "album", "quantity", "unit_price"]
    list_filter = ["order__status"]
    list_select_related = ["order", "album"]
    search_fields = ["album__title", "order__customer__name"]
    autocomplete_fields = ["order", "album"]


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ["album", "customer", "rating", "created_at"]
    list_filter = ["rating", "created_at"]
    list_select_related = ["album", "customer"]
    search_fields = ["album__title", "customer__name", "comment"]
    autocomplete_fields = ["album", "customer"]
