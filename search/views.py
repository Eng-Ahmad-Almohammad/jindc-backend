"""Search view."""

from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .service import SearchService


class SearchView(APIView):
    """Search view."""

    permission_classes = [AllowAny]

    def get(self: "SearchView", request: Request) -> Response:
        """Get search results."""
        query = request.query_params.get("q", "")
        if not query:
            return Response({"error": "Missing search query"}, status=400)

        limit = int(request.query_params.get("limit", 10))
        providers_param = request.query_params.get("providers", "")
        provider_names = [
            p.strip() for p in providers_param.split(",") if p.strip()
        ] or None

        filters = {}
        if "type" in request.query_params:
            filters["type"] = request.query_params["type"]

        service = SearchService()
        results = service.search(
            query=query,
            limit=limit,
            provider_names=provider_names,
            **filters,
        )
        return Response({"count": len(results), "results": results})
