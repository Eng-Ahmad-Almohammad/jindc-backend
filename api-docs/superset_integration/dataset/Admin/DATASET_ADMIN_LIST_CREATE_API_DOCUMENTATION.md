# Dataset Admin List & Create API Documentation

This document describes the admin Dataset list and create endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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
  - `superset_integration.dataset.write_dataset` for POST requests

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Dataset Admin Endpoints

### 1. List Datasets

**GET** `/admin/datasets/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dataset.read_dataset` with `EMPLOYEE` access context

List all datasets with pagination, filtering, and search capabilities. Returns datasets visible to the current user based on sharing rules.

**Query Parameters:**

#### Pagination Parameters:

- `limit` (Integer)

  - Maximum number of results to return
  - Default: `20`
  - Must be positive integer (> 0)
  - If invalid or missing, defaults to 20

- `offset` (Integer)
  - Number of results to skip before starting to return results
  - Default: `0`
  - Must be non-negative integer (>= 0)
  - If invalid or missing, defaults to 0

#### Filter Parameters:

- `workflow_status` (String)

  - Filter by workflow status from Dataset perspective
  - Optional
  - Valid values:
    - `"published"`: completed workflow
    - `"draft"`: no workflow instance yet OR returned to submitter
    - `"submitted"`: submitted and waiting to be claimed
    - `"under_review"`: active or paused workflow
    - `"rejected"`: cancelled workflow
  - Example: `?workflow_status=draft`

- `has_node` (Boolean)

  - Filter by whether dataset is node-linked or user-shared
  - Optional
  - Valid values: `true`, `false`
  - `true`: Returns datasets linked to a folder (ContentNode)
  - `false`: Returns datasets shared with specific users (not linked to a node)
  - No error codes (optional field)

- `parent_id` (String)

  - Filter by the specific ContentNode (folder) the dataset is linked to
  - Optional
  - Must be a valid ContentNode ID
  - Returns only datasets where `node` matches this folder
  - Works together with `has_node=true` when you need to narrow down to one folder
  - Example: `?parent_id=01JDQKFOLDER00000000001`

- `shared_with_user_id` (String)
  - Filter by user ID to find datasets shared with a specific user
  - Optional
  - Must be a valid user ID
  - Returns datasets where the specified user is in `shared_with_users`
  - No error codes (optional field)

**Validation Rules:**

#### Query Parameter Validation:

1. **Pagination Validation**:

   - `limit`: Must be positive integer. Invalid values default to 20
   - `offset`: Must be non-negative integer. Invalid values default to 0

2. **Filter Validation**:
   - `workflow_status`: Must be one of: `"published"`, `"draft"`, `"submitted"`, `"under_review"`, `"rejected"` (if provided)
   - `has_node`: Must be a valid boolean (`true` or `false`) (if provided)
   - `parent_id`: Must be a valid ContentNode ID (if provided)
   - `shared_with_user_id`: Must be a valid user ID (if provided)

#### Business Rules:

1. **Visibility Rules**:

   - Node-linked datasets (linked to a folder) are visible to all users with read permission
   - User-shared datasets are visible only to:
     - Creator (`created_by`)
     - Users in `shared_with_users`
     - Superusers
   - Superusers can see all datasets

2. **Workflow Status Filtering**:

   - `published`: includes latest published Dataset versions only
   - `draft`: includes Datasets with no workflow instance and returned-to-submitter Datasets (workflow status=`draft`)
   - `submitted`: includes Datasets with workflow status=`submitted`
   - `under_review`: includes Datasets with workflow status in `active`, `paused`
   - `rejected`: includes Datasets with workflow status=`cancelled`

3. **Node Filtering**:
   - `has_node=true`: Returns datasets linked to a folder (ContentNode)
   - `has_node=false`: Returns datasets shared with specific users (not linked to a node)
   - `parent_id=<ContentNode ID>`: Returns datasets linked to the specified folder (ContentNode)

