"""Views for identity app."""

from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from identity.serializers import IdentityProviderAccountSerializer, UserSerializer


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def user_profile(request: Request) -> Response:
    """Get current user profile.

    GET /api/v1/auth/profile/
    """
    serializer = UserSerializer(request.user)
    return Response(serializer.data, status=status.HTTP_200_OK)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def user_identities(request: Request) -> Response:
    """Get current user's identity accounts.

    GET /api/v1/auth/identities/
    """
    identities = request.user.identity_accounts.filter(is_active=True)
    serializer = IdentityProviderAccountSerializer(identities, many=True)
    return Response(serializer.data, status=status.HTTP_200_OK)
