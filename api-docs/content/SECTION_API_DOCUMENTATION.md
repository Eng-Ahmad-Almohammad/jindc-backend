# Section API Documentation

This document describes all section-related endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/content/` (exact base path may vary based on your Django URL configuration).

---

## Overview

Sections live under topics and inherit most of their behaviour from `ContentNode`. Key facts:

- Every section must belong to a topic (no standalone sections)
- Section names are unique across **all** sections (not just within a topic)
- Section metadata is optional and stored separately via the Section Metadata endpoints
- Sections can have folders (and folders can contain datasets)

Use the nested routes under `/topics/{topic_id}/sections/` to manage sections.

---

## Section Endpoints

### 1. List Sections for a Topic

**GET** `/topics/{topic_id}/sections/`

**Path Parameters:**

- `topic_id`: String (required) – ULID/UUID of the topic that owns the sections

**Query Parameters:** None

**Response (200 OK):**

```json
[
  {
    "id": "01HX7ABCD1234XYZ7890",
    "type": "section",
    "name_en": "Population Statistics",
    "name_ar": "إحصاءات السكان",
    "description_en": "Summary of population KPIs",
    "description_ar": "ملخص مؤشرات السكان",
    "parent": "01HX7ABCD0000TOPIC001",
    "children_count": 3,
    "kpi_count": 12,
    "has_metadata": true,
    "created_at": "2024-01-15T09:30:00Z",
    "updated_at": "2024-02-01T14:05:00Z"
  }
]
```

**Field Descriptions:**

- `id`: String (read-only, ULID/UUID assigned by backend)
- `type`: Always `"section"` (read-only)
- `name_en`: Section name in English
- `name_ar`: Section name in Arabic
- `description_en`: Optional English description (nullable, may be empty)
- `description_ar`: Optional Arabic description (nullable, may be empty)
- `parent`: Topic ID this section belongs to (read-only). In list views, this is just the ID. In detail views (retrieve), this is a full parent object with metadata.
- `children_count`: Number of immediate child nodes (folders) under this section (read-only)
- `kpi_count`: Number of KPIs linked to this section (read-only)
- `has_metadata`: Boolean indicating if Section Metadata exists (read-only)
- `created_at`, `updated_at`: ISO8601 timestamps (read-only)

**Error Responses:**

- **404 Not Found** – Topic does not exist or section path invalid

---

### 2. Create Section

**POST** `/topics/{topic_id}/sections/`

**Path Parameters:**

- `topic_id`: String (required) – Topic ULID/UUID

**Request Body (JSON or multipart/form-data):**

```json
{
  "name_en": "Population Statistics",
  "name_ar": "إحصاءات السكان",
  "description_en": "Summary of population KPIs",
  "description_ar": "ملخص مؤشرات السكان",
  "metadata": {
    "priority": 1,
    "color": "#F1C40F"
  }
}
```

> `parent` is derived from the URL and must **not** be sent in the payload. The backend automatically sets `parent` to the topic referenced in the route.

**Validation Rules:**

#### Required Fields

- `name_en` (String, max 255):
  - Must be provided and non-empty (after trimming)
  - Must be unique among all sections (case-sensitive)
- `name_ar` (String, max 255):
  - Must be provided and non-empty
  - Must be unique among all sections (case-sensitive)

#### Optional Fields

- `description_en` (String): Optional, unlimited length, nullable/empty allowed
- `description_ar` (String): Optional, unlimited length, nullable/empty allowed
- `metadata` (JSON object): Optional; must be valid JSON if provided. Stored as-is; there is no schema validation.

#### Forbidden Fields

- `id`, `type`, `created_at`, `updated_at`: read-only
- `parent`: managed by the backend; sending it will trigger validation errors

#### Business Rules

1. **Parent Enforcement**: Sections must belong to a topic. If a client submits a `parent` referencing anything other than a topic, the request fails with `"Sections can only belong to topics."`
2. **Name Uniqueness**: `name_en` and `name_ar` must be unique across _all_ sections, not just within the same topic.
3. **Type Locking**: The serializer enforces the section type. Clients cannot override `type`.

**Response (201 Created):**

```json
{
  "id": "01HX7SECTION123456789",
  "type": "section",
  "name_en": "Population Statistics",
  "name_ar": "إحصاءات السكان",
  "description_en": "Summary of population KPIs",
  "description_ar": "ملخص مؤشرات السكان",
  "parent": "01HX7ABCD0000TOPIC001",
  "metadata": {
    "priority": 1,
    "color": "#F1C40F"
  },
  "children_count": 0,
  "kpi_count": 0,
  "has_metadata": false,
  "created_at": "2024-01-15T09:30:00Z",
  "updated_at": "2024-01-15T09:30:00Z"
}
```

**Error Responses:**

- **400 Bad Request** – Missing/invalid fields, duplicate names, or attempting to provide `parent`
- **404 Not Found** – Topic does not exist

---

### 3. Retrieve Section

**GET** `/topics/{topic_id}/sections/{id}/`

**Path Parameters:**

- `topic_id`: Topic ULID/UUID
- `id`: Section ULID/UUID

**Response (200 OK):**

```json
{
  "id": "01HX7SECTION123456789",
  "type": "section",
  "name_en": "Population Statistics",
  "name_ar": "إحصاءات السكان",
  "description_en": "Summary of population KPIs",
  "description_ar": "ملخص مؤشرات السكان",
  "parent": {
    "id": "01HX7ABCD0000TOPIC001",
    "type": "topic",
    "name_en": "Economy",
    "name_ar": "الاقتصاد",
    "description_en": "Economic indicators and statistics",
    "description_ar": "مؤشرات وإحصائيات اقتصادية",
    "topic_metadata": {
      "id": "01HX7METADATA123456",
      "icon": "trending-up"
    },
    "section_metadata": null,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  },
  "metadata": {
    "priority": 1,
    "color": "#F1C40F"
  },
  "children_count": 3,
  "kpi_count": 12,
  "folder_count": 3,
  "dataset_count": 0,
  "topic_metadata": null,
  "children_hierarchy": [...],
  "created_at": "2024-01-15T09:30:00Z",
  "updated_at": "2024-02-01T14:05:00Z"
}
```

**Additional Fields in Detail Response:**

- `parent`: Full parent object (topic) with metadata (read-only)
  - `id`: Parent topic ID
  - `type`: Always `"topic"` for section parents
  - `name_en`, `name_ar`: Parent topic names
  - `description_en`, `description_ar`: Parent topic descriptions
  - `topic_metadata`: Topic metadata object with `id` and `icon` (null if parent is not a topic)
  - `section_metadata`: Always `null` for topic parents
  - `created_at`, `updated_at`: Parent topic timestamps
- `folder_count`: Number of child folders beneath this section (read-only)
- `dataset_count`: Always `0` for sections (only folders can have datasets)
- `topic_metadata`: Always `null` for sections (read-only)
- `children_hierarchy`: Nested structure of children (folders, datasets, dashboards) (read-only)

**Error Responses:**

- **404 Not Found** – Section or topic not found

---

### 4. Update Section (Full)

**PUT** `/topics/{topic_id}/sections/{id}/`

**Path Parameters:**

- `topic_id`: Topic ULID/UUID
- `id`: Section ULID/UUID

**Request Body:** Same fields as Create. All required fields must be present (even if unchanged).

**Validation Notes:**

- Names must remain unique across sections
- `type` cannot change (attempting to change type raises `"Cannot change the type of an existing content node."`)
- `parent` cannot be reassigned (any provided value is rejected)

**Response (200 OK):** Same structure as Retrieve.

**Error Responses:**

- **400 Bad Request** – Validation errors
- **404 Not Found** – Section or topic not found

---

### 5. Partial Update Section

**PATCH** `/topics/{topic_id}/sections/{id}/`

**Path Parameters:**

- `topic_id`: Topic ULID/UUID
- `id`: Section ULID/UUID

**Request Body:** Only include fields to update.

```json
{
  "description_en": "Updated narrative for population data"
}
```

**Validation Notes:**

- Provided fields follow the same rules as Create
- Omitted fields remain unchanged
- Attempting to change `type` or `parent` is rejected

**Response (200 OK):** Same structure as Retrieve.

**Error Responses:**

- **400 Bad Request** – Validation errors
- **404 Not Found** – Section or topic not found

---

### 6. Delete Section

**DELETE** `/topics/{topic_id}/sections/{id}/`

**Path Parameters:**

- `topic_id`: Topic ULID/UUID
- `id`: Section ULID/UUID

**Response (204 No Content)** – Empty body

**Error Responses:**

- **404 Not Found** – Section or topic not found

**Warning:** Deleting a section removes all nested folders, datasets, and metadata via cascading deletes. Confirm with users before invoking this endpoint.

---

## Section Metadata Endpoints

Section metadata is optional and stored separately from the core section record. One metadata instance is allowed per section.

### Base Pattern

`/topics/{topic_id}/sections/{section_id}/metadata/`

### 1. List Section Metadata

**GET** `/topics/{topic_id}/sections/{section_id}/metadata/`

**Response (200 OK):**

```json
[
  {
    "id": 5,
    "node": "01HX7SECTION123456789",
    "methodology_en": "Data collected from national census",
    "methodology_ar": "تم جمع البيانات من التعداد الوطني",
    "metadata_file": "/media/sections/metadata/methodology--a1b2c3d4-e5f6-7890-abcd-ef1234567890.pdf",
    "created_at": "2024-01-20T12:00:00Z",
    "updated_at": "2024-01-22T08:10:00Z"
  }
]
```

**When no metadata exists:** returns `[]` with status 200.

**Field Notes:**

- `node`: ID of the section (read-only)
- `metadata_file`: URL of the uploaded file. Filenames are stored as `original_name--UUID.ext` (see **Filename Format** below).

### 2. Create Section Metadata

**POST** `/topics/{topic_id}/sections/{section_id}/metadata/`

**Request Body (multipart/form-data):**

```
methodology_en: "Data collected from national census"
methodology_ar: "تم جمع البيانات من التعداد الوطني"
metadata_file: [File] (optional)
```

**Validation Rules:**

- `methodology_en`: Optional text (nullable)
- `methodology_ar`: Optional text (nullable)
- `metadata_file`:
  - Optional
  - Allowed types: PDF, CSV, XLSX, XLS
  - Max size: 50 MB (52,428,800 bytes)
  - MIME types validated server-side
- Only one metadata record per section. Trying to create another returns `{"node": ["Metadata already exists for this section."]}`.

**Business Rules:**

1. The section must exist and belong to the given topic (validated automatically by the viewset).
2. Metadata deletion is disallowed; updates must use PUT/PATCH.

**Response (201 Created):** Same structure as List response.

**Error Responses:**

- **400 Bad Request** – Invalid file type/size or metadata already exists
- **404 Not Found** – Section or topic not found

### 3. Retrieve Section Metadata

**GET** `/topics/{topic_id}/sections/{section_id}/metadata/{id}/`

**Response (200 OK):** Same as Create response.

**Error Responses:**

- **404 Not Found** – Metadata, section, or topic not found

### 4. Update Section Metadata (Full)

**PUT** `/topics/{topic_id}/sections/{section_id}/metadata/{id}/`

**Request Body (multipart/form-data):**

```
methodology_en: "Updated description"
methodology_ar: "وصف محدث"
metadata_file: [File] (optional)
```

**Notes:**

- All fields should be provided when using PUT
- Uploading a new file overwrites the existing one

**Response (200 OK):** Same as Retrieve.

### 5. Partial Update Section Metadata

**PATCH** `/topics/{topic_id}/sections/{section_id}/metadata/{id}/`

**Request Body:** Include only fields to update. Example (JSON or multipart/form-data):

```json
{
  "methodology_en": "Updated methodology summary"
}
```

- Omitted fields remain unchanged
- To remove the file, send `metadata_file` as `null` or an empty string (backend clears the file reference)

**Response (200 OK):** Same as Retrieve.

### 6. Delete Section Metadata

**DELETE** `/topics/{topic_id}/sections/{section_id}/metadata/{id}/`

**Response (405 Method Not Allowed):**

```json
{
  "detail": "Deletion of metadata is not allowed. Update fields to null/empty instead."
}
```

---

## Filename Format for Uploaded Files

When section metadata files are stored, the backend preserves the original filename and appends a UUID using the pattern:

```
{sanitized_original_name}--{uuid}.ext
```

- Original name is sanitized (spaces and hyphens → underscores, non-alphanumeric removed)
- The `--` separator is unique; frontend can split on it to recover the original name
- Example: `"Quality Report 2024.xlsx"` becomes `"Quality_Report_2024--e2f3c4d5-6789-4abc-8123-0fedcba98765.xlsx"`

**Frontend tip:** To display the friendly name:

1. Take the filename (`path.split('/').pop()`)
2. Split on `--`
3. The first part (before `--`) is the sanitized original name; append the extension if needed

---

## Frontend Validation Guide

### Section Create/Update Validation Checklist

Before sending data to the API, ensure:

- `name_en` present, trimmed, length ≤ 255, unique among sections
- `name_ar` present, trimmed, length ≤ 255, unique among sections
- `description_en` and `description_ar` are strings if provided (nullable)
- `metadata` is a valid JSON object if provided
- Do **not** include `parent`, `type`, `id`, or timestamps

### Section Metadata Validation Checklist

- `methodology_en` / `methodology_ar`: strings or null
- `metadata_file` (if provided):
  - Size ≤ 50 MB
  - Extension in `PDF`, `CSV`, `XLSX`, `XLS`
  - MIME type matches (validated server-side)
- Before creating metadata, ensure none exists by calling GET metadata list. If metadata exists, use PUT/PATCH.

### Sample Frontend Validation Helpers

```javascript
function validateSection(section, isUpdate = false) {
  const errors = {};

  if (!isUpdate || section.name_en !== undefined) {
    if (!section.name_en || section.name_en.trim() === "") {
      errors.name_en = "English name is required";
    } else if (section.name_en.length > 255) {
      errors.name_en = "English name must be 255 characters or less";
    }
  }

  if (!isUpdate || section.name_ar !== undefined) {
    if (!section.name_ar || section.name_ar.trim() === "") {
      errors.name_ar = "Arabic name is required";
    } else if (section.name_ar.length > 255) {
      errors.name_ar = "Arabic name must be 255 characters or less";
    }
  }

  if ("parent" in section) {
    errors.parent = "Parent is derived from the URL and must not be sent";
  }

  if ("type" in section) {
    errors.type = "Type is read-only";
  }

  return errors;
}

