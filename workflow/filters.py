"""FilterSets for workflow app."""

import django_filters
from django.db.models import Q, QuerySet
from django.utils.translation import gettext_lazy as _

from cms.service_instructions.models import ServiceChoices
from workflow.models import (
    Action,
    ContentTypeChoices,
    ContentWorkflowMapping,
    Step,
    WorkflowExecutionStatusChoices,
    WorkflowInstance,
    WorkflowStepDeadlineConfig,
)


class StepFilter(django_filters.FilterSet):
    """Filters for Step list endpoint."""

    class Meta:
        """Meta options."""

        model = Step
        fields = ["workflow", "is_initial"]


class ActionFilter(django_filters.FilterSet):
    """Filters for Action list endpoint."""

    class Meta:
        """Meta options."""

        model = Action
        fields = ["step"]


class ContentWorkflowMappingFilter(django_filters.FilterSet):
    """Filters for ContentWorkflowMapping list endpoint."""

    class Meta:
        """Meta options."""

        model = ContentWorkflowMapping
        fields = ["workflow", "content_type"]


class WorkflowStepDeadlineConfigFilter(django_filters.FilterSet):
    """Filters for workflow step deadline configuration list endpoint.

    Supported query params:
    - workflow: ULID (optional) – filter by workflow ID
    - step: ULID (optional) – filter by step ID
    """

    class Meta:
        """Meta options."""

        model = WorkflowStepDeadlineConfig
        fields = ["workflow", "step"]


