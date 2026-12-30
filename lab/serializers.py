"""Serializers de leitura (aninhados) e de escrita (chaves primárias).

Os de leitura não podem disparar queries próprias: usam apenas o que o
ViewSet já trouxe com select_related, prefetch_related ou annotate.
"""

from decimal import Decimal

from django.db import transaction
from rest_framework import serializers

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


def money_field(**kwargs):
    return serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True, **kwargs)


def format_duration(seconds):
    minutes, seconds = divmod(seconds or 0, 60)
    return f"{minutes}:{seconds:02d}"


# Resumos usados dentro de outros serializers


class LabelSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Label
        fields = ["id", "name", "country"]


class ArtistSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Artist
        fields = ["id", "name", "country"]


class CustomerSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ["id", "name", "email"]


class GenreSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Genre
        fields = ["id", "name", "slug"]


class TagSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ["id", "name", "slug"]


# Catálogo


class LabelSerializer(serializers.ModelSerializer):
    artist_count = serializers.IntegerField(read_only=True)
    album_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Label
        fields = [
            "id", "name", "country", "founded_year", "is_active", "artist_count", "album_count",
        ]


class GenreSerializer(serializers.ModelSerializer):
    parent_name = serializers.CharField(source="parent.name", read_only=True, default=None)
    album_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Genre
        fields = ["id", "name", "slug", "parent", "parent_name", "album_count"]

    def validate_parent(self, parent):
        # Impede ciclos (A -> B -> A), que a constraint do banco não detecta.
        node = parent
        while node is not None and self.instance is not None:
            if node.pk == self.instance.pk:
                raise serializers.ValidationError("Um gênero não pode descender de si mesmo.")
            node = node.parent
        return parent


class TagSerializer(serializers.ModelSerializer):
    album_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Tag
        fields = ["id", "name", "slug", "album_count"]


class ArtistProfileSerializer(serializers.ModelSerializer):
    artist_name = serializers.CharField(source="artist.name", read_only=True)

    class Meta:
        model = ArtistProfile
        fields = ["id", "artist", "artist_name", "bio", "members_count", "metadata", "website"]


class NestedArtistProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = ArtistProfile
        fields = ["bio", "members_count", "metadata", "website"]


class ArtistSerializer(serializers.ModelSerializer):
    label = LabelSummarySerializer(read_only=True)
    profile = NestedArtistProfileSerializer(read_only=True)  # None se não houver
    album_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Artist
        fields = [
            "id", "name", "country", "formed_year", "is_active", "label", "profile", "album_count",
        ]


class ArtistWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Artist
        fields = ["id", "name", "country", "formed_year", "label", "is_active"]


class TrackSerializer(serializers.ModelSerializer):
    album_title = serializers.CharField(source="album.title", read_only=True)
    artist_name = serializers.CharField(source="album.artist.name", read_only=True)
    duration_display = serializers.SerializerMethodField()

    class Meta:
        model = Track
        fields = [
            "id", "album", "album_title", "artist_name", "title", "track_number",
            "duration_seconds", "duration_display", "is_explicit", "plays_count",
        ]
        extra_kwargs = {
            "track_number": {"min_value": 1},
            "duration_seconds": {"min_value": 1},
        }

    def get_duration_display(self, obj):
        return format_duration(obj.duration_seconds)


class AlbumTrackSerializer(serializers.ModelSerializer):
    class Meta:
        model = Track
        fields = ["id", "track_number", "title", "duration_seconds", "is_explicit", "plays_count"]


class AlbumReviewSerializer(serializers.ModelSerializer):
    customer = serializers.CharField(source="customer.name", read_only=True)

    class Meta:
        model = Review
        fields = ["id", "customer", "rating", "comment", "created_at"]


