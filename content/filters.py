"""FilterSets for content app models."""

import django_filters

from .models import Governorate


class GovernorateFilter(django_filters.FilterSet):
    """Filters for Governorate list endpoint.

    Supported query params:
    - code: string (exact match) - Filter by governorate code (e.g., "JO-AM")
    """

    code = django_filters.CharFilter(field_name="code", lookup_expr="exact")

    class Meta:
        """Meta options."""

        model = Governorate
        fields = ["code"]

