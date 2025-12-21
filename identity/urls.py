"""URL configuration for identity app."""

from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView, TokenBlacklistView

from identity.views import user_identities, user_profile

app_name = "identity"

urlpatterns = [
    # Use default JWT views - serializers are configured in SIMPLE_JWT settings
    path("login/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("logout/", TokenBlacklistView.as_view(), name="logout"),
    path("profile/", user_profile, name="user_profile"),
    path("identities/", user_identities, name="user_identities"),
]
