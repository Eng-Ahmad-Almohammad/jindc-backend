"""Tests for the dashboards app."""

from datetime import datetime, timedelta
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import PublishedDashboard, SupersetConfiguration

User = get_user_model()


class SupersetClientTests(TestCase):
    """Tests for Superset client functionality."""

    def setUp(self):
        """Set up test data."""
        self.user = User.objects.create_user(
            username="testuser", email="test@example.com", password="testpass123"
        )

        self.superset_config = SupersetConfiguration.objects.create(
            name="Test Superset",
            superset_url="http://localhost:8088",
            superset_username="admin",
            superset_password="admin",
            is_active=True,
        )

    @patch("dashboards.superset_client.requests.Session")
    def test_superset_client_authentication(self, mock_session_class):
        """Test Superset client authentication."""
        from dashboards.superset_client import SupersetClient

        # Mock session and responses
        mock_session = Mock()
        mock_session_class.return_value = mock_session

        # Mock authentication response
        mock_auth_response = Mock()
        mock_auth_response.json.return_value = {"access_token": "test_token"}
        mock_auth_response.raise_for_status.return_value = None

        # Mock CSRF response
        mock_csrf_response = Mock()
        mock_csrf_response.json.return_value = {"result": "csrf_token"}
        mock_csrf_response.raise_for_status.return_value = None

        mock_session.post.return_value = mock_auth_response
        mock_session.get.return_value = mock_csrf_response

        # Test client initialization and authentication
        client = SupersetClient(
            base_url="http://localhost:8088", username="admin", password="admin"
        )

        # Test authentication
        client._authenticate()
        self.assertEqual(client._access_token, "test_token")

        # Test CSRF token retrieval
        csrf_token = client._get_csrf_token()
        self.assertEqual(csrf_token, "csrf_token")

    @patch("dashboards.superset_client.requests.Session")
    def test_superset_client_list_dashboards(self, mock_session_class):
        """Test listing dashboards from Superset."""
        from dashboards.superset_client import SupersetClient

        # Mock session and responses
        mock_session = Mock()
        mock_session_class.return_value = mock_session

        # Mock authentication response
        mock_auth_response = Mock()
        mock_auth_response.json.return_value = {"access_token": "test_token"}
        mock_auth_response.raise_for_status.return_value = None

        # Mock CSRF response
        mock_csrf_response = Mock()
        mock_csrf_response.json.return_value = {"result": "csrf_token"}
        mock_csrf_response.raise_for_status.return_value = None

        # Mock dashboards response
        mock_dashboards_response = Mock()
        mock_dashboards_response.json.return_value = {
            "result": [
                {
                    "id": 1,
                    "uuid": "test-uuid-1",
                    "dashboard_title": "Test Dashboard 1",
                    "url": "http://localhost:8088/superset/dashboard/1/",
                    "thumbnail_url": None,
                }
            ]
        }
        mock_dashboards_response.raise_for_status.return_value = None

        mock_session.post.return_value = mock_auth_response
        mock_session.get.side_effect = [mock_csrf_response, mock_dashboards_response]

        client = SupersetClient(
            base_url="http://localhost:8088", username="admin", password="admin"
        )

        dashboards = client.list_dashboards()
        self.assertEqual(len(dashboards), 1)
        self.assertEqual(dashboards[0]["dashboard_title"], "Test Dashboard 1")


