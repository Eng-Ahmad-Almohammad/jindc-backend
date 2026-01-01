"""URL configuration for content app."""

from django.urls import include, path
from rest_framework_nested import routers

from .views import (
    ContentTreeRangeView,
    ContentTreeView,
    FolderViewSet,
    GovernorateViewSet,
    SectionMetadataViewSet,
    SectionViewSet,
    StatisticsView,
    TopicMetadataViewSet,
    TopicViewSet,
)

# Create main router
router = routers.SimpleRouter()
router.register(r"topics", TopicViewSet, basename="topic")
router.register(r"governorate", GovernorateViewSet, basename="governorate")


# Create nested router for sections under topics
topics_router = routers.NestedSimpleRouter(router, r"topics", lookup="topic")
topics_router.register(r"sections", SectionViewSet, basename="topic-section")
topics_router.register(r"metadata", TopicMetadataViewSet, basename="topic-metadata")

# Create nested router for folders under sections
sections_router = routers.NestedSimpleRouter(
    topics_router,
    r"sections",
    lookup="section",
)
sections_router.register(r"folders", FolderViewSet, basename="section-folder")
sections_router.register(
    r"metadata",
    SectionMetadataViewSet,
    basename="section-metadata",
)

urlpatterns = [
    # Main router
    path("", include(router.urls)),
    # Nested routers
    path("", include(topics_router.urls)),
    path("", include(sections_router.urls)),
    # Tree view
    path("tree/", ContentTreeView.as_view(), name="content-tree"),
    # Tree range view (with from/to level parameters)
    path("tree-range/", ContentTreeRangeView.as_view(), name="content-tree-range"),
    # Statistics view
    path("statistics/", StatisticsView.as_view(), name="content-statistics"),
]
