"""CMS views."""

from rest_framework import status
from rest_framework.generics import CreateAPIView, ListAPIView
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from cms.models import Feedback, FeedbackCategory
from cms.serializers import FeedbackCategorySerializer, FeedbackPublicCreateSerializer, FeedbackPublicResponseSerializer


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