class WorkflowReviewPoolFilter(django_filters.FilterSet):
    """Filters for review pool endpoint.

    Supported query params:
    - content_type: string (optional) - Filter by content type (e.g., 'kpi', 'dataset', 'topic', 'section', "
    "'folder', 'researcher_application')
    - search: string (optional) - Search in content names (name_en, name_ar) or application_number/reason "
    "for applications
    - submitted_by: string (optional) - Filter by submitter user ID (ULID)
    """

    content_type = django_filters.ChoiceFilter(
        method="filter_content_type",
        choices=ContentTypeChoices.choices,
        help_text=_(
            "Filter by content type (e.g., 'kpi', 'dataset', 'dashboard', 'topic', 'section', 'folder', "
            "'researcher_application')",
        ),
    )
    search = django_filters.CharFilter(
        method="filter_search",
        help_text=_("Search in content names (name_en, name_ar)"),
    )
    submitted_by = django_filters.CharFilter(
        field_name="submitted_by_id",
        help_text=_("Filter by submitter user ID (ULID)"),
    )

    class Meta:
        """Meta options."""

        model = WorkflowInstance
        fields = ["content_type", "search", "submitted_by"]

    def _load_content_type_models(  # noqa: C901
        self: "WorkflowReviewPoolFilter",
    ) -> dict:
        """Load content type models dynamically to avoid circular imports.

        Returns:
            Dictionary mapping content type choices to model classes or tuples.
        """
        content_type_models = {
            ContentTypeChoices.KPI: None,
            ContentTypeChoices.KPI_WITH_TRENDS: None,
            ContentTypeChoices.DATASET: None,
            ContentTypeChoices.DASHBOARD: None,
            ContentTypeChoices.TOPIC: None,
            ContentTypeChoices.SECTION: None,
            ContentTypeChoices.FOLDER: None,
            ContentTypeChoices.RESEARCHER_APPLICATION: None,
        }

        try:
            from kpi.models import KPI, KPIWithTrends

            content_type_models[ContentTypeChoices.KPI] = KPI
            content_type_models[ContentTypeChoices.KPI_WITH_TRENDS] = KPIWithTrends
        except ImportError:
            pass

        try:
            from superset_integration.models import Dashboard, Dataset

            content_type_models[ContentTypeChoices.DATASET] = Dataset
            content_type_models[ContentTypeChoices.DASHBOARD] = Dashboard
        except ImportError:
            pass

        try:
            from content.models import ContentNode

            content_type_models[ContentTypeChoices.TOPIC] = (ContentNode, "topic")
            content_type_models[ContentTypeChoices.SECTION] = (ContentNode, "section")
            content_type_models[ContentTypeChoices.FOLDER] = (ContentNode, "folder")
        except ImportError:
            pass

        try:
            from applications.models import ResearcherApplication

            content_type_models[ContentTypeChoices.RESEARCHER_APPLICATION] = (
                ResearcherApplication
            )
        except ImportError:
            pass

        try:
            from applications.models import RequestDataApplication

            content_type_models[ContentTypeChoices.REQUEST_DATA_APPLICATION] = (
                RequestDataApplication
            )
        except ImportError:
            pass

        try:
            from applications.models import ExternalEntityExcelApplication

            content_type_models[
                ContentTypeChoices.EXTERNAL_ENTITY_EXCEL_APPLICATION
            ] = ExternalEntityExcelApplication
        except ImportError:
            pass

        return content_type_models

    def filter_content_type(  # noqa: C901
        self: "WorkflowReviewPoolFilter",
        queryset: QuerySet[WorkflowInstance],
        name: str,
        value: str,
    ) -> QuerySet[WorkflowInstance]:
        """Filter by content type, handling ContentNode types (topic, section, folder) specially.

        For ContentNode types, filters by both content_type.model == 'contentnode'
        and the ContentNode's type field. For other types, filters by content_type.model.

        Args:
            queryset: The WorkflowInstance queryset to filter
            name: The filter field name (unused)
            value: The content type choice value (e.g., 'kpi', 'topic', 'section', 'folder')

        Returns:
            Filtered queryset
        """
        if not value:
            return queryset

        from django.contrib.contenttypes.models import ContentType

        # Researcher application: choice value "researcher_application" != ContentType.model "researcherapplication"
        if value == ContentTypeChoices.RESEARCHER_APPLICATION:
            try:
                from django.contrib.contenttypes.models import ContentType as CT

                from applications.models import ResearcherApplication

                ct = CT.objects.get_for_model(ResearcherApplication)
                return queryset.filter(content_type=ct)
            except ImportError:
                return queryset.none()

        # Request data application: choice value "request_data_application" != ContentType.model
        if value == ContentTypeChoices.REQUEST_DATA_APPLICATION:
            try:
                from django.contrib.contenttypes.models import ContentType as CT

                from applications.models import RequestDataApplication

                ct = CT.objects.get_for_model(RequestDataApplication)
                return queryset.filter(content_type=ct)
            except ImportError:
                return queryset.none()

        if value == ContentTypeChoices.EXTERNAL_ENTITY_EXCEL_APPLICATION:
            try:
                from django.contrib.contenttypes.models import ContentType as CT

                from applications.models import ExternalEntityExcelApplication

                ct = CT.objects.get_for_model(ExternalEntityExcelApplication)
                return queryset.filter(content_type=ct)
            except ImportError:
                return queryset.none()

        # ContentNode types need special handling
        if value in [
            ContentTypeChoices.TOPIC,
            ContentTypeChoices.SECTION,
            ContentTypeChoices.FOLDER,
        ]:
            # Get ContentNode ContentType
            try:
                from content.models import ContentNode

                contentnode_ct = ContentType.objects.get_for_model(ContentNode)
                # Filter by ContentType and ContentNode type field
                # We need to join with ContentNode to check its type field
                node_type = value  # 'topic', 'section', or 'folder'
                matching_ids = ContentNode.objects.filter(type=node_type).values_list(
                    "id",
                    flat=True,
                )
                return queryset.filter(
                    content_type=contentnode_ct,
                    object_id__in=[str(obj_id) for obj_id in matching_ids],
                )
            except ImportError:
                # ContentNode not available, return empty queryset
                return queryset.none()

        # For other content types, filter by content_type.model
        return queryset.filter(content_type__model=value)

    def _search_model_by_name(
        self: "WorkflowReviewPoolFilter",
        model_info: type | tuple,
        search_term: str,
    ) -> set[str]:
        """Search a model for matching names (or application_number/reason for applications).

        Args:
            model_info: Model class or tuple of (model_class, node_type) for ContentNode
            search_term: Search term to match against name_en/name_ar or application_number/reason

        Returns:
            Set of matching object IDs as strings
        """
        if isinstance(model_info, tuple):
            model_class, node_type = model_info
            matching_ids = (
                model_class.objects.filter(
                    type=node_type,
                )
                .filter(
                    Q(name_en__icontains=search_term)
                    | Q(name_ar__icontains=search_term),
                )
                .values_list("id", flat=True)
            )
        else:
            model_class = model_info
            field_names = {f.name for f in model_class._meta.get_fields()}
            if "application_number" in field_names and "reason" in field_names:
                q = Q(application_number__icontains=search_term) | Q(
                    reason__icontains=search_term,
                )
                if "details" in field_names:
                    q |= Q(details__icontains=search_term)
                matching_ids = model_class.objects.filter(q).values_list(
                    "id",
                    flat=True,
                )
            else:
                matching_ids = model_class.objects.filter(
                    Q(name_en__icontains=search_term)
                    | Q(name_ar__icontains=search_term),
                ).values_list("id", flat=True)

        return {str(obj_id) for obj_id in matching_ids}

    def filter_search(
        self: "WorkflowReviewPoolFilter",
        queryset: QuerySet[WorkflowInstance],
        name: str,
        value: str,
    ) -> QuerySet[WorkflowInstance]:
        """Search in content object names across different content types.

        Since WorkflowInstance uses GenericForeignKey, we need to:
        1. Map content type choices to actual model classes
        2. Query each model for matching name_en/name_ar
        3. Collect matching object_ids
        4. Filter WorkflowInstances by those object_ids
        """
        if not value:
            return queryset

        search_term = value.strip()
        if not search_term:
            return queryset

        content_type_models = self._load_content_type_models()
        matching_object_ids = set()

        for model_info in content_type_models.values():
            if model_info is None:
                continue
            matching_object_ids.update(
                self._search_model_by_name(model_info, search_term),
            )

        if not matching_object_ids:
            return queryset.none()

        return queryset.filter(object_id__in=matching_object_ids)


