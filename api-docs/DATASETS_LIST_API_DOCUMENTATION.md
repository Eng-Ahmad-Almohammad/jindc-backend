# List Datasets API Documentation

This document describes the endpoint responsible for listing locally published Superset datasets. It follows the same style as the publish documentation and includes query parameters, filtering, pagination, and expected responses.

---

## Base URL

All routes are mounted under the Superset integration namespace:

```
/api/v1/superset/
```

---

## Endpoint Overview

### List Datasets

**GET** `/datasets/`

Returns a paginated list of `Dataset` records. Supports limit/offset pagination and filtering by published flag.

#### Query Parameters

| Param          | Type | Required | Default | Description                                   |
| -------------- | ---- | -------- | ------- | --------------------------------------------- |
| `limit`        | int  | No       | 10      | Max number of items to return.                |
| `offset`       | int  | No       | 0       | Number of items to skip (for pagination).     |
| `is_published` | bool | No       | —       | Filter by publish status (`true` or `false`). |

Examples:

- `GET /datasets/?limit=10&offset=0`
- `GET /datasets/?is_published=true`

---

## Response

### 200 OK (Paginated)

```json
{
  "count": 123,
  "next": "https://example.com/api/v1/superset/datasets/?limit=10&offset=10",
  "previous": null,
  "results": [
    {
      "id": 42,
      "superset_dataset_id": "123",
      "name_en": "Employment by Sector",
      "name_ar": "التوظيف حسب القطاع",
      "is_published": true,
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
      "created_at": "2025-11-10T11:35:21.742Z",
      "updated_at": "2025-11-10T11:35:21.742Z"
    }
  ]
}
```

### Field Reference (per result)

| Field                 | Type   | Description                                                            |
| --------------------- | ------ | ---------------------------------------------------------------------- |
| `id`                  | int    | Local dataset identifier.                                              |
| `superset_dataset_id` | string | Superset dataset ID.                                                   |
| `name_en`             | string | English name.                                                          |
| `name_ar`             | string | Arabic name.                                                           |
| `is_published`        | bool   | Publish status.                                                        |
| `node`                | string | Folder node ULID the dataset is attached to.                           |
| `node_hierarchy`      | object | Breadcrumb-style structure for folder → section → topic (see example). |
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

- Use `limit`/`offset` for server-side pagination in list views.
- Apply `is_published` filter to show only visible/published datasets where needed.
- The `node_hierarchy` object provides ready-to-render breadcrumbs for folder/section/topic.
- For dataset creation/publishing, use `POST /datasets/` (see Publish Dataset documentation).
