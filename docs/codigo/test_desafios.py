"""Testes dos desafios de docs/desafios.md, uma classe por desafio.

Copie este arquivo para lab/test_desafios.py e rode uma classe por vez:

    poetry run python manage.py test lab.test_desafios.NPlusOneTests

Os testes só conhecem as URLs, o JSON e os models. Os nomes das suas classes,
métodos e managers são livres.
"""

from collections import defaultdict
from decimal import Decimal

from django.db import connection
from django.db.models import Q
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from .models import (
    Album,
    Artist,
    Customer,
    Genre,
    Order,
    OrderItem,
    Review,
    Track,
)

SOLD = ("paid", "shipped")

RESOURCES = [
    "labels", "genres", "tags", "artists", "artist-profiles", "albums", "tracks", "playlists",
    "playlist-tracks", "customers", "orders", "order-items", "reviews",
]


class ChallengeTestCase(APITestCase):
    def get(self, path, **params):
        response = self.client.get(f"/api/{path}", params)
        self.assertEqual(response.status_code, 200, f"/api/{path} {params}: {response.content[:300]}")
        return response.json()

    def ids(self, path, **params):
        """IDs de todos os resultados; falha se algum vier repetido."""
        data = self.get(path, page_size=100, **params)
        ids = [row["id"] for row in data["results"]]
        self.assertEqual(len(ids), len(set(ids)), "há linhas repetidas")
        self.assertEqual(data["count"], len(ids))
        return set(ids)

    def assertFilter(self, path, params, expected):
        expected = set(expected.values_list("pk", flat=True))
        self.assertTrue(expected, "o caso de teste não deveria ser vazio")
        self.assertEqual(self.ids(path, **params), expected, params)


# 1
class NPlusOneTests(ChallengeTestCase):
    def test_query_count_does_not_grow_with_page_size(self):
        for resource in RESOURCES:
            with self.subTest(resource):
                with CaptureQueriesContext(connection) as small:
                    self.get(f"{resource}/", page_size=2)
                with CaptureQueriesContext(connection) as large:
                    self.get(f"{resource}/", page_size=50)
                self.assertEqual(len(small), len(large))


# 2
class SimpleFilterTests(ChallengeTestCase):
    def test_album_filters(self):
        cases = [
            ({"format": "vinyl"}, Q(format="vinyl")),
            ({"price_min": 100, "price_max": 300}, Q(price__gte=100, price__lte=300)),
            ({"year_min": 1980, "year_max": 1999}, Q(year__gte=1980, year__lte=1999)),
            ({"rating_min": 4}, Q(average_rating__gte=4)),
            ({"in_stock": "true"}, Q(stock__gt=0)),
            ({"in_stock": "false"}, Q(stock=0)),
            ({"tag": "cult"}, Q(tags__slug="cult")),
        ]
        for params, condition in cases:
            with self.subTest(params):
                self.assertFilter("albums/", params, Album.objects.filter(condition))

    def test_order_filters(self):
        self.assertFilter(
            "orders/", {"status": ["paid", "shipped"]}, Order.objects.filter(status__in=SOLD)
        )
        self.assertFilter(
            "orders/", {"has_coupon": "true"}, Order.objects.filter(coupon__isnull=False)
        )
        self.assertFilter(
            "orders/",
            {"created_after": "2026-01-01", "created_before": "2026-03-31"},
            Order.objects.filter(
                created_at__date__gte="2026-01-01", created_at__date__lte="2026-03-31"
            ),
        )

    def test_search_and_ordering(self):
        self.assertFilter(
            "albums/",
            {"search": "meridian"},
            Album.objects.filter(
                Q(title__icontains="meridian") | Q(artist__name__icontains="meridian")
            ),
        )
        prices = [
            Decimal(row["price"])
            for row in self.get("albums/", ordering="-price", page_size=100)["results"]
        ]
        self.assertEqual(prices, sorted(prices, reverse=True))