function validateMetadataFile(file) {
  if (!file) {
    return [];
  }

  const allowedExtensions = ["PDF", "CSV", "XLSX", "XLS"];
  const extension = file.name.split(".").pop().toUpperCase();
  const errors = [];

  if (!allowedExtensions.includes(extension)) {
    errors.push(`Invalid file type. Allowed: ${allowedExtensions.join(", ")}`);
  }

  const maxSizeBytes = 50 * 1024 * 1024;
  if (file.size > maxSizeBytes) {
    errors.push("File size exceeds 50 MB limit");
  }

  return errors;
}

function validateSectionMetadata(payload) {
  const errors = {};
  const fileErrors = validateMetadataFile(payload.metadata_file);
  if (fileErrors.length) {
    errors.metadata_file = fileErrors;
  }
  return errors;
}
```

---

## Common Error Response Format

All validation errors use the DRF standard structure:

```json
{
  "field_name": ["Error message"]
}
```

Examples:

- `{"name_en": ["This field is required."]}`
- `{"node": ["Metadata already exists for this section."]}`

---

## Integration Checklist

- [ ] Use nested routes: `/topics/{topic_id}/sections/` for sections, `/topics/{topic_id}/sections/{section_id}/metadata/` for section metadata
- [ ] For create/update, send JSON or multipart with section fields; never include `parent` or `type`
- [ ] Implement client-side validation mirrors (strings, lengths, uniqueness, file rules)
- [ ] When uploading files, use `multipart/form-data` and show upload progress for large files (50 MB)
- [ ] After creating/updating metadata, use the returned filename to display a friendly name by splitting on `--`
- [ ] Handle 405 responses gracefully when attempting to delete metadata (offer “clear fields” instead)
- [ ] Refresh lists after mutations to reflect `children_count`/`has_metadata`
- [ ] Ensure UI warns users before deleting a section (cascade delete)
- [ ] Add error handling for 404 responses (topic/section not found)

---

## Notes & Reminders

1. Section names must be globally unique per language across sections.
2. `metadata` JSON on the section record is free-form—define a schema on the frontend if required.
3. `has_metadata` helps the UI toggle between “Add metadata” vs “Edit metadata”.
4. When uploading metadata files, the backend sanitizes the filename and appends a UUID; the original name can be recovered by splitting on `--`.
5. Metadata deletion is intentionally disabled—update fields to null instead of removing the record.
6. All timestamps are returned in UTC ISO8601 format.

---
