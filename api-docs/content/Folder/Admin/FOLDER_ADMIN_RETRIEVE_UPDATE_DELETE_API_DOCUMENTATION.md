# Folder Admin Retrieve, Update & Delete API Documentation

This document describes the admin Folder retrieve, update, and delete endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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

## Folder Admin Endpoints

### 1. Retrieve Folder

**GET** `/admin/folders/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.read_contentnode` with `EMPLOYEE` access context

Retrieve a specific folder by its ID.

**Path Parameters:**

- `id` (String, required)
  - Folder ID (ULID format)
  - Must be a valid folder ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKFOLDER0000000001",
    "type": "folder",
    "name_en": "Annual Reports",
    "name_ar": "التقارير السنوية",
    "description_en": "Annual statistical reports",
    "description_ar": "التقارير الإحصائية السنوية",
    "parent": {
      "id": "01JDQKSECTION0000000001",
      "type": "section",
      "name_en": "Population Growth",
      "name_ar": "نمو السكان"
    },
    "metadata": {},
    "children_count": 0,
    "folder_count": 0,
    "dataset_count": 5,
    "children_hierarchy": [],
    "status": "draft",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the folder
- `type`: String - Content node type, always `"folder"`
- `name_en`: String - Folder name in English
- `name_ar`: String - Folder name in Arabic
- `description_en`: String (nullable) - Folder description in English
- `description_ar`: String (nullable) - Folder description in Arabic
- `parent`: Object - Parent section information
  - `id`: String (ULID) - Section ID
  - `type`: String - Always `"section"`
  - `name_en`: String - Section name in English
  - `name_ar`: String - Section name in Arabic
- `metadata`: Object - JSON object for additional metadata
- `children_count`: Integer - Always 0 for folders (datasets are associated, not children)
- `folder_count`: Integer - Always 0 for folders
- `dataset_count`: Integer - Number of datasets associated with this folder
- `children_hierarchy`: Array (nullable) - Always empty for folders (datasets are not in hierarchy)
- `status`: String - Folder workflow status:
  - `"draft"` when Folder has no workflow instance or was returned to submitter
  - `"submitted"` when waiting for claim
  - `"active"` / `"paused"` during review
  - `"completed"` when published
  - `"cancelled"` when rejected
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

**Error Responses:**

#### 404 Not Found - Folder does not exist:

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

### 2. Update Folder

**PUT** `/admin/folders/<id>/` (Full Update)

**PATCH** `/admin/folders/<id>/` (Partial Update)

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.write_contentnode` with `EMPLOYEE` access context

Update a specific folder. PUT requires all fields, PATCH allows partial updates.

**Workflow rule:** Folder cannot be updated while workflow status is `submitted`, `active`, or `paused`. If the folder is published (status=`completed`), updating will create a new version.

**Path Parameters:**

- `id` (String, required)
  - Folder ID (ULID format)
  - Must be a valid folder ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Request Body:**

#### PUT (Full Update) - All fields required:

```json
{
  "name_en": "Updated Annual Reports",
  "name_ar": "التقارير السنوية المحدثة",
  "description_en": "Updated annual statistical reports",
  "description_ar": "التقارير الإحصائية السنوية المحدثة",
  "parent": "01JDQKSECTION0000000001",
  "metadata": {
    "custom_field": "value"
  }
}
```

#### PATCH (Partial Update) - Only include fields to update:

```json
{
  "name_en": "Updated Annual Reports",
  "description_en": "Updated annual statistical reports"
}
```

**Validation Rules:**

#### Required Fields (PUT only):

- `name_en` (String)
  - Required for PUT, optional for PATCH
  - Maximum length: 255 characters
  - Must be unique among all folders (case-sensitive)
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."
    - Custom validation: "A folder with this English name already exists."

- `name_ar` (String)
  - Required for PUT, optional for PATCH
  - Maximum length: 255 characters
  - Must be unique among all folders (case-sensitive)
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."
    - Custom validation: "A folder with this Arabic name already exists."

- `parent` (String)
  - Required for PUT, optional for PATCH
  - Must be a valid section ID (ULID format)
  - The parent must exist and have `type="section"`
  - Error codes:
    - `required`: "This field is required."
    - `does_not_exist`: "Invalid pk \"<id>\" - object does not exist."
    - `invalid_parent`: "Folders must have a section parent."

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

- `id` - Folder identifier
- `type` - Always `"folder"` (cannot be changed)
- `created_at` - Creation timestamp
- `updated_at` - Last update timestamp (automatically updated)
- `status` - Workflow status (read-only)

#### Business Rules:

1. **Name Uniqueness** (if `name_en` or `name_ar` is provided):
   - English and Arabic names must be unique among all folders
   - Uniqueness is checked separately for each language
   - Current folder is excluded from uniqueness check

2. **Parent Constraint**:
   - Folders must have a section parent
   - The parent must exist and have `type="section"`
   - If parent is not a section, validation error is raised

3. **Type Immutability**:
   - Type cannot be changed after creation
   - Always remains `"folder"`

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

7. **Versioning for Published Folders**:
   - If folder is published (status=`completed`), updating creates a new version
   - Previous version is archived
   - New version starts workflow from beginning
   - Response returns the new version

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKFOLDER0000000001",
    "type": "folder",
    "name_en": "Updated Annual Reports",
    "name_ar": "التقارير السنوية المحدثة",
    "description_en": "Updated annual statistical reports",
    "description_ar": "التقارير الإحصائية السنوية المحدثة",
    "parent": {
      "id": "01JDQKSECTION0000000001",
      "type": "section",
      "name_en": "Population Growth",
      "name_ar": "نمو السكان"
    },
    "metadata": {
      "custom_field": "value"
    },
    "children_count": 0,
    "folder_count": 0,
    "dataset_count": 5,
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
        "detail": "Folders must have a section parent."
      }
    ]
  }
}
```

