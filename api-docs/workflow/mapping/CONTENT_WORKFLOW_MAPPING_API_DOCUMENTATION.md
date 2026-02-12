# Content Workflow Mapping API Documentation

This document describes the Content Workflow Mapping API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/workflow/mappings/` (exact base path may vary based on your Django URL configuration).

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
- **Access Context**: Must be authenticated
- **Access Control**: All endpoints require superuser access (`is_superuser=True`)

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Content Workflow Mapping Endpoints

### 1. List Mappings

**GET** `/mappings/`

**Authentication:** Required (JWT token)

**Access:** Superuser only

Retrieve all content workflow mappings with pagination. Returns a paginated list of mappings ordered by creation date (newest first).

**Query Parameters:**

#### Pagination Parameters:

- `limit` (Integer)
  - Maximum number of results to return
  - Default: Determined by pagination class settings
  - Must be positive integer (> 0)
  - If invalid or missing, uses default limit

- `offset` (Integer)
  - Number of results to skip before starting to return results
  - Default: `0`
  - Must be non-negative integer (>= 0)
  - If invalid or missing, defaults to 0

#### Filter Parameters:

- `workflow` (String, ULID)
  - Filter mappings by workflow ID
  - Optional
  - Must be a valid workflow ULID
  - Returns only mappings for the specified workflow
  - Example: `?workflow=01JDQKWF0000000001`

- `content_type` (String)
  - Filter mappings by content type choice
  - Optional
  - Must be one of: `kpi`, `kpiwithtrends`, `dataset`, `dashboard`, `topic`, `section`, `folder`
  - Returns only mappings for the specified content type
  - Example: `?content_type=kpi` - Get mapping for KPI content type
  - Example: `?content_type=dataset` - Get mapping for Dataset content type

**Note:** Filter parameters can be combined with pagination parameters. Multiple filters can be used together.

**Example Requests:**

- `GET /mappings/` - Get first page (default limit)
- `GET /mappings/?limit=10&offset=0` - Get first 10 mappings
- `GET /mappings/?workflow=01JDQKWF0000000001` - Get all mappings for a specific workflow
- `GET /mappings/?content_type=kpi` - Get mapping for KPI content type
- `GET /mappings/?content_type=dataset&workflow=01JDQKWF0000000001` - Get mapping for Dataset with specific workflow

**Response (200 OK) - With records:**

```json
{
  "success": true,
  "data": {
    "count": 5,
    "next": null,
    "previous": null,
    "results": [
      {
        "id": "01JDQKMP0000000001",
        "content_type": "kpi",
        "content_type_display": "KPI",
        "workflow": "01JDQKWF0000000001",
        "workflow_name_en": "Content Publishing",
        "workflow_name_ar": "نشر المحتوى",
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      },
      {
        "id": "01JDQKMP0000000002",
        "content_type": "dataset",
        "content_type_display": "Dataset",
        "workflow": "01JDQKWF0000000002",
        "workflow_name_en": "Dataset Publishing",
        "workflow_name_ar": "نشر البيانات",
        "created_at": "2024-01-02T00:00:00Z",
        "updated_at": "2024-01-02T00:00:00Z"
      }
    ]
  }
}
```

**Response (200 OK) - No records:**

```json
{
  "success": true,
  "data": {
    "count": 0,
    "next": null,
    "previous": null,
    "results": []
  }
}
```

**Pagination Response Fields:**

- `count`: Integer - Total number of mappings available (before pagination)
- `next`: String or null - URL to the next page of results (null if no next page)
- `previous`: String or null - URL to the previous page of results (null if no previous page)
- `results`: Array - Paginated list of mapping objects

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the mapping
- `content_type`: String - Content type choice (e.g., "kpi", "dataset", "topic") - read-only
- `content_type_display`: String - Human-readable content type name (e.g., "KPI", "Dataset", "Topic") - read-only
- `workflow`: String (ULID) or null - The workflow assigned to this content type (can be null if not yet assigned)
- `workflow_name_en`: String or null - Workflow name in English - read-only
- `workflow_name_ar`: String or null - Workflow name in Arabic - read-only
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

**Error Responses:**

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

#### 403 Forbidden - Not a superuser:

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

### 2. Retrieve Mapping

**GET** `/mappings/<pk>/`

**Authentication:** Required (JWT token)

**Access:** Superuser only

**Path Parameters:**

- `pk` (String, ULID) - The unique identifier of the mapping

Retrieve a specific mapping by its ID.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKMP0000000001",
    "content_type": "kpi",
    "content_type_display": "KPI",
    "workflow": "01JDQKWF0000000001",
    "workflow_name_en": "Content Publishing",
    "workflow_name_ar": "نشر المحتوى",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Field Descriptions:**

Same as List endpoint - see field descriptions above.

**Error Responses:**

#### 404 Not Found - Mapping does not exist:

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

#### 403 Forbidden - Not a superuser:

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

### 3. Update Mapping

**PUT** `/mappings/<pk>/` or **PATCH** `/mappings/<pk>/`

**Authentication:** Required (JWT token)

**Access:** Superuser only

**Path Parameters:**

- `pk` (String, ULID) - The unique identifier of the mapping

Update an existing mapping. PUT requires all fields, PATCH allows partial updates.

**Request Body (PUT - all fields required):**

```json
{
  "workflow": "01JDQKWF0000000001"
}
```

**Request Body (PATCH - partial update):**

```json
{
  "workflow": "01JDQKWF0000000002"
}
```

**Validation Rules:**

#### Required Fields:

- `workflow` (String, ULID or null)
  - Required for PUT, optional for PATCH
  - Must be a valid workflow ID if provided
  - The workflow to assign to this content type
  - **Important**: The workflow must be active (`workflow.active = True`) if provided
  - Can be `null` to unassign a workflow
  - Error codes:
    - `required`: "This field is required." (PUT only)
    - `does_not_exist`: "Invalid pk \"{value}\" - object does not exist."
    - `incorrect_type`: "Incorrect type. Expected pk value, received {type}."
    - `invalid`: "Cannot assign an inactive workflow. Please activate the workflow first."

#### Read-Only Fields (Cannot be set in request):

- `id` - Mapping identifier (automatically generated)
- `content_type` - Content type choice (set via backfill, cannot be changed)
- `content_type_display` - Human-readable content type name (automatically derived)
- `workflow_name_en` - Workflow name in English (automatically derived)
- `workflow_name_ar` - Workflow name in Arabic (automatically derived)
- `created_at` - Creation timestamp (automatically set)
- `updated_at` - Last update timestamp (automatically updated)

**Note:** The `content_type` field is read-only and cannot be changed after creation. Mappings are created via backfill script with all 7 content types (kpi, kpiwithtrends, dataset, dashboard, topic, section, folder).

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKMP0000000001",
    "content_type": "kpi",
    "content_type_display": "KPI",
    "workflow": "01JDQKWF0000000001",
    "workflow_name_en": "Content Publishing",
    "workflow_name_ar": "نشر المحتوى",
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
        "attr": "workflow",
        "code": "invalid",
        "detail": "Cannot assign an inactive workflow. Please activate the workflow first."
      }
    ]
  }
}
```

