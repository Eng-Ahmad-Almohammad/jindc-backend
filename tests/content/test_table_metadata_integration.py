"""Integration tests for table metadata API (admin CRUD + public read)."""

import json

import pytest
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse
from rest_framework import status

from content.models import ContentNode, TableMetadata, TableMetadataRelatedConcept
from workflow.models import Workflow, WorkflowExecutionStatusChoices, WorkflowInstance


def _unwrap_api_response(response):
    """Parse middleware-wrapped JSON (`success` + `data` / `error`)."""
    body = json.loads(response.content.decode())
    if 200 <= response.status_code < 300:
        assert body.get("success") is True, body
        return body["data"]
    assert body.get("success") is False, body
    return body["error"]


def _minimal_payload(folder_id: str) -> dict:
    return {
        "table_name_ar": "جدول تجريبي",
        "table_name_en": "Sample table",
        "table_properties_ar": "خصائص",
        "table_properties_en": "Properties",
        "data_source_type_ar": "نوع المصدر",
        "data_source_type_en": "Source type",
        "subject_name_ar": "موضوع",
        "subject_name_en": "Subject",
        "folder": folder_id,
        "related_concepts": [
            {
                "term_ar": "مصطلح",
                "definition_ar": "تعريف",
                "term_en": "Term",
                "definition_en": "Definition",
                "sort_order": 0,
            },
        ],
    }


def _publish_content_node(node: ContentNode) -> None:
    """Attach a completed workflow instance so the node is treated as published."""
    wf = Workflow.objects.create(
        name_en="Content WF",
        name_ar="سير",
        active=True,
    )
    ct = ContentType.objects.get_for_model(ContentNode)
    WorkflowInstance.objects.create(
        content_type=ct,
        object_id=str(node.id),
        workflow=wf,
        workflow_version=1,
        status=WorkflowExecutionStatusChoices.COMPLETED,
    )