class PublishedDashboardAPITests(APITestCase):
    """Tests for PublishedDashboard API endpoints."""

    def setUp(self):
        """Set up test data."""
        self.user = User.objects.create_user(
            username="testuser", email="test@example.com", password="testpass123"
        )

        self.superset_config = SupersetConfiguration.objects.create(
            name="Test Superset",
            superset_url="http://localhost:8088",
            superset_username="admin",
            superset_password="admin",
            is_active=True,
        )

        self.published_dashboard = PublishedDashboard.objects.create(
            uuid="test-uuid-1",
            title="Test Dashboard",
            url="http://localhost:8088/superset/dashboard/1/",
            thumbnail_url="http://localhost:8088/thumbnail.jpg",
            owner=self.user,
        )

    def test_list_published_dashboards(self):
        """Test listing published dashboards."""
        url = reverse("dashboards:published_dashboards")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["title"], "Test Dashboard")

    @patch("dashboards.views.SupersetClientManager.list_dashboards")
    def test_list_available_dashboards(self, mock_list_dashboards):
        """Test listing available dashboards from Superset."""
        mock_list_dashboards.return_value = [
            {
                "id": 1,
                "uuid": "available-uuid-1",
                "dashboard_title": "Available Dashboard 1",
                "url": "http://localhost:8088/superset/dashboard/1/",
                "thumbnail_url": None,
                "owners": [],
                "created_on": "2024-01-15T10:30:00Z",
                "changed_on": "2024-01-15T10:30:00Z",
            }
        ]

        url = reverse("dashboards:available_dashboards")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["dashboard_title"], "Available Dashboard 1")

    @patch("dashboards.views.SupersetClientManager.get_dashboard")
    def test_publish_dashboard(self, mock_get_dashboard):
        """Test publishing a dashboard."""
        mock_get_dashboard.return_value = {
            "dashboard_title": "New Dashboard",
            "url": "http://localhost:8088/superset/dashboard/2/",
            "thumbnail_url": "http://localhost:8088/thumbnail2.jpg",
        }

        self.client.force_authenticate(user=self.user)

        url = reverse("dashboards:publish_dashboard")
        data = {"uuid": "new-uuid-2"}
        response = self.client.post(url, data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["title"], "New Dashboard")

        # Verify dashboard was created
        self.assertTrue(PublishedDashboard.objects.filter(uuid="new-uuid-2").exists())

    def test_publish_dashboard_duplicate(self):
        """Test publishing a dashboard that already exists."""
        self.client.force_authenticate(user=self.user)

        url = reverse("dashboards:publish_dashboard")
        data = {"uuid": "test-uuid-1"}  # Already exists
        response = self.client.post(url, data)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("already published", response.data["error"])

    @patch("dashboards.views.SupersetClientManager.generate_guest_token")
    def test_get_embed_token(self, mock_generate_token):
        """Test getting embed token for a dashboard."""
        mock_generate_token.return_value = {
            "token": "test_guest_token",
            "expires_at": datetime.now() + timedelta(minutes=5),
            "dashboard_id": "test-uuid-1",
        }

        self.client.force_authenticate(user=self.user)

        url = reverse("dashboards:embed_token", kwargs={"uuid": "test-uuid-1"})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["token"], "test_guest_token")

    def test_get_embed_token_not_found(self):
        """Test getting embed token for non-existent dashboard."""
        self.client.force_authenticate(user=self.user)

        url = reverse("dashboards:embed_token", kwargs={"uuid": "non-existent"})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_publish_dashboard_requires_authentication(self):
        """Test that publishing requires authentication."""
        url = reverse("dashboards:publish_dashboard")
        data = {"uuid": "test-uuid"}
        response = self.client.post(url, data)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_get_embed_token_requires_authentication(self):
        """Test that getting embed token requires authentication."""
        url = reverse("dashboards:embed_token", kwargs={"uuid": "test-uuid-1"})
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class SupersetClientManagerTests(TestCase):
    """Tests for SupersetClientManager."""

    def setUp(self):
        """Set up test data."""
        self.superset_config = SupersetConfiguration.objects.create(
            name="Test Superset",
            superset_url="http://localhost:8088",
            superset_username="admin",
            superset_password="admin",
            is_active=True,
        )

    @patch("dashboards.superset_client.SupersetClient")
    def test_get_client(self, mock_client_class):
        """Test getting Superset client."""
        from dashboards.superset_client import SupersetClientManager

        mock_client = Mock()
        mock_client_class.return_value = mock_client

        client = SupersetClientManager.get_client()

        self.assertEqual(client, mock_client)
        mock_client_class.assert_called_once_with(
            base_url="http://localhost:8088",
            username="admin",
            password="admin",
        )

    def test_get_client_no_config(self):
        """Test getting client when no configuration exists."""
        SupersetConfiguration.objects.all().delete()

        from dashboards.superset_client import SupersetClientManager

        with self.assertRaises(Exception) as context:
            SupersetClientManager.get_client()

        self.assertIn("No active Superset configuration found", str(context.exception))
