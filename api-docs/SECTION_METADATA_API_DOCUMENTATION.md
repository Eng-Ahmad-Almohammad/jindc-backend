# Section Metadata API Documentation

This document describes all section metadata endpoints, validation rules, and expected responses. Reference it when implementing frontend validation, writing automated tests, or preparing QA scenarios.

---

## Base URL

All endpoints are served under the content API namespace, typically:

```
/api/v1/content/
```

Section metadata routes are nested beneath topics and sections:

```
/topics/{topic_id}/sections/{section_id}/metadata/
```

---

## Overview

- Each section (`ContentNode` with `type="section"`) can have at most one metadata record.
- Metadata stores localized methodology descriptions and an optional downloadable file (PDF/CSV/Excel).
- Deletion is disabled; update metadata fields to clear or replace values.
- All responses use JSON and follow Django REST Framework (DRF) conventions for errors.

---

## Section Metadata Endpoints

### 1. List Section Metadata

**GET** `/topics/{topic_id}/sections/{section_id}/metadata/`

**Path Parameters**

- `topic_id` (string/ULID/UUID) – ID of the topic that owns the section.
- `section_id` (string/ULID/UUID) – ID of the section whose metadata you want to read.

**Query Parameters:** none.

**Successful Response (200 OK):**

```json
[
  {
    "id": 12,
    "node": "01J0SECTION123456789",
    "methodology_en": "Overview of the methodology in English.",
    "methodology_ar": "نظرة عامة على المنهجية بالعربية.",
    "metadata_file": "/media/sections/metadata/methodology--e1b2c3.xlsx",
    "created_at": "2024-01-15T09:30:00Z",
    "updated_at": "2024-02-01T14:05:00Z"
  }
]
```

**When No Metadata Exists (200 OK):**

```json
[]
```

**Possible Errors**

- **401 Unauthorized** – Missing or invalid authentication credentials.
- **403 Forbidden** – Authenticated, but lacking permission to view the section.
- **404 Not Found** – Topic or section does not exist, or section is not under the topic.
- **429 Too Many Requests** – Rate limit exceeded (reserved for future throttling).

---

### 2. Create Section Metadata

**POST** `/topics/{topic_id}/sections/{section_id}/metadata/`

Creates metadata for the given section. Since each section may only have one record, this endpoint should only be called when no metadata exists.

**Request Body** (multipart/form-data recommended):

```
methodology_en: "Detailed methodology in English" (optional, text)
methodology_ar: "تفاصيل المنهجية بالعربية" (optional, text)
metadata_file: [File] (optional, PDF/CSV/XLSX/XLS, ≤ 50 MB)
```

**Validation Rules**

- `methodology_en`
  - Optional text.
  - Accepts empty string or null.
- `methodology_ar`
  - Optional text.
  - Accepts empty string or null.
- `metadata_file`
  - Optional file.
  - Allowed extensions: `.pdf`, `.csv`, `.xlsx`, `.xls`.
  - Allowed MIME types validated server-side (application/pdf, text/csv, application/vnd.ms-excel, application/vnd.openxmlformats-officedocument.spreadsheetml.sheet, etc.).
  - Maximum size: 50 MB (52,428,800 bytes).
  - Validation errors return an array, e.g. `["Invalid file type. Allowed types: PDF, CSV, XLSX, XLS"]`.
- `node`, `id`, `created_at`, `updated_at`
  - Read-only; MUST NOT be provided.

**Business Rules**

1. **Section Enforcement** – Metadata may only be created for section nodes. If the supplied `section_id` does not belong to a section, validation fails.
2. **Uniqueness** – Attempting to create metadata when one already exists produces:
   ```json
   { "node": ["Metadata already exists for this section."] }
   ```

**Successful Response (201 Created):**

```json
{
  "id": 12,
  "node": "01J0SECTION123456789",
  "methodology_en": "Detailed methodology in English",
  "methodology_ar": "تفاصيل المنهجية بالعربية",
  "metadata_file": "/media/sections/metadata/methodology--e1b2c3.xlsx",
  "created_at": "2024-01-15T09:30:00Z",
  "updated_at": "2024-01-15T09:30:00Z"
}
```

**Error Responses**

- **400 Bad Request** – Validation failure (invalid file, duplicate metadata, node is not a section, etc.).
- **401 Unauthorized** – Authentication required.
- **403 Forbidden** – Authenticated but lacks permission to modify the section.
- **404 Not Found** – Topic or section not found.
- **429 Too Many Requests** – Rate limit exceeded (future use).

---

### 3. Retrieve Section Metadata

**GET** `/topics/{topic_id}/sections/{section_id}/metadata/{id}/`

Fetch a specific metadata record by ID.

**Response (200 OK):** Same structure as Create response.

**Error Responses**

- **401 Unauthorized**
- **403 Forbidden**
- **404 Not Found** – Metadata, section, or topic missing; or mismatch between section and topic.
- **429 Too Many Requests** – Reserved for throttling.

---

### 4. Update Section Metadata (Full)

**PUT** `/topics/{topic_id}/sections/{section_id}/metadata/{id}/`

