"""Domínio do laboratório: catálogo musical + loja."""

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from .querysets import (
    AlbumQuerySet,
    ArtistQuerySet,
    CustomerQuerySet,
    GenreQuerySet,
    OrderQuerySet,
)


class Label(models.Model):
    name = models.CharField("nome", max_length=120, unique=True)
    country = models.CharField("país", max_length=60)
    founded_year = models.PositiveSmallIntegerField("ano de fundação")
    is_active = models.BooleanField("ativo", default=True)

    class Meta:
        verbose_name = "selo"
        verbose_name_plural = "selos"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Genre(models.Model):
    # O nome pode se repetir em ramos diferentes (ex.: "Progressive"); o slug não.
    name = models.CharField("nome", max_length=80)
    slug = models.SlugField(max_length=100, unique=True)
    parent = models.ForeignKey(
        "self",
        verbose_name="gênero pai",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
    )

    objects = GenreQuerySet.as_manager()

    class Meta:
        verbose_name = "gênero"
        verbose_name_plural = "gêneros"
        ordering = ["name", "slug"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(parent=F("id")), name="genre_parent_not_self"
            ),
        ]

    def __str__(self):
        return self.name


class Tag(models.Model):
    name = models.CharField("nome", max_length=60)
    slug = models.SlugField(max_length=80, unique=True)

    class Meta:
        verbose_name = "tag"
        verbose_name_plural = "tags"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Artist(models.Model):
    name = models.CharField("nome", max_length=120, unique=True)
    country = models.CharField("país", max_length=60)
    formed_year = models.PositiveSmallIntegerField("formado em", null=True, blank=True)
    label = models.ForeignKey(
        Label,
        verbose_name="selo",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="artists",
    )
    is_active = models.BooleanField("ativo", default=True)

    objects = ArtistQuerySet.as_manager()

    class Meta:
        verbose_name = "artista"
        verbose_name_plural = "artistas"
        ordering = ["name"]

    def __str__(self):
        return self.name


class ArtistProfile(models.Model):
    artist = models.OneToOneField(
        Artist, verbose_name="artista", on_delete=models.CASCADE, related_name="profile"
    )
    bio = models.TextField("biografia", blank=True)
    members_count = models.PositiveSmallIntegerField("número de membros", default=1)
    metadata = models.JSONField("metadados", default=dict, blank=True)
    website = models.URLField(blank=True)

    class Meta:
        verbose_name = "perfil de artista"
        verbose_name_plural = "perfis de artistas"
        ordering = ["artist__name"]

    def __str__(self):
        return f"Perfil de {self.artist}"


class Album(models.Model):
    class Format(models.TextChoices):
        VINYL = "vinyl", "Vinil"
        CD = "cd", "CD"
        DIGITAL = "digital", "Digital"

    title = models.CharField("título", max_length=160)
    artist = models.ForeignKey(
        Artist, verbose_name="artista", on_delete=models.CASCADE, related_name="albums"
    )
    label = models.ForeignKey(
        Label,
        verbose_name="selo",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="albums",
    )
    year = models.PositiveSmallIntegerField("ano")
    release_date = models.DateField("data de lançamento", null=True, blank=True)
    price = models.DecimalField("preço", max_digits=8, decimal_places=2)
    stock = models.PositiveIntegerField("estoque", default=0)
    format = models.CharField("formato", max_length=10, choices=Format.choices)
    # Cache calculado a partir das reviews; None quando não há avaliações.
    average_rating = models.DecimalField(
        "nota média", max_digits=3, decimal_places=2, null=True, blank=True
    )
    genres = models.ManyToManyField(Genre, verbose_name="gêneros", blank=True, related_name="albums")
    tags = models.ManyToManyField(Tag, verbose_name="tags", blank=True, related_name="albums")

    objects = AlbumQuerySet.as_manager()

    class Meta:
        verbose_name = "álbum"
        verbose_name_plural = "álbuns"
        ordering = ["title", "id"]
        indexes = [models.Index(fields=["release_date"])]
        constraints = [
            models.UniqueConstraint(
                fields=["artist", "title", "format"], name="album_unique_artist_title_format"
            ),
            models.CheckConstraint(condition=Q(price__gte=0), name="album_price_gte_0"),
            models.CheckConstraint(
                condition=Q(average_rating__isnull=True)
                | Q(average_rating__gte=1, average_rating__lte=5),
                name="album_average_rating_range",
            ),
        ]

    def __str__(self):
        return f"{self.title} ({self.get_format_display()})"


class Track(models.Model):
    album = models.ForeignKey(
        Album, verbose_name="álbum", on_delete=models.CASCADE, related_name="tracks"
    )
    title = models.CharField("título", max_length=160)
    track_number = models.PositiveSmallIntegerField("número da faixa")
    duration_seconds = models.PositiveIntegerField("duração (s)")
    is_explicit = models.BooleanField("explícita", default=False)
    plays_count = models.PositiveIntegerField("reproduções", default=0)

    class Meta:
        verbose_name = "faixa"
        verbose_name_plural = "faixas"
        ordering = ["album_id", "track_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["album", "track_number"], name="track_unique_album_number"
            ),
            models.CheckConstraint(condition=Q(track_number__gte=1), name="track_number_gte_1"),
            models.CheckConstraint(condition=Q(duration_seconds__gt=0), name="track_duration_gt_0"),
        ]

    def __str__(self):
        return f"{self.track_number}. {self.title}"


