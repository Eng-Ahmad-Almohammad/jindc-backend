# Section Admin Retrieve, Update & Delete API Documentation

This document describes the admin Section retrieve, update, and delete endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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
  - `content.contentnode.write_contentnode` for PUT/PATCH requests
  - `content.contentnode.write_contentnode` for DELETE requests

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Section Admin Endpoints

### 1. Retrieve Section

**GET** `/admin/sections/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.read_contentnode` with `EMPLOYEE` access context

Retrieve a specific section by its ID.

**Path Parameters:**

- `id` (String, required)
  - Section ID (ULID format)
  - Must be a valid section ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKSECTION0000000001",
    "type": "section",
    "name_en": "Population Growth",
    "name_ar": "نمو السكان",
    "description_en": "Population growth statistics",
    "description_ar": "إحصائيات نمو السكان",
    "parent": {
      "id": "01JDQKTOPIC00000000001",
      "type": "topic",
      "name_en": "Demographics",
      "name_ar": "التركيبة السكانية"
    },
    "metadata": {},
    "children_count": 3,
    "folder_count": 3,
    "dataset_count": 0,
    "section_metadata": {
      "id": "01JDQKSECMETA00000001",
      "icon": "trending-up",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    "children_hierarchy": [
      {
        "id": "01JDQKFOLDER0000000001",
        "name_en": "Annual Reports",
        "name_ar": "التقارير السنوية",
        "datasets": [],
        "dashboards": []
      }
    ],
    "status": "draft",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the section
- `type`: String - Content node type, always `"section"`
- `name_en`: String - Section name in English
- `name_ar`: String - Section name in Arabic
- `description_en`: String (nullable) - Section description in English
- `description_ar`: String (nullable) - Section description in Arabic
- `parent`: Object - Parent topic information
  - `id`: String (ULID) - Topic ID
  - `type`: String - Always `"topic"`
  - `name_en`: String - Topic name in English
  - `name_ar`: String - Topic name in Arabic
- `metadata`: Object - JSON object for additional metadata
- `children_count`: Integer - Number of direct child folders
- `folder_count`: Integer - Number of folders (same as `children_count`)
- `dataset_count`: Integer - Number of datasets (always 0 for sections, datasets are under folders)
- `section_metadata`: Object (nullable) - Section metadata object if exists
- `children_hierarchy`: Array (nullable) - Nested structure of folders, datasets, and dashboards
- `status`: String - Section workflow status:
  - `"draft"` when Section has no workflow instance or was returned to submitter
  - `"submitted"` when waiting for claim
  - `"active"` / `"paused"` during review
  - `"completed"` when published
  - `"cancelled"` when rejected
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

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

### 2. Update Section

**PUT** `/admin/sections/<id>/` (Full Update)

**PATCH** `/admin/sections/<id>/` (Partial Update)

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.write_contentnode` with `EMPLOYEE` access context

Update a specific section. PUT requires all fields, PATCH allows partial updates.

**Workflow rule:** Section cannot be updated while workflow status is `submitted`, `active`, or `paused`. If the section is published (status=`completed`), updating will create a new version.

**Path Parameters:**

- `id` (String, required)
  - Section ID (ULID format)
  - Must be a valid section ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Request Body:**

#### PUT (Full Update) - All fields required:

```json
{
  "name_en": "Updated Population Growth",
  "name_ar": "نمو السكان المحدث",
  "description_en": "Updated population growth statistics",
  "description_ar": "إحصائيات نمو السكان المحدثة",
  "parent": "01JDQKTOPIC00000000001",
  "metadata": {
    "custom_field": "value"
  }
}
```

#### PATCH (Partial Update) - Only include fields to update:

```json
{
  "name_en": "Updated Population Growth",
  "description_en": "Updated population growth statistics"
}
```

**Validation Rules:**

#### Required Fields (PUT only):

- `name_en` (String)
  - Required for PUT, optional for PATCH
  - Maximum length: 255 characters
  - Must be unique among all sections (case-sensitive)
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."
    - Custom validation: "A section with this English name already exists."

- `name_ar` (String)
  - Required for PUT, optional for PATCH
  - Maximum length: 255 characters
  - Must be unique among all sections (case-sensitive)
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."
    - Custom validation: "A section with this Arabic name already exists."

- `parent` (String)
  - Required for PUT, optional for PATCH
  - Must be a valid topic ID (ULID format)
  - The parent must exist and have `type="topic"`
  - Error codes:
    - `required`: "This field is required."
    - `does_not_exist`: "Invalid pk \"<id>\" - object does not exist."
    - `invalid_parent`: "Sections must have a topic parent."

#### Optional Fields:

- `description_en` (String)
  - Optional
  - Maximum length: 1000 characters
  - Error codes:
    - `max_length`: "Ensure this field has no more than 1000 characters."

- `description_ar` (String)
  - Optional
  - Maximum length: 1000 characters
  - Error codes:
    - `max_length`: "Ensure this field has no more than 1000 characters."

- `metadata` (Object)
  - Optional
  - JSON object for additional metadata
  - Error codes: None (free-form JSON)

#### Read-Only Fields (Cannot be updated):

- `id` - Section identifier
- `type` - Always `"section"` (cannot be changed)
- `created_at` - Creation timestamp
- `updated_at` - Last update timestamp (automatically updated)
- `status` - Workflow status (read-only)

#### Business Rules:

1. **Name Uniqueness** (if `name_en` or `name_ar` is provided):
   - English and Arabic names must be unique among all sections
   - Uniqueness is checked separately for each language
   - Current section is excluded from uniqueness check

2. **Parent Constraint**:
   - Sections must have a topic parent
   - The parent must exist and have `type="topic"`
   - If parent is not a topic, validation error is raised

3. **Type Immutability**:
   - Type cannot be changed after creation
   - Always remains `"section"`

4. **Partial Update (PATCH)**:
   - Only provided fields are updated
   - Omitted fields remain unchanged
   - Parent can be omitted in PATCH (keeps current parent)

5. **Full Update (PUT)**:
   - All fields must be provided
   - Missing fields will cause validation errors

6. **Workflow Status Restrictions**:
   - Cannot update if workflow status is `submitted`, `active`, or `paused`
   - Error code: `workflow_active`
   - Error message: "Cannot update content node while it is in workflow review. Withdraw or cancel the workflow first."

7. **Versioning for Published Sections**:
   - If section is published (status=`completed`), updating creates a new version
   - Previous version is archived
   - New version starts workflow from beginning
   - Response returns the new version

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKSECTION0000000001",
    "type": "section",
    "name_en": "Updated Population Growth",
    "name_ar": "نمو السكان المحدث",
    "description_en": "Updated population growth statistics",
    "description_ar": "إحصائيات نمو السكان المحدثة",
    "parent": {
      "id": "01JDQKTOPIC00000000001",
      "type": "topic",
      "name_en": "Demographics",
      "name_ar": "التركيبة السكانية"
    },
    "metadata": {
      "custom_field": "value"
    },
    "children_count": 3,
    "folder_count": 3,
    "dataset_count": 0,
    "section_metadata": {
      "id": "01JDQKSECMETA00000001",
      "icon": "trending-up",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    "children_hierarchy": [],
    "status": "draft",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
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
        "attr": "name_en",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

#### 400 Bad Request - Workflow Active:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "detail",
        "code": "workflow_active",
        "detail": "Cannot update content node while it is in workflow review. Withdraw or cancel the workflow first."
      }
    ]
  }
}
```

#### 400 Bad Request - Invalid Parent:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "parent",
        "code": "invalid_parent",
        "detail": "Sections must have a topic parent."
      }
    ]
  }
}
```

---

### 3. Delete Section

**DELETE** `/admin/sections/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.write_contentnode` with `EMPLOYEE` access context

Delete a specific section. This will also delete all associated folders, datasets, and metadata (cascade delete).

**Workflow rule:** Section cannot be deleted while workflow status is `submitted`, `active`, or `paused`.

**Path Parameters:**

- `id` (String, required)
  - Section ID (ULID format)
  - Must be a valid section ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (204 No Content):**

No response body is returned on successful deletion.

**Error Responses:**

#### 400 Bad Request - Workflow Active:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "detail",
        "code": "workflow_active",
        "detail": "Cannot delete content node while it is in workflow review. Withdraw or cancel the workflow first."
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

#### 403 Forbidden - Not owner or missing permission:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "permission_denied",
        "detail": "You do not have permission to perform this action."
      }
    ]
  }
}
```

