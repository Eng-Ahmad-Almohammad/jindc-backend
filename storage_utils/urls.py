"""Storage utils URLs."""

from django.urls import path

from .views import stream_private_file, stream_public_media

urlpatterns = [
    # Public assets (like CMS topic images)
    path("media/<path:path>", stream_public_media, name="public-media"),
    # Secure private downloads
    path(
        "api/v1/files/<path:key>/download/",
        stream_private_file,
        name="download-private-file",
    ),
]
