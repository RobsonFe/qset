"""O banco de teste roda as migrações, portanto já nasce com o seed."""

from decimal import Decimal

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import connection
from django.db.models import Count, F, Sum
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from rest_framework.test import APITestCase

from .migrations._seed_data import seed
from .models import (
    Album,
    Artist,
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
from .urls import router

EXPECTED_COUNTS = {
    "Label": 6,
    "Genre": 12,
    "Tag": 10,
    "Artist": 15,
    "ArtistProfile": 12,
    "Album": 30,
    "Playlist": 6,
    "Customer": 20,
    "Order": 60,
    "Review": 80,
}


def table_counts():
    return {m.__name__: m.objects.count() for m in apps.get_app_config("lab").get_models()}


class SeedTests(TestCase):
    def test_volumes(self):
        counts = table_counts()
        for name, expected in EXPECTED_COUNTS.items():
            self.assertEqual(counts[name], expected, name)
        self.assertTrue(150 <= counts["Track"] <= 200, counts["Track"])

    def test_rerunning_seed_does_not_duplicate(self):
        before = table_counts()
        seed(apps)
        self.assertEqual(table_counts(), before)

    def test_edge_cases_exist(self):
        self.assertTrue(Label.objects.filter(artists__isnull=True).exists())
        self.assertTrue(Artist.objects.filter(label__isnull=True).exists())
        self.assertTrue(Artist.objects.filter(profile__isnull=True).exists())
        self.assertTrue(Artist.objects.filter(albums__isnull=True).exists())
        self.assertTrue(Album.objects.filter(stock=0).exists())
        self.assertTrue(Album.objects.filter(release_date__isnull=True).exists())
        self.assertTrue(Album.objects.filter(reviews__isnull=True).exists())
        self.assertTrue(Album.objects.filter(order_items__isnull=True).exists())
        self.assertTrue(Album.objects.filter(tracks__isnull=True).exists())
        self.assertTrue(Playlist.objects.filter(entries__isnull=True).exists())
        self.assertTrue(Customer.objects.filter(orders__isnull=True).exists())
        self.assertTrue(Review.objects.filter(comment__isnull=True).exists())
        self.assertTrue(Review.objects.filter(comment="").exists())
        self.assertEqual(set(Order.objects.values_list("status", flat=True)), set(Order.Status.values))
        self.assertEqual(set(Review.objects.values_list("rating", flat=True)), {1, 2, 3, 4, 5})
        self.assertTrue(Genre.objects.filter(parent__parent__isnull=False).exists())
        self.assertEqual(Genre.objects.filter(name="Progressive").count(), 2)

    def test_dates_spread_over_more_than_a_year(self):
        months = Order.objects.dates("created_at", "month")
        self.assertGreaterEqual(len(months), 15)

    def test_average_rating_cache_matches_reviews(self):
        self.assertFalse(
            Album.objects.filter(reviews__isnull=True, average_rating__isnull=False).exists()
        )
        self.assertFalse(
            Album.objects.filter(reviews__isnull=False, average_rating__isnull=True).exists()
        )

    def test_subquery_stats_are_not_inflated_by_joins(self):
        for album in Album.objects.with_stats():
            sold = OrderItem.objects.filter(album=album, order__status__in=["paid", "shipped"])
            totals = sold.aggregate(
                units=Sum("quantity"), revenue=Sum(F("quantity") * F("unit_price"))
            )
            self.assertEqual(album.units_sold, totals["units"] or 0)
            self.assertAlmostEqual(album.revenue, totals["revenue"] or Decimal("0"), places=2)
            self.assertEqual(album.review_count, album.reviews.count())
            self.assertEqual(album.track_count, album.tracks.count())


class ReadEndpointTests(APITestCase):
    def get(self, url, **params):
        response = self.client.get(url, params)
        self.assertEqual(response.status_code, 200, f"{url} {params}: {response.content[:500]}")
        return response.json()

    def test_every_list_and_detail(self):
        for prefix, viewset, basename in router.registry:
            with self.subTest(prefix):
                data = self.get(reverse(f"{basename}-list"))
                self.assertGreater(data["count"], 0)
                pk = data["results"][0]["id"]
                self.get(reverse(f"{basename}-detail", args=[pk]))

    def test_query_count_does_not_grow_with_page_size(self):
        for prefix, viewset, basename in router.registry:
            url = reverse(f"{basename}-list")
            with self.subTest(prefix):
                with CaptureQueriesContext(connection) as small:
                    self.get(url, page_size=2)
                with CaptureQueriesContext(connection) as large:
                    self.get(url, page_size=50)
                self.assertEqual(len(small), len(large), [q["sql"] for q in large])
                self.assertLessEqual(len(large), 4)

    def test_album_full_uses_fixed_queries(self):
        album = Album.objects.annotate(n=Count("reviews")).order_by("-n").first()
        # álbum, genres, tags, tracks, reviews
        with self.assertNumQueries(5):
            data = self.get(reverse("album-full", args=[album.pk]))
        self.assertEqual(len(data["reviews"]), album.n)
        numbers = [t["track_number"] for t in data["tracks"]]
        self.assertEqual(numbers, sorted(numbers))

    def test_genre_filter_includes_descendants_without_duplicates(self):
        data = self.get(reverse("album-list"), genre="rock", page_size=100)
        ids = [row["id"] for row in data["results"]]
        expected = set(
            Album.objects.filter(genres__in=Genre.objects.with_descendants("rock"))
            .values_list("pk", flat=True)
        )
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), expected)
        self.assertTrue(Album.objects.filter(pk__in=ids, genres__slug="thrash-metal").exists())

    def test_stats_summary_and_ordering(self):
        data = self.get(reverse("album-stats"), page_size=100)
        revenues = [Decimal(row["revenue"]) for row in data["results"]]
        self.assertEqual(revenues, sorted(revenues, reverse=True))
        self.assertEqual(data["summary"]["total_albums"], 30)
        self.assertEqual(Decimal(data["summary"]["total_revenue"]), sum(revenues))

    def test_stats_with_genre_filter_is_not_inflated(self):
        data = self.get(reverse("album-stats"), genre="rock", page_size=100)
        self.assertEqual(data["summary"]["total_albums"], len(data["results"]))
        self.assertEqual(
            data["summary"]["total_units_sold"], sum(r["units_sold"] for r in data["results"])
        )

    def test_ranking_is_partitioned_by_format(self):
        data = self.get(reverse("album-ranking"), top=1)
        self.assertEqual({r["format"] for r in data["results"]}, {"vinyl", "cd", "digital"})
        self.assertTrue(all(r["rank"] == 1 for r in data["results"]))

    def test_top_tracks_per_album(self):
        data = self.get(reverse("track-top-per-album"), n=2, page_size=100)
        self.assertEqual(data["count"], 29 * 2)

    def test_invalid_window_parameters(self):
        for url in (reverse("album-ranking"), reverse("track-top-per-album")):
            response = self.client.get(url, {"top": "x", "n": "0"})
            self.assertEqual(response.status_code, 400)

    def test_customer_spending(self):
        data = self.get(reverse("customer-spending"), page_size=100)
        rows = data["results"]
        self.assertEqual({r["tier"] for r in rows}, {"gold", "silver", "bronze", "none"})
        sold = Order.objects.filter(status__in=["paid", "shipped"])
        gross = sold.aggregate(v=Sum(F("items__quantity") * F("items__unit_price")))["v"]
        discount = sold.aggregate(v=Sum("discount"))["v"]
        self.assertAlmostEqual(
            sum(Decimal(r["total_spent"]) for r in rows), gross - discount, places=2
        )

    def test_monthly_summary(self):
        rows = self.get(reverse("order-monthly-summary"))
        self.assertEqual(sum(r["orders"] for r in rows), 60)
        for row in rows:
            self.assertEqual(
                row["orders"], row["pending"] + row["paid"] + row["shipped"] + row["canceled"]
            )
        total = sum(Decimal(r["revenue"]) for r in rows)
        spending = Customer.objects.with_spending().aggregate(v=Sum("total_spent"))["v"]
        self.assertAlmostEqual(total, spending, places=2)

    def test_genre_tree_uses_one_query(self):
        with self.assertNumQueries(1):
            roots = self.get(reverse("genre-tree"))
        rock = next(g for g in roots if g["slug"] == "rock")
        metal = next(g for g in rock["children"] if g["slug"] == "heavy-metal")
        self.assertIn("thrash-metal", [g["slug"] for g in metal["children"]])

    def test_filters(self):
        cases = [
            ("label-list", {"is_active": "false"}),
            ("genre-list", {"is_root": "true"}),
            ("tag-list", {"slug": "classico"}),
            ("artist-list", {"has_label": "false"}),
            ("artist-list", {"has_profile": "false"}),
            ("artist-list", {"has_albums": "false"}),
            ("artist-profile-list", {"city": "recife"}),
            ("album-list", {"in_stock": "false"}),
            ("album-list", {"has_reviews": "false", "ordering": "-units_sold"}),
            ("album-list", {"price_min": 100, "price_max": 300, "tag": "cult"}),
            ("track-list", {"is_explicit": "true", "duration_min": 200}),
            ("playlist-list", {"is_empty": "true"}),
            ("customer-list", {"has_orders": "false"}),
            ("order-list", {"status": ["paid", "shipped"], "has_coupon": "true"}),
            ("order-list", {"created_after": "2026-01-01", "ordering": "-total"}),
            ("order-item-list", {"status": "canceled"}),
            ("review-list", {"has_comment": "false", "rating_min": 4}),
        ]
        for name, params in cases:
            with self.subTest(name=name, params=params):
                self.assertGreater(self.get(reverse(name), **params)["count"], 0)


