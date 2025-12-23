"""URL configuration for config app."""

from rest_framework.routers import DefaultRouter

from .views import PopulationGlobalVariablesViewSet

# Create router
router = DefaultRouter()
router.register(
    r"population-global-variables",
    PopulationGlobalVariablesViewSet,
    basename="population_global_variables",
)

urlpatterns = router.urls
