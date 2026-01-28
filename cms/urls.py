"""URL configuration for CMS app."""

from django.urls import include, path

urlpatterns = [
    # Public feedback endpoints
    path("feedback/", include("cms.feedback.urls")),
    # Contact Us endpoints
    path("contact-us/", include("cms.contact_us.urls")),
    # Policies endpoints
    path("policies/", include("cms.policies.urls")),
    # Platforms endpoints
    path("platforms/", include("cms.platforms.urls")),
    # Social Media endpoints
    path("social-media/", include("cms.social_media.urls")),
    # Service Instructions endpoints
    path("service-instructions/", include("cms.service_instructions.urls")),
    # FAQ endpoints
    path("faq/", include("cms.faq.urls")),
    # Right to Access Information endpoints
    path(
        "right-to-access-information/",
        include("cms.right_to_access_information.urls"),
    ),
    # Help Center endpoints
    path("help-center/", include("cms.help_center.urls")),
]