4. **User Sharing Filtering**:
   - `shared_with_user_id`: Filters datasets by the user ID in `shared_with_users`
   - Useful for finding datasets shared with a specific user

5. **Pagination**:
   - Uses limit/offset pagination
   - Response includes `count`, `next`, `previous`, and `results`

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 25,
    "next": "http://example.com/api/v1/superset/admin/datasets/?limit=20&offset=20",
    "previous": null,
    "results": [
      {
        "id": "01JDQKDATASET0000000001",
        "superset_dataset_id": "32",
        "name_en": "Population Estimates",
        "name_ar": "تقديرات السكان",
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
    ]
  }
}
```

**Field Descriptions:**

- `count`: Integer - Total number of datasets matching the filters
- `next`: String (nullable) - URL to the next page of results, or `null` if no next page
- `previous`: String (nullable) - URL to the previous page of results, or `null` if no previous page
- `results`: Array - List of dataset objects
  - `id`: String (ULID) - Unique identifier for the dataset
  - `superset_dataset_id`: String - ID of the Superset dataset
  - `name_en`: String - Dataset name in English
  - `name_ar`: String - Dataset name in Arabic
  - `node`: String (nullable) - ID of the folder ContentNode this dataset is linked to (null if user-shared)
  - `node_hierarchy`: Object (nullable) - Nested hierarchy of the folder (folder -> section -> topic)
    - `id`: String - ContentNode ID
    - `type`: String - ContentNode type (`"folder"`, `"section"`, or `"topic"`)
    - `title_en`: String - ContentNode name in English
    - `title_ar`: String - ContentNode name in Arabic
    - `parent`: Object (nullable) - Parent ContentNode (recursive structure)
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

---

### 2. Create Dataset

**POST** `/admin/datasets/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dataset.write_dataset` with `EMPLOYEE` access context

Create a new Dataset. The dataset must be either linked to a folder (ContentNode) OR shared with specific users (mutually exclusive).

**Request Body:**

```json
{
  "superset_dataset_id": "32",
  "name_en": "Population Estimates",
  "name_ar": "تقديرات السكان",
  "node": "01JDQKFOLDER00000000001",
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
  ]
}
```

**Validation Rules:**

#### Required Fields:

- `superset_dataset_id` (String)

  - Must be provided
  - Must be a valid integer (Superset dataset ID)
  - Dataset must exist in Superset
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Superset dataset ID must be a valid integer." or "Dataset not found in Superset"

- `name_en` (String)

  - Must be provided
  - Maximum length: 255 characters
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."

- `name_ar` (String)

  - Must be provided
  - Maximum length: 255 characters
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."

#### Optional Fields:

- `node` (String)

  - Optional (mutually exclusive with `shared_with_users`)
  - Must be a valid ContentNode ID with type `"folder"`
  - The folder must be published
  - If provided, dataset is linked to the folder
  - If not provided, `shared_with_users` must be provided
  - Error codes:
    - `invalid`: "Datasets can only be linked to folders." or "Cannot create a dataset under an unpublished folder. The folder must be published first."

- `shared_with_users` (Array)

  - Optional (mutually exclusive with `node`)
  - Array of user IDs (strings)
  - Users who will have access to this dataset when it's not linked to a node
  - If provided, `node` must not be provided
  - If not provided, `node` must be provided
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

#### Business Rules:

1. **Placement Mode (Mutually Exclusive)**:

   - Dataset must be either:
     - Linked to a folder (`node` is provided, `shared_with_users` is empty)
     - Shared with specific users (`shared_with_users` is provided, `node` is null)
   - Cannot have both `node` and `shared_with_users`
   - Cannot have neither `node` nor `shared_with_users`

2. **Node Validation** (if `node` is provided):

   - `node` must be a ContentNode with type `"folder"`
   - The folder must be published (`is_published=True`)

3. **Superset Integration**:

   - `superset_dataset_id` must exist in Superset
   - System validates the dataset exists before creating the record

4. **Selected Columns Validation**:
   - All column `name` values must exist in the Superset dataset
   - System fetches column names from Superset and validates against `selected_columns`
   - Invalid column names are reported in the error message

5. **Versioning**:
   - New datasets are created with `version_number=1`, `is_archived=False`, `previous_version=null`
   - `created_by` is automatically set to the current user

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKDATASET0000000001",
    "superset_dataset_id": "32",
    "name_en": "Population Estimates",
    "name_ar": "تقديرات السكان",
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

#### 400 Bad Request - Invalid Node Type:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "node",
        "code": "invalid",
        "detail": "Datasets can only be linked to folders."
      }
    ]
  }
}
```

