"""CMS views."""

from django.conf import settings
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status
from rest_framework.generics import CreateAPIView, ListAPIView, UpdateAPIView
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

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
    - Filtering: status, category, employee, has_reply, created_after, created_before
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

        # Return full feedback details
        detail_serializer = FeedbackAdminDetailSerializer(instance)
        return Response(detail_serializer.data, status=status.HTTP_200_OK)