Replaces the entire metadata record. All fields should be included (even if unchanged).

**Request Body (multipart/form-data):**

```
methodology_en: "Updated methodology" (optional, send even if unchanged)
methodology_ar: "المنهجية المحدثة" (optional, send even if unchanged)
metadata_file: [File] (optional; omit to keep existing file; send empty value to clear)
```

**Validation Rules:** Same as Create. If you want to remove the file, send an empty string; the backend will clear the field.

**Response (200 OK):** Same structure as Retrieve.

**Error Responses**

- **400 Bad Request** – Validation failure.
- **401 Unauthorized**
- **403 Forbidden**
- **404 Not Found**
- **429 Too Many Requests**

---

### 5. Partial Update Section Metadata

**PATCH** `/topics/{topic_id}/sections/{section_id}/metadata/{id}/`

Updates only the provided fields.

**Request Body (multipart/form-data or JSON):**

```
methodology_en: "Shorter methodology summary" (optional)
metadata_file: [File] (optional; omit to keep, empty string to remove)
```

**Validation Rules**

- Only supplied fields are validated.
- File validations mirror Create.
- Setting `metadata_file` to an empty string removes the existing file reference.

**Response (200 OK):** Same structure as Retrieve.

**Error Responses**

- **400 Bad Request** – Validation failure.
- **401 Unauthorized**
- **403 Forbidden**
- **404 Not Found**
- **429 Too Many Requests**

---

### 6. Delete Section Metadata

**DELETE** `/topics/{topic_id}/sections/{section_id}/metadata/{id}/`

Deletion is intentionally disabled.

**Response (405 Method Not Allowed):**

```json
{
  "detail": "Deletion of metadata is not allowed. Update fields to null/empty instead."
}
```

**Error Responses**

- **401 Unauthorized**
- **403 Forbidden**
- **404 Not Found**
- **429 Too Many Requests**

---

## Validation Reference

| Field            | Required  | Type     | Notes                                                |
| ---------------- | --------- | -------- | ---------------------------------------------------- |
| `methodology_en` | No        | text     | Optional English description (may be null or empty). |
| `methodology_ar` | No        | text     | Optional Arabic description (may be null or empty).  |
| `metadata_file`  | No        | file     | Optional file; PDF, CSV, XLSX, XLS; ≤ 50 MB.         |
| `node`           | Read-only | string   | Set automatically; must not be sent in requests.     |
| `id`             | Read-only | integer  | Auto-generated.                                      |
| `created_at`     | Read-only | datetime | ISO-8601 timestamp.                                  |
| `updated_at`     | Read-only | datetime | ISO-8601 timestamp.                                  |

**File Validation**

- Size: ≤ 50 MB (52,428,800 bytes).
- Extensions: `.pdf`, `.csv`, `.xlsx`, `.xls`.
- MIME Types: validated via `validate_file_by_size_and_mime_type`.
- Validation errors are returned as arrays inside the field key.

**Business Rules Recap**

1. Section metadata can only exist for nodes with `type="section"`.
2. Each section can have at most one metadata record.
3. Metadata cannot be deleted; use PATCH/PUT to clear fields instead.

---

## Error Response Examples

### 400 Bad Request (Invalid File Type)

```json
{
  "metadata_file": ["Invalid file type. Allowed types: PDF, CSV, XLSX, XLS"]
}
```

### 400 Bad Request (Metadata Already Exists)

```json
{
  "node": ["Metadata already exists for this section."]
}
```

### 401 Unauthorized

```json
{
  "detail": "Authentication credentials were not provided."
}
```

### 403 Forbidden

```json
{
  "detail": "You do not have permission to perform this action."
}
```

### 404 Not Found

```json
{
  "detail": "Not found."
}
```

### 429 Too Many Requests

```json
{
  "detail": "Request was throttled. Expected available in 1 second."
}
```

---

## Integration Checklist

- [ ] Always provide authenticated requests; handle 401 errors by redirecting to login.
- [ ] Ensure the selected section belongs to the specified topic before calling these endpoints.
- [ ] Check for existing metadata (`GET /metadata/`) before attempting to create a new record.
- [ ] Use `multipart/form-data` for POST/PUT/PATCH when sending files.
- [ ] Validate file size and extension client-side to provide early feedback.
- [ ] Provide a UI action to clear the optional file (send empty string).
- [ ] Handle 405 responses gracefully (e.g., disable delete buttons).
- [ ] Implement retry/backoff strategies if 429 responses are later enabled.
- [ ] Log and surface validation messages returned by the API to end users.

---

## Testing Scenarios

- Create metadata with valid PDF, CSV, XLSX, and XLS uploads.
- Attempt to create duplicate metadata and confirm the uniqueness error.
- Update methodology text without a file.
- Replace the metadata file with a new one.
- Remove the metadata file by sending an empty value.
- Ensure unauthorized/forbidden users receive 401/403 responses.
- Validate that DELETE requests return 405.
- Test rate-limiting by simulating multiple rapid requests (prepare for future throttling).

---
