# Folder API Documentation

This document describes the folder-related endpoints and their validation rules. It mirrors the structure of `TOPIC_API_DOCUMENTATION.md` so the frontend can apply consistent validation logic.

---

## Base URL

All endpoints reside under the content API namespace:

```
/api/v1/content/
```

Folders are always nested beneath sections, which are themselves nested beneath topics:

```
/topics/{topic_id}/sections/{section_id}/folders/
```

---

## Folder Endpoints

### 1. List Folders within a Section

**GET** `/topics/{topic_id}/sections/{section_id}/folders/`

**Path Parameters**

- `topic_id` (string/ULID/UUID) – ID of the parent topic.
- `section_id` (string/ULID/UUID) – ID of the section that owns the folders.

**Query Parameters:** none.

**Response (200 OK):**

```json
[
  {
    "id": "01J0FOLDER123456789",
    "type": "folder",
    "name_en": "Datasets Folder",
    "name_ar": "مجلد البيانات",
    "description_en": "Optional English description",
    "description_ar": "وصف اختياري بالعربية",
    "parent": "01J0SECTION123456789",
    "children_count": 0,
    "kpi_count": 0,
    "has_metadata": false,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
]
```

**Field Descriptions**

- `id`: Folder identifier (read-only).
- `type`: Always `"folder"` (read-only).
- `name_en`: Folder name (English).
- `name_ar`: Folder name (Arabic).
- `description_en`: Optional English description.
- `description_ar`: Optional Arabic description.
- `parent`: Section ID this folder belongs to. In list and create responses, this is just the ID. In detail/retrieve responses, this is a full parent object with metadata.
- `children_count`: Number of direct child nodes (folders do not have children, so typically 0).
- `kpi_count`: Number of KPIs linked to the folder (always 0 for folders).
- `has_metadata`: Always false (folders do not have metadata records).
- `created_at`, `updated_at`: ISO-8601 timestamps.

**Error Responses**

- **401 Unauthorized** – Missing/invalid authentication.
- **403 Forbidden** – Authenticated but lacking permission to view the section.
- **404 Not Found** – Topic or section does not exist.
- **429 Too Many Requests** – Reserved for future rate limiting.

---

### 2. Create Folder

**POST** `/topics/{topic_id}/sections/{section_id}/folders/`

Creates a folder beneath the specified section.

**Request Body:**

```json
{
  "name_en": "Datasets Folder",
  "name_ar": "مجلد البيانات",
  "description_en": "Optional English description",
  "description_ar": "وصف اختياري بالعربية",
  "metadata": {
    "custom_key": "custom_value"
  }
}
```

**Validation Rules**

#### Required Fields

- `name_en` (string, max 255)
  - Must be provided and non-empty.
  - Must be unique among folders (case-sensitive).
- `name_ar` (string, max 255)
  - Must be provided and non-empty.
  - Must be unique among folders (case-sensitive).

#### Optional Fields

- `description_en`, `description_ar` (string) – Optional text; may be null or empty.
- `metadata` (JSON object) – Optional; defaults to `{}`; no schema validation.

#### Forbidden Fields

- `type`, `parent`, `id`, `created_at`, `updated_at`
  - Read-only system fields; MUST NOT be supplied.

#### Business Rules

1. **Parent Enforcement** – The folder’s parent is determined by the `section_id` in the URL. Attempts to override `parent` in the body will be rejected.
2. **Location Enforcement** – Folders can only be created under sections. If the provided `section_id` is not a section node, validation fails:
   ```json
   { "parent": ["Folders can only belong to sections."] }
   ```

**Response (201 Created):**

```json
{
  "id": "01J0FOLDER123456789",
  "type": "folder",
  "name_en": "Datasets Folder",
  "name_ar": "مجلد البيانات",
  "description_en": "Optional English description",
  "description_ar": "وصف اختياري بالعربية",
  "parent": "01J0SECTION123456789",
  "metadata": {
    "custom_key": "custom_value"
  },
  "children_count": 0,
  "kpi_count": 0,
  "has_metadata": false,
  "created_at": "2024-01-01T00:00:00Z",
  "updated_at": "2024-01-01T00:00:00Z"
}
```

**Note:** In list and create responses, `parent` is just the parent section ID. In detail/retrieve responses, `parent` is a full parent object with metadata (see Retrieve Folder section below).

**Error Responses**

- **400 Bad Request** – Validation errors (missing names, duplicates, invalid parent, etc.).
- **401 Unauthorized**
- **403 Forbidden**
- **404 Not Found** – Topic or section does not exist.
- **429 Too Many Requests** – Reserved for future throttling.

---

### 3. Retrieve Folder

**GET** `/topics/{topic_id}/sections/{section_id}/folders/{id}/`

**Response (200 OK):**

```json
{
  "id": "01J0FOLDER123456789",
  "type": "folder",
  "name_en": "Datasets Folder",
  "name_ar": "مجلد البيانات",
  "description_en": "Optional English description",
  "description_ar": "وصف اختياري بالعربية",
  "parent": {
    "id": "01J0SECTION123456789",
    "type": "section",
    "name_en": "GDP Statistics",
    "name_ar": "إحصائيات الناتج المحلي",
    "description_en": "Gross Domestic Product statistics",
    "description_ar": "إحصائيات الناتج المحلي الإجمالي",
    "topic_metadata": null,
    "section_metadata": {
      "id": "01J0SECTIONMETA123",
      "icon": "chart-line"
    },
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  },
  "metadata": {
    "custom_key": "custom_value"
  },
  "children_count": 0,
  "folder_count": 0,
  "dataset_count": 5,
  "topic_metadata": null,
  "children_hierarchy": {
    "datasets": [...],
    "dashboards": [...]
  },
  "created_at": "2024-01-01T00:00:00Z",
  "updated_at": "2024-01-01T00:00:00Z"
}
```