# 3
class RelatedFilterTests(ChallengeTestCase):
    def test_existence_filters(self):
        cases = [
            ("artists/", "has_label", Artist.objects.filter(label__isnull=False)),
            ("artists/", "has_profile", Artist.objects.filter(profile__isnull=False)),
            ("artists/", "has_albums", Artist.objects.filter(albums__isnull=False).distinct()),
            ("albums/", "has_reviews", Album.objects.filter(reviews__isnull=False).distinct()),
            ("customers/", "has_orders", Customer.objects.filter(orders__isnull=False).distinct()),
        ]
        for path, param, with_related in cases:
            with self.subTest(param):
                self.assertFilter(path, {param: "true"}, with_related)
                without = with_related.model.objects.exclude(
                    pk__in=list(with_related.values_list("pk", flat=True))
                )
                self.assertFilter(path, {param: "false"}, without)

    def test_genre_includes_descendants(self):
        family = Genre.objects.filter(
            Q(slug="rock") | Q(parent__slug="rock") | Q(parent__parent__slug="rock")
        )
        self.assertFilter(
            "albums/", {"genre": "rock"}, Album.objects.filter(genres__in=family).distinct()
        )

    def test_has_comment_treats_null_and_empty_alike(self):
        empty = Q(comment__isnull=True) | Q(comment="")
        self.assertFilter("reviews/", {"has_comment": "false"}, Review.objects.filter(empty))
        self.assertFilter("reviews/", {"has_comment": "true"}, Review.objects.exclude(empty))


# 4
class ReadWriteSerializerTests(ChallengeTestCase):
    def test_album_reads_nested(self):
        album = Album.objects.get(title="Crown of Rivets")
        data = self.get(f"albums/{album.pk}/")
        self.assertEqual(data["artist"]["name"], "Iron Meridian")
        self.assertEqual(data["label"]["name"], "Iron Anvil Music")
        self.assertEqual({g["slug"] for g in data["genres"]}, {"heavy-metal", "thrash-metal"})
        self.assertIs(data["in_stock"], True)

    def test_artist_without_profile_or_label(self):
        artist = Artist.objects.get(name="Silent Debut")
        data = self.get(f"artists/{artist.pk}/")
        self.assertIsNone(data["profile"])
        self.assertIsNone(data["label"])

    def test_album_writes_ids_and_answers_nested(self):
        payload = {
            "title": "Primeiro",
            "artist": Artist.objects.get(name="Silent Debut").pk,
            "year": 2026,
            "price": "30.00",
            "format": "cd",
            "genres": [Genre.objects.get(slug="rock").pk],
        }
        response = self.client.post("/api/albums/", payload, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["artist"]["name"], "Silent Debut")
        self.assertEqual(response.json()["genres"][0]["slug"], "rock")


# 5
class ErrorHandlingTests(ChallengeTestCase):
    def test_check_constraint_becomes_400(self):
        album = Album.objects.first()
        response = self.client.patch(f"/api/albums/{album.pk}/", {"price": "-1"})
        self.assertEqual(response.status_code, 400)

    def test_protected_delete_becomes_409(self):
        buyer = Customer.objects.filter(orders__isnull=False).first()
        self.assertEqual(self.client.delete(f"/api/customers/{buyer.pk}/").status_code, 409)
        rock = Genre.objects.get(slug="rock")
        self.assertEqual(self.client.delete(f"/api/genres/{rock.pk}/").status_code, 409)

    def test_genre_cycle_becomes_400(self):
        rock = Genre.objects.get(slug="rock")
        thrash = Genre.objects.get(slug="thrash-metal")
        response = self.client.patch(f"/api/genres/{rock.pk}/", {"parent": thrash.pk})
        self.assertEqual(response.status_code, 400)


# 6
class RestockTests(ChallengeTestCase):
    def test_adds_to_stock(self):
        album = Album.objects.filter(stock__gt=0).first()
        response = self.client.post(f"/api/albums/{album.pk}/restock/", {"quantity": 7})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["stock"], album.stock + 7)

    def test_rejects_non_positive_quantity(self):
        album = Album.objects.first()
        response = self.client.post(f"/api/albums/{album.pk}/restock/", {"quantity": 0})
        self.assertEqual(response.status_code, 400)


