"""Django Rest Framework settings file for the core django project."""

import os
from datetime import timedelta
from pathlib import Path

import environ

# Build paths - rest_framework.py is in core/settings/components/, so 4 levels up to reach project root
BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent

environ.Env.read_env(os.path.join(BASE_DIR, ".env"))
env = environ.Env(
    JWT_ACCESS_TOKEN_LIFETIME_HOURS=(int, 1),  # Access token lifetime in hours (default: 1 hour)
    JWT_REFRESH_TOKEN_LIFETIME_HOURS=(int, 168),  # Refresh token lifetime in hours (default: 7 days = 168 hours)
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
        "anon": "1000/hour",  # Default for anonymous users
        "feedback_submit": "10/hour",  # Feedback submission limit
        "feedback_categories": "60/minute",  # Category listing limit
    },
}

# JWT Settings
# Only override what we need - defaults are fine for everything else
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=env("JWT_ACCESS_TOKEN_LIFETIME_HOURS")),
    "REFRESH_TOKEN_LIFETIME": timedelta(hours=env("JWT_REFRESH_TOKEN_LIFETIME_HOURS")),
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
