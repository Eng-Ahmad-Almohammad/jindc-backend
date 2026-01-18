"""Development settings file for the core django project."""

from core.settings.common import INSTALLED_APPS, MIDDLEWARE

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

INSTALLED_APPS += ["debug_toolbar"]

# Insert debug toolbar middleware early, but after static files
# It should be after WhiteNoise but before most other middleware
MIDDLEWARE.insert(2, "debug_toolbar.middleware.DebugToolbarMiddleware")

INTERNAL_IPS = ["127.0.0.1", "localhost"]


# Configure debug toolbar
# Allow toolbar to show for all requests so you can view SQL queries for API endpoints
def show_toolbar(request: object) -> bool:
    """Show toolbar for all requests in DEBUG mode."""
    return DEBUG


DEBUG_TOOLBAR_CONFIG = {
    "SHOW_TOOLBAR_CALLBACK": show_toolbar,
    "SHOW_COLLAPSED": True,
    "HIDE_DJANGO_SQL": False,
    "DISABLE_PANELS": {
        "debug_toolbar.panels.redirects.RedirectsPanel",
        "debug_toolbar.panels.profiling.ProfilingPanel",  # Disable profiling to avoid cProfile conflicts
    },
    # Ensure panels can render even for JSON responses
    "RENDER_PANELS": True,
}

CORS_ALLOW_ALL_ORIGINS = True
