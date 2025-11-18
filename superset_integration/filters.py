"""FilterSets for superset_integration app."""

import django_filters

from .models import Dataset


class DatasetFilter(django_filters.FilterSet):
    """Filters for Dataset list endpoint.

    Supported query params:
    - is_published: bool
    """

    is_published = django_filters.BooleanFilter(field_name="is_published")

    class Meta:
        """Meta options."""

        model = Dataset
        fields = ["is_published"]
