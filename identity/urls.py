"""URL configuration for identity app."""

from django.urls import include, path
from rest_framework_simplejwt.views import TokenRefreshView

from identity.views import (
    KeycloakLogoutView,
    KeycloakSSOLogoutView,
    keycloak_oauth_callback,
    user_identities,
    user_profile,
)

urlpatterns = [
    # Use default JWT views - serializers are configured in SIMPLE_JWT settings
    path("refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("profile/", user_profile, name="user_profile"),
    path("identities/", user_identities, name="user_identities"),
    # OIDC only (Keycloak). We intentionally do NOT expose allauth account-management UIs.
    # This keeps /accounts/ pages like change-password/email/connections out of the API.
    path(
        "accounts/oidc/",
        include("allauth.socialaccount.providers.openid_connect.urls"),
    ),
    # After allauth finishes, it redirects here to issue our JWT cookies
    path("keycloak/callback/", keycloak_oauth_callback, name="keycloak_oauth_callback"),
    path("keycloak/logout/", KeycloakLogoutView.as_view(), name="keycloak_logout"),
    path(
        "keycloak/sso-logout/",
        KeycloakSSOLogoutView.as_view(),
        name="keycloak_sso_logout",
    ),
]