---

## Example Use Cases

### 1. Retrieve Section

```javascript
const sectionId = "01JDQKSECTION0000000001";
fetch(`/api/v1/content/admin/sections/${sectionId}/`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Section:", data.data);
      console.log("Parent topic:", data.data.parent);
      console.log("Folders:", data.data.children_hierarchy);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Update Section (Full Update)

```javascript
const sectionId = "01JDQKSECTION0000000001";
const sectionData = {
  name_en: "Updated Population Growth",
  name_ar: "نمو السكان المحدث",
  description_en: "Updated population growth statistics",
  description_ar: "إحصائيات نمو السكان المحدثة",
  parent: "01JDQKTOPIC00000000001",
  metadata: {
    custom_field: "value",
  },
};

fetch(`/api/v1/content/admin/sections/${sectionId}/`, {
  method: "PUT",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(sectionData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Section updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Partial Update Section

```javascript
const sectionId = "01JDQKSECTION0000000001";
const sectionData = {
  name_en: "Updated Population Growth",
  description_en: "Updated population growth statistics",
};

fetch(`/api/v1/content/admin/sections/${sectionId}/`, {
  method: "PATCH",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(sectionData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Section partially updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Delete Section

```javascript
const sectionId = "01JDQKSECTION0000000001";
fetch(`/api/v1/content/admin/sections/${sectionId}/`, {
  method: "DELETE",
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => {
    if (response.status === 204) {
      console.log("Section deleted successfully");
    } else {
      return response.json();
    }
  })
  .then((data) => {
    if (data && !data.success) {
      console.error("Error:", data.error);
    }
  });
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Section IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. The endpoint requires `EMPLOYEE` access context
4. Permissions required:
   - `content.contentnode.read_contentnode` for GET requests
   - `content.contentnode.write_contentnode` for PUT/PATCH/DELETE requests
5. **Parent Constraint**: Sections must have a topic parent. The parent cannot be changed to a non-topic node.
6. **Workflow Status Restrictions**:
   - Cannot update/delete if workflow status is `submitted`, `active`, or `paused`
   - Error code: `workflow_active`
7. **Versioning for Published Sections**:
   - Updating a published section creates a new version
   - Previous version is archived
   - New version starts workflow from beginning
8. **Cascade Delete**: Deleting a section also deletes all associated folders, datasets, and metadata
9. **Ownership**: Update/delete operations require ownership (checked via `IsOwnerOrReadOnly` permission)
10. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
11. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
12. The `created_by` field is automatically set to the authenticated user but is not returned in the response
