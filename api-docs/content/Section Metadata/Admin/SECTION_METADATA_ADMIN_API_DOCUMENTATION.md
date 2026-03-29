# Section Metadata Admin API Documentation

This document describes the admin Section Metadata endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/content/` (exact base path may vary based on your Django URL configuration).

## Response Format

All API responses are wrapped by middleware in the following format:

**Success Response (2xx status codes):**

```json
{
  "success": true,
  "data": { ... }
}
```

**Error Response (4xx/5xx status codes):**

```json
{
  "success": false,
  "error": {
    "type": "validation_error" | "client_error" | "server_error",
    "errors": [
      {
        "attr": "field_name",
        "code": "error_code",
        "detail": "Error message"
      }
    ]
  }
}
```

The error format follows DRF Standardized Errors handler structure.

---

## Authentication Overview

This API uses **JWT (JSON Web Tokens)** for authentication. All endpoints require:

- **Access Token**: Short-lived token (1 hour) used for API requests
- **Access Context**: Must be `EMPLOYEE` context
- **Permissions**: 
  - `content.contentnode.read_contentnode` for GET requests
  - `content.contentnode.write_contentnode` for POST/PUT/PATCH requests

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Section Metadata Admin Endpoints

### 1. List Section Metadata

**GET** `/admin/sections/<section_id>/metadata/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.read_contentnode` with `EMPLOYEE` access context

List metadata for a specific section. Returns an array (typically one item since metadata is OneToOne with section).

**Path Parameters:**

- `section_id` (String, required)
  - Section ID (ULID format)
  - Must be a valid section ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "id": "01JDQKSECMETA00000001",
      "node": "01JDQKSECTION0000000001",
      "section_role": "standard",
      "icon": "trending-up",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    }
  ]
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the metadata
- `node`: String (ULID) - Section ID this metadata belongs to (read-only)
- `section_role`: String - `standard` (default) or `ministry_planning_indicators`; at most **one** metadata row system-wide may use `ministry_planning_indicators`
- `icon`: String - Lucide icon name (e.g., "trending-up", "home", "settings")
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

**Empty Response (200 OK):**

If the section has no metadata, an empty array is returned:

```json
{
  "success": true,
  "data": []
}
```

**Error Responses:**

#### 404 Not Found - Section does not exist:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "not_found",
        "detail": "Not found."
      }
    ]
  }
}
```

---

### 2. Create Section Metadata

**POST** `/admin/sections/<section_id>/metadata/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.write_contentnode` with `EMPLOYEE` access context

Create metadata for a specific section. Each section can have only one metadata record (OneToOne relationship).

**Path Parameters:**

- `section_id` (String, required)
  - Section ID (ULID format)
  - Must be a valid section ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Request Body:**

```json
{
  "section_role": "standard",
  "icon": "trending-up"
}
```

**Field Descriptions:**

- `section_role` (String, optional on create)
  - Defaults to `standard` if omitted
  - Set to `ministry_planning_indicators` only for the designated Ministry Planning Indicators section
  - Error codes:
    - `invalid`: "Only one Ministry Planning Indicators section is allowed in the system." (when another section already has this role)

- `icon` (String, required)
  - Lucide icon name
  - Must be a valid Lucide icon name
  - Validation rules:
    - Required (cannot be empty or null)
    - Must contain only lowercase letters, numbers, hyphens, and underscores
    - Maximum length: 100 characters
    - Whitespace is automatically stripped
  - Error codes:
    - `required`: "Icon name is required."
    - `invalid`: "Icon name must contain only lowercase letters, numbers, hyphens, and underscores."
    - `max_length`: "Icon name must be 100 characters or less."

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKSECMETA00000001",
    "node": "01JDQKSECTION0000000001",
    "section_role": "standard",
    "icon": "trending-up",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Responses:**

#### 400 Bad Request - Validation Error:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "icon",
        "code": "required",
        "detail": "Icon name is required."
      }
    ]
  }
}
```

#### 400 Bad Request - Metadata already exists:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "node",
        "code": "invalid",
        "detail": "Metadata already exists for this section."
      }
    ]
  }
}
```

#### 400 Bad Request - Second Ministry Planning Indicators section:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "section_role",
        "code": "invalid",
        "detail": "Only one Ministry Planning Indicators section is allowed in the system."
      }
    ]
  }
}
```

#### 404 Not Found - Section does not exist:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "not_found",
        "detail": "Not found."
      }
    ]
  }
}
```

---

### 3. Retrieve Section Metadata

**GET** `/admin/sections/<section_id>/metadata/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.read_contentnode` with `EMPLOYEE` access context

Retrieve a specific section metadata record by its ID.

**Path Parameters:**

- `section_id` (String, required) - Parent section ID
- `id` (String, required)
  - Metadata ID (ULID format)
  - Must be a valid metadata ID that belongs to the specified section
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKSECMETA00000001",
    "node": "01JDQKSECTION0000000001",
    "section_role": "standard",
    "icon": "trending-up",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Responses:**

