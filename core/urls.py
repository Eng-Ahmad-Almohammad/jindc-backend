"""URL configuration for core project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/

Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from superset_integration.views import DatasetConfigurationRetrieveView

from . import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/auth/", include("identity.urls")),
    path("api/v1/content/", include("content.urls")),
    path("api/v1/superset/", include("superset_integration.urls")),
    path("api/v1/kpis/", include("kpi.urls")),
    path("api/v1/search/", include("search.urls")),
    path("api/v1/audit/", include("audit.urls")),
    path("api/v1/config/", include("config.urls")),
    path("api/v1/cms/", include("cms.urls")),
    path("api/v1/calendar/", include("calendar_events.urls")),
    path(
        "api/v1/data/<str:config_id>/",
        DatasetConfigurationRetrieveView.as_view(),
        name="dataset-configuration-retrieve",
    ),
    path("api/v1/workflow/", include("workflow.urls")),
    path("api/v1/notifications/", include("notifications.urls")),
    path("api/v1/applications/", include("applications.urls")),
    # Storage proxy for MinIO files
    path("", include("storage_utils.urls")),
    path("health/", views.health_check, name="health_check"),
]

if settings.DEBUG:
    from debug_toolbar.toolbar import debug_toolbar_urls

    urlpatterns = [
        *urlpatterns,
    ] + debug_toolbar_urls()
