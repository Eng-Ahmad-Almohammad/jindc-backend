"""URL configuration for superset_integration app."""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .views import AvailableDatasetsView, DatasetColumnsView, DatasetViewSet, KPIViewSet, PublishDatasetView

# Create router
router = SimpleRouter()
router.register(r"datasets", DatasetViewSet, basename="dataset")
router.register(r"kpis", KPIViewSet, basename="kpi")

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
    path("datasets/publish/", PublishDatasetView.as_view(), name="publish-dataset"),
    path("", include(router.urls)),
]
