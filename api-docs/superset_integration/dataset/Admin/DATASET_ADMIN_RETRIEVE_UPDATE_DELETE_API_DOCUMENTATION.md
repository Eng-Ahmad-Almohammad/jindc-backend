# Dataset Admin Retrieve, Update & Delete API Documentation

This document describes the admin Dataset retrieve, update, and delete endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/superset/` (exact base path may vary based on your Django URL configuration).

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
  - `superset_integration.dataset.read_dataset` for GET requests
  - `superset_integration.dataset.write_dataset` for PUT/PATCH requests
  - `superset_integration.dataset.write_dataset` for DELETE requests

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Dataset Admin Endpoints

### 1. Retrieve Dataset

**GET** `/admin/datasets/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dataset.read_dataset` with `EMPLOYEE` access context

Retrieve a specific Dataset by its ID. Returns dataset details including node hierarchy and sharing settings.

**Path Parameters:**

- `id` (String, required)
  - Dataset ID (ULID format)
  - Must be a valid Dataset ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKDATASET0000000001",
    "node": "01JDQKFOLDER00000000001",
    "node_hierarchy": {
      "id": "01JDQKFOLDER00000000001",
      "type": "folder",
      "title_en": "Demographics Data",
      "title_ar": "بيانات التركيبة السكانية",
      "parent": {
        "id": "01JDQKSECTION0000000001",
        "type": "section",
        "title_en": "Demographics",
        "title_ar": "التركيبة السكانية",
        "parent": {
          "id": "01JDQKTOPIC00000000001",
          "type": "topic",
          "title_en": "Population",
          "title_ar": "السكان",
          "parent": null
        }
      }
    },
    "superset_dataset_id": "32",
    "name_en": "Population Estimates",
    "name_ar": "تقديرات السكان",
    "selected_columns": [
      {
        "name": "Governarate",
        "label": "Governorate"
      },
      {
        "name": "gender",
        "label": "Gender"
      },
      {
        "name": "population",
        "label": "Population"
      }
    ],
    "status": "draft",
    "created_by": {
      "id": "user123",
      "username": "john.doe",
      "first_name": "John",
      "last_name": "Doe"
    },
    "shared_with_users": [],
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the dataset
- `node`: String (nullable) - ID of the folder ContentNode this dataset is linked to (null if user-shared)
- `node_hierarchy`: Object (nullable) - Nested hierarchy of the folder (folder -> section -> topic)
  - `id`: String - ContentNode ID
  - `type`: String - ContentNode type (`"folder"`, `"section"`, or `"topic"`)
  - `title_en`: String - ContentNode name in English
  - `title_ar`: String - ContentNode name in Arabic
  - `parent`: Object (nullable) - Parent ContentNode (recursive structure)
- `superset_dataset_id`: String - ID of the Superset dataset
- `name_en`: String - Dataset name in English
- `name_ar`: String - Dataset name in Arabic
- `selected_columns`: Array - List of column mappings with `name` (Superset column) and `label` (admin alias)
  - `name`: String - Superset column name
  - `label`: String - Admin-defined display label
- `status`: String - Dataset workflow status:
  - `"draft"` when Dataset has no workflow instance or was returned to submitter
  - `"submitted"` when waiting for claim
  - `"active"` / `"paused"` during review
  - `"completed"` when published
  - `"cancelled"` when rejected
- `created_by`: Object (nullable) - User who created the dataset
  - `id`: String - User ID
  - `username`: String - Username
  - `first_name`: String - First name
  - `last_name`: String - Last name
- `shared_with_users`: Array - List of users who have access to this dataset (when sharing is restricted, `node` is null)
- `created_at`: String - ISO 8601 datetime
- `updated_at`: String - ISO 8601 datetime

**Error Responses:**

#### 404 Not Found - Dataset does not exist:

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

#### 401 Unauthorized - Missing or invalid authentication:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "authentication_failed",
        "detail": "Authentication credentials were not provided."
      }
    ]
  }
}
```

#### 403 Forbidden - Missing permission:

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

### 2. Update Dataset

**PUT** `/admin/datasets/<id>/` (Full Update)

