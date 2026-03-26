"""URL configuration for identity app."""

from django.urls import include, path

from identity.permission_views import (
    BulkUserRoleAssignmentView,
    PermissionListView,
    PermissionRetrieveView,
    PermissionRolesAssignmentView,
    PermissionTreeView,
    RoleCloneView,
    RoleListCreateView,
    RolePermissionsAssignmentView,
    RoleRetrieveUpdateDestroyView,
    UserListView,
    UserRetrieveView,
    UserRolesAssignmentView,
)
from identity.views import (
    CitizenRegistrationView,
    KeycloakSSOLogoutView,
    LogoutView,
    ResendOTPView,
    ResetPasswordView,
    TokenObtainPairView,
    TokenRefreshView,
    VerifyOTPView,
    change_user_password,
    delete_user_account,
    keycloak_oauth_callback,
    update_user_profile,
    user_identities,
    user_profile,
)

urlpatterns = [
    # Public registration endpoints
    path("register/", CitizenRegistrationView.as_view(), name="citizen_registration"),
    # Traditional text captcha endpoints (drf-captcha)
    path("captcha/", include("rest_captcha.urls")),
    # JWT endpoints
    path("login/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    # Unified OTP endpoints (supports REGISTRATION, LOGIN, PASSWORD_RESET)
    path("verify-otp/", VerifyOTPView.as_view(), name="verify_otp"),
    path("resend-otp/", ResendOTPView.as_view(), name="resend_otp"),
    path("reset-password/", ResetPasswordView.as_view(), name="reset_password"),
    path("profile/", user_profile, name="user_profile"),
    path("profile/update/", update_user_profile, name="update_user_profile"),
    path("profile/delete/", delete_user_account, name="delete_user_account"),
    path(
        "profile/change-password/",
        change_user_password,
        name="change_user_password",
    ),
    path("identities/", user_identities, name="user_identities"),
    # OIDC only (Keycloak). We intentionally do NOT expose allauth account-management UIs.
    # This keeps /accounts/ pages like change-password/email/connections out of the API.
    path(
        "accounts/oidc/",
        include("allauth.socialaccount.providers.openid_connect.urls"),
    ),
    # After allauth finishes, it redirects here to issue our JWT cookies
    path("keycloak/callback/", keycloak_oauth_callback, name="keycloak_oauth_callback"),
    # Local logout (blacklists JWT refresh token, independent of IdP)
    path("logout/", LogoutView.as_view(), name="logout"),
    path(
        "keycloak/sso-logout/",
        KeycloakSSOLogoutView.as_view(),
        name="keycloak_sso_logout",
    ),
    # ========================================================================
    # Roles endpoints
    # ========================================================================
    path("roles/", RoleListCreateView.as_view(), name="role-list-create"),
    path(
        "roles/<str:pk>/",
        RoleRetrieveUpdateDestroyView.as_view(),
        name="role-detail",
    ),
    path("roles/<str:pk>/clone/", RoleCloneView.as_view(), name="role-clone"),
    # ========================================================================
    # Permissions endpoints
    # ========================================================================
    path("permissions/", PermissionListView.as_view(), name="permission-list"),
    path("permissions/tree/", PermissionTreeView.as_view(), name="permission-tree"),
    path(
        "permissions/<str:pk>/",
        PermissionRetrieveView.as_view(),
        name="permission-detail",
    ),
    # ========================================================================
    # Users endpoints
    # ========================================================================
    path("users/", UserListView.as_view(), name="user-list"),
    path("users/<str:pk>/", UserRetrieveView.as_view(), name="user-detail"),
    # ========================================================================
    # User-Role assignment endpoints
    # ========================================================================
    path(
        "users/<str:user_id>/roles/",
        UserRolesAssignmentView.as_view(),
        name="user-roles-assignment",
    ),
    path(
        "roles/<str:role_id>/users/",
        BulkUserRoleAssignmentView.as_view(),
        name="role-users-assignment",
    ),
    # ========================================================================
    # Role-Permission assignment endpoints
    # ========================================================================
    path(
        "roles/<str:role_id>/permissions/",
        RolePermissionsAssignmentView.as_view(),
        name="role-permissions-assignment",
    ),
    path(
        "permissions/<str:permission_id>/roles/",
        PermissionRolesAssignmentView.as_view(),
        name="permission-roles-assignment",
    ),
]
