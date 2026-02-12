# Workflow API Documentation

This document describes the Workflow API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/workflow/workflows/` (exact base path may vary based on your Django URL configuration).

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

**All Endpoints:**
- **GET** `/workflows/` - Requires superuser access
- **POST** `/workflows/` - Requires superuser access
- **GET** `/workflows/<pk>/` - Requires superuser access
- **PUT/PATCH** `/workflows/<pk>/` - Requires superuser access
- **DELETE** `/workflows/<pk>/` - Requires superuser access

**Access Control:**
- All endpoints require the user to be a superuser (`is_superuser=True`)
- No permission-based access control is used for these endpoints

---

## Workflow Endpoints

### 1. List Workflows

**GET** `/workflows/`

**Authentication:** Required (JWT token)

**Access:** Superuser only

Retrieve all workflows with pagination. Returns a paginated list of workflows ordered by creation date (newest first).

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

**Example Requests:**

- `GET /workflows/` - Get first page (default limit)
- `GET /workflows/?limit=10&offset=0` - Get first 10 workflows
- `GET /workflows/?limit=10&offset=10` - Get next 10 workflows

**Response (200 OK) - With records:**

```json
{
  "success": true,
  "data": {
    "count": 15,
    "next": "http://example.com/api/v1/workflow/workflows/?limit=10&offset=10",
    "previous": null,
    "results": [
      {
        "id": "01JDQKWF0000000001",
        "name_ar": "نشر المحتوى",
        "name_en": "Content Publishing",
        "active": true,
        "version": 1,
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      },
      {
        "id": "01JDQKWF0000000002",
        "name_ar": "مراجعة البيانات",
        "name_en": "Data Review",
        "active": true,
        "version": 1,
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

- `count`: Integer - Total number of workflows available (before pagination)
- `next`: String or null - URL to the next page of results (null if no next page)
- `previous`: String or null - URL to the previous page of results (null if no previous page)
- `results`: Array - Paginated list of workflow objects

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the workflow
- `name_ar`: String - Workflow name in Arabic (max 255 characters, optional)
- `name_en`: String - Workflow name in English (max 255 characters, optional)
- `active`: Boolean - Whether the workflow is active (default: true)
- `version`: Integer - Workflow version number (default: 1)
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

---

### 2. Create Workflow

**POST** `/workflows/`

**Authentication:** Required (JWT token)

**Access:** Superuser only

Create a new workflow.

**Request Body:**

```json
{
  "name_ar": "نشر المحتوى",
  "name_en": "Content Publishing"
}
```

**Validation Rules:**

#### Required Fields:

None - All fields are optional, but at least one of `name_ar` or `name_en` should be provided for meaningful workflow names.

#### Optional Fields:

- `name_ar` (String)
  - Optional
  - Maximum length: 255 characters
  - Workflow name in Arabic
  - Error codes:
    - `max_length`: "Ensure this field has no more than 255 characters."

- `name_en` (String)
  - Optional
  - Maximum length: 255 characters
  - Workflow name in English
  - Error codes:
    - `max_length`: "Ensure this field has no more than 255 characters."

#### Read-Only Fields (Cannot be set in request):

- `id` - Workflow identifier (automatically generated)
- `active` - Active status (automatically set to `true` on creation, cannot be changed via API)
- `version` - Version number (automatically set to `1` on creation, cannot be changed via API)
- `created_at` - Creation timestamp (automatically set)
- `updated_at` - Last update timestamp (automatically updated)

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKWF0000000001",
    "name_ar": "نشر المحتوى",
    "name_en": "Content Publishing",
    "active": true,
    "version": 1,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Note:** The `active` field is automatically set to `true` and `version` is automatically set to `1` on creation. These fields cannot be set in the request body.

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
      },
      {
        "attr": "name_ar",
        "code": "max_length",
        "detail": "Ensure this field has no more than 255 characters."
      }
    ]
  }
}
```

---

### 3. Retrieve Workflow

**GET** `/workflows/<pk>/`

**Authentication:** Required (JWT token)

**Access:** Superuser only

**Parameters:**
- `pk` (String, ULID) - The unique identifier of the workflow

Retrieve a specific workflow by its ID.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKWF0000000001",
    "name_ar": "نشر المحتوى",
    "name_en": "Content Publishing",
    "active": true,
    "version": 1,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Responses:**

#### 404 Not Found - Workflow does not exist:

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

### 4. Update Workflow

**PUT** `/workflows/<pk>/` or **PATCH** `/workflows/<pk>/`

**Authentication:** Required (JWT token)

**Access:** Superuser only

**Parameters:**
- `pk` (String, ULID) - The unique identifier of the workflow

Update an existing workflow. PUT requires all fields, PATCH allows partial updates.

**Request Body (PUT - all fields optional):**

```json
{
  "name_ar": "نشر المحتوى المحدث",
  "name_en": "Updated Content Publishing"
}
```

**Request Body (PATCH - partial update):**

```json
{
  "name_en": "Updated Content Publishing"
}
```

**Validation Rules:**

Same as Create endpoint - all field validation rules apply.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKWF0000000001",
    "name_ar": "نشر المحتوى المحدث",
    "name_en": "Updated Content Publishing",
    "active": true,
    "version": 1,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

**Note:** The `active` and `version` fields are read-only and cannot be updated via the API. Only `name_ar` and `name_en` can be modified.

**Error Responses:**

Same as Create endpoint, plus:

#### 404 Not Found - Workflow does not exist:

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

### 5. Delete Workflow

**DELETE** `/workflows/<pk>/`

**Authentication:** Required (JWT token)

**Access:** Superuser only

**Parameters:**
- `pk` (String, ULID) - The unique identifier of the workflow

Delete a workflow entry.

**Important**: You cannot delete a workflow that has active workflow instances (instances with status `"submitted"`, `"active"`, or `"paused"`). You must first complete, cancel, or delete all active workflow instances before deleting the workflow.

**Response (204 No Content):**

Empty response body with 204 status code.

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

#### 400 Bad Request - Cannot delete workflow with active instances:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "error",
        "code": "invalid",
        "detail": "Cannot delete workflow with active instances. Please complete, cancel, or delete all active workflow instances first."
      }
    ]
  }
}
```

