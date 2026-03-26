"""Cache configuration for Django.

Cache backend selection:
1. If USE_REDIS_CACHE is explicitly set (True/False), use that
2. Otherwise, fall back to DJANGO_ENV:
   - Development: Uses local memory cache (LocMemCache)
   - Production/Staging: Uses Redis

Redis URL format (django-redis):
- redis://host:port/db
- redis://:password@host:port/db
- redis://username:password@host:port/db
- rediss://host:port/db (SSL/TLS)

Note: Redis is required for allauth JWT verification (cache.add() functionality).
"""

import os

import environ

from core.settings.common import BASE_DIR

environ.Env.read_env(os.path.join(BASE_DIR, ".env"))
env = environ.Env(
    DJANGO_ENV=(str, "development"),
    USE_REDIS_CACHE=(
        bool,
        None,
    ),  # Explicit control: True=Redis, False=Memory, None=auto
    REDIS_URL=(str, "redis://redis:6379/1"),
)

DJANGO_ENV = env("DJANGO_ENV")
USE_REDIS_CACHE = env("USE_REDIS_CACHE")

# Determine which cache backend to use
# Priority: USE_REDIS_CACHE env var > DJANGO_ENV
if USE_REDIS_CACHE is True:
    # Explicitly use Redis
    use_redis = True
elif USE_REDIS_CACHE is False:
    # Explicitly use memory cache
    use_redis = False
else:
    # Auto-detect based on DJANGO_ENV
    use_redis = DJANGO_ENV != "development"

if use_redis:
    # Use Redis cache backend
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
            "MAX_ENTRIES": 10000,
        },
    }
else:
    # Use local memory cache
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