**PATCH** `/admin/datasets/<id>/` (Partial Update)

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dataset.write_dataset` with `EMPLOYEE` access context

Update a specific Dataset. PUT requires all fields, PATCH allows partial updates.

**Workflow rule:** Dataset cannot be updated while workflow status is `submitted`, `active`, or `paused`. If the dataset is published (workflow status=`completed`), updating it will create a new version.

**Path Parameters:**

- `id` (String, required)
  - Dataset ID (ULID format)
  - Must be a valid Dataset ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Request Body:**

#### PUT (Full Update) - All fields required:

```json
{
  "superset_dataset_id": "32",
  "name_en": "Updated Population Estimates",
  "name_ar": "تقديرات السكان المحدثة",
  "node": "01JDQKFOLDER00000000001",
  "selected_columns": [
    {
      "name": "Governarate",
      "label": "Governorate"
    },
    {
      "name": "population",
      "label": "Population"
    }
  ]
}
```

#### PATCH (Partial Update) - Only include fields to update:

```json
{
  "name_en": "Updated Population Estimates",
  "selected_columns": [
    {
      "name": "Governarate",
      "label": "Governorate"
    }
  ]
}
```

**Validation Rules:**

#### Required Fields (PUT only):

- `superset_dataset_id` (String)

  - Required for PUT, optional for PATCH
  - Must be a valid integer (Superset dataset ID)
  - Dataset must exist in Superset
  - Error codes:
    - `required`: "This field is required." (PUT only)
    - `invalid`: "Superset dataset ID must be a valid integer." or "Dataset not found in Superset"

- `name_en` (String)

  - Required for PUT, optional for PATCH
  - Maximum length: 255 characters
  - Error codes:
    - `required`: "This field is required." (PUT only)
    - `max_length`: "Ensure this field has no more than 255 characters."

- `name_ar` (String)

  - Required for PUT, optional for PATCH
  - Maximum length: 255 characters
  - Error codes:
    - `required`: "This field is required." (PUT only)
    - `max_length`: "Ensure this field has no more than 255 characters."

#### Optional Fields:

- `node` (String)

  - Optional (mutually exclusive with `shared_with_users`)
  - Must be a valid ContentNode ID with type `"folder"`
  - The folder must be published
  - For PATCH: If not provided, the existing placement mode is preserved
  - Error codes:
    - `invalid`: "Datasets can only be linked to folders." or "Cannot create a dataset under an unpublished folder. The folder must be published first."

- `shared_with_users` (Array)

  - Optional (mutually exclusive with `node`)
  - Array of user IDs (strings)
  - Users who will have access to this dataset when it's not linked to a node
  - For PATCH: If not provided, the existing placement mode is preserved
  - Error codes:
    - `invalid`: "Dataset must be linked to exactly one mode: node or shared users."

- `selected_columns` (Array)
  - Optional
  - Array of column mapping objects
  - Each object must have:
    - `name` (String, required): Superset column name (must exist in the Superset dataset)
    - `label` (String, optional): Admin-defined display label (defaults to column name if not provided)
  - Error codes:
    - `invalid`: "Each selected column must be a dictionary with 'name' and optional 'label' fields." or "Each selected column must have a 'name' field specifying the Superset column name." or "The following columns do not exist in the Superset dataset: {columns}"

#### Read-Only Fields (Cannot be updated):

- `id` - Dataset identifier
- `created_at` - Creation timestamp
- `updated_at` - Last update timestamp (automatically updated)

#### Business Rules:

1. **Workflow Lock Guards**:

   - Dataset cannot be updated if workflow status is `submitted`, `active`, or `paused`
   - Returns 400 Bad Request with error code `workflow_locked` if attempted
   - Error message: "Cannot update Dataset while it is in workflow review. Withdraw or cancel the workflow first."

2. **Versioning for Published Datasets**:

   - If workflow status is `completed` (published), updating the dataset creates a new version
   - The old version is archived (`is_archived=True`)
   - The new version has incremented `version_number`
   - The new version is submitted to workflow automatically

3. **Placement Mode (Mutually Exclusive)**:

   - Dataset must be either:
     - Linked to a folder (`node` is provided, `shared_with_users` is empty)
     - Shared with specific users (`shared_with_users` is provided, `node` is null)
   - Cannot have both `node` and `shared_with_users`
   - For PATCH: If neither is provided, the existing placement mode is preserved

4. **Node Validation** (if `node` is provided):

   - `node` must be a ContentNode with type `"folder"`
   - The folder must be published (`is_published=True`)

5. **Superset Integration** (if `superset_dataset_id` is provided):

   - System validates the dataset exists in Superset
   - System validates `selected_columns` against Superset dataset columns

6. **Selected Columns Validation**:
   - All column `name` values must exist in the Superset dataset
   - System fetches column names from Superset and validates against `selected_columns`
   - Invalid column names are reported in the error message

7. **Partial Update (PATCH)**:
   - Only provided fields are updated
   - Omitted fields remain unchanged
   - `node` and `shared_with_users` can be omitted to preserve existing placement mode

8. **Full Update (PUT)**:
   - All fields must be provided
   - Missing fields will cause validation errors

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKDATASET0000000001",
    "node": "01JDQKFOLDER00000000001",
    "node_hierarchy": {
      "id": "01JDQKFOLDER00000000001",
      "type": "folder",
      "title_en": "Demographics Data",
      "title_ar": "بيانات التركيبة السكانية",
      "parent": {
        "id": "01JDQKSECTION0000000001",
        "type": "section",
        "title_en": "Demographics",
        "title_ar": "التركيبة السكانية",
        "parent": {
          "id": "01JDQKTOPIC00000000001",
          "type": "topic",
          "title_en": "Population",
          "title_ar": "السكان",
          "parent": null
        }
      }
    },
    "superset_dataset_id": "32",
    "name_en": "Updated Population Estimates",
    "name_ar": "تقديرات السكان المحدثة",
    "selected_columns": [
      {
        "name": "Governarate",
        "label": "Governorate"
      },
      {
        "name": "population",
        "label": "Population"
      }
    ],
    "status": "draft",
    "created_by": {
      "id": "user123",
      "username": "john.doe",
      "first_name": "John",
      "last_name": "Doe"
    },
    "shared_with_users": [],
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
        "code": "max_length",
        "detail": "Ensure this field has no more than 255 characters."
      }
    ]
  }
}
```