#### 404 Not Found - Workflow does not exist:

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

## Example Use Cases

### 1. Retrieve All Workflows with Pagination

```javascript
// Get first page
fetch("/api/v1/workflow/workflows/?limit=10&offset=0", {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Total workflows: ${data.data.count}`);
      console.log("Workflows:", data.data.results);
      data.data.results.forEach((workflow) => {
        console.log(`Workflow: ${workflow.name_en} (v${workflow.version})`);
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

### 2. Create Workflow

```javascript
const workflowData = {
  name_ar: "نشر المحتوى",
  name_en: "Content Publishing",
};

const token = "your-jwt-token";

fetch("/api/v1/workflow/workflows/", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(workflowData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Workflow created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Update Workflow (Full Update)

```javascript
const updatedWorkflowData = {
  name_ar: "نشر المحتوى المحدث",
  name_en: "Updated Content Publishing",
};

const token = "your-jwt-token";
const workflowId = "01JDQKWF0000000001";

fetch(`/api/v1/workflow/workflows/${workflowId}/`, {
  method: "PUT",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(updatedWorkflowData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Workflow updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Partial Update Workflow

```javascript
const partialUpdate = {
  name_en: "Updated Content Publishing",
};

const token = "your-jwt-token";
const workflowId = "01JDQKWF0000000001";

fetch(`/api/v1/workflow/workflows/${workflowId}/`, {
  method: "PATCH",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(partialUpdate),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Workflow partially updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Retrieve Single Workflow

```javascript
const token = "your-jwt-token";
const workflowId = "01JDQKWF0000000001";

fetch(`/api/v1/workflow/workflows/${workflowId}/`, {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Workflow:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 6. Delete Workflow

```javascript
const token = "your-jwt-token";
const workflowId = "01JDQKWF0000000001";

fetch(`/api/v1/workflow/workflows/${workflowId}/`, {
  method: "DELETE",
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => {
    if (response.status === 204) {
      console.log("Workflow deleted successfully");
    } else {
      return response.json().then((data) => {
        console.error("Error:", data.error);
      });
    }
  });
```

---

## Validation Details

### Workflow Fields Validation

- **name_ar** (Arabic name):
  - **Required**: No
  - **Type**: String (CharField)
  - **Maximum length**: 255 characters
  - **Error codes**:
    - `max_length`: "Ensure this field has no more than 255 characters."

- **name_en** (English name):
  - **Required**: No
  - **Type**: String (CharField)
  - **Maximum length**: 255 characters
  - **Error codes**:
    - `max_length`: "Ensure this field has no more than 255 characters."

- **active** (Active status):
  - **Read-only**: Yes
  - **Type**: Boolean
  - **Default**: `true` (automatically set on creation)
  - **Cannot be modified via API**

- **version** (Version number):
  - **Read-only**: Yes
  - **Type**: Integer
  - **Default**: `1` (automatically set on creation)
  - **Cannot be modified via API**

---

## Notes

1. **Workflow Versioning**: The `version` field is used to track workflow structure changes. When steps are added, removed, or reordered, the version should be incremented (this must be done via database or admin interface, not via API). New workflow instances use the latest version, while existing instances remain locked to their submission version. The `version` field is read-only in the API.

2. **Editable Fields**: Only `name_ar` and `name_en` can be set or updated via the API. The `active` and `version` fields are read-only and cannot be modified through API requests.

3. **Authentication**: 
   - All endpoints require authentication with JWT token
   - All endpoints require superuser access (`is_superuser=True`)
   - No permission-based access control is used for these endpoints

4. **Read-only Fields**: `id`, `active`, `version`, `created_at`, and `updated_at` are automatically managed and cannot be set in requests. Only `name_ar` and `name_en` can be modified.

5. **Multilingual Support**: The API supports both English and Arabic for workflow names.

6. **Response Format**: All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`

7. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, and `detail` for each error.

8. **Pagination**: The list endpoint uses limit/offset pagination:
   - Default limit is determined by the pagination class settings
   - Use `limit` and `offset` query parameters to control pagination
   - Response includes pagination metadata: `count`, `next`, `previous`, and `results`
   - `count` represents the total number of workflows available
   - `next` and `previous` contain URLs to navigate between pages (null if no page exists)
   - `results` contains the paginated list of workflow objects
   - Workflows are ordered by creation date (newest first)

9. **Partial Updates**: PATCH endpoint allows partial updates (only provided fields are updated), while PUT requires all fields (but all are optional). Only `name_ar` and `name_en` can be updated.

10. **Delete Endpoint**: DELETE endpoint returns 204 No Content status with empty response body on success, unless the workflow has active instances (returns 400 Bad Request).

11. **Delete Restriction**: You cannot delete a workflow that has active workflow instances (instances with status `"submitted"`, `"active"`, or `"paused"`). You must first complete, cancel, or delete all active workflow instances before deleting the workflow.

12. **Datetime Format**: All datetime fields are in ISO 8601 format (UTC).

13. **ID Format**: Workflow IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers).

14. **Active Status**: The `active` field is read-only and cannot be modified via the API. It is automatically set to `true` on creation. To change the active status, use the database or admin interface.

15. **Field Types**: 
    - Name fields use CharField (max 255 characters)
    - Active field uses BooleanField (read-only)
    - Version field uses IntegerField (read-only)

16. **Ordering**: Workflows are ordered by creation date in descending order (newest first) by default.
