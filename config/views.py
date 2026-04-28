"""Views for config app API endpoints."""

import logging

from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.diff import build_audit_snapshot, diff_snapshots
from audit.models import AuditModuleChoices
from audit.services import log as audit_log
from identity.permissions import HasPermissionWithContext

from .models import PopulationGlobalVariables
from .serializers import PopulationGlobalVariablesSerializer

logger = logging.getLogger(__name__)


class PopulationGlobalVariablesListView(ListAPIView):
    """List view for PopulationGlobalVariables singleton model.

    Business Rules:
    - GET: Returns the single record if it exists, or empty list if not.
    Public access (no authentication required).
    """

    serializer_class = PopulationGlobalVariablesSerializer
    permission_classes = [AllowAny]

    def get_queryset(
        self: "PopulationGlobalVariablesListView",
    ) -> list[PopulationGlobalVariables]:
        """Return the single PopulationGlobalVariables instance as a list."""
        instance = PopulationGlobalVariables.objects.first()
        if instance:
            logger.info(
                "Population global variables retrieved",
                extra={
                    "event": "config.population_global_variables.retrieved",
                    "exists": True,
                    "population_global_variables_id": str(instance.id),
                },
            )
            return [instance]
        logger.info(
            "Population global variables retrieved",
            extra={
                "event": "config.population_global_variables.retrieved",
                "exists": False,
            },
        )
        return []


class PopulationGlobalVariablesCreateUpdateView(APIView):
    """Create or update view for PopulationGlobalVariables singleton model (upsert).

    Business Rules:
    - POST: Creates or updates the record (upsert)
    Requires EMPLOYEE context with write_populationglobalvariables permission.
    """

    serializer_class = PopulationGlobalVariablesSerializer

    def get_permissions(
        self: "PopulationGlobalVariablesCreateUpdateView",
    ) -> list[object]:
        """Return permission instances."""
        return [
            HasPermissionWithContext(
                "config.populationglobalvariables.write_populationglobalvariables",
                access_context="EMPLOYEE",
            ),
        ]

    def post(
        self: "PopulationGlobalVariablesCreateUpdateView",
        request: Request,
    ) -> Response:
        """Create or update the PopulationGlobalVariables record (upsert)."""
        instance = PopulationGlobalVariables.objects.first()
        action = "created" if not instance else "updated"
        serializer = self.serializer_class(
            instance,
            data=request.data,
            partial=bool(instance),
            context={"request": request},
        )

        serializer.is_valid(raise_exception=True)
        _snapshot_before = build_audit_snapshot(instance) if instance else {}
        serializer.save()
        _saved = serializer.instance
        if instance:
            _db, _da = diff_snapshots(_snapshot_before, build_audit_snapshot(_saved))
        else:
            _db, _da = {}, build_audit_snapshot(_saved)
        logger.info(
            "Population global variables upsert completed",
            extra={
                "event": "config.population_global_variables.upsert.completed",
                "action": action,
                "population_global_variables_id": str(_saved.id),
                "changed_fields_count": len(_da),
            },
        )

        audit_log(
            actor=request.user,
            action=action,
            module=AuditModuleChoices.POPULATION_CLOCK,
            request=request,
            data_before=_db,
            data_after=_da,
            content_object=_saved,
        )

        if instance:
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
