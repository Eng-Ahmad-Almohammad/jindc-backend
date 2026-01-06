"""Superset client utilities for superset_integration app."""

import json
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import jwt
import requests

from .models import SupersetConfig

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
        self._refresh_token: Optional[str] = None
        self._refresh_token_expires_at: Optional[datetime] = None

        self.CLOCK_SKEW_SECONDS = 30

    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #
    def _is_token_valid(self: "SupersetClient") -> bool:
        """Check if current access token is still valid."""
        if not (self._access_token and self._token_expires_at):
            return False
        return datetime.now() < self._token_expires_at - timedelta(
            seconds=self.CLOCK_SKEW_SECONDS,
        )

    def _is_refresh_token_valid(self: "SupersetClient") -> bool:
        """Check if current refresh token is still valid."""
        if not (self._refresh_token and self._refresh_token_expires_at):
            return False
        return datetime.now() < self._refresh_token_expires_at - timedelta(
            seconds=self.CLOCK_SKEW_SECONDS,
        )

    def _authenticate(self: "SupersetClient") -> None:
        """Ensure a valid access token is available, refreshing if needed."""
        if self._is_token_valid():
            return

        if self._is_refresh_token_valid():
            try:
                self._refresh_access_token()
                return
            except Exception as exc:  # pragma: no cover - defensive
                logger.warning(
                    "Superset token refresh failed, attempting full login: %s",
                    exc,
                )

        self._login()

    def _login(self: "SupersetClient") -> None:
        """Authenticate with Superset and obtain new access/refresh tokens."""
        auth_url = f"{self.base_url}/api/v1/security/login"
        payload = {
            "username": self.username,
            "password": self.password,
            "provider": "db",
            "refresh": True,
        }

        try:
            response = self.session.post(auth_url, json=payload, timeout=30)
            response.raise_for_status()
        except requests.RequestException as exc:
            logger.error("Failed to authenticate with Superset: %s", exc)
            raise Exception(f"Superset authentication failed: {exc}") from exc

        result = response.json()
        self._update_tokens_from_response(result)

        logger.info("Authenticated with Superset API")

    def _refresh_access_token(self: "SupersetClient") -> None:
        """Attempt to refresh the access token using the refresh token."""
        if not self._refresh_token:
            raise Exception("No Superset refresh token available")

        refresh_url = f"{self.base_url}/api/v1/security/refresh"
        payload = {"refresh_token": self._refresh_token}

        try:
            response = self.session.post(refresh_url, json=payload, timeout=30)
            response.raise_for_status()
        except requests.RequestException as exc:
            logger.error("Failed to refresh Superset token: %s", exc)
            # Reset tokens so a subsequent login can take place cleanly
            self._access_token = None
            self._token_expires_at = None
            self._refresh_token = None
            self._refresh_token_expires_at = None
            self._csrf_token = None
            raise Exception(f"Superset token refresh failed: {exc}") from exc

        result = response.json()
        self._update_tokens_from_response(result)
        logger.info("Refreshed Superset access token")

    def _update_tokens_from_response(
        self: "SupersetClient",
        result: Dict[str, Any],
    ) -> None:
        """Update access/refresh tokens from Superset authentication responses."""
        access_token = result.get("access_token")
        if not access_token:
            raise Exception(
                "Superset authentication failed: access token missing in response",
            )

        self._access_token = access_token
        self._token_expires_at = self._determine_expiry(
            token=access_token,
            fallback_seconds=result.get("expires_in"),
        )

        refresh_token = result.get("refresh_token")
        if refresh_token:
            self._refresh_token = refresh_token
            self._refresh_token_expires_at = self._determine_expiry(
                token=refresh_token,
                fallback_seconds=result.get("refresh_expires_in")
                or result.get("refresh_token_expires_in"),
            )
        else:
            self._refresh_token = None
            self._refresh_token_expires_at = None

        # Reset CSRF token to ensure it is re-fetched for the new access token
        self._csrf_token = None

    def _decode_token_payload(
        self: "SupersetClient",
        token: Optional[str],
    ) -> Optional[Dict[str, Any]]:
        """Decode a JWT without verifying signature and return payload."""
        if not token:
            return None
        try:
            return jwt.decode(token, options={"verify_signature": False})
        except Exception as exc:  # pragma: no cover - best-effort decoding
            logger.warning("Unable to decode Superset token payload: %s", exc)
            return None

    def _extract_token_expiration(
        self: "SupersetClient",
        token: Optional[str],
    ) -> Optional[datetime]:
        """Decode Superset JWT and return its expiration timestamp if available."""
        payload = self._decode_token_payload(token)
        if not payload:
            return None

        exp = payload.get("exp")
        if exp is None:
            return None

        try:
            return datetime.fromtimestamp(exp)
        except (TypeError, ValueError) as exc:  # pragma: no cover - defensive
            logger.warning("Invalid exp value in Superset access token: %s", exc)
            return None

    def _determine_expiry(
        self: "SupersetClient",
        token: Optional[str],
        fallback_seconds: Optional[int],
    ) -> Optional[datetime]:
        """Calculate token expiry using JWT exp claim or fallback seconds."""
        expiry = self._extract_token_expiration(token)
        if expiry:
            return expiry

        if fallback_seconds:
            try:
                return datetime.now() + timedelta(seconds=int(fallback_seconds))
            except (TypeError, ValueError):  # pragma: no cover - defensive
                logger.warning("Invalid Superset expiry value: %s", fallback_seconds)

        logger.warning(
            "Superset token missing expiry information; using 5-minute fallback",
        )
        return datetime.now() + timedelta(minutes=5)

    def _get_csrf_token(self: "SupersetClient") -> str:
        """Get CSRF token from Superset."""
        if not self._access_token:
            self._authenticate()

        csrf_url = f"{self.base_url}/api/v1/security/csrf_token/"
        headers = {"Authorization": f"Bearer {self._access_token}"}

        try:
            response = self.session.get(csrf_url, headers=headers, timeout=30)
            response.raise_for_status()
        except requests.RequestException as exc:
            logger.error("Failed to obtain CSRF token from Superset: %s", exc)
            raise Exception(f"Failed to obtain CSRF token: {exc}") from exc

        result = response.json()
        token = result.get("result")
        if not token:
            raise Exception("Superset CSRF token response missing result")

        self._csrf_token = token
        return token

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

    # ------------------------------------------------------------------ #
    # Public dataset operations
    # ------------------------------------------------------------------ #
    def list_datasets(
        self: "SupersetClient",
        filters: Optional[Dict[str, Any]] = None,
        page: Optional[int] = None,
        page_size: Optional[int] = None,
        columns: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Fetch datasets from Superset with optional filters and pagination."""
        if not self._is_token_valid():
            self._authenticate()

        datasets_url = f"{self.base_url}/api/v1/dataset/"
        headers = self._get_headers()
        query_payload = self._build_dataset_list_query(
            filters=filters,
            page=page,
            page_size=page_size,
            columns=columns,
        )

        params: Dict[str, Any] = {}
        if query_payload:
            params["q"] = json.dumps(query_payload)

        try:
            response = self.session.get(
                datasets_url,
                headers=headers,
                params=params,
                timeout=30,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            logger.error("Failed to fetch datasets from Superset: %s", exc)
            raise Exception(f"Failed to fetch datasets: {exc}") from exc

        result = response.json()
        datasets = result.get("result", [])
        count = result.get("count", len(datasets))
        logger.info(
            "Retrieved %s datasets from Superset (total count: %s)",
            len(datasets),
            count,
        )
        return {
            "result": datasets,
            "count": count,
        }

    @staticmethod
    def _build_dataset_list_query(
        filters: Optional[Dict[str, Any]],
        page: Optional[int],
        page_size: Optional[int],
        columns: Optional[List[str]],
    ) -> Dict[str, Any]:
        """Build query payload for Superset dataset listing."""
        payload: Dict[str, Any] = {}
        if filters:
            payload.update(filters)

        if page is not None:
            payload["page"] = max(page - 1, 0)

        if page_size is not None:
            payload["page_size"] = max(page_size, 1)

        if columns:
            payload["columns"] = columns

        return payload

    def get_dataset_by_id(self: "SupersetClient", dataset_id: int) -> Dict[str, Any]:
        """Fetch details of a specific dataset by ID."""
        if not self._is_token_valid():
            self._authenticate()

        dataset_url = f"{self.base_url}/api/v1/dataset/{dataset_id}"
        headers = self._get_headers()

        try:
            response = self.session.get(dataset_url, headers=headers, timeout=30)
            response.raise_for_status()
        except requests.RequestException as exc:
            logger.error(
                "Failed to fetch dataset %s from Superset: %s",
                dataset_id,
                exc,
            )
            raise Exception(f"Failed to fetch dataset: {exc}") from exc

        result = response.json()
        dataset = result.get("result")
        if dataset is None:
            raise Exception(
                f"Superset returned an empty result for dataset {dataset_id}",
            )

        logger.info("Retrieved dataset %s from Superset", dataset_id)
        return dataset

    def get_dataset_data(
        self: "SupersetClient",
        dataset_id: int,
        query_context: Optional[Dict[str, Any]] = None,
        column: Optional[str] = None,
        row_offset: int = 0,
        row_limit: int = 1000,
    ) -> Dict[str, Any]:
        """Get actual data from a dataset using chart/data endpoint."""
        if not self._is_token_valid():
            self._authenticate()

        data_url = f"{self.base_url}/api/v1/chart/data"
        headers = self._get_headers()

        # Default query context if not provided (for KPI queries - expects single value)
        if not query_context:
            columns = [column] if column else []
            query_context = {
                "datasource": {"id": dataset_id, "type": "table"},
                "queries": [
                    {
                        "columns": columns,
                        "metrics": [],
                        "orderby": [],
                        "filters": [],
                        "result_type": "results",
                        "row_limit": row_limit,
                        "row_offset": row_offset,
                    },
                ],
                "result_format": "json",
                "result_type": "results",
            }

        try:
            response = self.session.post(
                data_url,
                json=query_context,
                headers=headers,
                timeout=120,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            logger.error(
                "Failed to fetch dataset data %s from Superset: %s",
                dataset_id,
                exc,
            )
            raise Exception(f"Failed to fetch dataset data: {exc}") from exc

        result = response.json()

        logger.info("Retrieved data for dataset %s from Superset", dataset_id)
        return result

    # ------------------------------------------------------------------ #
    # Public chart operations
    # ------------------------------------------------------------------ #
    def list_charts(
        self: "SupersetClient",
        filters: Optional[Dict[str, Any]] = None,
        page: Optional[int] = None,
        page_size: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Fetch charts from Superset with optional filters and pagination."""
        if not self._is_token_valid():
            self._authenticate()

        charts_url = f"{self.base_url}/api/v1/chart/"
        headers = self._get_headers()

        # Build query payload
        query_payload: Dict[str, Any] = {}
        if filters:
            query_payload.update(filters)

        if page is not None:
            query_payload["page"] = max(page - 1, 0)

        if page_size is not None:
            query_payload["page_size"] = max(page_size, 1)

        params: Dict[str, Any] = {}
        if query_payload:
            params["q"] = json.dumps(query_payload)

        try:
            response = self.session.get(
                charts_url,
                headers=headers,
                params=params,
                timeout=30,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            logger.error("Failed to fetch charts from Superset: %s", exc)
            raise Exception(f"Failed to fetch charts: {exc}") from exc

        result = response.json()
        charts = result.get("result", [])
        count = result.get("count", len(charts))
        logger.info(
            "Retrieved %s charts from Superset (total count: %s)",
            len(charts),
            count,
        )
        return {
            "result": charts,
            "count": count,
        }

    def get_chart_by_id(self: "SupersetClient", chart_id: int) -> Dict[str, Any]:
        """Fetch details of a specific chart by ID."""
        if not self._is_token_valid():
            self._authenticate()

        chart_url = f"{self.base_url}/api/v1/chart/{chart_id}"
        headers = self._get_headers()

        try:
            response = self.session.get(chart_url, headers=headers, timeout=30)
            response.raise_for_status()
        except requests.RequestException as exc:
            logger.error(
                "Failed to fetch chart %s from Superset: %s",
                chart_id,
                exc,
            )
            raise Exception(f"Failed to fetch chart: {exc}") from exc

        result = response.json()
        chart = result.get("result")
        if chart is None:
            raise Exception(
                f"Superset returned an empty result for chart {chart_id}",
            )

        logger.info("Retrieved chart %s from Superset", chart_id)
        return chart

    def get_chart_data(
        self: "SupersetClient",
        query_context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Get chart data using query_context from a chart."""
        if not self._is_token_valid():
            self._authenticate()

        data_url = f"{self.base_url}/api/v1/chart/data"
        headers = self._get_headers()

        try:
            response = self.session.post(
                data_url,
                json=query_context,
                headers=headers,
                timeout=120,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            logger.error(
                "Failed to fetch chart data from Superset: %s",
                exc,
            )
            raise Exception(f"Failed to fetch chart data: {exc}") from exc

        result = response.json()
        logger.info("Retrieved chart data from Superset")
        return result

    # ------------------------------------------------------------------ #
    # Public dashboard operations
    # ------------------------------------------------------------------ #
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

            logger.info("Retrieved dashboard %s from Superset", dashboard_id)
            return dashboard

        except requests.RequestException as exc:
            logger.error(
                "Failed to fetch dashboard %s from Superset: %s",
                dashboard_id,
                exc,
            )
            raise Exception(f"Failed to fetch dashboard: {exc}") from exc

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
                "Enabled embedding for dashboard %s, embed UUID: %s",
                dashboard_id,
                embed_uuid,
            )
            return embed_uuid

        except requests.RequestException as exc:
            logger.error("Failed to enable embedding: %s", exc)
            raise Exception(f"Failed to enable embedding: {exc}") from exc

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
            dashboards = result.get("result", [])

            logger.info("Retrieved %s dashboards from Superset", len(dashboards))
            return dashboards

        except requests.RequestException as exc:
            logger.error("Failed to fetch dashboards: %s", exc)
            raise Exception(f"Failed to fetch dashboards: {exc}") from exc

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

            logger.info("Generated guest token for dashboard %s", dashboard_id)
            return {
                "token": token,
                "expires_at": datetime.now() + timedelta(minutes=5),
                "dashboard_id": dashboard_id,
            }

        except requests.RequestException as exc:
            logger.error("Failed to generate guest token: %s", exc)
            raise Exception(f"Failed to generate guest token: {exc}") from exc


class SupersetClientManager:
    """Superset client access helpers."""

    @classmethod
    def get_client(cls: "SupersetClientManager") -> SupersetClient:
        """Get configured Superset client."""
        config = SupersetConfig.objects.filter(is_active=True).first()
        if not config:
            raise Exception("No active Superset configuration found")

        return SupersetClient(
            base_url=config.base_url,
            username=config.username,
            password=config.password,
        )

    # ------------------------------------------------------------------ #
    # Dataset helpers
    # ------------------------------------------------------------------ #
    @classmethod
    def list_datasets(
        cls: "SupersetClientManager",
        filters: Optional[Dict[str, Any]] = None,
        page: Optional[int] = None,
        page_size: Optional[int] = None,
        columns: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """List datasets using cached client with optional filters and pagination."""
        client = cls.get_client()
        datasets = client.list_datasets(
            filters=filters,
            page=page,
            page_size=page_size,
            columns=columns,
        )
        return datasets

    @classmethod
    def get_dataset_by_id(
        cls: "SupersetClientManager",
        dataset_id: int,
    ) -> Dict[str, Any]:
        """Get dataset details using client."""
        return cls.get_client().get_dataset_by_id(dataset_id)

    @classmethod
    def get_dataset_data(
        cls: "SupersetClientManager",
        dataset_id: int,
        query_context: Optional[Dict[str, Any]] = None,
        column: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Get dataset data using client."""
        return cls.get_client().get_dataset_data(dataset_id, query_context, column)

    # ------------------------------------------------------------------ #
    # Chart helpers
    # ------------------------------------------------------------------ #
    @classmethod
    def list_charts(
        cls: "SupersetClientManager",
        filters: Optional[Dict[str, Any]] = None,
        page: Optional[int] = None,
        page_size: Optional[int] = None,
    ) -> Dict[str, Any]:
        """List charts using client with optional filters and pagination."""
        return cls.get_client().list_charts(
            filters=filters,
            page=page,
            page_size=page_size,
        )

    @classmethod
    def get_chart_by_id(
        cls: "SupersetClientManager",
        chart_id: int,
    ) -> Dict[str, Any]:
        """Get chart details using client."""
        return cls.get_client().get_chart_by_id(chart_id)

    @classmethod
    def get_chart_data(
        cls: "SupersetClientManager",
        query_context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Get chart data using client."""
        return cls.get_client().get_chart_data(query_context)

    # ------------------------------------------------------------------ #
    # Dashboard helpers
    # ------------------------------------------------------------------ #
    @classmethod
    def get_dashboard_by_id(
        cls: "SupersetClientManager",
        dashboard_id: int,
    ) -> Dict[str, Any]:
        """Get dashboard details using client."""
        return cls.get_client().get_dashboard_by_id(dashboard_id)

    @classmethod
    def enable_dashboard_embedding(
        cls: "SupersetClientManager",
        dashboard_id: int,
    ) -> str:
        """Enable dashboard embedding and return embed UUID."""
        return cls.get_client().enable_dashboard_embedding(dashboard_id)

    @classmethod
    def list_dashboards(
        cls: "SupersetClientManager",
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """List dashboards using client with optional filters."""
        return cls.get_client().list_dashboards(filters)

    @classmethod
    def generate_guest_token(
        cls: "SupersetClientManager",
        dashboard_id: str,
        user_info: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate guest token using client."""
        return cls.get_client().generate_guest_token(dashboard_id, user_info)
