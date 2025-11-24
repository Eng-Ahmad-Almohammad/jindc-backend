"""URL configuration for superset_integration app."""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .views import (
    AvailableDatasetsView,
    DatasetColumnsView,
    DatasetDataView,
    DatasetViewSet,
    KPIListCreateView,
    KPIRetrieveUpdateDestroyView,
)

# Create router
router = SimpleRouter()
router.register(r"datasets", DatasetViewSet, basename="dataset")

urlpatterns = [
    path(
        "datasets/available/",
        AvailableDatasetsView.as_view(),
        name="available-datasets",
    ),
    path(
        "datasets/available/<int:superset_id>/",
        DatasetColumnsView.as_view(),
        name="available-dataset-details",
    ),
    path(
        "datasets/<str:dataset_id>/data/",
        DatasetDataView.as_view(),
        name="dataset-data",
    ),
    # KPI endpoints using generics
    path(
        "kpis/",
        KPIListCreateView.as_view(),
        name="kpi-list-create",
    ),
    path(
        "kpis/<str:id>/",
        KPIRetrieveUpdateDestroyView.as_view(),
        name="kpi-retrieve-update-destroy",
    ),
    path("", include(router.urls)),
]
