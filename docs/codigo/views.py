"""ViewSets da API.

O queryset de cada um já traz tudo o que o serializer de leitura usa, para
que o número de queries não cresça com o número de itens da página.
Ligue DEBUG_SQL em settings.py para ver o SQL gerado.
"""

from django.db import transaction
from django.db.models import (
    Avg,
    Case,
    CharField,
    Count,
    F,
    Max,
    Min,
    OuterRef,
    Prefetch,
    ProtectedError,
    Q,
    Subquery,
    Sum,
    Value,
    When,
    Window,
)
from django.db.models.functions import Coalesce, Rank, RowNumber, TruncMonth
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response

from . import filters, serializers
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
from .querysets import MONEY, SOLD_STATUSES


class ProtectedObjectError(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Não é possível excluir: há registros que dependem deste."
    default_code = "protected"


class LabModelViewSet(viewsets.ModelViewSet):
    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError as error:
            raise ProtectedObjectError() from error


class ReadWriteViewSet(LabModelViewSet):
    """Escreve com `write_serializer_class` e responde com o serializer de leitura."""

    write_serializer_class = None

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return self.write_serializer_class
        return super().get_serializer_class()

    def _read_response(self, instance, **kwargs):
        # Busca de novo para incluir annotations e prefetches atualizados.
        fresh = self.get_queryset().get(pk=instance.pk)
        serializer = self.serializer_class(fresh, context=self.get_serializer_context())
        return Response(serializer.data, **kwargs)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return self._read_response(serializer.instance, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        serializer = self.get_serializer(self.get_object(), data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return self._read_response(serializer.instance)


def positive_int_param(request, name, default):
    raw = request.query_params.get(name)
    if raw is None:
        return default
    if not raw.isdigit() or int(raw) < 1:
        raise ValidationError({name: "Informe um inteiro maior que zero."})
    return int(raw)


class LabelViewSet(LabModelViewSet):
    # distinct=True: dois JOINs "para muitos" no mesmo GROUP BY inflariam a contagem.
    queryset = Label.objects.annotate(
        artist_count=Count("artists", distinct=True),
        album_count=Count("albums", distinct=True),
    ).order_by("name")
    serializer_class = serializers.LabelSerializer
    filterset_class = filters.LabelFilter
    search_fields = ["name", "country"]
    ordering_fields = ["name", "founded_year", "artist_count", "album_count"]


class GenreViewSet(LabModelViewSet):
    queryset = (
        Genre.objects.select_related("parent")
        .annotate(album_count=Count("albums"))
        .order_by("name", "slug")
    )
    serializer_class = serializers.GenreSerializer
    filterset_class = filters.GenreFilter
    search_fields = ["name", "slug"]
    ordering_fields = ["name", "album_count"]

    @action(detail=False, pagination_class=None, filter_backends=[])
    def tree(self, request):
        """Hierarquia completa com uma única query, montada em Python."""
        rows = list(Genre.objects.order_by("name", "slug").values("id", "name", "slug", "parent_id"))
        nodes = {row["id"]: {**row, "children": []} for row in rows}
        roots = []
        for row in rows:
            node = nodes[row["id"]]
            parent_id = node.pop("parent_id")
            (nodes[parent_id]["children"] if parent_id else roots).append(node)
        return Response(roots)


class TagViewSet(LabModelViewSet):
    queryset = Tag.objects.annotate(album_count=Count("albums")).order_by("name")
    serializer_class = serializers.TagSerializer
    filterset_class = filters.TagFilter
    search_fields = ["name", "slug"]
    ordering_fields = ["name", "album_count"]


class ArtistViewSet(ReadWriteViewSet):
    # select_related cobre FK (label) e o lado reverso do 1:1 (profile).
    queryset = (
        Artist.objects.select_related("label", "profile").with_album_count().order_by("name")
    )
    serializer_class = serializers.ArtistSerializer
    write_serializer_class = serializers.ArtistWriteSerializer
    filterset_class = filters.ArtistFilter
    search_fields = ["name", "country", "profile__bio"]
    ordering_fields = ["name", "formed_year", "album_count"]


class ArtistProfileViewSet(LabModelViewSet):
    queryset = ArtistProfile.objects.select_related("artist")
    serializer_class = serializers.ArtistProfileSerializer
    filterset_class = filters.ArtistProfileFilter
    search_fields = ["artist__name", "bio"]
    ordering_fields = ["artist__name", "members_count"]


class AlbumViewSet(ReadWriteViewSet):
    queryset = Album.objects.with_relations().with_stats().order_by("title", "id")
    serializer_class = serializers.AlbumSerializer
    write_serializer_class = serializers.AlbumWriteSerializer
    filterset_class = filters.AlbumFilter
    search_fields = ["title", "artist__name"]
    ordering_fields = [
        "title", "year", "release_date", "price", "stock", "average_rating",
        "units_sold", "review_count",
    ]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action == "full":
            queryset = queryset.prefetch_related(
                Prefetch("tracks", queryset=Track.objects.order_by("track_number")),
                Prefetch(
                    "reviews",
                    queryset=Review.objects.select_related("customer").order_by("-created_at"),
                ),
            )
        return queryset

    def get_serializer_class(self):
        if self.action == "full":
            return serializers.AlbumFullSerializer
        if self.action == "restock":
            return serializers.RestockSerializer
        return super().get_serializer_class()

    def _filtered_albums(self):
        """Álbuns que passam nos filtros, num queryset limpo para agregar.

        O filtro de gênero usa distinct(), que só age depois das window
        functions; filtrar por pk__in evita linhas repetidas no cálculo.
        """
        ids = self.filter_queryset(Album.objects.all()).values("pk")
        return Album.objects.filter(pk__in=ids).select_related("artist").with_stats()

    @action(detail=True)
    def full(self, request, pk=None):
        """Álbum com faixas e reviews: número fixo de queries (Prefetch)."""
        return Response(self.get_serializer(self.get_object()).data)

    @action(detail=False)
    def stats(self, request):
        """Métricas por álbum (annotate) e totais do conjunto filtrado (aggregate)."""
        albums = self._filtered_albums()
        summary = albums.aggregate(
            total_albums=Count("pk"),
            out_of_stock=Count("pk", filter=Q(stock=0)),
            total_units_sold=Coalesce(Sum("units_sold"), 0),
            total_revenue=Coalesce(Sum("revenue"), Value(0), output_field=MONEY),
            average_price=Avg("price"),
            min_price=Min("price"),
            max_price=Max("price"),
        )
        for key in ("total_revenue", "average_price", "min_price", "max_price"):
            if summary[key] is not None:
                summary[key] = f"{summary[key]:.2f}"

        page = self.paginate_queryset(albums.order_by("-revenue", "pk"))
        data = serializers.AlbumStatsSerializer(page, many=True).data
        response = self.get_paginated_response(data)
        response.data["summary"] = summary
        return response

    @action(detail=False)
    def ranking(self, request):
        """Ranking de vendas dentro de cada formato. Use ?top=3 para cortar."""
        albums = self._filtered_albums().annotate(
            rank=Window(
                expression=Rank(),
                partition_by=[F("format")],
                order_by=F("units_sold").desc(),
            )
        )
        top = positive_int_param(request, "top", None)
        if top:
            albums = albums.filter(rank__lte=top)
        page = self.paginate_queryset(albums.order_by("format", "rank", "title"))
        data = serializers.AlbumRankingSerializer(page, many=True).data
        return self.get_paginated_response(data)

    @action(detail=True, methods=["post"])
    def restock(self, request, pk=None):
        """Soma ao estoque com F(), sem condição de corrida."""
        album = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        Album.objects.filter(pk=album.pk).update(
            stock=F("stock") + serializer.validated_data["quantity"]
        )
        return self._read_response(album)


class TrackViewSet(LabModelViewSet):
    queryset = Track.objects.select_related("album__artist")
    serializer_class = serializers.TrackSerializer
    filterset_class = filters.TrackFilter
    search_fields = ["title", "album__title", "album__artist__name"]
    ordering_fields = ["track_number", "title", "duration_seconds", "plays_count"]

    @action(detail=False, url_path="top-per-album")
    def top_per_album(self, request):
        """As N faixas mais tocadas de cada álbum (?n=3), com RowNumber."""
        limit = positive_int_param(request, "n", 3)
        tracks = (
            self.filter_queryset(self.get_queryset())
            .annotate(
                position_in_album=Window(
                    expression=RowNumber(),
                    partition_by=[F("album_id")],
                    order_by=[F("plays_count").desc(), F("track_number").asc()],
                )
            )
            .filter(position_in_album__lte=limit)
            .order_by("album_id", "position_in_album")
        )
        page = self.paginate_queryset(tracks)
        data = serializers.TopTrackSerializer(page, many=True).data
        return self.get_paginated_response(data)


class PlaylistViewSet(ReadWriteViewSet):
    queryset = Playlist.objects.prefetch_related(
        Prefetch(
            "entries",
            queryset=PlaylistTrack.objects.select_related("track__album__artist").order_by(
                "position", "id"
            ),
        )
    )
    serializer_class = serializers.PlaylistSerializer
    write_serializer_class = serializers.PlaylistWriteSerializer
    filterset_class = filters.PlaylistFilter
    search_fields = ["name", "description"]
    ordering_fields = ["name", "created_at"]


class PlaylistTrackViewSet(LabModelViewSet):
    queryset = PlaylistTrack.objects.select_related("playlist", "track")
    serializer_class = serializers.PlaylistTrackSerializer
    filterset_class = filters.PlaylistTrackFilter
    search_fields = ["playlist__name", "track__title"]
    ordering_fields = ["position", "added_at"]


class CustomerViewSet(LabModelViewSet):
    queryset = Customer.objects.with_spending().order_by("name", "id")
    serializer_class = serializers.CustomerSerializer
    filterset_class = filters.CustomerFilter
    search_fields = ["name", "email", "city"]
    ordering_fields = ["name", "registered_at", "order_count", "total_spent"]

    @transaction.atomic
    def perform_destroy(self, instance):
        # As reviews somem em cascata; a média dos álbuns precisa acompanhar.
        album_ids = list(instance.reviews.values_list("album_id", flat=True))
        super().perform_destroy(instance)
        Album.objects.filter(pk__in=album_ids).refresh_average_rating()

    @action(detail=False)
    def spending(self, request):
        """Quanto cada cliente gastou, com faixa (Case/When) e pedido em aberto."""
        last_order = Order.objects.filter(customer=OuterRef("pk")).order_by("-created_at")
        customers = (
            self.filter_queryset(Customer.objects.with_spending().order_by("-total_spent", "id"))
            .annotate(
                last_order_at=Subquery(last_order.values("created_at")[:1]),
                tier=Case(
                    When(total_spent__gte=1500, then=Value("gold")),
                    When(total_spent__gte=600, then=Value("silver")),
                    When(total_spent__gt=0, then=Value("bronze")),
                    default=Value("none"),
                    output_field=CharField(),
                ),
            )
        )
        page = self.paginate_queryset(customers)
        data = serializers.CustomerSpendingSerializer(page, many=True).data
        return self.get_paginated_response(data)


class OrderViewSet(ReadWriteViewSet):
    queryset = (
        Order.objects.select_related("customer")
        .prefetch_related(
            Prefetch("items", queryset=OrderItem.objects.select_related("album").order_by("id"))
        )
        .with_totals()
        .order_by("-created_at", "-id")
    )
    serializer_class = serializers.OrderSerializer
    write_serializer_class = serializers.OrderWriteSerializer
    filterset_class = filters.OrderFilter
    search_fields = ["customer__name", "customer__email", "coupon"]
    ordering_fields = ["created_at", "total", "item_count"]

    @action(detail=False, url_path="monthly-summary", pagination_class=None)
    def monthly_summary(self, request):
        """Pedidos e faturamento por mês (TruncMonth + agregação condicional)."""
        ids = self.filter_queryset(Order.objects.all()).values("pk")
        sold = Q(status__in=SOLD_STATUSES)
        rows = (
            Order.objects.filter(pk__in=ids)
            .with_totals()
            .annotate(month=TruncMonth("created_at"))
            .values("month")
            .annotate(
                orders=Count("pk"),
                pending=Count("pk", filter=Q(status=Order.Status.PENDING)),
                paid=Count("pk", filter=Q(status=Order.Status.PAID)),
                shipped=Count("pk", filter=Q(status=Order.Status.SHIPPED)),
                canceled=Count("pk", filter=Q(status=Order.Status.CANCELED)),
                revenue=Coalesce(Sum("total", filter=sold), Value(0), output_field=MONEY),
            )
            .order_by("month")
        )
        return Response(
            [
                {**row, "month": row["month"].strftime("%Y-%m"), "revenue": f"{row['revenue']:.2f}"}
                for row in rows
            ]
        )


class OrderItemViewSet(viewsets.ReadOnlyModelViewSet):
    """Somente leitura: os itens são criados junto com o pedido."""

    queryset = OrderItem.objects.select_related("album")
    serializer_class = serializers.OrderItemSerializer
    filterset_class = filters.OrderItemFilter
    search_fields = ["album__title", "order__customer__name"]
    ordering_fields = ["quantity", "unit_price", "order__created_at"]


class ReviewViewSet(LabModelViewSet):
    queryset = Review.objects.select_related("album", "customer")
    serializer_class = serializers.ReviewSerializer
    filterset_class = filters.ReviewFilter
    search_fields = ["comment", "album__title", "customer__name"]
    ordering_fields = ["rating", "created_at"]

    @staticmethod
    def _refresh_ratings(*album_ids):
        Album.objects.filter(pk__in=album_ids).refresh_average_rating()

    @transaction.atomic
    def perform_create(self, serializer):
        review = serializer.save()
        self._refresh_ratings(review.album_id)

    @transaction.atomic
    def perform_update(self, serializer):
        previous_album_id = serializer.instance.album_id
        review = serializer.save()
        self._refresh_ratings(previous_album_id, review.album_id)

    @transaction.atomic
    def perform_destroy(self, instance):
        album_id = instance.album_id
        super().perform_destroy(instance)
        self._refresh_ratings(album_id)
