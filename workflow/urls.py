"""URL configuration for workflow app."""

from django.urls import path

from workflow.views import (
    ActionDetailView,
    ActionListCreateView,
    ContentWorkflowMappingDetailView,
    ContentWorkflowMappingListCreateView,
    StepDeadlineConfigDetailView,
    StepDeadlineConfigExportCsvView,
    StepDeadlineConfigListCreateView,
    StepDetailView,
    StepListCreateView,
    WorkflowActionView,
    WorkflowAssignedDetailView,
    WorkflowAssignedListView,
    WorkflowAuditLogView,
    WorkflowClaimView,
    WorkflowDetailView,
    WorkflowInstanceDetailView,
    WorkflowInstanceListView,
    WorkflowListCreateView,
    WorkflowReopenTargetsView,
    WorkflowReopenView,
    WorkflowReviewDetailView,
    WorkflowReviewPoolView,
    WorkflowUnclaimView,
)

urlpatterns = [
    # Workflow endpoints
    path(
        "workflows/",
        WorkflowListCreateView.as_view(),
        name="workflow-list-create",
    ),
    path(
        "workflows/<str:pk>/",
        WorkflowDetailView.as_view(),
        name="workflow-detail",
    ),
    # Step endpoints
    path(
        "steps/",
        StepListCreateView.as_view(),
        name="step-list-create",
    ),
    path(
        "steps/<str:pk>/",
        StepDetailView.as_view(),
        name="step-detail",
    ),
    # Action endpoints
    path(
        "actions/",
        ActionListCreateView.as_view(),
        name="action-list-create",
    ),
    path(
        "actions/<str:pk>/",
        ActionDetailView.as_view(),
        name="action-detail",
    ),
    # Content workflow mapping endpoints
    path(
        "mappings/",
        ContentWorkflowMappingListCreateView.as_view(),
        name="content-workflow-mapping-list-create",
    ),
    path(
        "mappings/<str:pk>/",
        ContentWorkflowMappingDetailView.as_view(),
        name="content-workflow-mapping-detail",
    ),
    # Workflow instances (permission-gated list + detail with audit)
    path(
        "instances/",
        WorkflowInstanceListView.as_view(),
        name="workflow-instance-list",
    ),
    # Reopen for correction endpoints (before the catch-all detail view)
    path(
        "instances/<str:pk>/reopen-targets/",
        WorkflowReopenTargetsView.as_view(),
        name="workflow-instance-reopen-targets",
    ),
    path(
        "instances/<str:pk>/reopen/",
        WorkflowReopenView.as_view(),
        name="workflow-instance-reopen",
    ),
    path(
        "instances/<str:pk>/",
        WorkflowInstanceDetailView.as_view(),
        name="workflow-instance-detail",
    ),
    # Workflow execution endpoints
    path(
        "review-pool/",
        WorkflowReviewPoolView.as_view(),
        name="workflow-review-pool",
    ),
    path(
        "review-pool/<str:pk>/",
        WorkflowReviewDetailView.as_view(),
        name="workflow-review-detail",
    ),
    path(
        "review-pool/<str:pk>/claim/",
        WorkflowClaimView.as_view(),
        name="workflow-instance-claim",
    ),
    path(
        "assigned/",
        WorkflowAssignedListView.as_view(),
        name="workflow-assigned-list",
    ),
    path(
        "assigned/<str:pk>/unclaim/",
        WorkflowUnclaimView.as_view(),
        name="workflow-instance-unclaim",
    ),
    path(
        "assigned/<str:pk>/action/",
        WorkflowActionView.as_view(),
        name="workflow-instance-action",
    ),
    path(
        "assigned/<str:pk>/",
        WorkflowAssignedDetailView.as_view(),
        name="workflow-assigned-detail",
    ),
    # Step deadline configuration endpoints
    path(
        "step-deadline-config/export/csv/",
        StepDeadlineConfigExportCsvView.as_view(),
        name="step-deadline-config-export-csv",
    ),
    path(
        "step-deadline-config/",
        StepDeadlineConfigListCreateView.as_view(),
        name="step-deadline-config-list-create",
    ),
    path(
        "step-deadline-config/<str:pk>/",
        StepDeadlineConfigDetailView.as_view(),
        name="step-deadline-config-detail",
    ),
    # Audit log endpoint
    path(
        "audit-log/<str:content_type>/<str:object_id>/",
        WorkflowAuditLogView.as_view(),
        name="workflow-audit-log",
    ),
]