# 7
class NestedOrderTests(ChallengeTestCase):
    def setUp(self):
        self.customer = Customer.objects.first()
        self.album = Album.objects.filter(stock__gt=0).first()
        self.item = {"album": self.album.pk, "quantity": 2}

    def post(self, **payload):
        return self.client.post(
            "/api/orders/", {"customer": self.customer.pk, **payload}, format="json"
        )

    def test_copies_price_and_returns_totals(self):
        response = self.post(items=[self.item], discount="5.00")
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(Decimal(data["items"][0]["unit_price"]), self.album.price)
        self.assertEqual(Decimal(data["subtotal"]), self.album.price * 2)
        self.assertEqual(Decimal(data["total"]), self.album.price * 2 - 5)

    def test_validation(self):
        before = Order.objects.count()
        for payload in (
            {},
            {"items": []},
            {"items": [self.item, self.item]},
            {"items": [self.item], "discount": "99999"},
        ):
            with self.subTest(payload):
                self.assertEqual(self.post(**payload).status_code, 400)
        self.assertEqual(Order.objects.count(), before)


# 8
class RatingCacheTests(ChallengeTestCase):
    def test_average_follows_reviews(self):
        album = Album.objects.get(title="Vector Zero")
        first, second = Customer.objects.all()[:2]

        def average():
            album.refresh_from_db()
            return album.average_rating

        def review(customer, rating):
            response = self.client.post(
                "/api/reviews/", {"album": album.pk, "customer": customer.pk, "rating": rating}
            )
            self.assertEqual(response.status_code, 201, response.content)
            return f"/api/reviews/{response.json()['id']}/"

        self.assertIsNone(average())
        one = review(first, 4)
        self.assertEqual(average(), Decimal("4.00"))
        two = review(second, 1)
        self.assertEqual(average(), Decimal("2.50"))
        self.client.patch(two, {"rating": 5})
        self.assertEqual(average(), Decimal("4.50"))
        self.client.delete(one)
        self.client.delete(two)
        self.assertIsNone(average())


# 9
class GenreTreeTests(ChallengeTestCase):
    def test_nested_tree_with_one_query(self):
        with self.assertNumQueries(1):
            roots = self.get("genres/tree/")
        self.assertEqual({g["slug"] for g in roots}, {"rock", "electronic", "jazz", "mpb"})
        rock = next(g for g in roots if g["slug"] == "rock")
        metal = next(g for g in rock["children"] if g["slug"] == "heavy-metal")
        self.assertEqual({g["slug"] for g in metal["children"]}, {"thrash-metal", "death-metal"})


# 10
class AlbumFullTests(ChallengeTestCase):
    def test_tracks_and_reviews_with_fixed_queries(self):
        album = Album.objects.get(title="Ashen Throne")
        # álbum, genres, tags, tracks e reviews
        with self.assertNumQueries(5):
            data = self.get(f"albums/{album.pk}/full/")
        self.assertEqual(len(data["reviews"]), album.reviews.count())
        self.assertIsInstance(data["reviews"][0]["customer"], str)
        numbers = [t["track_number"] for t in data["tracks"]]
        self.assertEqual(numbers, list(range(1, album.tracks.count() + 1)))


# 11
class AlbumStatsTests(ChallengeTestCase):
    def test_rows_are_not_inflated_by_joins(self):
        rows = self.get("albums/stats/", page_size=100)["results"]
        self.assertEqual(len(rows), Album.objects.count())
        for row in rows:
            items = OrderItem.objects.filter(album=row["id"], order__status__in=SOLD)
            self.assertEqual(row["units_sold"], sum(i.quantity for i in items))
            self.assertEqual(
                Decimal(row["revenue"]), sum(i.quantity * i.unit_price for i in items)
            )
            self.assertEqual(row["review_count"], Review.objects.filter(album=row["id"]).count())
            self.assertEqual(row["track_count"], Track.objects.filter(album=row["id"]).count())

    def test_ordering_and_summary(self):
        for params in ({}, {"genre": "rock"}):
            with self.subTest(params):
                data = self.get("albums/stats/", page_size=100, **params)
                rows, summary = data["results"], data["summary"]
                revenues = [Decimal(row["revenue"]) for row in rows]
                self.assertEqual(revenues, sorted(revenues, reverse=True))
                self.assertEqual(summary["total_albums"], len(rows))
                self.assertEqual(summary["total_units_sold"], sum(r["units_sold"] for r in rows))
                self.assertEqual(Decimal(summary["total_revenue"]), sum(revenues))


