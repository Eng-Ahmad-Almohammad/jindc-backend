"""Views for right_to_access_information app API endpoints."""

from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.diff import build_audit_snapshot, diff_snapshots
from audit.models import AuditModuleChoices
from audit.services import log as audit_log
from cms.right_to_access_information.models import RightToAccessInformation
from cms.right_to_access_information.serializers import RightToAccessInformationSerializer
from identity.permissions import HasPermissionWithContext


class RightToAccessInformationListView(ListAPIView):
    """List view for RightToAccessInformation singleton model.

    Business Rules:
    - GET: Returns the single RightToAccessInformation record if it exists, or empty list if not
    Public access (no authentication required).
    """

    serializer_class = RightToAccessInformationSerializer
    permission_classes = [AllowAny]

    def get_queryset(
        self: "RightToAccessInformationListView",
    ) -> list[RightToAccessInformation]:
        """Return the single RightToAccessInformation instance as a list."""
        instance = RightToAccessInformation.objects.first()
        if instance:
            return [instance]
        return []


class RightToAccessInformationCreateUpdateView(APIView):
    """Create or update view for RightToAccessInformation singleton model (upsert).

    Business Rules:
    - POST: Creates or updates the RightToAccessInformation record (upsert)
    Requires EMPLOYEE context with write_righttoaccessinformation permission.
    """

    serializer_class = RightToAccessInformationSerializer

    def get_permissions(
        self: "RightToAccessInformationCreateUpdateView",
    ) -> list[object]:
        """Return permission instances."""
        return [
            HasPermissionWithContext(
                "cms.righttoaccessinformation.write_righttoaccessinformation",
                access_context="EMPLOYEE",
            ),
        ]

    def post(
        self: "RightToAccessInformationCreateUpdateView",
        request: Request,
    ) -> Response:
        """Create or update the RightToAccessInformation record (upsert)."""
        instance = RightToAccessInformation.objects.first()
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

        audit_log(
            actor=request.user,
            action="updated" if instance else "created",
            module=AuditModuleChoices.RIGHT_TO_ACCESS_INFORMATION,
            request=request,
            data_before=_db,
            data_after=_da,
            content_object=_saved,
        )

        if instance:
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
