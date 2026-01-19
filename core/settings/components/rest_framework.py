"""Django Rest Framework settings file for the core django project."""

from datetime import timedelta

REST_FRAMEWORK = {
    "EXCEPTION_HANDLER": "drf_standardized_errors.handler.exception_handler",
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "100/hour",  # Default for anonymous users
        "feedback_submit": "10/hour",  # Feedback submission limit
        "feedback_categories": "60/minute",  # Category listing limit
    },
}

# JWT Settings
# Only override what we need - defaults are fine for everything else
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=1),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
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