#### 404 Not Found - Metadata does not exist:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "not_found",
        "detail": "Not found."
      }
    ]
  }
}
```

---

### 4. Update Section Metadata

**PUT** `/admin/sections/<section_id>/metadata/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.write_contentnode` with `EMPLOYEE` access context

Update a section metadata record. This is a full update (all fields must be provided).

**Path Parameters:**

- `section_id` (String, required) - Parent section ID
- `id` (String, required) - Metadata ID

**Request Body:**

```json
{
  "section_role": "standard",
  "icon": "home"
}
```

**Field Descriptions:**

Same as create endpoint.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKSECMETA00000001",
    "node": "01JDQKSECTION0000000001",
    "section_role": "standard",
    "icon": "home",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Responses:**

Same as create endpoint.

---

### 5. Partial Update Section Metadata

**PATCH** `/admin/sections/<section_id>/metadata/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.write_contentnode` with `EMPLOYEE` access context

Partially update a section metadata record. Only provided fields will be updated.

**Path Parameters:**

- `section_id` (String, required) - Parent section ID
- `id` (String, required) - Metadata ID

**Request Body:**

```json
{
  "section_role": "standard",
  "icon": "settings"
}
```

**Field Descriptions:**

Same as create endpoint. All fields are optional for partial update.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKSECMETA00000001",
    "node": "01JDQKSECTION0000000001",
    "section_role": "standard",
    "icon": "settings",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Responses:**

Same as create endpoint.

---

### 6. Delete Section Metadata

**DELETE** `/admin/sections/<section_id>/metadata/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.write_contentnode` with `EMPLOYEE` access context

**Note:** Deletion of metadata is **not allowed**. This endpoint returns `405 Method Not Allowed`.

To remove metadata values, update the fields to null/empty values instead.

**Response (405 Method Not Allowed):**

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "method_not_allowed",
        "detail": "Deletion of metadata is not allowed. Update fields to null/empty instead."
      }
    ]
  }
}
```

---

## Example Use Cases

### 1. List Section Metadata

```javascript
const sectionId = "01JDQKSECTION0000000001";
fetch(`/api/v1/content/admin/sections/${sectionId}/metadata/`, {
  method: "GET",
  headers: {
    Authorization: `Bearer ${accessToken}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Section metadata:", data.data);
      // Returns array (typically one item)
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Create Section Metadata

```javascript
const sectionId = "01JDQKSECTION0000000001";
fetch(`/api/v1/content/admin/sections/${sectionId}/metadata/`, {
  method: "POST",
  headers: {
    Authorization: `Bearer ${accessToken}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    icon: "trending-up",
    section_role: "standard",
  }),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Created metadata:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Retrieve Section Metadata

```javascript
const sectionId = "01JDQKSECTION0000000001";
const metadataId = "01JDQKSECMETA00000001";
fetch(
  `/api/v1/content/admin/sections/${sectionId}/metadata/${metadataId}/`,
  {
    method: "GET",
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
  },
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Metadata:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Update Section Metadata (Full Update)

```javascript
const sectionId = "01JDQKSECTION0000000001";
const metadataId = "01JDQKSECMETA00000001";
fetch(
  `/api/v1/content/admin/sections/${sectionId}/metadata/${metadataId}/`,
  {
    method: "PUT",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      icon: "home",
      section_role: "standard",
    }),
  },
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Updated metadata:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Partial Update Section Metadata

```javascript
const sectionId = "01JDQKSECTION0000000001";
const metadataId = "01JDQKSECMETA00000001";
fetch(
  `/api/v1/content/admin/sections/${sectionId}/metadata/${metadataId}/`,
  {
    method: "PATCH",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      icon: "settings",
      section_role: "standard",
    }),
  },
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Partially updated metadata:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Notes

1. **OneToOne Relationship**: Each section can have only one metadata record. Attempting to create a second metadata record for the same section will result in a validation error.

2. **Deletion Not Allowed**: Metadata records cannot be deleted. To remove metadata values, update the fields to null/empty values instead.

3. **Icon Validation**: 
   - Icon names must follow Lucide icon naming conventions
   - Only lowercase letters, numbers, hyphens, and underscores are allowed
   - Maximum length is 100 characters
   - Whitespace is automatically stripped

4. **Section Validation**: 
   - Metadata can only be created for nodes with `type="section"`
   - The section must exist before creating metadata

5. **Section role (MPI)**:
   - Only one metadata record in the database may have `section_role=ministry_planning_indicators`
   - Enforced in the database and in serializer validation
   - Assign this role on the canonical MPI section after creating metadata (or include it on create)

6. **Read-Only Fields**: 
   - `id`: Auto-generated ULID
   - `node`: Set automatically from path parameter
   - `created_at`: Set automatically on creation
   - `updated_at`: Updated automatically on modification

7. **Authentication**: All endpoints require JWT authentication with `EMPLOYEE` access context.

8. **Permissions**: 
   - GET requests require `content.contentnode.read_contentnode` permission
   - POST/PUT/PATCH requests require `content.contentnode.write_contentnode` permission

9. All datetime fields are in ISO 8601 format (UTC)

10. Metadata IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)

11. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`

12. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error

13. **List Endpoint Behavior**: The list endpoint returns an array, but since metadata is OneToOne with sections, it typically contains zero or one item.