#### 400 Bad Request - Workflow Locked:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "detail",
        "code": "workflow_locked",
        "detail": "Cannot update Dataset while it is in workflow review. Withdraw or cancel the workflow first."
      }
    ]
  }
}
```

#### 400 Bad Request - Invalid Placement Mode:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "non_field_errors",
        "code": "invalid",
        "detail": "Dataset must be linked to exactly one mode: node or shared users."
      }
    ]
  }
}
```

#### 400 Bad Request - Invalid Column Names:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "selected_columns",
        "code": "invalid",
        "detail": "The following columns do not exist in the Superset dataset: InvalidColumn1"
      }
    ]
  }
}
```

#### 404 Not Found - Dataset does not exist:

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

#### 401 Unauthorized - Missing or invalid authentication:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "authentication_failed",
        "detail": "Authentication credentials were not provided."
      }
    ]
  }
}
```

#### 403 Forbidden - Missing permission or not owner:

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

### 3. Delete Dataset

**DELETE** `/admin/datasets/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dataset.write_dataset` with `EMPLOYEE` access context

Delete a specific Dataset. The dataset must not be in workflow review.

**Workflow rule:** Dataset cannot be deleted while workflow status is `submitted`, `active`, or `paused`.

**Path Parameters:**

- `id` (String, required)
  - Dataset ID (ULID format)
  - Must be a valid Dataset ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (204 No Content):**

No response body. Status code 204 indicates successful deletion.

**Error Responses:**

#### 400 Bad Request - Workflow Locked:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "detail",
        "code": "workflow_locked",
        "detail": "Cannot delete Dataset while it is in workflow review. Withdraw or cancel the workflow first."
      }
    ]
  }
}
```

#### 404 Not Found - Dataset does not exist:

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

#### 401 Unauthorized - Missing or invalid authentication:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "authentication_failed",
        "detail": "Authentication credentials were not provided."
      }
    ]
  }
}
```

#### 403 Forbidden - Missing permission or not owner:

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

### 1. Retrieve a Dataset

```javascript
const datasetId = "01JDQKDATASET0000000001";
fetch(`/api/v1/superset/admin/datasets/${datasetId}/`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Dataset:", data.data);
  });
```

### 2. Update Dataset (Full Update - PUT)

```javascript
const datasetId = "01JDQKDATASET0000000001";
const datasetData = {
  superset_dataset_id: "32",
  name_en: "Updated Population Estimates",
  name_ar: "تقديرات السكان المحدثة",
  node: "01JDQKFOLDER00000000001",
  selected_columns: [
    {
      name: "Governarate",
      label: "Governorate",
    },
    {
      name: "population",
      label: "Population",
    },
  ],
};

fetch(`/api/v1/superset/admin/datasets/${datasetId}/`, {
  method: "PUT",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(datasetData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Dataset updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Update Dataset (Partial Update - PATCH)

```javascript
const datasetId = "01JDQKDATASET0000000001";
const datasetData = {
  name_en: "Updated Population Estimates",
  selected_columns: [
    {
      name: "Governarate",
      label: "Governorate",
    },
  ],
};

fetch(`/api/v1/superset/admin/datasets/${datasetId}/`, {
  method: "PATCH",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(datasetData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Dataset updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Delete a Dataset

```javascript
const datasetId = "01JDQKDATASET0000000001";
fetch(`/api/v1/superset/admin/datasets/${datasetId}/`, {
  method: "DELETE",
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => {
    if (response.status === 204) {
      console.log("Dataset deleted successfully");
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
2. Dataset IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. The endpoint requires `EMPLOYEE` access context
4. Permissions required:
   - `superset_integration.dataset.read_dataset` for GET requests
   - `superset_integration.dataset.write_dataset` for PUT/PATCH/DELETE requests
5. **Placement Mode**: Datasets must be either node-linked (to a folder) OR user-shared (mutually exclusive)
6. **Folder Requirement**: When linking to a node, the node must be a folder (ContentNode with type=`"folder"`)
7. **Published Folder**: The folder must be published before a dataset can be created/updated on it
8. **Selected Columns**: Column names must exist in the Superset dataset. System validates this during update
9. **Workflow Lock Rules**:
   - Dataset cannot be updated or deleted if workflow status is `submitted`, `active`, or `paused`
   - Returns 400 Bad Request with error code `workflow_locked` if attempted
10. **Versioning Behavior**:
    - If a published dataset (workflow status=`completed`) is updated, a new version is created
    - The old version is archived (`is_archived=True`)
    - The new version has incremented `version_number`
    - The new version is automatically submitted to workflow
11. **Ownership**: Only the creator (`created_by`) or superusers can update/delete datasets
12. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
13. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