class Playlist(models.Model):
    name = models.CharField("nome", max_length=120, unique=True)
    description = models.TextField("descrição", blank=True)
    # default (e não auto_now_add) para permitir datas históricas no seed.
    created_at = models.DateTimeField("criada em", default=timezone.now)
    tracks = models.ManyToManyField(
        Track, through="PlaylistTrack", blank=True, related_name="playlists"
    )

    class Meta:
        verbose_name = "playlist"
        verbose_name_plural = "playlists"
        ordering = ["name"]

    def __str__(self):
        return self.name


class PlaylistTrack(models.Model):
    playlist = models.ForeignKey(Playlist, on_delete=models.CASCADE, related_name="entries")
    track = models.ForeignKey(
        Track, verbose_name="faixa", on_delete=models.CASCADE, related_name="playlist_entries"
    )
    position = models.PositiveIntegerField("posição")
    added_at = models.DateTimeField("adicionada em", default=timezone.now)

    class Meta:
        verbose_name = "faixa da playlist"
        verbose_name_plural = "faixas das playlists"
        ordering = ["playlist_id", "position", "id"]
        # Sem unique em position: o SQLite não adia constraints, e reordenar
        # com update(position=F("position") + 1) falharia.
        constraints = [
            models.UniqueConstraint(
                fields=["playlist", "track"], name="playlisttrack_unique_playlist_track"
            ),
            models.CheckConstraint(condition=Q(position__gte=1), name="playlisttrack_position_gte_1"),
        ]

    def __str__(self):
        return f"{self.playlist} #{self.position}"


class Customer(models.Model):
    name = models.CharField("nome", max_length=120)
    email = models.EmailField("e-mail", unique=True)
    city = models.CharField("cidade", max_length=80)
    country = models.CharField("país", max_length=60)
    registered_at = models.DateTimeField("cadastrado em", default=timezone.now)
    is_vip = models.BooleanField("VIP", default=False)

    objects = CustomerQuerySet.as_manager()

    class Meta:
        verbose_name = "cliente"
        verbose_name_plural = "clientes"
        ordering = ["name", "id"]

    def __str__(self):
        return self.name


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pendente"
        PAID = "paid", "Pago"
        SHIPPED = "shipped", "Enviado"
        CANCELED = "canceled", "Cancelado"

    customer = models.ForeignKey(
        Customer, verbose_name="cliente", on_delete=models.PROTECT, related_name="orders"
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField("criado em", default=timezone.now)
    # null (em vez de só blank) é intencional: serve para praticar isnull/Coalesce.
    coupon = models.CharField("cupom", max_length=30, null=True, blank=True)
    discount = models.DecimalField("desconto", max_digits=8, decimal_places=2, default=0)

    objects = OrderQuerySet.as_manager()

    class Meta:
        verbose_name = "pedido"
        verbose_name_plural = "pedidos"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["status", "created_at"])]
        constraints = [
            models.CheckConstraint(condition=Q(discount__gte=0), name="order_discount_gte_0"),
        ]

    def __str__(self):
        return f"Pedido #{self.pk}"


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order, verbose_name="pedido", on_delete=models.CASCADE, related_name="items"
    )
    album = models.ForeignKey(
        Album, verbose_name="álbum", on_delete=models.PROTECT, related_name="order_items"
    )
    quantity = models.PositiveSmallIntegerField("quantidade", default=1)
    unit_price = models.DecimalField("preço unitário", max_digits=8, decimal_places=2)

    class Meta:
        verbose_name = "item do pedido"
        verbose_name_plural = "itens dos pedidos"
        ordering = ["order_id", "id"]
        constraints = [
            models.UniqueConstraint(fields=["order", "album"], name="orderitem_unique_order_album"),
            models.CheckConstraint(condition=Q(quantity__gte=1), name="orderitem_quantity_gte_1"),
            models.CheckConstraint(condition=Q(unit_price__gte=0), name="orderitem_price_gte_0"),
        ]

    def __str__(self):
        return f"{self.quantity}x álbum {self.album_id} (pedido {self.order_id})"


class Review(models.Model):
    album = models.ForeignKey(
        Album, verbose_name="álbum", on_delete=models.CASCADE, related_name="reviews"
    )
    customer = models.ForeignKey(
        Customer, verbose_name="cliente", on_delete=models.CASCADE, related_name="reviews"
    )
    rating = models.PositiveSmallIntegerField(
        "nota", validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    # null e "" coexistem de propósito no seed.
    comment = models.TextField("comentário", null=True, blank=True)
    created_at = models.DateTimeField("criada em", default=timezone.now)

    class Meta:
        verbose_name = "avaliação"
        verbose_name_plural = "avaliações"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["album", "customer"], name="review_unique_album_customer"),
            models.CheckConstraint(
                condition=Q(rating__gte=1, rating__lte=5), name="review_rating_range"
            ),
        ]

    def __str__(self):
        return f"{self.rating}★ álbum {self.album_id}"