class WriteEndpointTests(APITestCase):
    def test_create_order_copies_price_and_returns_totals(self):
        customer = Customer.objects.first()
        album = Album.objects.filter(stock__gt=0).first()
        response = self.client.post(
            reverse("order-list"),
            {"customer": customer.pk, "discount": "5.00",
             "items": [{"album": album.pk, "quantity": 2}]},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(data["items"][0]["unit_price"], str(album.price))
        self.assertEqual(Decimal(data["total"]), album.price * 2 - 5)

    def test_order_validation(self):
        customer = Customer.objects.first()
        album = Album.objects.first()
        item = {"album": album.pk, "quantity": 1}
        for payload in (
            {"customer": customer.pk},
            {"customer": customer.pk, "items": [item, item]},
            {"customer": customer.pk, "items": [item], "discount": "99999"},
        ):
            response = self.client.post(reverse("order-list"), payload, format="json")
            self.assertEqual(response.status_code, 400, payload)

    def test_review_changes_refresh_average_rating(self):
        album = Album.objects.get(title="Vector Zero")
        customer = Customer.objects.first()
        self.assertIsNone(album.average_rating)

        response = self.client.post(
            reverse("review-list"), {"album": album.pk, "customer": customer.pk, "rating": 4}
        )
        self.assertEqual(response.status_code, 201, response.content)
        album.refresh_from_db()
        self.assertEqual(album.average_rating, Decimal("4.00"))

        self.client.delete(reverse("review-detail", args=[response.json()["id"]]))
        album.refresh_from_db()
        self.assertIsNone(album.average_rating)

    def test_restock(self):
        album = Album.objects.filter(stock=0).first()
        response = self.client.post(reverse("album-restock", args=[album.pk]), {"quantity": 7})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["stock"], 7)

    def test_create_and_update_album(self):
        artist = Artist.objects.get(name="Silent Debut")
        payload = {
            "title": "Primeiro", "artist": artist.pk, "year": 2026, "price": "30.00",
            "format": "cd", "genres": [Genre.objects.get(slug="rock").pk],
            "tags": [Tag.objects.get(slug="estreia").pk],
        }
        response = self.client.post(reverse("album-list"), payload, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["artist"]["name"], "Silent Debut")

        url = reverse("album-detail", args=[response.json()["id"]])
        self.assertEqual(self.client.patch(url, {"price": "-1"}).status_code, 400)
        self.assertEqual(self.client.patch(url, {"price": "35.00"}).json()["price"], "35.00")
        duplicate = self.client.post(reverse("album-list"), payload, format="json")
        self.assertEqual(duplicate.status_code, 400)

    def test_constraints_return_400(self):
        track = Track.objects.first()
        response = self.client.post(
            reverse("track-list"),
            {"album": track.album_id, "title": "x", "track_number": track.track_number,
             "duration_seconds": 10},
        )
        self.assertEqual(response.status_code, 400)
        entry = PlaylistTrack.objects.first()
        response = self.client.post(
            reverse("playlist-track-list"),
            {"playlist": entry.playlist_id, "track": entry.track_id, "position": 99},
        )
        self.assertEqual(response.status_code, 400)

    def test_protected_delete_returns_409(self):
        rock = Genre.objects.get(slug="rock")
        response = self.client.delete(reverse("genre-detail", args=[rock.pk]))
        self.assertEqual(response.status_code, 409)
        buyer = Customer.objects.filter(orders__isnull=False).first()
        response = self.client.delete(reverse("customer-detail", args=[buyer.pk]))
        self.assertEqual(response.status_code, 409)

    def test_genre_cycle_is_rejected(self):
        rock = Genre.objects.get(slug="rock")
        thrash = Genre.objects.get(slug="thrash-metal")
        response = self.client.patch(reverse("genre-detail", args=[rock.pk]), {"parent": thrash.pk})
        self.assertEqual(response.status_code, 400)


class AdminTests(TestCase):
    def test_every_changelist_and_change_form(self):
        user = get_user_model().objects.create_superuser("admin-test", password="x")
        self.client.force_login(user)
        for model in apps.get_app_config("lab").get_models(include_auto_created=False):
            name = model._meta.model_name
            with self.subTest(name):
                response = self.client.get(reverse(f"admin:lab_{name}_changelist"), {"q": "a"})
                self.assertEqual(response.status_code, 200)
                url = reverse(f"admin:lab_{name}_change", args=[model.objects.first().pk])
                self.assertEqual(self.client.get(url).status_code, 200)