class AlbumSerializer(serializers.ModelSerializer):
    artist = ArtistSummarySerializer(read_only=True)
    label = LabelSummarySerializer(read_only=True)
    genres = GenreSummarySerializer(many=True, read_only=True)
    tags = TagSummarySerializer(many=True, read_only=True)
    format_display = serializers.CharField(source="get_format_display", read_only=True)
    in_stock = serializers.SerializerMethodField()
    review_count = serializers.IntegerField(read_only=True)
    units_sold = serializers.IntegerField(read_only=True)
    track_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Album
        fields = [
            "id", "title", "artist", "label", "year", "release_date", "price", "stock",
            "in_stock", "format", "format_display", "average_rating", "genres", "tags",
            "review_count", "units_sold", "track_count",
        ]

    def get_in_stock(self, obj):
        return obj.stock > 0


class AlbumFullSerializer(AlbumSerializer):
    tracks = AlbumTrackSerializer(many=True, read_only=True)
    reviews = AlbumReviewSerializer(many=True, read_only=True)

    class Meta(AlbumSerializer.Meta):
        fields = AlbumSerializer.Meta.fields + ["tracks", "reviews"]


class AlbumWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Album
        fields = [
            "id", "title", "artist", "label", "year", "release_date", "price", "stock",
            "format", "genres", "tags",
        ]
        extra_kwargs = {"price": {"min_value": Decimal("0")}}


class AlbumStatsSerializer(serializers.ModelSerializer):
    artist = serializers.CharField(source="artist.name", read_only=True)
    review_count = serializers.IntegerField(read_only=True)
    units_sold = serializers.IntegerField(read_only=True)
    revenue = money_field()
    track_count = serializers.IntegerField(read_only=True)
    total_duration = serializers.IntegerField(read_only=True)

    class Meta:
        model = Album
        fields = [
            "id", "title", "artist", "format", "price", "stock", "average_rating",
            "review_count", "units_sold", "revenue", "track_count", "total_duration",
        ]


class AlbumRankingSerializer(serializers.ModelSerializer):
    artist = serializers.CharField(source="artist.name", read_only=True)
    units_sold = serializers.IntegerField(read_only=True)
    rank = serializers.IntegerField(read_only=True)

    class Meta:
        model = Album
        fields = ["id", "title", "artist", "format", "units_sold", "rank"]


class RestockSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1, max_value=10_000)


class TopTrackSerializer(TrackSerializer):
    position_in_album = serializers.IntegerField(read_only=True)

    class Meta(TrackSerializer.Meta):
        fields = TrackSerializer.Meta.fields + ["position_in_album"]


# Playlists


class PlaylistEntrySerializer(serializers.ModelSerializer):
    track_id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(source="track.title", read_only=True)
    artist = serializers.CharField(source="track.album.artist.name", read_only=True)
    album = serializers.CharField(source="track.album.title", read_only=True)
    duration_seconds = serializers.IntegerField(source="track.duration_seconds", read_only=True)

    class Meta:
        model = PlaylistTrack
        fields = ["position", "track_id", "title", "artist", "album", "duration_seconds", "added_at"]


class PlaylistSerializer(serializers.ModelSerializer):
    entries = PlaylistEntrySerializer(many=True, read_only=True)
    track_count = serializers.SerializerMethodField()
    total_duration = serializers.SerializerMethodField()

    class Meta:
        model = Playlist
        fields = [
            "id", "name", "description", "created_at", "track_count", "total_duration", "entries",
        ]

    # len() e sum() sobre .all() reaproveitam o cache do prefetch.
    def get_track_count(self, obj):
        return len(obj.entries.all())

    def get_total_duration(self, obj):
        return format_duration(sum(e.track.duration_seconds for e in obj.entries.all()))


class PlaylistWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Playlist
        fields = ["id", "name", "description"]


class PlaylistTrackSerializer(serializers.ModelSerializer):
    playlist_name = serializers.CharField(source="playlist.name", read_only=True)
    track_title = serializers.CharField(source="track.title", read_only=True)

    class Meta:
        model = PlaylistTrack
        fields = [
            "id", "playlist", "playlist_name", "track", "track_title", "position", "added_at",
        ]
        read_only_fields = ["added_at"]
        extra_kwargs = {"position": {"min_value": 1}}