#### 400 Bad Request - Unpublished Folder:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "node",
        "code": "invalid",
        "detail": "Cannot create a dataset under an unpublished folder. The folder must be published first."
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
        "detail": "The following columns do not exist in the Superset dataset: InvalidColumn1, InvalidColumn2"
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

## Example Use Cases

### 1. List All Datasets with Pagination

```javascript
fetch("/api/v1/superset/admin/datasets/?limit=10&offset=0", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Datasets:", data.data.results);
    console.log("Total:", data.data.count);
  });
```

### 2. Filter by Workflow Status

```javascript
fetch("/api/v1/superset/admin/datasets/?workflow_status=draft", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Draft datasets:", data.data.results);
  });
```

### 3. Filter Node-Linked Datasets

```javascript
fetch("/api/v1/superset/admin/datasets/?has_node=true", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Node-linked datasets:", data.data.results);
  });
```

### 4. Filter User-Shared Datasets

```javascript
fetch("/api/v1/superset/admin/datasets/?has_node=false", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("User-shared datasets:", data.data.results);
  });
```

### 5. Filter by Shared User

```javascript
const userId = "user123";
fetch(`/api/v1/superset/admin/datasets/?shared_with_user_id=${userId}`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Shared datasets:", data.data.results);
  });
```

### 6. Create a Node-Linked Dataset

```javascript
const datasetData = {
  superset_dataset_id: "32",
  name_en: "Population Estimates",
  name_ar: "تقديرات السكان",
  node: "01JDQKFOLDER00000000001",
  selected_columns: [
    {
      name: "Governarate",
      label: "Governorate",
    },
    {
      name: "gender",
      label: "Gender",
    },
    {
      name: "population",
      label: "Population",
    },
  ],
};

fetch("/api/v1/superset/admin/datasets/", {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(datasetData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Dataset created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 7. Create a User-Shared Dataset

```javascript
const datasetData = {
  superset_dataset_id: "32",
  name_en: "Population Estimates",
  name_ar: "تقديرات السكان",
  shared_with_users: ["user123", "user456"],
  selected_columns: [
    {
      name: "Governarate",
      label: "Governorate",
    },
    {
      name: "gender",
      label: "Gender",
    },
  ],
};

fetch("/api/v1/superset/admin/datasets/", {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(datasetData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Dataset created:", data.data);
    } else {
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
   - `superset_integration.dataset.write_dataset` for POST requests
5. Response format uses limit/offset pagination
6. **Placement Mode**: Datasets must be either node-linked (to a folder) OR user-shared (mutually exclusive)
7. **Folder Requirement**: When linking to a node, the node must be a folder (ContentNode with type=`"folder"`)
8. **Published Folder**: The folder must be published before a dataset can be created on it
9. **Selected Columns**: Column names must exist in the Superset dataset. System validates this during creation
10. **Superset Integration**: `superset_dataset_id` must exist in Superset
11. `workflow_status` filter values:
    - `published`: completed workflow
    - `draft`: no workflow instance OR returned to submitter
    - `submitted`: submitted and waiting to be claimed
    - `under_review`: active or paused workflow
    - `rejected`: cancelled workflow
12. Dataset visibility is controlled by placement mode:
    - Node-linked datasets are visible to all users with read permission
    - User-shared datasets are visible only to creator, shared users, and superusers
13. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
14. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
