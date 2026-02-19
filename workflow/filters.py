"""FilterSets for workflow app."""

import django_filters
from django.db.models import Q, QuerySet
from django.utils.translation import gettext_lazy as _

from workflow.models import Action, ContentTypeChoices, ContentWorkflowMapping, Step, WorkflowInstance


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


class WorkflowReviewPoolFilter(django_filters.FilterSet):
    """Filters for review pool endpoint.

    Supported query params:
    - content_type: string (optional) - Filter by content type (e.g., 'kpi', 'dataset')
    - search: string (optional) - Search in content names (name_en, name_ar)
    - submitted_by: string (optional) - Filter by submitter user ID (ULID)
    """

    content_type = django_filters.ChoiceFilter(
        field_name="content_type__model",
        choices=ContentTypeChoices.choices,
        help_text=_("Filter by content type (e.g., 'kpi', 'dataset', 'dashboard')"),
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

    def _load_content_type_models(self: "WorkflowReviewPoolFilter") -> dict:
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

        return content_type_models

    def _search_model_by_name(
        self: "WorkflowReviewPoolFilter",
        model_info: type | tuple,
        search_term: str,
    ) -> set[str]:
        """Search a model for matching names.

        Args:
            model_info: Model class or tuple of (model_class, node_type) for ContentNode
            search_term: Search term to match against name_en and name_ar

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
            matching_ids = model_info.objects.filter(
                Q(name_en__icontains=search_term) | Q(name_ar__icontains=search_term),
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