@pytest.mark.django_db
class TestTableMetadataAdminAPI:
    """Tests for /api/v1/content/admin/table-metadata/."""

    @pytest.fixture(autouse=True)
    def _disable_permissions(self, settings):
        """Allow admin API without real permission rows (matches other content tests)."""
        settings.ENABLE_PERMISSIONS = False

    def test_create_list_retrieve_update_delete(self, api_client, folder):
        create_url = reverse("admin-table-metadata-list-create")
        payload = _minimal_payload(str(folder.id))
        response = api_client.post(create_url, payload, format="json")
        assert response.status_code == status.HTTP_201_CREATED
        created = _unwrap_api_response(response)
        tm_id = created["id"]
        assert created["table_name_en"] == "Sample table"
        assert created["folder"] == str(folder.id)
        assert len(created["related_concepts"]) == 1

        list_resp = api_client.get(create_url)
        assert list_resp.status_code == status.HTTP_200_OK
        assert len(_unwrap_api_response(list_resp)) >= 1

        detail_url = reverse(
            "admin-table-metadata-detail",
            kwargs={"pk": tm_id},
        )
        get_resp = api_client.get(detail_url)
        assert get_resp.status_code == status.HTTP_200_OK
        assert _unwrap_api_response(get_resp)["subject_name_en"] == "Subject"

        patch_resp = api_client.patch(
            detail_url,
            {"subject_name_en": "Updated subject"},
            format="json",
        )
        assert patch_resp.status_code == status.HTTP_200_OK
        assert _unwrap_api_response(patch_resp)["subject_name_en"] == "Updated subject"

        del_resp = api_client.delete(detail_url)
        assert del_resp.status_code == status.HTTP_204_NO_CONTENT
        assert not TableMetadata.objects.filter(pk=tm_id).exists()

    def test_create_rejects_non_folder_id(self, api_client, section):
        create_url = reverse("admin-table-metadata-list-create")
        payload = _minimal_payload(str(section.id))
        response = api_client.post(create_url, payload, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        err = _unwrap_api_response(response)
        assert "folder" in json.dumps(err)

    def test_create_second_metadata_for_same_folder_fails(
        self,
        api_client,
        folder,
    ):
        create_url = reverse("admin-table-metadata-list-create")
        api_client.post(create_url, _minimal_payload(str(folder.id)), format="json")
        r2 = api_client.post(
            create_url, _minimal_payload(str(folder.id)), format="json"
        )
        assert r2.status_code == status.HTTP_400_BAD_REQUEST
        assert "folder" in json.dumps(_unwrap_api_response(r2))

    def test_update_replaces_related_concepts(self, api_client, folder):
        create_url = reverse("admin-table-metadata-list-create")
        payload = _minimal_payload(str(folder.id))
        r = api_client.post(create_url, payload, format="json")
        tm_id = _unwrap_api_response(r)["id"]
        detail_url = reverse("admin-table-metadata-detail", kwargs={"pk": tm_id})
        api_client.patch(
            detail_url,
            {"related_concepts": []},
            format="json",
        )
        assert (
            TableMetadataRelatedConcept.objects.filter(table_metadata_id=tm_id).count()
            == 0
        )


@pytest.mark.django_db
class TestTableMetadataPublicAPI:
    """Tests for /api/v1/content/table-metadata/ (published folders only)."""

    def test_public_list_empty_without_published_folder(self, api_client, folder):
        url = reverse("table-metadata-list")
        response = api_client.get(url)
        assert response.status_code == status.HTTP_200_OK
        assert _unwrap_api_response(response) == []

    def test_public_list_and_retrieve_with_published_folder(self, api_client, folder):
        tm = TableMetadata.objects.create(
            folder=folder,
            table_name_ar="ع",
            table_name_en="T",
            table_properties_ar="a",
            table_properties_en="b",
            data_source_type_ar="c",
            data_source_type_en="d",
            subject_name_ar="س",
            subject_name_en="S",
        )
        TableMetadataRelatedConcept.objects.create(
            table_metadata=tm,
            term_en="x",
            definition_en="y",
            sort_order=0,
        )
        _publish_content_node(folder)

        list_url = reverse("table-metadata-list")
        r = api_client.get(list_url)
        assert r.status_code == status.HTTP_200_OK
        items = _unwrap_api_response(r)
        assert len(items) == 1
        assert items[0]["id"] == str(tm.id)

        detail_url = reverse("table-metadata-detail", kwargs={"pk": tm.id})
        dr = api_client.get(detail_url)
        assert dr.status_code == status.HTTP_200_OK
        detail = _unwrap_api_response(dr)
        assert detail["table_name_en"] == "T"
        assert len(detail["related_concepts"]) == 1

    def test_public_retrieve_404_when_folder_not_published(self, api_client, folder):
        tm = TableMetadata.objects.create(
            folder=folder,
            table_name_ar="ع",
            table_name_en="T",
            table_properties_ar="a",
            table_properties_en="b",
            data_source_type_ar="c",
            data_source_type_en="d",
            subject_name_ar="س",
            subject_name_en="S",
        )

        detail_url = reverse("table-metadata-detail", kwargs={"pk": tm.id})
        r = api_client.get(detail_url)
        assert r.status_code == status.HTTP_404_NOT_FOUND

    def test_public_filter_by_folder(self, api_client, folder):
        _publish_content_node(folder)
        TableMetadata.objects.create(
            folder=folder,
            table_name_ar="ع",
            table_name_en="T",
            table_properties_ar="a",
            table_properties_en="b",
            data_source_type_ar="c",
            data_source_type_en="d",
            subject_name_ar="س",
            subject_name_en="S",
        )

        url = reverse("table-metadata-list")
        r = api_client.get(url, {"folder": str(folder.id)})
        assert r.status_code == status.HTTP_200_OK
        assert len(_unwrap_api_response(r)) == 1
