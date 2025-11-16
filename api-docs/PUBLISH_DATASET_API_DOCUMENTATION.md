# Publish Dataset API Documentation

This document describes the endpoint responsible for publishing Superset datasets into the local system. It follows the same style as the section documentation guides and includes expected status codes, validation rules, and integration guidance.

---

## Base URL

All routes are mounted under the Superset integration namespace:

```
/api/v1/superset/
```

---

## Endpoint Overview

### Publish Dataset

**POST** `/datasets/publish/`

Creates a `Dataset` record based on metadata fetched from Superset. The endpoint validates the incoming payload, retrieves Superset details, and persists the dataset if it is not already published.

#### Request Body (JSON)

```json
{
  "superset_id": 123,
  "node": "01J0FOLDER123456789",
  "name_en": "Custom English Name",
  "name_ar": "اسم مخصص بالعربية",
  "selected_columns": ["country", "year", "value"]
}
```

#### Field Reference

| Field              | Type   | Required | Description                                                                             |
| ------------------ | ------ | -------- | --------------------------------------------------------------------------------------- |
| `superset_id`      | int    | Yes      | Superset dataset ID to publish. Must exist remotely.                                    |
| `node`             | string | Yes      | Folder ID (`ContentNode` with `type="folder"`) under which the dataset will be created. |
| `name_en`          | string | Yes      | English display name.                                                                   |
| `name_ar`          | string | Yes      | Arabic display name.                                                                    |
| `selected_columns` | array  | Yes      | List of column names to mark as selected. Must contain at least one entry.              |

> The serializer ensures `node` points to a folder (using `PrimaryKeyRelatedField` with `ContentNode.objects.filter(type="folder")`). Any violation triggers a 400 error with validation details.

---

## Responses

### 201 Created

Returned when the dataset is successfully published.

```json
{
  "id": 42,
  "node": "01J0FOLDER123456789",
  "node_name_en": "Employment Datasets",
  "node_name_ar": "مجلد بيانات التوظيف",
  "superset_dataset_id": "123",
  "name_en": "Custom English Name",
  "name_ar": "اسم مخصص بالعربية",
  "is_published": true,
  "selected_columns": ["country", "year", "value"],
  "created_at": "2025-11-10T11:35:21.742Z",
  "updated_at": "2025-11-10T11:35:21.742Z"
}
```

### 400 Bad Request

Returned when validation fails. Examples:

```json
{ "superset_id": ["Dataset already published"] }
```

```json
{ "node": ["Invalid pk \"01INVALID\" - object does not exist."] }
```

```json
{ "superset_id": ["Dataset not found in Superset"] }
```

### 401 Unauthorized _(future permission enforcement)_

If authentication becomes mandatory, unauthenticated requests should return:

```json
{ "detail": "Authentication credentials were not provided." }
```

### 403 Forbidden _(future permission enforcement)_

When the user lacks publishing permissions:

```json
{ "detail": "You do not have permission to perform this action." }
```

### 404 Not Found

If the target folder (`node`) is missing or the Superset dataset cannot be retrieved:

```json
{ "error": "Failed to fetch dataset details: Dataset 123 not found" }
```

### 429 Too Many Requests _(reserved for throttling)_

If throttling is added later:

```json
{ "detail": "Request was throttled. Expected available in 1 second." }
```

### 500 Internal Server Error

Unexpected errors from Superset or internal logic:

```json
{ "error": "Failed to fetch dataset details: <exception message>" }
```

---

## Request Flow

1. **Validate Payload** – Uses `PublishDatasetSerializer`. It performs:
   - `superset_id` existence check via Superset API.
   - Folder validation (`node` must be a folder).
   - Duplicate prevention (`Dataset.objects.filter(superset_dataset_id=superset_id)`).
2. **Fetch Superset Metadata** – Retrieves Superset dataset details; optional names default from Superset.
3. **Create Dataset** – Persists record with `is_published=True` and `selected_columns`.
4. **Respond** – Serializes the dataset using `DatasetDetailSerializer`.

---

## Integration Checklist

- [ ] Always authenticate requests once permissions are enabled (prepare for 401/403).
- [ ] Ensure `node` corresponds to a valid folder ID; pre-select from folder listings where possible.
- [ ] Validate `superset_id` client-side (numeric) and handle Superset “not found” errors gracefully.
- [ ] Collect required English/Arabic names from users (no empty values allowed).
- [ ] Enforce at least one selected column before submission.
- [ ] On success, refresh the local dataset list so the new entry appears immediately.
- [ ] Surface validation errors to users verbatim when practical.
- [ ] Implement retry/backoff strategies for transient 500 errors (Superset outages).
- [ ] Consider rate limiting/analytics to detect repeated Superset failures.

---

## Testing Scenarios

- Publish with custom English/Arabic names and column selections.
- Publish without custom names (falls back to Superset table name).
- Attempt to publish the same `superset_id` twice (expect 400 duplicate error).
- Publish with an invalid folder ID (expect 400/404).
- Simulate Superset downtime (mock 500 error to confirm error handling).
- Test unauthorized and forbidden responses once authentication is enforced.
- Stress test by submitting multiple publishes rapidly (prepare for 429 handling).

---
