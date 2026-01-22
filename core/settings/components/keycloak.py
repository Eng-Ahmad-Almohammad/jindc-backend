"""Keycloak (employee SSO) + django-allauth settings."""

import os

import environ

from core.settings.common import AUTHENTICATION_BACKENDS, BASE_DIR, INSTALLED_APPS

environ.Env.read_env(os.path.join(BASE_DIR, ".env"))
env = environ.Env(
    KEYCLOAK_SERVER_URL=(str, ""),
    KEYCLOAK_REALM=(str, ""),
    KEYCLOAK_CLIENT_ID=(str, ""),
    KEYCLOAK_DEBUG=(bool, False),
    FRONTEND_URL=(str, ""),
    FRONTEND_AUTH_SUCCESS_URL=(str, ""),
    FRONTEND_AUTH_ERROR_URL=(str, ""),
)

# django-allauth apps
if "django.contrib.sites" not in INSTALLED_APPS:
    INSTALLED_APPS.append("django.contrib.sites")

INSTALLED_APPS += [
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.oauth2",
    # Keycloak works via the generic OpenID Connect provider
    "allauth.socialaccount.providers.openid_connect",
]

# Auth backends: enable allauth session-based login after Keycloak callback
ALLAUTH_BACKEND = "allauth.account.auth_backends.AuthenticationBackend"
DJANGO_MODEL_BACKEND = "django.contrib.auth.backends.ModelBackend"

if ALLAUTH_BACKEND not in AUTHENTICATION_BACKENDS:
    try:
        AUTHENTICATION_BACKENDS.insert(
            AUTHENTICATION_BACKENDS.index(DJANGO_MODEL_BACKEND),
            ALLAUTH_BACKEND,
        )
    except ValueError:
        AUTHENTICATION_BACKENDS.append(ALLAUTH_BACKEND)

# django-allauth core settings
SITE_ID = 1
ACCOUNT_EMAIL_VERIFICATION = "none"
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*", "password2*"]
# Our custom User model has no `username` field
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
# Let social logins auto-provision users (we also handle it in our adapter)
SOCIALACCOUNT_AUTO_SIGNUP = True
SOCIALACCOUNT_QUERY_EMAIL = True
SOCIALACCOUNT_STORE_TOKENS = False

# OIDC login UX:
# - Redirect straight to Keycloak on GET (no "Continue" HTML page)
SOCIALACCOUNT_LOGIN_ON_GET = True
# - We mount OIDC under /api/v1/auth/accounts/oidc/ ourselves
SOCIALACCOUNT_OPENID_CONNECT_URL_PREFIX = ""

# Adapter to map Keycloak users into our canonical User + IdentityProviderAccount
SOCIALACCOUNT_ADAPTER = "identity.adapters.KeycloakSocialAccountAdapter"

# Keycloak env
KEYCLOAK_SERVER_URL = env("KEYCLOAK_SERVER_URL", default="")
KEYCLOAK_REALM = env("KEYCLOAK_REALM", default="")
KEYCLOAK_CLIENT_ID = env("KEYCLOAK_CLIENT_ID", default="")
KEYCLOAK_DEBUG = env("KEYCLOAK_DEBUG")

FRONTEND_URL = env("FRONTEND_URL", default="")
FRONTEND_AUTH_SUCCESS_URL = env("FRONTEND_AUTH_SUCCESS_URL", default="")
FRONTEND_AUTH_ERROR_URL = env("FRONTEND_AUTH_ERROR_URL", default="")

# Note: For OpenID Connect, allauth reads `server_url` from the SocialApp.settings JSON
# you configure in Django admin (Social Applications). We keep these env vars as
# convenient values for deployment/config docs, but they are not automatically
# injected into SocialApp at runtime.

# After a successful Keycloak social login, redirect into our JWT-cookie issuer.
LOGIN_REDIRECT_URL = "/api/v1/auth/keycloak/callback/"