**Additional Fields in Detail Response:**

- `parent`: Full parent object (section) with metadata (read-only)
  - `id`: Parent section ID
  - `type`: Always `"section"` for folder parents
  - `name_en`, `name_ar`: Parent section names
  - `description_en`, `description_ar`: Parent section descriptions
  - `topic_metadata`: Always `null` for section parents
  - `section_metadata`: Section metadata object with `id` and `icon` (null if parent has no metadata)
  - `created_at`, `updated_at`: Parent section timestamps
- `folder_count`: Always `0` for folders (read-only)
- `dataset_count`: Number of datasets in this folder (read-only)
- `topic_metadata`: Always `null` for folders (read-only)
- `children_hierarchy`: Object containing `datasets` and `dashboards` arrays (read-only)

**Error Responses**

- **401 Unauthorized**
- **403 Forbidden**
- **404 Not Found** – Folder, section, or topic missing, or folder not under the specified section.
- **429 Too Many Requests**

---

### 4. Update Folder (Full)

**PUT** `/topics/{topic_id}/sections/{section_id}/folders/{id}/`

Replaces the folder resource. All required fields must be included.

**Request Body:** Same shape as Create.

**Validation:** Same rules as Create, plus type immutability (cannot change `type`).

**Response (200 OK):** Same as Retrieve.

**Error Responses:** 400 / 401 / 403 / 404 / 429.

---

### 5. Partial Update Folder

**PATCH** `/topics/{topic_id}/sections/{section_id}/folders/{id}/`

Updates only the provided fields.

**Request Body Example:**

```json
{
  "description_en": "Revised description"
}
```

**Validation**

- Only supplied fields are validated.
- Required fields may be omitted if unchanged.
- `name_en` / `name_ar` must still be unique when updated.

**Response (200 OK):** Same as Retrieve.

**Error Responses:** 400 / 401 / 403 / 404 / 429.

---

### 6. Delete Folder

**DELETE** `/topics/{topic_id}/sections/{section_id}/folders/{id}/`

**Response (204 No Content)** – Empty body.

**Error Responses**

- **401 Unauthorized**
- **403 Forbidden**
- **404 Not Found** – Folder or section not found.
- **429 Too Many Requests**

> **Note:** Deleting a folder cascades to remove any datasets associated with it.

---

## Validation Reference

| Field            | Required  | Type     | Notes                                                         |
| ---------------- | --------- | -------- | ------------------------------------------------------------- |
| `name_en`        | Yes       | string   | ≤ 255 chars; unique among folders; no leading/trailing blank. |
| `name_ar`        | Yes       | string   | ≤ 255 chars; unique among folders.                            |
| `description_en` | No        | string   | Optional; may be null or empty.                               |
| `description_ar` | No        | string   | Optional; may be null or empty.                               |
| `metadata`       | No        | object   | Optional JSON payload; defaults to `{}`.                      |
| `parent`         | Read-only | string   | Set automatically from section.                               |
| `type`           | Read-only | string   | Always `"folder"`.                                            |
| `children_count` | Read-only | integer  | Always 0.                                                     |
| `kpi_count`      | Read-only | integer  | Always 0.                                                     |
| `has_metadata`   | Read-only | boolean  | Always false.                                                 |
| `created_at`     | Read-only | datetime | ISO-8601 timestamp.                                           |
| `updated_at`     | Read-only | datetime | ISO-8601 timestamp.                                           |

---

## Common Error Response Format

Validation failures follow the DRF structure:

```json
{
  "field_name": ["Error message"]
}
```

Examples:

- Missing English name:
  ```json
  { "name_en": ["This field is required."] }
  ```
- Duplicate Arabic name:
  ```json
  { "name_ar": ["A folder with this Arabic name already exists."] }
  ```
- Folder already exists under section:
  ```json
  { "parent": ["Folders can only belong to sections."] }
  ```

Authentication/permission errors use standard DRF responses:

- **401 Unauthorized**
  ```json
  { "detail": "Authentication credentials were not provided." }
  ```
- **403 Forbidden**
  ```json
  { "detail": "You do not have permission to perform this action." }
  ```
- **404 Not Found**
  ```json
  { "detail": "Not found." }
  ```
- **429 Too Many Requests** (future)
  ```json
  { "detail": "Request was throttled. Expected available in 1 second." }
  ```

---

## Integration Checklist

- [ ] Always include authenticated requests; handle 401/403 gracefully.
- [ ] Confirm the section exists before creating a folder (fetch section details).
- [ ] Validate `name_en` / `name_ar` lengths and uniqueness before submission.
- [ ] Ensure `metadata` is valid JSON if provided.
- [ ] Do not send `type`, `parent`, or other read-only fields in payloads.
- [ ] After creating/updating/deleting, refresh folder lists to reflect changes.
- [ ] Handle 404 responses (missing topic/section/folder) by redirecting or showing error state.
- [ ] Prepare for potential 429 responses by implementing retry/backoff strategies.

---

## Testing Scenarios

- Create a folder with minimal fields (`name_en`, `name_ar`) and verify success.
- Create a folder with metadata payload; confirm structure is preserved.
- Attempt to create duplicate folder names (English and Arabic).
- Attempt to create a folder under an invalid section ID and expect `404`.
- Update folder descriptions using PATCH.
- Delete a folder and confirm datasets underneath are removed (if applicable).
- Exercise unauthorized/forbidden flows to ensure correct error handling.
- Simulate rapid successive requests to prepare for future throttling responses.

---
