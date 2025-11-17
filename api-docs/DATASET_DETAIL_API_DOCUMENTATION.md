# Dataset Detail API Documentation

This document describes the endpoint responsible for retrieving a single locally published Superset dataset by its identifier. It follows the same style as the list documentation and includes path parameters, response structure, and expected error codes.

---

## Base URL

All routes are mounted under the Superset integration namespace:

```
/api/v1/superset/
```

---

## Endpoint Overview

### Get Dataset Detail

**GET** `/datasets/<id>/`

Returns a single `Dataset` record with complete details including the node hierarchy breadcrumb.

#### Path Parameters

| Param | Type | Required | Description                     |
| ----- | ---- | -------- | ------------------------------- |
| `id`  | int  | Yes      | Local dataset primary key (PK). |

Example:

- `GET /datasets/42/`

---

## Response

### 200 OK

```json
{
  "id": 42,
  "node": "01J0FOLDER123456789",
  "node_hierarchy": {
    "id": "01J0FOLDER123456789",
    "type": "folder",
    "title_en": "Employment Datasets",
    "title_ar": "مجلد بيانات التوظيف",
    "parent": {
      "id": "01J0SECTION987654321",
      "type": "section",
      "title_en": "Labor Market",
      "title_ar": "سوق العمل",
      "parent": {
        "id": "01J0TOPIC111222333",
        "type": "topic",
        "title_en": "Economy",
        "title_ar": "الاقتصاد",
        "parent": null
      }
    }
  },
  "superset_dataset_id": "123",
  "name_en": "Employment by Sector",
  "name_ar": "التوظيف حسب القطاع",
  "is_published": true,
  "selected_columns": ["country", "year", "value", "sector"],
  "created_at": "2025-11-10T11:35:21.742Z",
  "updated_at": "2025-11-10T11:35:21.742Z"
}
```

### Field Reference

| Field                 | Type   | Description                                                            |
| --------------------- | ------ | ---------------------------------------------------------------------- |
| `id`                  | int    | Local dataset identifier.                                              |
| `node`                | string | Folder node ULID the dataset is attached to.                           |
| `node_hierarchy`      | object | Breadcrumb-style structure for folder → section → topic (see example). |
| `superset_dataset_id` | string | Superset dataset ID.                                                   |
| `name_en`             | string | English name.                                                          |
| `name_ar`             | string | Arabic name.                                                           |
| `is_published`        | bool   | Publish status.                                                        |
| `selected_columns`    | array  | List of column names selected for this dataset.                        |
| `created_at`          | string | ISO timestamp.                                                         |
| `updated_at`          | string | ISO timestamp.                                                         |

---

## Errors

### 401 Unauthorized _(future permission enforcement)_

```json
{ "detail": "Authentication credentials were not provided." }
```

### 403 Forbidden _(future permission enforcement)_

```json
{ "detail": "You do not have permission to perform this action." }
```

### 404 Not Found

Returned when the dataset with the specified `id` does not exist.

```json
{ "detail": "Not found." }
```

### 429 Too Many Requests _(reserved for throttling)_

```json
{ "detail": "Request was throttled. Expected available in 1 second." }
```

### 500 Internal Server Error

Unexpected server error:

```json
{ "detail": "Internal Server Error" }
```

---

## Integration Notes

- Use this endpoint to fetch complete dataset details for edit forms or detail views.
- The `node_hierarchy` object provides ready-to-render breadcrumbs for folder/section/topic navigation.
- The `selected_columns` array shows which columns are currently configured for this dataset.
- For updating dataset details, use `PUT /datasets/<id>/` (see Update Dataset documentation).
