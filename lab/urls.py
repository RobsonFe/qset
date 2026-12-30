from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("labels", views.LabelViewSet)
router.register("genres", views.GenreViewSet)
router.register("tags", views.TagViewSet)
router.register("artists", views.ArtistViewSet)
router.register("artist-profiles", views.ArtistProfileViewSet)
router.register("albums", views.AlbumViewSet)
router.register("tracks", views.TrackViewSet)
router.register("playlists", views.PlaylistViewSet)
router.register("playlist-tracks", views.PlaylistTrackViewSet)
router.register("customers", views.CustomerViewSet)
router.register("orders", views.OrderViewSet)
router.register("order-items", views.OrderItemViewSet)
router.register("reviews", views.ReviewViewSet)

urlpatterns = router.urls
