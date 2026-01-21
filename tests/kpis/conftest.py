"""KPI app conftest.

Fixtures live in `tests/kpis/fixtures.py` so other test modules can load them via
`pytest_plugins` without importing a conftest module as a plugin (which can
cause duplicate plugin registration).
"""

from tests.kpis.fixtures import *  # noqa: F403 F401
