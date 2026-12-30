from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("labels", views.LabelViewSet, basename="label")
router.register("genres", views.GenreViewSet, basename="genre")
router.register("tags", views.TagViewSet, basename="tag")
router.register("artists", views.ArtistViewSet, basename="artist")
router.register("artist-profiles", views.ArtistProfileViewSet, basename="artist-profile")
router.register("albums", views.AlbumViewSet, basename="album")
router.register("tracks", views.TrackViewSet, basename="track")
router.register("playlists", views.PlaylistViewSet, basename="playlist")
router.register("playlist-tracks", views.PlaylistTrackViewSet, basename="playlist-track")
router.register("customers", views.CustomerViewSet, basename="customer")
router.register("orders", views.OrderViewSet, basename="order")
router.register("order-items", views.OrderItemViewSet, basename="order-item")
router.register("reviews", views.ReviewViewSet, basename="review")

urlpatterns = router.urls
