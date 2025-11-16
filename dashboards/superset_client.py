"""Superset client service for API integration."""

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import requests
from django.core.cache import cache

logger = logging.getLogger(__name__)


class SupersetClient:
    """Client for interacting with Superset API."""

    def __init__(
        self: "SupersetClient",
        base_url: str,
        username: str,
        password: str,
    ) -> None:
        """Initialize Superset client."""
        self.base_url = base_url.rstrip("/")
        self.username = username
        self.password = password
        self.session = requests.Session()
        self._access_token: Optional[str] = None
        self._csrf_token: Optional[str] = None
        self._token_expires_at: Optional[datetime] = None

    def _is_token_valid(self: "SupersetClient") -> bool:
        """Check if current access token is still valid."""
        if not self._access_token or not self._token_expires_at:
            return False
        return datetime.now() < self._token_expires_at

    def _authenticate(self: "SupersetClient") -> None:
        """Authenticate with Superset and get access token."""
        if self._is_token_valid():
            return

        auth_url = f"{self.base_url}/api/v1/security/login"
        auth_data = {
            "username": self.username,
            "password": self.password,
            "provider": "db",
            "refresh": True,
        }

        try:
            response = self.session.post(auth_url, json=auth_data, timeout=30)
            response.raise_for_status()

            auth_result = response.json()
            self._access_token = auth_result["access_token"]

            # Set token expiration (typically 1 hour)
            self._token_expires_at = datetime.now() + timedelta(hours=1)

            logger.info("Successfully authenticated with Superset")

        except requests.RequestException as e:
            logger.error(f"Failed to authenticate with Superset: {e}")
            raise Exception(f"Superset authentication failed: {e}")

    def _get_csrf_token(self: "SupersetClient") -> str:
        """Get CSRF token from Superset."""
        if not self._access_token:
            self._authenticate()

        csrf_url = f"{self.base_url}/api/v1/security/csrf_token"
        headers = {"Authorization": f"Bearer {self._access_token}"}

        try:
            response = self.session.get(csrf_url, headers=headers, timeout=30)
            response.raise_for_status()

            csrf_result = response.json()
            self._csrf_token = csrf_result["result"]

            return self._csrf_token

        except requests.RequestException as e:
            logger.error(f"Failed to get CSRF token: {e}")
            raise Exception(f"Failed to get CSRF token: {e}")

    def _get_headers(self: "SupersetClient") -> Dict[str, str]:
        """Get headers for API requests."""
        if not self._access_token:
            self._authenticate()

        if not self._csrf_token:
            self._get_csrf_token()

        return {
            "Authorization": f"Bearer {self._access_token}",
            "X-CSRFToken": self._csrf_token,
            "Content-Type": "application/json",
        }

    def list_dashboards(
        self: "SupersetClient",
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Fetch dashboards from Superset with optional filters."""
        if not self._is_token_valid():
            self._authenticate()

        dashboards_url = f"{self.base_url}/api/v1/dashboard/"
        headers = self._get_headers()

        # Add query parameters if filters are provided
        params = {}
        if filters:
            import json

            params["q"] = json.dumps(filters)

        try:
            response = self.session.get(
                dashboards_url,
                headers=headers,
                params=params,
                timeout=30,
            )
            response.raise_for_status()

            result = response.json()
            print(f"Result: {result}")
            dashboards = result.get("result", [])

            logger.info(f"Retrieved {len(dashboards)} dashboards from Superset")
            return dashboards

        except requests.RequestException as e:
            logger.error(f"Failed to fetch dashboards: {e}")
            raise Exception(f"Failed to fetch dashboards: {e}")

    def get_dashboard_by_id(
        self: "SupersetClient",
        dashboard_id: int,
    ) -> Dict[str, Any]:
        """Fetch details of a specific dashboard by ID."""
        if not self._is_token_valid():
            self._authenticate()

        dashboard_url = f"{self.base_url}/api/v1/dashboard/{dashboard_id}"
        headers = self._get_headers()

        try:
            response = self.session.get(dashboard_url, headers=headers, timeout=30)
            response.raise_for_status()

            result = response.json()
            dashboard = result.get("result", {})

            logger.info(f"Retrieved dashboard {dashboard_id} from Superset")
            return dashboard

        except requests.RequestException as e:
            logger.error(f"Failed to fetch dashboard {dashboard_id}: {e}")
            raise Exception(f"Failed to fetch dashboard: {e}")

    def enable_dashboard_embedding(self: "SupersetClient", dashboard_id: int) -> str:
        """Enable embedding for a dashboard and return embed UUID."""
        if not self._is_token_valid():
            self._authenticate()

        # Enable embedding using the correct Superset API endpoint
        embed_url = f"{self.base_url}/api/v1/dashboard/{dashboard_id}/embedded"
        headers = self._get_headers()

        # Request body for enabling embedding
        embed_data = {
            "allowed_domains": [],
        }

        try:
            response = self.session.post(
                embed_url,
                json=embed_data,
                headers=headers,
                timeout=30,
            )
            response.raise_for_status()

            # Get the embed UUID from the response
            result = response.json()
            embed_uuid = result.get("result", {}).get("uuid")

            if not embed_uuid:
                raise Exception("No embed UUID returned from Superset")

            logger.info(
                f"Enabled embedding for dashboard {dashboard_id}, embed UUID: {embed_uuid}",
            )
            return embed_uuid

        except requests.RequestException as e:
            logger.error(f"Failed to enable embedding: {e}")
            raise Exception(f"Failed to enable embedding: {e}")

    def generate_guest_token(
        self: "SupersetClient",
        dashboard_id: str,
        user_info: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate a guest token for embedding a dashboard."""
        if not self._is_token_valid():
            self._authenticate()

        guest_token_url = f"{self.base_url}/api/v1/security/guest_token/"
        headers = self._get_headers()

        guest_token_data = {
            "user": {"username": user_info.get("username", "guest")},
            "resources": [
                {
                    "type": "dashboard",
                    "id": dashboard_id,
                },
            ],
            "rls": [],
        }

        try:
            response = self.session.post(
                guest_token_url,
                json=guest_token_data,
                headers=headers,
                timeout=30,
            )
            response.raise_for_status()

            result = response.json()
            token = result.get("token")

            if not token:
                raise Exception("No token returned from Superset")

            logger.info(f"Generated guest token for dashboard {dashboard_id}")
            return {
                "token": token,
                "expires_at": datetime.now() + timedelta(minutes=5),
                "dashboard_id": dashboard_id,
            }

        except requests.RequestException as e:
            logger.error(f"Failed to generate guest token: {e}")
            raise Exception(f"Failed to generate guest token: {e}")

    def list_datasets(
        self: "SupersetClient",
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Fetch datasets from Superset with optional filters."""
        if not self._is_token_valid():
            self._authenticate()

        datasets_url = f"{self.base_url}/api/v1/dataset/"
        headers = self._get_headers()

        # Add query parameters if filters are provided
        params = {}
        if filters:
            import json

            params["q"] = json.dumps(filters)

        try:
            response = self.session.get(
                datasets_url,
                headers=headers,
                params=params,
                timeout=30,
            )
            response.raise_for_status()

            result = response.json()
            datasets = result.get("result", [])

            logger.info(f"Retrieved {len(datasets)} datasets from Superset")
            return datasets

        except requests.RequestException as e:
            logger.error(f"Failed to fetch datasets: {e}")
            raise Exception(f"Failed to fetch datasets: {e}")

    def get_dataset_by_id(self: "SupersetClient", dataset_id: int) -> Dict[str, Any]:
        """Fetch details of a specific dataset by ID."""
        if not self._is_token_valid():
            self._authenticate()

        dataset_url = f"{self.base_url}/api/v1/dataset/{dataset_id}"
        headers = self._get_headers()

        try:
            response = self.session.get(dataset_url, headers=headers, timeout=30)
            response.raise_for_status()

            result = response.json()
            dataset = result.get("result", {})

            logger.info(f"Retrieved dataset {dataset_id} from Superset")
            return dataset

        except requests.RequestException as e:
            logger.error(f"Failed to fetch dataset {dataset_id}: {e}")
            raise Exception(f"Failed to fetch dataset: {e}")

    def get_dataset_data(
        self: "SupersetClient",
        dataset_id: int,
        query_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Get actual data from a dataset using chart/data endpoint."""
        if not self._is_token_valid():
            self._authenticate()

        data_url = f"{self.base_url}/api/v1/chart/data"
        headers = self._get_headers()

        # Default query context if not provided
        if not query_context:
            query_context = {
                "datasource": {"id": dataset_id, "type": "table"},
                "queries": [
                    {
                        "columns": [],
                        "metrics": [],
                        "orderby": [],
                        "filters": [],
                        "row_limit": 1000,
                    },
                ],
                "form_data": {
                    "datasource": f"{dataset_id}__table",
                },
            }

        try:
            response = self.session.post(
                data_url,
                json=query_context,
                headers=headers,
                timeout=30,
            )
            response.raise_for_status()

            result = response.json()

            logger.info(f"Retrieved data for dataset {dataset_id}")
            return result

        except requests.RequestException as e:
            logger.error(f"Failed to fetch dataset data {dataset_id}: {e}")
            raise Exception(f"Failed to fetch dataset data: {e}")


class SupersetClientManager:
    """Manager for Superset client instances."""

    @staticmethod
    def get_client() -> SupersetClient:
        """Get configured Superset client."""
        from superset_integration.models import SupersetConfig

        config = SupersetConfig.objects.filter(is_active=True).first()
        if not config:
            raise Exception("No active Superset configuration found")

        return SupersetClient(
            base_url=config.superset_url,
            username=config.superset_username,
            password=config.superset_password,
        )

    @staticmethod
    def list_dashboards(
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """List dashboards using cached client with optional filters."""
        # Create cache key based on filters
        cache_key = f"superset_dashboards_{hash(str(filters)) if filters else 'all'}"
        cached_dashboards = cache.get(cache_key)

        if cached_dashboards:
            return cached_dashboards

        try:
            client = SupersetClientManager.get_client()
            dashboards = client.list_dashboards(filters)
            print(f"Dashboards: {dashboards}")

            # Cache for 5 minutes
            cache.set(cache_key, dashboards, 300)
            return dashboards

        except Exception as e:
            logger.error(f"Failed to list dashboards: {e}")
            raise

    @staticmethod
    def get_dashboard_by_id(dashboard_id: int) -> Dict[str, Any]:
        """Get dashboard details using client."""
        try:
            client = SupersetClientManager.get_client()
            return client.get_dashboard_by_id(dashboard_id)
        except Exception as e:
            logger.error(f"Failed to get dashboard {dashboard_id}: {e}")
            raise

    @staticmethod
    def enable_dashboard_embedding(dashboard_id: int) -> str:
        """Enable dashboard embedding using client."""
        try:
            client = SupersetClientManager.get_client()
            embed_uuid = client.enable_dashboard_embedding(dashboard_id)
            return embed_uuid
        except Exception as e:
            logger.error(f"Failed to enable dashboard embedding: {e}")
            raise

    @staticmethod
    def generate_guest_token(
        dashboard_id: str,
        user_info: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate guest token using client."""
        try:
            client = SupersetClientManager.get_client()
            return client.generate_guest_token(dashboard_id, user_info)
        except Exception as e:
            logger.error(f"Failed to generate guest token: {e}")
            raise

    @staticmethod
    def list_datasets(
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """List datasets using cached client with optional filters."""
        # Create cache key based on filters
        cache_key = f"superset_datasets_{hash(str(filters)) if filters else 'all'}"
        cached_datasets = cache.get(cache_key)

        if cached_datasets:
            return cached_datasets

        try:
            client = SupersetClientManager.get_client()
            datasets = client.list_datasets(filters)

            # Cache for 5 minutes
            cache.set(cache_key, datasets, 300)
            return datasets

        except Exception as e:
            logger.error(f"Failed to list datasets: {e}")
            raise

    @staticmethod
    def get_dataset_by_id(dataset_id: int) -> Dict[str, Any]:
        """Get dataset details using client."""
        try:
            client = SupersetClientManager.get_client()
            return client.get_dataset_by_id(dataset_id)
        except Exception as e:
            logger.error(f"Failed to get dataset {dataset_id}: {e}")
            raise

    @staticmethod
    def get_dataset_data(
        dataset_id: int,
        query_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Get dataset data using client."""
        try:
            client = SupersetClientManager.get_client()
            return client.get_dataset_data(dataset_id, query_context)
        except Exception as e:
            logger.error(f"Failed to get dataset data: {e}")
            raise
