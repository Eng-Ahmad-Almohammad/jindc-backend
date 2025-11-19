"""Core views."""

from django.http import HttpRequest, HttpResponse


def health_check(request: HttpRequest) -> HttpResponse:
    """Health check view."""
    return HttpResponse("OK")
