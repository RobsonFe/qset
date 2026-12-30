"""Testes da base do laboratório: seed, CRUD e admin.

O banco de teste roda as migrações, portanto já nasce com o seed. Estes testes
devem continuar passando enquanto você evolui as views e os serializers. Os
testes dos desafios ficam em docs/codigo/test_desafios.py.
"""

from django.apps import apps
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APITestCase

from .migrations._seed_data import seed
from .models import Album, Artist, Customer, Genre, Label, Order, Playlist, Review, Tag, Track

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

RESOURCES = [
    "labels", "genres", "tags", "artists", "artist-profiles", "albums", "tracks", "playlists",
    "playlist-tracks", "customers", "orders", "order-items", "reviews",
]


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
        self.assertGreaterEqual(len(Order.objects.dates("created_at", "month")), 15)

    def test_average_rating_cache_matches_reviews(self):
        rated = Album.objects.filter(average_rating__isnull=False)
        reviewed = Album.objects.filter(reviews__isnull=False).distinct()
        self.assertEqual(set(rated), set(reviewed))


class CrudTests(APITestCase):
    def test_every_list_and_detail(self):
        for resource in RESOURCES:
            with self.subTest(resource):
                response = self.client.get(f"/api/{resource}/")
                self.assertEqual(response.status_code, 200)
                data = response.json()
                self.assertGreater(data["count"], 0)
                detail = self.client.get(f"/api/{resource}/{data['results'][0]['id']}/")
                self.assertEqual(detail.status_code, 200)

    def test_full_cycle(self):
        created = self.client.post("/api/tags/", {"name": "Lo-fi", "slug": "lo-fi"})
        self.assertEqual(created.status_code, 201, created.content)
        url = f"/api/tags/{created.json()['id']}/"

        replaced = self.client.put(url, {"name": "Lofi", "slug": "lofi"})
        self.assertEqual(replaced.status_code, 200, replaced.content)
        patched = self.client.patch(url, {"name": "Lo-Fi"})
        self.assertEqual(patched.json()["name"], "Lo-Fi")
        self.assertEqual(patched.json()["slug"], "lofi")

        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_create_album_with_relations(self):
        rock = Genre.objects.get(slug="rock")
        tag = Tag.objects.get(slug="estreia")
        payload = {
            "title": "Primeiro",
            "artist": Artist.objects.get(name="Silent Debut").pk,
            "year": 2026,
            "price": "30.00",
            "format": "cd",
            "genres": [rock.pk],
            "tags": [tag.pk],
        }
        response = self.client.post("/api/albums/", payload, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        album = Album.objects.get(title="Primeiro")
        self.assertEqual(list(album.genres.all()), [rock])
        self.assertEqual(list(album.tags.all()), [tag])

    def test_unique_constraint_becomes_400(self):
        track = Track.objects.first()
        response = self.client.post(
            "/api/tracks/",
            {"album": track.album_id, "title": "x", "track_number": track.track_number,
             "duration_seconds": 10},
        )
        self.assertEqual(response.status_code, 400)


class AdminTests(TestCase):
    def test_every_changelist_and_change_form(self):
        user = get_user_model().objects.create_superuser("admin-test", password="x")
        self.client.force_login(user)
        for model in apps.get_app_config("lab").get_models():
            name = model._meta.model_name
            with self.subTest(name):
                response = self.client.get(reverse(f"admin:lab_{name}_changelist"), {"q": "a"})
                self.assertEqual(response.status_code, 200)
                url = reverse(f"admin:lab_{name}_change", args=[model.objects.first().pk])
                self.assertEqual(self.client.get(url).status_code, 200)