# 12
class RankingTests(ChallengeTestCase):
    def test_rank_restarts_for_each_format_and_ties_share_it(self):
        rows = self.get("albums/ranking/", page_size=100)["results"]
        self.assertEqual(len(rows), Album.objects.count())
        by_format = defaultdict(list)
        for row in rows:
            by_format[row["format"]].append(row)
        self.assertEqual(set(by_format), {"vinyl", "cd", "digital"})
        for group in by_format.values():
            for row in group:
                better = sum(other["units_sold"] > row["units_sold"] for other in group)
                self.assertEqual(row["rank"], better + 1)

    def test_top(self):
        rows = self.get("albums/ranking/", top=2, page_size=100)["results"]
        self.assertTrue(rows)
        self.assertTrue(all(row["rank"] <= 2 for row in rows))
        self.assertEqual(self.client.get("/api/albums/ranking/", {"top": "x"}).status_code, 400)


# 13
class TopTracksTests(ChallengeTestCase):
    def test_n_most_played_per_album(self):
        rows = self.get("tracks/top-per-album/", n=2, page_size=100)["results"]
        by_album = defaultdict(list)
        for row in rows:
            by_album[row["album"]].append(row["id"])
        self.assertEqual(len(by_album), 29)
        for album, ids in by_album.items():
            best = Track.objects.filter(album=album).order_by("-plays_count", "track_number")[:2]
            self.assertEqual(ids, [track.pk for track in best])

    def test_invalid_n(self):
        self.assertEqual(self.client.get("/api/tracks/top-per-album/", {"n": 0}).status_code, 400)


# 14
class SpendingTests(ChallengeTestCase):
    def test_totals_tiers_and_open_orders(self):
        rows = self.get("customers/spending/", page_size=100)["results"]
        self.assertEqual(len(rows), Customer.objects.count())
        spent_values = [Decimal(row["total_spent"]) for row in rows]
        self.assertEqual(spent_values, sorted(spent_values, reverse=True))
        for row in rows:
            orders = Order.objects.filter(customer=row["id"])
            spent = Decimal("0")
            for order in orders.filter(status__in=SOLD):
                spent += sum(i.quantity * i.unit_price for i in order.items.all()) - order.discount
            self.assertEqual(Decimal(row["total_spent"]), spent)
            tier = (
                "gold" if spent >= 1500 else "silver" if spent >= 600
                else "bronze" if spent > 0 else "none"
            )
            self.assertEqual(row["tier"], tier)
            self.assertEqual(row["order_count"], orders.count())
            self.assertEqual(row["has_open_order"], orders.filter(status="pending").exists())
            self.assertEqual(row["last_order_at"] is None, not orders.exists())


# 15
class MonthlySummaryTests(ChallengeTestCase):
    def test_counts_and_revenue(self):
        rows = self.get("orders/monthly-summary/")
        months = [row["month"] for row in rows]
        self.assertEqual(months, sorted(months))
        self.assertRegex(months[0], r"^\d{4}-\d{2}$")
        self.assertEqual(sum(row["orders"] for row in rows), Order.objects.count())
        for status in Order.Status.values:
            self.assertEqual(
                sum(row[status] for row in rows), Order.objects.filter(status=status).count()
            )
        expected = Decimal("0")
        for order in Order.objects.filter(status__in=SOLD).prefetch_related("items"):
            expected += sum(i.quantity * i.unit_price for i in order.items.all()) - order.discount
        self.assertEqual(sum(Decimal(row["revenue"]) for row in rows), expected)