# Loja


class CustomerSerializer(serializers.ModelSerializer):
    order_count = serializers.IntegerField(read_only=True)
    total_spent = money_field()

    class Meta:
        model = Customer
        fields = [
            "id", "name", "email", "city", "country", "registered_at", "is_vip",
            "order_count", "total_spent",
        ]
        read_only_fields = ["registered_at"]


class CustomerSpendingSerializer(serializers.ModelSerializer):
    order_count = serializers.IntegerField(read_only=True)
    total_spent = money_field()
    tier = serializers.CharField(read_only=True)
    has_open_order = serializers.BooleanField(read_only=True)
    last_order_at = serializers.DateTimeField(read_only=True)

    class Meta:
        model = Customer
        fields = [
            "id", "name", "city", "is_vip", "order_count", "total_spent", "tier",
            "has_open_order", "last_order_at",
        ]


class OrderItemSerializer(serializers.ModelSerializer):
    album_title = serializers.CharField(source="album.title", read_only=True)
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = ["id", "order", "album", "album_title", "quantity", "unit_price", "line_total"]

    def get_line_total(self, obj):
        return f"{obj.quantity * obj.unit_price:.2f}"


class OrderSerializer(serializers.ModelSerializer):
    customer = CustomerSummarySerializer(read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    items = OrderItemSerializer(many=True, read_only=True)
    item_count = serializers.IntegerField(read_only=True)
    subtotal = money_field()
    total = money_field()

    class Meta:
        model = Order
        fields = [
            "id", "customer", "status", "status_display", "created_at", "coupon", "discount",
            "item_count", "subtotal", "total", "items",
        ]


class OrderItemWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = ["album", "quantity"]
        extra_kwargs = {"quantity": {"min_value": 1}}


class OrderWriteSerializer(serializers.ModelSerializer):
    """Cria pedido e itens juntos. O preço unitário é copiado do álbum."""

    items = OrderItemWriteSerializer(many=True, write_only=True, required=False)

    class Meta:
        model = Order
        fields = ["id", "customer", "status", "coupon", "discount", "items"]
        extra_kwargs = {"discount": {"min_value": Decimal("0")}}

    def validate_items(self, items):
        albums = [item["album"] for item in items]
        if len(albums) != len(set(albums)):
            raise serializers.ValidationError("Álbum repetido: some as quantidades num item só.")
        return items

    def validate(self, attrs):
        items = attrs.get("items")
        if self.instance is None:
            if not items:
                raise serializers.ValidationError({"items": "Informe ao menos um item."})
            subtotal = sum(i["album"].price * i.get("quantity", 1) for i in items)
        else:
            if items is not None:
                raise serializers.ValidationError(
                    {"items": "Os itens não podem ser alterados depois de criado o pedido."}
                )
            subtotal = sum(i.quantity * i.unit_price for i in self.instance.items.all())

        discount = attrs.get("discount", getattr(self.instance, "discount", Decimal("0")))
        if discount > subtotal:
            raise serializers.ValidationError({"discount": "Desconto maior que o subtotal."})
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        items = validated_data.pop("items")
        order = Order.objects.create(**validated_data)
        OrderItem.objects.bulk_create(
            OrderItem(order=order, unit_price=item["album"].price, **item) for item in items
        )
        return order


class ReviewSerializer(serializers.ModelSerializer):
    album_title = serializers.CharField(source="album.title", read_only=True)
    customer_name = serializers.CharField(source="customer.name", read_only=True)

    class Meta:
        model = Review
        fields = [
            "id", "album", "album_title", "customer", "customer_name", "rating", "comment",
            "created_at",
        ]
        read_only_fields = ["created_at"]
