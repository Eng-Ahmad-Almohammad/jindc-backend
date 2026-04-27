"""Search views."""

from django.utils.translation import gettext_lazy as _
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .service import SearchService


class SearchView(APIView):
    """Search view."""

    permission_classes = [AllowAny]
    pagination_class = LimitOffsetPagination

    def get(self: "SearchView", request: Request) -> Response:
        """Get search results."""
        query = request.query_params.get("q", "")
        if not query:
            return Response({"error": _("Missing search query")}, status=400)

        providers_param = request.query_params.get("providers", "")
        provider_names = [
            p.strip() for p in providers_param.split(",") if p.strip()
        ] or None

        filters = {}
        if "type" in request.query_params:
            filters["type"] = request.query_params["type"]
        if "is_published" in request.query_params:
            filters["is_published"] = request.query_params["is_published"]
        if "categories" in request.query_params:
            filters["categories"] = request.query_params["categories"]

        # Initialize paginator with default limit
        paginator = self.pagination_class()
        paginator.default_limit = 10

        # Fetch a reasonable maximum from each provider to support offset pagination
        # This allows proper pagination across combined results from multiple providers
        max_results_per_provider = 100

        service = SearchService()
        results = service.search(
            query=query,
            limit=max_results_per_provider,
            provider_names=provider_names,
            **filters,
        )

        # Paginate the combined results list
        # Ensure paginator state is set up correctly
        requested_limit = paginator.get_limit(request)
        paginator.limit = (
            requested_limit if requested_limit is not None else paginator.default_limit
        )
        paginator.offset = paginator.get_offset(request) or 0
        paginator.count = len(results)
        paginated_results = paginator.paginate_queryset(results, request)
        return paginator.get_paginated_response(paginated_results)


class AutocompleteView(APIView):
    """Autocomplete endpoint - returns text completions like Google search.

    Returns distinct titles/names that match the query prefix.
    Use this for search-as-you-type query completion.
    """

    permission_classes = [AllowAny]

    def get(self: "AutocompleteView", request: Request) -> Response:
        """Get autocomplete suggestions.

        Query Parameters:
            q: Search query (required, minimum 2 characters)
            limit: Maximum number of completions (default 5, max 10)

        Returns:
            List of text completions (strings)
        """
        query = request.query_params.get("q", "").strip()

        # Require minimum 2 characters
        if not query or len(query) < 2:
            return Response({"completions": []})

        # Parse limit (default 5, max 10)
        try:
            limit = min(int(request.query_params.get("limit", 5)), 10)
        except ValueError:
            limit = 5

        filters = {}
        if "categories" in request.query_params:
            filters["categories"] = request.query_params["categories"]

        service = SearchService()
        completions = service.autocomplete(query=query, limit=limit, **filters)

        return Response({"completions": completions})