class WorkflowAssignedFilter(WorkflowReviewPoolFilter):
    """Filters for assigned applications endpoint."""

    class Meta:
        """Meta options."""

        model = WorkflowInstance
        fields = ["content_type", "search", "submitted_by"]


# Workflow instance list: "open" = still in progress; "closed" = terminal.
_WORKFLOW_INSTANCE_OPEN_STATUSES = [
    WorkflowExecutionStatusChoices.DRAFT,
    WorkflowExecutionStatusChoices.SUBMITTED,
    WorkflowExecutionStatusChoices.ACTIVE,
    WorkflowExecutionStatusChoices.PAUSED,
]
_WORKFLOW_INSTANCE_CLOSED_STATUSES = [
    WorkflowExecutionStatusChoices.COMPLETED,
    WorkflowExecutionStatusChoices.REJECTED,
    WorkflowExecutionStatusChoices.CANCELLED,
    WorkflowExecutionStatusChoices.FAILED,
    WorkflowExecutionStatusChoices.ARCHIVED,
]


class WorkflowInstanceListFilter(django_filters.FilterSet):
    """Filters for workflow instances list (researcher + request-data applications).

    - submitted_by: Filter by submitter user ID (ULID).
    - search: Search across both application types (number, user, researcher reason).
    - service_name: Filter by service choice (transfer_to_researcher / statistical_data_request).
    - application_state: ``open`` (in progress) or ``closed`` (terminal).
    """

    submitted_by = django_filters.CharFilter(
        field_name="submitted_by_id",
        help_text=_("Filter by submitter user ID (ULID)"),
    )
    search = django_filters.CharFilter(
        method="filter_search",
        help_text=_(
            "Search in application number, applicant email, full name, "
            "request-data details text, and researcher reason text",
        ),
    )
    application_state = django_filters.ChoiceFilter(
        method="filter_application_state",
        choices=[
            ("open", _("Open (in progress)")),
            ("closed", _("Closed (terminal)")),
        ],
        help_text=_(
            "Filter by workflow phase: open = draft/submitted/active/paused; "
            "closed = completed/rejected/cancelled/failed/archived",
        ),
    )
    service_name = django_filters.ChoiceFilter(
        method="filter_service_name",
        choices=ServiceChoices.choices,
        help_text=_("Filter by ServiceInstruction.service."),
    )

    class Meta:
        """Meta options."""

        model = WorkflowInstance
        fields = ["submitted_by", "search", "service_name", "application_state"]

    def filter_service_name(
        self: "WorkflowInstanceListFilter",
        queryset: QuerySet[WorkflowInstance],
        name: str,
        value: str,
    ) -> QuerySet[WorkflowInstance]:
        """Filter workflow instances by the underlying application's ServiceInstruction.service."""
        if not value:
            return queryset

        from django.contrib.contenttypes.models import ContentType

        from applications.models import RequestDataApplication, ResearcherApplication

        rda_ct = ContentType.objects.get_for_model(RequestDataApplication)
        ra_ct = ContentType.objects.get_for_model(ResearcherApplication)

        # WorkflowInstance stores the application through (content_type, object_id).
        rda_ids = RequestDataApplication.objects.filter(
            service_instruction__service=value,
        ).values_list("id", flat=True)
        ra_ids = ResearcherApplication.objects.filter(
            service_instruction__service=value,
        ).values_list("id", flat=True)

        rda_object_ids = [str(pk) for pk in rda_ids]
        ra_object_ids = [str(pk) for pk in ra_ids]

        q_parts: list[Q] = []
        if ra_object_ids:
            q_parts.append(Q(content_type=ra_ct, object_id__in=ra_object_ids))
        if rda_object_ids:
            q_parts.append(Q(content_type=rda_ct, object_id__in=rda_object_ids))

        if not q_parts:
            return queryset.none()

        combined = q_parts[0]
        for part in q_parts[1:]:
            combined |= part

        return queryset.filter(combined)

    def filter_application_state(
        self: "WorkflowInstanceListFilter",
        queryset: QuerySet[WorkflowInstance],
        name: str,
        value: str,
    ) -> QuerySet[WorkflowInstance]:
        """Restrict to open (in-flight) or closed (terminal) workflow instances."""
        if not value:
            return queryset
        key = str(value).strip().lower()
        if key == "open":
            return queryset.filter(status__in=_WORKFLOW_INSTANCE_OPEN_STATUSES)
        if key == "closed":
            return queryset.filter(status__in=_WORKFLOW_INSTANCE_CLOSED_STATUSES)
        return queryset

    def filter_search(
        self: "WorkflowInstanceListFilter",
        queryset: QuerySet[WorkflowInstance],
        name: str,
        value: str,
    ) -> QuerySet[WorkflowInstance]:
        """Match Request Data or Researcher applications by common searchable fields."""
        if not value:
            return queryset

        search_term = value.strip()
        if not search_term:
            return queryset

        from django.contrib.contenttypes.models import ContentType

        from applications.models import RequestDataApplication, ResearcherApplication

        rda_ct = ContentType.objects.get_for_model(RequestDataApplication)
        ra_ct = ContentType.objects.get_for_model(ResearcherApplication)

        user_q = Q(user__email__icontains=search_term) | Q(
            user__full_name__icontains=search_term,
        )
        rda_ids = RequestDataApplication.objects.filter(
            Q(application_number__icontains=search_term)
            | user_q
            | Q(details__icontains=search_term),
        ).values_list("id", flat=True)
        ra_ids = ResearcherApplication.objects.filter(
            Q(application_number__icontains=search_term)
            | user_q
            | Q(reason__icontains=search_term),
        ).values_list("id", flat=True)

        rda_object_ids = [str(pk) for pk in rda_ids]
        ra_object_ids = [str(pk) for pk in ra_ids]

        # Important: ensure this filter composes correctly with other filters
        # (e.g. `service_name`). We intersect matches with the content objects
        # already present in the incoming `queryset` so we never "re-add"
        # workflow instances from other services.
        existing_rda_object_ids = set(
            queryset.filter(content_type=rda_ct).values_list("object_id", flat=True),
        )
        existing_ra_object_ids = set(
            queryset.filter(content_type=ra_ct).values_list("object_id", flat=True),
        )
        rda_object_ids = [pk for pk in rda_object_ids if pk in existing_rda_object_ids]
        ra_object_ids = [pk for pk in ra_object_ids if pk in existing_ra_object_ids]

        q_parts: list[Q] = []
        if rda_object_ids:
            q_parts.append(Q(content_type=rda_ct, object_id__in=rda_object_ids))
        if ra_object_ids:
            q_parts.append(Q(content_type=ra_ct, object_id__in=ra_object_ids))
        if not q_parts:
            return queryset.none()

        combined = q_parts[0]
        for part in q_parts[1:]:
            combined |= part
        return queryset.filter(combined)