---

### 3. Delete Folder

**DELETE** `/admin/folders/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.write_contentnode` with `EMPLOYEE` access context

Delete a specific folder. This will also delete all associated datasets (cascade delete).

**Workflow rule:** Folder cannot be deleted while workflow status is `submitted`, `active`, or `paused`.

**Path Parameters:**

- `id` (String, required)
  - Folder ID (ULID format)
  - Must be a valid folder ID that exists in the system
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

#### 404 Not Found - Folder does not exist:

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

### 1. Retrieve Folder

```javascript
const folderId = "01JDQKFOLDER0000000001";
fetch(`/api/v1/content/admin/folders/${folderId}/`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Folder:", data.data);
      console.log("Parent section:", data.data.parent);
      console.log("Datasets:", data.data.dataset_count);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Update Folder (Full Update)

```javascript
const folderId = "01JDQKFOLDER0000000001";
const folderData = {
  name_en: "Updated Annual Reports",
  name_ar: "التقارير السنوية المحدثة",
  description_en: "Updated annual statistical reports",
  description_ar: "التقارير الإحصائية السنوية المحدثة",
  parent: "01JDQKSECTION0000000001",
  metadata: {
    custom_field: "value",
  },
};

fetch(`/api/v1/content/admin/folders/${folderId}/`, {
  method: "PUT",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(folderData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Folder updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Partial Update Folder

```javascript
const folderId = "01JDQKFOLDER0000000001";
const folderData = {
  name_en: "Updated Annual Reports",
  description_en: "Updated annual statistical reports",
};

fetch(`/api/v1/content/admin/folders/${folderId}/`, {
  method: "PATCH",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(folderData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Folder partially updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Delete Folder

```javascript
const folderId = "01JDQKFOLDER0000000001";
fetch(`/api/v1/content/admin/folders/${folderId}/`, {
  method: "DELETE",
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => {
    if (response.status === 204) {
      console.log("Folder deleted successfully");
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
2. Folder IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. The endpoint requires `EMPLOYEE` access context
4. Permissions required:
   - `content.contentnode.read_contentnode` for GET requests
   - `content.contentnode.write_contentnode` for PUT/PATCH/DELETE requests
5. **Parent Constraint**: Folders must have a section parent. The parent cannot be changed to a non-section node.
6. **Workflow Status Restrictions**:
   - Cannot update/delete if workflow status is `submitted`, `active`, or `paused`
   - Error code: `workflow_active`
7. **Versioning for Published Folders**:
   - Updating a published folder creates a new version
   - Previous version is archived
   - New version starts workflow from beginning
8. **Cascade Delete**: Deleting a folder also deletes all associated datasets
9. **Ownership**: Update/delete operations require ownership (checked via `IsOwnerOrReadOnly` permission)
10. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
11. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
12. The `created_by` field is automatically set to the authenticated user but is not returned in the response
13. Folders don't have metadata (unlike topics and sections)
14. Datasets are associated with folders but are not children in the ContentNode hierarchy
