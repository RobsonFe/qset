"""QuerySets com annotations reutilizáveis.

Cada métrica que atravessa uma relação "para muitos" é calculada numa
Subquery própria. Encadear Count/Sum em vários JOINs no mesmo annotate()
multiplica as linhas e infla os resultados.
"""

from decimal import Decimal

from django.db import models
from django.db.models import (
    Avg,
    Count,
    DecimalField,
    Exists,
    F,
    IntegerField,
    OuterRef,
    Q,
    Subquery,
    Sum,
    Value,
)
from django.db.models.functions import Coalesce, Round

# Status que contam como venda efetivada (valores de Order.Status).
SOLD_STATUSES = ("paid", "shipped")

MONEY = DecimalField(max_digits=12, decimal_places=2)
RATING = DecimalField(max_digits=3, decimal_places=2)


def group_subquery(queryset, group_by, aggregate, output_field, default=0):
    """Agrega `queryset` (já filtrado por OuterRef) num único valor por linha externa."""
    subquery = Subquery(
        queryset.order_by().values(group_by).annotate(value=aggregate).values("value"),
        output_field=output_field,
    )
    if default is None:
        return subquery
    return Coalesce(subquery, Value(default), output_field=output_field)


class AlbumQuerySet(models.QuerySet):
    def with_relations(self):
        return self.select_related("artist", "label").prefetch_related("genres", "tags")

    def with_stats(self):
        from .models import OrderItem, Review, Track

        reviews = Review.objects.filter(album=OuterRef("pk"))
        sales = OrderItem.objects.filter(album=OuterRef("pk"), order__status__in=SOLD_STATUSES)
        tracks = Track.objects.filter(album=OuterRef("pk"))

        return self.annotate(
            review_count=group_subquery(reviews, "album", Count("pk"), IntegerField()),
            units_sold=group_subquery(sales, "album", Sum("quantity"), IntegerField()),
            revenue=group_subquery(
                sales,
                "album",
                Sum(F("quantity") * F("unit_price"), output_field=MONEY),
                MONEY,
                default=Decimal("0"),
            ),
            track_count=group_subquery(tracks, "album", Count("pk"), IntegerField()),
            total_duration=group_subquery(tracks, "album", Sum("duration_seconds"), IntegerField()),
        )

    def refresh_average_rating(self):
        """Recalcula o cache `average_rating` num único UPDATE (NULL se não há reviews)."""
        from .models import Review

        reviews = Review.objects.filter(album=OuterRef("pk"))
        return self.update(
            average_rating=group_subquery(
                reviews, "album", Round(Avg("rating"), 2), RATING, default=None
            )
        )


class CustomerQuerySet(models.QuerySet):
    def with_spending(self):
        from .models import Order, OrderItem

        orders = Order.objects.filter(customer=OuterRef("pk"))
        sold_orders = orders.filter(status__in=SOLD_STATUSES)
        sold_items = OrderItem.objects.filter(
            order__customer=OuterRef("pk"), order__status__in=SOLD_STATUSES
        )

        gross = group_subquery(
            sold_items,
            "order__customer",
            Sum(F("quantity") * F("unit_price"), output_field=MONEY),
            MONEY,
            default=Decimal("0"),
        )
        discounts = group_subquery(
            sold_orders, "customer", Sum("discount"), MONEY, default=Decimal("0")
        )

        return self.annotate(
            order_count=group_subquery(orders, "customer", Count("pk"), IntegerField()),
            total_spent=models.ExpressionWrapper(gross - discounts, output_field=MONEY),
            has_open_order=Exists(orders.filter(status="pending")),
        )


class OrderQuerySet(models.QuerySet):
    def with_totals(self):
        from .models import OrderItem

        items = OrderItem.objects.filter(order=OuterRef("pk"))
        subtotal = group_subquery(
            items,
            "order",
            Sum(F("quantity") * F("unit_price"), output_field=MONEY),
            MONEY,
            default=Decimal("0"),
        )
        return self.annotate(
            subtotal=subtotal,
            item_count=group_subquery(items, "order", Sum("quantity"), IntegerField()),
        ).annotate(total=models.ExpressionWrapper(F("subtotal") - F("discount"), output_field=MONEY))


class ArtistQuerySet(models.QuerySet):
    def with_album_count(self):
        from .models import Album

        albums = Album.objects.filter(artist=OuterRef("pk"))
        return self.annotate(
            album_count=group_subquery(albums, "artist", Count("pk"), IntegerField()),
        )


class GenreQuerySet(models.QuerySet):
    def with_descendants(self, slug):
        """Gênero `slug` e seus filhos e netos (a árvore do projeto tem 3 níveis)."""
        return self.filter(
            Q(slug=slug) | Q(parent__slug=slug) | Q(parent__parent__slug=slug)
        )
