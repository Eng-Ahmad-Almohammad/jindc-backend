"""Django Rest Framework settings file for the core django project."""

import os
from datetime import timedelta

import environ

# Build paths - rest_framework.py is in core/settings/components/, so 4 levels up to reach project root
from core.settings.common import BASE_DIR

environ.Env.read_env(os.path.join(BASE_DIR, ".env"))
env = environ.Env(
    JWT_ACCESS_TOKEN_LIFETIME_MINUTES=(
        int,
        60,
    ),  # Access token lifetime in minutes (default: 60 minutes = 1 hour)
    JWT_REFRESH_TOKEN_LIFETIME_MINUTES=(
        int,
        10080,
    ),  # Refresh token lifetime in minutes (default: 10080 minutes = 7 days)
)

REST_FRAMEWORK = {
    "EXCEPTION_HANDLER": "drf_standardized_errors.handler.exception_handler",
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "identity.jwt_authentication.CookieJWTAuthentication",
    ],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "10000/hour",  # Default for anonymous users
        "feedback_submit": "10/hour",  # Feedback submission limit
        "feedback_categories": "60/minute",  # Category listing limit
    },
}

# JWT Settings
# Only override what we need - defaults are fine for everything else
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(
        minutes=env("JWT_ACCESS_TOKEN_LIFETIME_MINUTES"),
    ),
    "REFRESH_TOKEN_LIFETIME": timedelta(
        minutes=env("JWT_REFRESH_TOKEN_LIFETIME_MINUTES"),
    ),
    # ROTATE_REFRESH_TOKENS: When True, each refresh generates a new refresh token.
    # This is a security best practice - if a refresh token is stolen, it can only be used once.
    "ROTATE_REFRESH_TOKENS": True,
    # BLACKLIST_AFTER_ROTATION: When True, old refresh tokens are blacklisted after rotation.
    # Requires 'rest_framework_simplejwt.token_blacklist' in INSTALLED_APPS (now enabled).
    "BLACKLIST_AFTER_ROTATION": True,
    # Custom serializer for token generation (login)
    "TOKEN_OBTAIN_SERIALIZER": "identity.serializers.CustomTokenObtainPairSerializer",
    # Using default TokenRefreshSerializer - it preserves custom claims automatically
}
