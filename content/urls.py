"""URL configuration for content app."""

from django.urls import include, path
from rest_framework_nested import routers

from .views import (
    ContentTreeRangeView,
    ContentTreeView,
    FolderAdminListCreateView,
    FolderAdminRetrieveUpdateDestroyView,
    FolderSubmitToWorkflowView,
    FolderViewSet,
    GovernorateViewSet,
    MinistryPlanningIndicatorsSectionView,
    SectionAdminListCreateView,
    SectionAdminRetrieveUpdateDestroyView,
    SectionMetadataAdminViewSet,
    SectionMetadataViewSet,
    SectionSubmitToWorkflowView,
    SectionViewSet,
    StatisticsView,
    TableMetadataAdminViewSet,
    TableMetadataPublicViewSet,
    TopicAdminListCreateView,
    TopicAdminRetrieveUpdateDestroyView,
    TopicFollowView,
    TopicMetadataAdminViewSet,
    TopicMetadataViewSet,
    TopicSubmitToWorkflowView,
    TopicViewSet,
    UserTopicFollowsView,
)

# Create main router
router = routers.SimpleRouter()
router.register(r"topics", TopicViewSet, basename="topic")
router.register(r"governorate", GovernorateViewSet, basename="governorate")
router.register(
    r"table-metadata",
    TableMetadataPublicViewSet,
    basename="table-metadata",
)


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
    # Flat admin endpoints
    path(
        "admin/topics/",
        TopicAdminListCreateView.as_view(),
        name="admin-topic-list-create",
    ),
    path(
        "admin/topics/<str:id>/",
        TopicAdminRetrieveUpdateDestroyView.as_view(),
        name="admin-topic-detail",
    ),
    path(
        "admin/topics/<str:id>/submit-to-workflow/",
        TopicSubmitToWorkflowView.as_view(),
        name="admin-topic-submit-to-workflow",
    ),
    path(
        "admin/sections/",
        SectionAdminListCreateView.as_view(),
        name="admin-section-list-create",
    ),
    path(
        "admin/sections/<str:id>/",
        SectionAdminRetrieveUpdateDestroyView.as_view(),
        name="admin-section-detail",
    ),
    path(
        "admin/sections/<str:id>/submit-to-workflow/",
        SectionSubmitToWorkflowView.as_view(),
        name="admin-section-submit-to-workflow",
    ),
    path(
        "admin/folders/",
        FolderAdminListCreateView.as_view(),
        name="admin-folder-list-create",
    ),
    path(
        "admin/folders/<str:id>/",
        FolderAdminRetrieveUpdateDestroyView.as_view(),
        name="admin-folder-detail",
    ),
    path(
        "admin/folders/<str:id>/submit-to-workflow/",
        FolderSubmitToWorkflowView.as_view(),
        name="admin-folder-submit-to-workflow",
    ),
    # Admin metadata endpoints
    path(
        "admin/topics/<str:topic_id>/metadata/",
        TopicMetadataAdminViewSet.as_view({"get": "list", "post": "create"}),
        name="admin-topic-metadata-list-create",
    ),
    path(
        "admin/topics/<str:topic_id>/metadata/<str:pk>/",
        TopicMetadataAdminViewSet.as_view(
            {"get": "retrieve", "put": "update", "patch": "partial_update"},
        ),
        name="admin-topic-metadata-detail",
    ),
    path(
        "admin/sections/<str:section_id>/metadata/",
        SectionMetadataAdminViewSet.as_view({"get": "list", "post": "create"}),
        name="admin-section-metadata-list-create",
    ),
    path(
        "admin/sections/<str:section_id>/metadata/<str:pk>/",
        SectionMetadataAdminViewSet.as_view(
            {"get": "retrieve", "put": "update", "patch": "partial_update"},
        ),
        name="admin-section-metadata-detail",
    ),
    path(
        "admin/table-metadata/",
        TableMetadataAdminViewSet.as_view({"get": "list", "post": "create"}),
        name="admin-table-metadata-list-create",
    ),
    path(
        "admin/table-metadata/<str:pk>/",
        TableMetadataAdminViewSet.as_view(
            {
                "get": "retrieve",
                "put": "update",
                "patch": "partial_update",
                "delete": "destroy",
            },
        ),
        name="admin-table-metadata-detail",
    ),
    # Published MPI section (no topic id required)
    path(
        "sections/ministry-planning-indicators/",
        MinistryPlanningIndicatorsSectionView.as_view(),
        name="ministry-planning-indicators-section",
    ),
    # Nested routers (now public-only)
    path("", include(router.urls)),
    path("", include(topics_router.urls)),
    path("", include(sections_router.urls)),
    # Tree view
    path("tree/", ContentTreeView.as_view(), name="content-tree"),
    # Tree range view (with from/to level parameters)
    path("tree-range/", ContentTreeRangeView.as_view(), name="content-tree-range"),
    # Statistics view
    path("statistics/", StatisticsView.as_view(), name="content-statistics"),
    # Topic follow endpoints (authenticated)
    path(
        "topics/<str:topic_id>/follow/",
        TopicFollowView.as_view(),
        name="topic-follow",
    ),
    path("my-follows/", UserTopicFollowsView.as_view(), name="user-topic-follows"),
]
