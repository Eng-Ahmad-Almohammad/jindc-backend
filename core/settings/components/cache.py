"""Cache configuration for Django.

Development: Uses local memory cache (LocMemCache)
Production/Staging: Uses Redis with REDIS_URL environment variable

Redis URL format (django-redis):
- redis://host:port/db
- redis://:password@host:port/db
- redis://username:password@host:port/db
- rediss://host:port/db (SSL/TLS)
"""

import os

import environ

from core.settings.common import BASE_DIR

environ.Env.read_env(os.path.join(BASE_DIR, ".env"))
env = environ.Env(
    DJANGO_ENV=(str, "development"),
    REDIS_URL=(str, "redis://redis:6379/1"),
)

DJANGO_ENV = env("DJANGO_ENV")

# Development: Use local memory cache
# Production/Staging: Use Redis
if DJANGO_ENV == "development":
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "unique-snowflake",
            "KEY_PREFIX": "jindc",
            "TIMEOUT": 300,  # Default timeout (5 minutes)
            "OPTIONS": {
                "MAX_ENTRIES": 10000,  # Limit number of entries to prevent memory issues
            },
        },
    }
else:
    # Production/Staging: Use Redis
    CACHES = {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": env("REDIS_URL"),
            "OPTIONS": {
                "CLIENT_CLASS": "django_redis.client.DefaultClient",
                "SOCKET_CONNECT_TIMEOUT": 5,
                "SOCKET_TIMEOUT": 5,
                "COMPRESSOR": "django_redis.compressors.zlib.ZlibCompressor",
                "IGNORE_EXCEPTIONS": True,  # Don't crash if Redis is unavailable
            },
            "KEY_PREFIX": "jindc",
            "TIMEOUT": 300,  # Default timeout (5 minutes)
        },
    }
