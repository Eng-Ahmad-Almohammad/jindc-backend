"""Views for the dashboards app."""

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import PublishedDashboard, PublishedDataset
from .serializers import (
    DatasetDetailsSerializer,
    EmbedTokenSerializer,
    PublishDashboardSerializer,
    PublishDatasetSerializer,
    PublishedDashboardSerializer,
    PublishedDatasetSerializer,
    SupersetDashboardSerializer,
    SupersetDatasetSerializer,
)


class AvailableDashboardsView(APIView):
    """List dashboards available from Superset (not yet published)."""

    def get(self: "AvailableDashboardsView", request: Request) -> Response:
        """Get list of available published dashboards from Superset."""
        from .superset_client import SupersetClientManager

        try:
            # Filter for published dashboards using Superset API
            filters = {
                "filters": [
                    {
                        "col": "published",
                        "opr": "eq",
                        "value": True,
                    },
                ],
            }

            dashboards = SupersetClientManager.list_dashboards(filters)
            serializer = SupersetDashboardSerializer(dashboards, many=True)
            return Response(serializer.data)
        except Exception as e:
            return Response(
                {"error": f"Failed to fetch dashboards: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class PublishDashboardView(APIView):
    """Publish a dashboard into our system (Back Office Portal)."""

    def post(self: "PublishDashboardView", request: Request) -> Response:
        """Publish a dashboard from Superset and enable embedding."""
        from .superset_client import SupersetClientManager

        serializer = PublishDashboardSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        superset_id = serializer.validated_data["superset_id"]

        try:
            # Get dashboard details from Superset
            dashboard_data = SupersetClientManager.get_dashboard_by_id(superset_id)

            # Check if already published
            if PublishedDashboard.objects.filter(superset_id=superset_id).exists():
                return Response(
                    {"error": "Dashboard already published"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Enable embedding in Superset and get embed UUID
            embed_uuid = SupersetClientManager.enable_dashboard_embedding(superset_id)

            # Create published dashboard with embed UUID
            published_dashboard = PublishedDashboard.objects.create(
                superset_id=superset_id,
                embed_uuid=embed_uuid,
                title=dashboard_data.get("dashboard_title", "Untitled Dashboard"),
                url=dashboard_data.get("url", ""),
                thumbnail_url=dashboard_data.get("thumbnail_url"),
            )

            response_serializer = PublishedDashboardSerializer(published_dashboard)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response(
                {"error": f"Failed to publish dashboard: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class PublishedDashboardsView(APIView):
    """List dashboards published into our app (Public Portal)."""

    def get(self: "PublishedDashboardsView", request: Request) -> Response:
        """Get list of published dashboards with embed UUIDs for public portal."""
        # Only return dashboards that have embed UUIDs (successfully published)
        dashboards = PublishedDashboard.objects.filter(
            is_active=True,
            embed_uuid__isnull=False,
        ).exclude(embed_uuid="")

        serializer = PublishedDashboardSerializer(dashboards, many=True)
        return Response(serializer.data)


class EmbedTokenView(APIView):
    """Generate embed token for a published dashboard."""

    def get(self: "EmbedTokenView", request: Request, superset_id: str) -> Response:
        """Get embed token for a dashboard."""
        from .superset_client import SupersetClientManager

        try:
            # Get the published dashboard
            published_dashboard = get_object_or_404(
                PublishedDashboard,
                superset_id=superset_id,
                is_active=True,
            )

            # Generate guest token for anonymous or authenticated users
            if request.user.is_authenticated:
                user_info = {
                    "username": request.user.username,
                    "user_id": str(request.user.id),
                }
            else:
                user_info = {
                    "username": "guest",
                    "user_id": "guest",
                }

            token_data = SupersetClientManager.generate_guest_token(
                published_dashboard.embed_uuid,
                user_info,
            )

            response_serializer = EmbedTokenSerializer(token_data)
            return Response(response_serializer.data)

        except Exception as e:
            return Response(
                {"error": f"Failed to generate embed token: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class AvailableDatasetsView(APIView):
    """List datasets available from Superset (not yet published)."""

    def get(self: "AvailableDatasetsView", request: Request) -> Response:
        """Get list of available datasets from Superset."""
        from .superset_client import SupersetClientManager

        try:
            datasets = SupersetClientManager.list_datasets()
            serializer = SupersetDatasetSerializer(datasets, many=True)
            return Response(serializer.data)
        except Exception as e:
            return Response(
                {"error": f"Failed to fetch datasets: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class DatasetDetailsView(APIView):
    """Get detailed information about a dataset including columns and metrics."""

    def get(self: "DatasetDetailsView", request: Request, superset_id: int) -> Response:
        """Get dataset details with columns and metrics for column selection."""
        from .superset_client import SupersetClientManager

        try:
            # Get dataset details from Superset
            dataset_data = SupersetClientManager.get_dataset_by_id(superset_id)
            serializer = DatasetDetailsSerializer(dataset_data)
            return Response(serializer.data)
        except Exception as e:
            return Response(
                {"error": f"Failed to fetch dataset details: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class PublishDatasetView(APIView):
    """Publish a dataset into our system (Back Office Portal)."""

    def post(self: "PublishDatasetView", request: Request) -> Response:
        """Publish a dataset from Superset with selected columns."""
        from .superset_client import SupersetClientManager

        serializer = PublishDatasetSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        superset_id = serializer.validated_data["superset_id"]
        selected_columns = serializer.validated_data.get("selected_columns", [])
        selected_metrics = serializer.validated_data.get("selected_metrics", [])

        try:
            # Get dataset details from Superset
            dataset_data = SupersetClientManager.get_dataset_by_id(superset_id)

            # Check if already published
            if PublishedDataset.objects.filter(superset_id=superset_id).exists():
                return Response(
                    {"error": "Dataset already published"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Extract database name from database object
            database = dataset_data.get("database", {})
            database_name = database.get("database_name", "") if database else ""

            # Create published dataset with selected columns
            published_dataset = PublishedDataset.objects.create(
                superset_id=superset_id,
                table_name=dataset_data.get("table_name", "Untitled Dataset"),
                database_name=database_name,
                schema=dataset_data.get("schema"),
                description=dataset_data.get("description"),
                selected_columns=selected_columns,
                selected_metrics=selected_metrics,
            )

            response_serializer = PublishedDatasetSerializer(published_dataset)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response(
                {"error": f"Failed to publish dataset: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class PublishedDatasetsView(APIView):
    """List datasets published into our app (Public Portal)."""

    def get(self: "PublishedDatasetsView", request: Request) -> Response:
        """Get list of published datasets for public portal."""
        datasets = PublishedDataset.objects.filter(is_active=True)

        serializer = PublishedDatasetSerializer(datasets, many=True)
        return Response(serializer.data)


class DatasetDataView(APIView):
    """Get actual data from a published dataset."""

    def post(self: "DatasetDataView", request: Request, superset_id: int) -> Response:
        """Get data for a dataset with optional query context."""
        from .superset_client import SupersetClientManager

        try:
            # Get the published dataset
            published_dataset = get_object_or_404(
                PublishedDataset,
                superset_id=superset_id,
                is_active=True,
            )

            # Get optional query context from request body
            query_context = request.data.get("query_context")

            # If no query context provided, build one from selected columns
            if not query_context and published_dataset.selected_columns:
                query_context = {
                    "datasource": {
                        "id": published_dataset.superset_id,
                        "type": "table",
                    },
                    "queries": [
                        {
                            "columns": published_dataset.selected_columns,
                            "metrics": [],
                            "orderby": [],
                            "filters": [],
                            "is_rowcount": False,
                            "result_type": "results",
                        },
                    ],
                    "result_format": "json",
                    "result_type": "results",
                }

            # Get dataset data from Superset
            data = SupersetClientManager.get_dataset_data(
                published_dataset.superset_id,
                query_context,
            )
            print(data)

            return Response(data)

        except Exception as e:
            return Response(
                {"error": f"Failed to fetch dataset data: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