#### 400 Bad Request - Missing required field (PUT only):

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "workflow",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

#### 404 Not Found - Mapping does not exist:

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

#### 403 Forbidden - Not a superuser:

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

### 1. Retrieve All Mappings with Pagination

```javascript
// Get first page
fetch("/api/v1/workflow/mappings/?limit=10&offset=0", {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Total mappings: ${data.data.count}`);
      console.log("Mappings:", data.data.results);
      data.data.results.forEach((mapping) => {
        console.log(
          `${mapping.content_type_display} → ${mapping.workflow_name_en}`,
        );
      });
      // Check if there's a next page
      if (data.data.next) {
        console.log("Next page available:", data.data.next);
      }
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Filter Mappings by Content Type

```javascript
// Get mapping for KPI content type
fetch("/api/v1/workflow/mappings/?content_type=kpi", {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("KPI mapping:", data.data.results[0]);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Filter Mappings by Workflow

```javascript
// Get all mappings for a specific workflow
const workflowId = "01JDQKWF0000000001";
fetch(`/api/v1/workflow/mappings/?workflow=${workflowId}`, {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Mappings for workflow ${workflowId}:`, data.data.results);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Update Mapping: Assign Workflow to KPI

```javascript
const mappingData = {
  workflow: "01JDQKWF0000000001",
};

const token = "your-jwt-token";
const mappingId = "01JDQKMP0000000001"; // KPI mapping ID from backfill

fetch(`/api/v1/workflow/mappings/${mappingId}/`, {
  method: "PATCH",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(mappingData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Mapping updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Update Mapping: Change Workflow

```javascript
const updateData = {
  workflow: "01JDQKWF0000000002", // New workflow
};

const token = "your-jwt-token";
const mappingId = "01JDQKMP0000000001";

fetch(`/api/v1/workflow/mappings/${mappingId}/`, {
  method: "PATCH",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(updateData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Mapping updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 6. Update Mapping: Unassign Workflow

```javascript
const updateData = {
  workflow: null, // Unassign workflow
};

const token = "your-jwt-token";
const mappingId = "01JDQKMP0000000001";

fetch(`/api/v1/workflow/mappings/${mappingId}/`, {
  method: "PATCH",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(updateData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Workflow unassigned:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 7. Retrieve Single Mapping

```javascript
const token = "your-jwt-token";
const mappingId = "01JDQKMP0000000001";

fetch(`/api/v1/workflow/mappings/${mappingId}/`, {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Mapping:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Validation Details

### Mapping Fields Validation

- **content_type** (Content type choice):
  - **Required**: No (read-only, set via backfill)
  - **Type**: String - CharField with choices
  - **Choices**: `kpi`, `kpiwithtrends`, `dataset`, `dashboard`, `topic`, `section`, `folder`
  - **Constraint**: Unique - Each content type can only have one mapping
  - **Read-only**: Cannot be changed after creation
  - **Error codes**:
    - `invalid_choice`: "Invalid choice: {value}. Expected one of: kpi, kpiwithtrends, dataset, dashboard, topic, section, folder."

- **workflow** (Workflow reference):
  - **Required**: No (optional, can be null)
  - **Type**: String (ULID) or null - ForeignKey to Workflow
  - **Constraint**: If provided, workflow must be active (`workflow.active = True`)
  - **Can be null**: Set to `null` to unassign a workflow
  - **Error codes**:
    - `required`: "This field is required." (PUT only)
    - `does_not_exist`: "Invalid pk \"{value}\" - object does not exist."
    - `incorrect_type`: "Incorrect type. Expected pk value, received {type}."
    - `invalid`: "Cannot assign an inactive workflow. Please activate the workflow first."

---

## Notes

1. **Unique Constraint**: Each content type can only have one workflow mapping. The 7 content types (kpi, kpiwithtrends, dataset, dashboard, topic, section, folder) are pre-created via backfill script.

2. **Active Workflow Requirement**: If a workflow is assigned, it must be active. You cannot assign an inactive workflow to a content type.

3. **Workflow Optional**: The `workflow` field can be `null`, meaning no workflow is assigned yet. Set `workflow: null` to unassign a workflow.

4. **Content Types Supported**:
   - KPI (`kpi`)
   - KPI With Trends (`kpiwithtrends`)
   - Dataset (`dataset`)
   - Dashboard (`dashboard`)
   - Topic (`topic`) - ContentNode with type='topic'
   - Section (`section`) - ContentNode with type='section'
   - Folder (`folder`) - ContentNode with type='folder'

5. **Authentication**:
   - All endpoints require authentication with JWT token
   - All endpoints require superuser access (`is_superuser=True`)
   - No permission-based access control is used for these endpoints

6. **Read-only Fields**: `id`, `content_type`, `content_type_display`, `workflow_name_en`, `workflow_name_ar`, `created_at`, and `updated_at` are automatically managed and cannot be set in requests.

7. **Response Format**: All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`

8. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, and `detail` for each error.

9. **Pagination**: The list endpoint uses limit/offset pagination:
   - Default limit is determined by the pagination class settings
   - Use `limit` and `offset` query parameters to control pagination
   - Response includes pagination metadata: `count`, `next`, `previous`, and `results`
   - `count` represents the total number of mappings available
   - `next` and `previous` contain URLs to navigate between pages (null if no page exists)
   - `results` contains the paginated list of mapping objects
   - Mappings are ordered by creation date (newest first)

10. **Filtering**: The list endpoint supports filtering by:
    - `workflow` (ULID): Filter mappings by workflow ID
    - `content_type` (String): Filter mappings by content type choice (kpi, dataset, topic, etc.)
    - Filters can be combined with each other and with pagination parameters
    - Example: `?workflow=01JDQKWF0000000001&content_type=kpi&limit=10`

11. **Partial Updates**: PATCH endpoint allows partial updates (only provided fields are updated), while PUT requires all fields.

12. **Create/Delete**: Mappings cannot be created or deleted via the API. They are created via backfill script (`backfill/content-workflow-mappings.json`) and are permanent records. Use PATCH to update workflow assignments.

13. **Datetime Format**: All datetime fields are in ISO 8601 format (UTC).

14. **ID Format**: Mapping IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers).

15. **Content Type Choices**: The `content_type` field uses string choices instead of ContentType IDs for environment independence:
    - `kpi` - KPI model
    - `kpiwithtrends` - KPIWithTrends model
    - `dataset` - Dataset model
    - `dashboard` - Dashboard model
    - `topic` - ContentNode with type='topic'
    - `section` - ContentNode with type='section'
    - `folder` - ContentNode with type='folder'

16. **Utility Functions**: The workflow app provides utility functions to retrieve workflows:

    ```python
    from workflow.utils import get_workflow_for_model, get_workflow_for_content_node
    from kpi.models import KPI
    from content.models import ContentNode
    
    # For models
    workflow = get_workflow_for_model(KPI)
    
    # For ContentNode instances (uses their type field)
    content_node = ContentNode.objects.get(id="...")
    workflow = get_workflow_for_content_node(content_node)
    # Returns the active workflow for the content node's type, or None if no mapping exists
    ```

17. **Ordering**: Mappings are ordered by creation date in descending order (newest first) by default.

18. **Backfill**: Initial mappings are created using:

    ```bash
    python manage.py loaddata_safe backfill/content-workflow-mappings.json
    ```

    This creates 7 mappings (one for each content type) with `workflow: null`. Use the API to assign workflows afterward.
