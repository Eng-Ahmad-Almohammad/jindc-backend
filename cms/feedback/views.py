"""CMS views."""

import csv
from collections.abc import Iterator
from datetime import datetime

from django.conf import settings
from django.http import StreamingHttpResponse
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status
from rest_framework.generics import CreateAPIView, ListAPIView, UpdateAPIView
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from audit.diff import build_audit_snapshot, diff_snapshots
from audit.models import AuditModuleChoices
from audit.services import log as audit_log
from cms.feedback.filters import FeedbackFilter
from cms.feedback.models import Feedback, FeedbackCategory, FeedbackStatus
from cms.feedback.serializers import (
    FeedbackAdminDetailSerializer,
    FeedbackAdminListSerializer,
    FeedbackCategorySerializer,
    FeedbackPublicCreateSerializer,
    FeedbackPublicResponseSerializer,
    FeedbackReplySerializer,
)
from cms.feedback.utils import send_feedback_reply_email
from identity.permissions import HasPermissionWithContext


class FeedbackSubmitThrottle(AnonRateThrottle):
    """Custom throttle for feedback submission."""

    scope = "feedback_submit"


class FeedbackCategoriesThrottle(AnonRateThrottle):
    """Custom throttle for feedback categories listing."""

    scope = "feedback_categories"


