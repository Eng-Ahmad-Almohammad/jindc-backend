# Update Dataset API Documentation

This document describes the endpoint responsible for editing a locally stored Superset dataset.
It follows the same structure as the other Superset integration API docs and includes expected status codes.

---

## Base URL

All routes are mounted under the Superset integration namespace:

```
/api/v1/superset/
```

---

## Endpoint Overview

### Update Dataset

**PUT** `/datasets/<id>/`

Updates a `Dataset` record by its local identifier. This operation modifies only the local representation (name(s), publish flag, selected columns, folder linkage). It does not modify the underlying dataset in Apache Superset.

#### Path Parameters

| Param | Type | Required | Description                     |
| ----- | ---- | -------- | ------------------------------- |
| `id`  | int  | Yes      | Local dataset primary key (PK). |

#### Request Body (JSON)

At least one updatable field should be provided:

```json
{
  "node": "01J0FOLDER123456789",
  "name_en": "Updated English Name",
  "name_ar": "اسم محدث بالعربية",
  "is_published": true,
  "selected_columns": ["country", "year", "value", "source"]
}
```

#### Field Reference (updatable)

| Field              | Type    | Required | Description                                                                 |
| ------------------ | ------- | -------- | --------------------------------------------------------------------------- |
| `node`             | string  | No       | Folder ID (`ContentNode` with `type="folder"`). Must be a valid folder.     |
| `name_en`          | string  | No       | English display name.                                                       |
| `name_ar`          | string  | No       | Arabic display name.                                                        |
| `is_published`     | bool    | No       | Publish status.                                                             |
| `selected_columns` | string[]| No       | Updated list of selected column names.                                      |

Fields not intended to change here (e.g., `superset_dataset_id`, timestamps) are ignored if provided.

---

## Responses

### 200 OK

Returned when the dataset is successfully updated.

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
  "name_en": "Updated English Name",
  "name_ar": "اسم محدث بالعربية",
  "is_published": true,
  "selected_columns": ["country", "year", "value", "source"],
  "created_at": "2025-11-10T11:35:21.742Z",
  "updated_at": "2025-11-16T10:15:02.001Z"
}
```

### 400 Bad Request

Returned when validation fails. Examples:

```json
{ "node": ["Datasets can only be linked to folders."] }
```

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

- Only local attributes are updated; Superset datasets are not changed by this endpoint.
- Ensure the target `node` is a valid folder if you choose to move the dataset.
- After a successful update, refresh the dataset list or detail view to reflect changes.*** End Patch```}ี้ย ***!

