"""Storage utils views."""

from django.conf import settings
from django.http import HttpRequest, HttpResponseNotFound, StreamingHttpResponse
from django.utils.translation import gettext_lazy as _

from .utils import get_s3_client


def stream_public_media(request: HttpRequest, path: str) -> StreamingHttpResponse:
    """Streams public (CMS) media files through Django.

    Use for topic images, banners, or static public assets.
    Example URL: /media/<path>
    """
    s3 = get_s3_client()
    try:
        obj = s3.get_object(Bucket=settings.AWS_STORAGE_BUCKET_NAME, Key=path)
        response = StreamingHttpResponse(
            obj["Body"].iter_chunks(),
            content_type=obj.get("ContentType", "application/octet-stream"),
        )
        response["Cache-Control"] = "public, max-age=86400"  # Cache 1 day
        return response
    except s3.exceptions.NoSuchKey:
        return HttpResponseNotFound(_("File not found"))
    except Exception as e:
        return HttpResponseNotFound(str(e))


def stream_private_file(
    request: HttpRequest,
    key: str,
    filename: str = None,
) -> StreamingHttpResponse:
    """Streams a private file securely from MinIO.

    Use for user documents, reports, and confidential files.
    Example URL: /api/v1/files/<key>/download/
    """
    s3 = get_s3_client()
    try:
        obj = s3.get_object(Bucket=settings.AWS_STORAGE_BUCKET_NAME, Key=key)
        response = StreamingHttpResponse(
            obj["Body"].iter_chunks(),
            content_type=obj.get("ContentType", "application/octet-stream"),
        )
        response["Content-Disposition"] = (
            f'attachment; filename="{filename or key.split("/")[-1]}"'
        )
        return response
    except s3.exceptions.NoSuchKey:
        return HttpResponseNotFound(_("File not found"))
    except Exception as e:
        return HttpResponseNotFound(str(e))