class FeedbackPublicCreateView(CreateAPIView):
    """Public API endpoint for anonymous feedback submission.

    Allows public users to submit feedback without authentication.
    Returns the created feedback with reference number for tracking.
    Rate limited to 10 submissions per hour per IP address.
    """

    queryset = Feedback.objects.all()
    serializer_class = FeedbackPublicCreateSerializer
    permission_classes = [AllowAny]
    throttle_classes = [FeedbackSubmitThrottle]

    def create(
        self: "FeedbackPublicCreateView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Create a new feedback submission and return with response serializer."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        feedback = serializer.save()

        # Notify all users with create_feedback permission
        try:
            from identity.models import Role, UserRole
            from identity.permissions import get_users_with_permission
            from notifications.models import NotificationType
            from notifications.services import create_bulk_notifications

            users_with_permission = get_users_with_permission(
                "cms.feedback.write_feedback",
            )
            seen_ids = {u.id for u in users_with_permission}
            recipients = list(users_with_permission)

            try:
                admin_role = Role.objects.get(name__iexact="admin", is_active=True)
                for user_role in UserRole.objects.filter(
                    role=admin_role,
                ).select_related(
                    "user",
                ):
                    user = user_role.user
                    if user and user.is_active and user.id not in seen_ids:
                        seen_ids.add(user.id)
                        recipients.append(user)
            except Role.DoesNotExist:
                pass

            if recipients:
                create_bulk_notifications(
                    users=recipients,
                    notification_type=NotificationType.FEEDBACK_RECEIVED,
                    related_object=feedback,
                    metadata={
                        "feedback_id": str(feedback.id),
                        "reference_number": feedback.reference_number,
                        "category": (
                            feedback.category.name_en if feedback.category else None
                        ),
                    },
                    template_context={"feedback": feedback},
                )
        except Exception as exc:  # noqa: BLE001
            # Log error but don't fail feedback creation
            import logging

            logger = logging.getLogger(__name__)
            logger.error(
                "Failed to send feedback notifications: %s",
                exc,
                exc_info=True,
            )

        audit_log(
            actor=request.user,
            action="created",
            module=AuditModuleChoices.FEEDBACK,
            request=request,
            data_after=build_audit_snapshot(feedback),
            content_object=feedback,
        )

        # Use response serializer for output
        response_serializer = FeedbackPublicResponseSerializer(feedback)
        return Response(
            response_serializer.data,
            status=status.HTTP_201_CREATED,
        )


class FeedbackCategoryListView(ListAPIView):
    """Public API endpoint for listing feedback categories.

    Returns all available feedback categories for public users to choose from.
    Rate limited to 60 requests per minute per IP address.
    """

    queryset = FeedbackCategory.objects.all().order_by("name_en")
    serializer_class = FeedbackCategorySerializer
    permission_classes = [AllowAny]
    throttle_classes = [FeedbackCategoriesThrottle]


# ============================================================
# =============== Admin Views ===============================
# ============================================================


class FeedbackAdminListView(ListAPIView):
    """Admin view for listing feedback.

    Requires EMPLOYEE context with appropriate permissions.

    Supports:
    - Pagination: limit/offset (default limit: 20)
    - Filtering: status, category, employee, created_after, created_before
    - Search: name, email, subject, feedback, reference_number
    """

    queryset = Feedback.objects.select_related("category", "employee").order_by(
        "-created_at",
    )
    serializer_class = FeedbackAdminListSerializer
    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = FeedbackFilter

    def get_permissions(self: "FeedbackAdminListView") -> list[BasePermission]:
        """Return permission classes based on HTTP method."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "cms.feedback.read_feedback",
                    access_context="EMPLOYEE",
                ),
            ]
        return super().get_permissions()


class _Echo:
    """File-like buffer used by csv.writer for streaming responses."""

    def write(self: "_Echo", value: str) -> str:
        """Return value as-is (csv.writer calls this to write each row)."""
        return value


class FeedbackAdminExportCSVView(ListAPIView):
    """Admin view for exporting feedback as a streamed CSV file.

    Designed for large datasets: uses StreamingHttpResponse + queryset.iterator()
    to avoid loading all rows into memory.

    Supports the same filters as FeedbackAdminListView via FeedbackFilter.
    Requires EMPLOYEE context with read_feedback permission.
    """

    queryset = Feedback.objects.select_related("category", "employee").order_by(
        "-created_at",
    )
    filter_backends = [DjangoFilterBackend]
    filterset_class = FeedbackFilter

    def get_permissions(self: "FeedbackAdminExportCSVView") -> list[BasePermission]:
        """Return permission classes."""
        return [
            HasPermissionWithContext(
                "cms.feedback.export_feedback",
                access_context="EMPLOYEE",
            ),
        ]

    def get(
        self: "FeedbackAdminExportCSVView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response | StreamingHttpResponse:
        """Stream filtered feedback rows as a CSV attachment."""
        # Apply filters (same as admin list)
        filterset = self.filterset_class(request.GET, queryset=self.get_queryset())
        if not filterset.is_valid():
            # Match DRF style: invalid filter params are a 400 with details
            return Response(filterset.errors, status=status.HTTP_400_BAD_REQUEST)

        qs = filterset.qs.values_list(
            "id",
            "reference_number",
            "status",
            "category_id",
            "category__name_en",
            "category__name_ar",
            "name",
            "email",
            "subject",
            "feedback",
            "reply",
            "employee_id",
            "created_at",
            "replied_at",
        )

        pseudo_buffer = _Echo()
        writer = csv.writer(pseudo_buffer)

        def row_iter() -> Iterator[str]:
            """Yield CSV rows as strings for StreamingHttpResponse."""
            # Excel compatibility: emit UTF-8 BOM so Excel auto-detects UTF-8
            yield "\ufeff"

            # Header row
            yield writer.writerow(
                [
                    "id",
                    "reference_number",
                    "status",
                    "category_id",
                    "category_name_en",
                    "category_name_ar",
                    "name",
                    "email",
                    "subject",
                    "feedback",
                    "reply",
                    "employee_id",
                    "created_at",
                    "replied_at",
                ],
            )

            for row in qs.iterator(chunk_size=2000):
                (
                    feedback_id,
                    reference_number,
                    status_value,
                    category_id,
                    category_name_en,
                    category_name_ar,
                    name,
                    email,
                    subject,
                    feedback_text,
                    reply_text,
                    employee_id,
                    created_at,
                    replied_at,
                ) = row

                def fmt_dt(dt: datetime | None) -> str:
                    if not dt:
                        return ""
                    if timezone.is_naive(dt):
                        dt = timezone.make_aware(dt, timezone.get_current_timezone())
                    return dt.isoformat()

                yield writer.writerow(
                    [
                        str(feedback_id),
                        reference_number,
                        status_value,
                        str(category_id),
                        category_name_en,
                        category_name_ar,
                        name,
                        email,
                        subject,
                        feedback_text,
                        reply_text or "",
                        str(employee_id) if employee_id else "",
                        fmt_dt(created_at),
                        fmt_dt(replied_at),
                    ],
                )

        filename = f"feedback_export_{timezone.now().strftime('%Y%m%d_%H%M%S')}.csv"
        response = StreamingHttpResponse(
            row_iter(),
            content_type="text/csv; charset=utf-8",
        )
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


class FeedbackReplyView(UpdateAPIView):
    """Admin view for replying to feedback.

    Allows employees to reply to feedback.
    When a reply is added, the feedback status is automatically set to "closed".
    Automatically sets the employee field to the current user and replied_at timestamp.

    Requires EMPLOYEE context with write_feedback permission.
    """

    queryset = Feedback.objects.select_related("category", "employee")
    serializer_class = FeedbackReplySerializer
    lookup_field = "id"

    def get_permissions(self: "FeedbackReplyView") -> list[BasePermission]:
        """Return permission classes."""
        return [
            HasPermissionWithContext(
                "cms.feedback.write_feedback",
                access_context="EMPLOYEE",
            ),
        ]

    def update(
        self: "FeedbackReplyView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Update feedback with reply and automatically close it."""
        instance = self.get_object()
        _snapshot_before = build_audit_snapshot(instance)

        serializer = self.get_serializer(
            data=request.data,
        )
        serializer.is_valid(raise_exception=True)
        if getattr(settings, "ENABLE_PERMISSIONS", False):
            # Set employee to current user
            instance.employee = request.user

        # Update reply (but don't save yet)
        instance.reply = serializer.validated_data["reply"]

        # Automatically set status to closed when replying (but don't save yet)
        instance.status = FeedbackStatus.CLOSED

        # Send email notification to feedback submitter BEFORE saving
        # If email fails, we won't save the reply to prevent false negative situations
        email_sent = send_feedback_reply_email(instance)

        if not email_sent:
            # If email failed, return error response
            return Response(
                {
                    "error": "Failed to send email notification. Please try again.",
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        # Only save to database if email was sent successfully
        # Save will automatically set replied_at if reply is set
        instance.save()

        _db, _da = diff_snapshots(_snapshot_before, build_audit_snapshot(instance))
        audit_log(
            actor=request.user,
            action="updated",
            module=AuditModuleChoices.FEEDBACK,
            request=request,
            data_before=_db,
            data_after=_da,
            content_object=instance,
        )

        # Return full feedback details
        detail_serializer = FeedbackAdminDetailSerializer(instance)
        return Response(detail_serializer.data, status=status.HTTP_200_OK)
