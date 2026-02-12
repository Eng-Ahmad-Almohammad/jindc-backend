# Action API Documentation

This document describes the Action API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/workflow/actions/` (exact base path may vary based on your Django URL configuration).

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
- **GET** `/actions/` - Requires superuser access
- **POST** `/actions/` - Requires superuser access
- **GET** `/actions/<pk>/` - Requires superuser access
- **PUT/PATCH** `/actions/<pk>/` - Requires superuser access
- **DELETE** `/actions/<pk>/` - Requires superuser access

**Access Control:**
- All endpoints require the user to be a superuser (`is_superuser=True`)
- No permission-based access control is used for these endpoints

---

## Action Endpoints

### 1. List Actions

**GET** `/actions/`

**Authentication:** Required (JWT token)

**Access:** Superuser only

Retrieve all actions with pagination. Returns a paginated list of actions ordered by creation date (newest first).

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

- `step` (String, ULID)
  - Filter actions by step ID
  - Optional
  - Must be a valid step ULID
  - Returns only actions belonging to the specified step
  - Example: `?step=01JDQKST0000000001`

**Note:** Filter parameters can be combined with pagination parameters.

**Example Requests:**

- `GET /actions/` - Get first page (default limit)
- `GET /actions/?limit=10&offset=0` - Get first 10 actions
- `GET /actions/?limit=10&offset=10` - Get next 10 actions
- `GET /actions/?step=01JDQKST0000000001` - Get all actions for a specific step
- `GET /actions/?step=01JDQKST0000000001&limit=10&offset=0` - Get first 10 actions for a step with pagination

**Response (200 OK) - With records:**

```json
{
  "success": true,
  "data": {
    "count": 30,
    "next": "http://example.com/api/v1/workflow/actions/?limit=10&offset=10",
    "previous": null,
    "results": [
      {
        "id": "01JDQKAC0000000001",
        "name_ar": "الموافقة",
        "name_en": "Approve",
        "action_type": "step",
        "status": "approved",
        "step": "01JDQKST0000000001",
        "next_step": "01JDQKST0000000002",
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      },
      {
        "id": "01JDQKAC0000000002",
        "name_ar": "الرفض",
        "name_en": "Reject",
        "action_type": "step",
        "status": "rejected",
        "step": "01JDQKST0000000001",
        "next_step": null,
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

- `count`: Integer - Total number of actions available (before pagination)
- `next`: String or null - URL to the next page of results (null if no next page)
- `previous`: String or null - URL to the previous page of results (null if no previous page)
- `results`: Array - Paginated list of action objects

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the action
- `name_ar`: String - Action name in Arabic (max 255 characters, required)
- `name_en`: String - Action name in English (max 255 characters, required)
- `action_type`: String - Type of action: `"step"`, `"complete_application"`, or `"return_to_submitter"` (default: `"step"`)
- `status`: String - Status of the action: `"approved"`, `"cancelled"`, or `"rejected"` (default: `"approved"`)
- `step`: String (ULID) - The step this action belongs to (required)
- `next_step`: String (ULID) or null - The next step to transition to (optional)
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

---

### 2. Create Action

**POST** `/actions/`

**Authentication:** Required (JWT token)

**Access:** Superuser only

Create a new action.

**Request Body:**

```json
{
  "name_ar": "الموافقة",
  "name_en": "Approve",
  "action_type": "step",
  "status": "approved",
  "step": "01JDQKST0000000001",
  "next_step": "01JDQKST0000000002"
}
```

**Validation Rules:**

#### Required Fields:

- `name_ar` (String)
  - Required
  - Maximum length: 255 characters
  - Action name in Arabic
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."

- `name_en` (String)
  - Required
  - Maximum length: 255 characters
  - Action name in English
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."

- `step` (String, ULID)
  - Required
  - Must be a valid step ID
  - The step this action belongs to
  - Error codes:
    - `required`: "This field is required."
    - `does_not_exist`: "Invalid pk \"{value}\" - object does not exist."
    - `incorrect_type`: "Incorrect type. Expected pk value, received {type}."

#### Optional Fields:

- `action_type` (String)
  - Optional
  - Default: `"step"`
  - Choices: `"step"`, `"complete_application"`, `"return_to_submitter"`
  - Type of action
  - Error codes:
    - `invalid_choice`: "Invalid choice: {value}. Expected one of: step, complete_application, return_to_submitter."

- `status` (String)
  - Optional
  - Default: `"approved"`
  - Choices: `"approved"`, `"cancelled"`, `"rejected"`
  - Status of the action
  - Error codes:
    - `invalid_choice`: "Invalid choice: {value}. Expected one of: approved, cancelled, rejected."

- `next_step` (String, ULID or null)
  - Optional
  - Default: `null`
  - Must be a valid step ID if provided
  - The next step to transition to
  - **Important**: `next_step` cannot be the same as `step` (circular reference validation)
  - Error codes:
    - `does_not_exist`: "Invalid pk \"{value}\" - object does not exist."
    - `incorrect_type`: "Incorrect type. Expected pk value, received {type}."
    - `invalid`: "Next step cannot be the same as the current step. This would create a circular reference."

#### Read-Only Fields (Cannot be set in request):

- `id` - Action identifier (automatically generated)
- `created_at` - Creation timestamp (automatically set)
- `updated_at` - Last update timestamp (automatically updated)

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKAC0000000001",
    "name_ar": "الموافقة",
    "name_en": "Approve",
    "action_type": "step",
    "status": "approved",
    "step": "01JDQKST0000000001",
    "next_step": "01JDQKST0000000002",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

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
        "attr": "next_step",
        "code": "invalid",
        "detail": "Next step cannot be the same as the current step. This would create a circular reference."
      }
    ]
  }
}
```

#### 400 Bad Request - Missing required field:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "step",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

---

### 3. Retrieve Action

**GET** `/actions/<pk>/`

**Authentication:** Required (JWT token)

**Access:** Superuser only

**Parameters:**
- `pk` (String, ULID) - The unique identifier of the action

Retrieve a specific action by its ID.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKAC0000000001",
    "name_ar": "الموافقة",
    "name_en": "Approve",
    "action_type": "step",
    "status": "approved",
    "step": "01JDQKST0000000001",
    "next_step": "01JDQKST0000000002",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Responses:**

#### 404 Not Found - Action does not exist:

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

### 4. Update Action

**PUT** `/actions/<pk>/` or **PATCH** `/actions/<pk>/`

**Authentication:** Required (JWT token)

**Access:** Superuser only

**Parameters:**
- `pk` (String, ULID) - The unique identifier of the action

Update an existing action. PUT requires all fields, PATCH allows partial updates.

**Request Body (PUT - all fields required):**

```json
{
  "name_ar": "الموافقة المحدثة",
  "name_en": "Updated Approve",
  "action_type": "step",
  "status": "approved",
  "step": "01JDQKST0000000001",
  "next_step": "01JDQKST0000000002"
}
```

**Request Body (PATCH - partial update):**

```json
{
  "name_en": "Updated Action Name"
}
```

**Validation Rules:**

Same as Create endpoint - all field validation rules apply. The circular reference validation (next_step cannot equal step) is enforced on updates as well.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKAC0000000001",
    "name_ar": "الموافقة المحدثة",
    "name_en": "Updated Approve",
    "action_type": "step",
    "status": "approved",
    "step": "01JDQKST0000000001",
    "next_step": "01JDQKST0000000002",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

**Error Responses:**

Same as Create endpoint, plus:

#### 404 Not Found - Action does not exist:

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

### 5. Delete Action

**DELETE** `/actions/<pk>/`

**Authentication:** Required (JWT token)

**Access:** Superuser only

**Parameters:**
- `pk` (String, ULID) - The unique identifier of the action

Delete an action entry.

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

#### 404 Not Found - Action does not exist:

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

### 1. Retrieve All Actions with Pagination

```javascript
// Get first page
fetch("/api/v1/workflow/actions/?limit=10&offset=0", {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Total actions: ${data.data.count}`);
      console.log("Actions:", data.data.results);
      data.data.results.forEach((action) => {
        console.log(`Action: ${action.name_en} (${action.action_type})`);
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

### 1a. Filter Actions by Step

```javascript
// Get all actions for a specific step
const stepId = "01JDQKST0000000001";
fetch(`/api/v1/workflow/actions/?step=${stepId}`, {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Actions for step ${stepId}:`, data.data.results);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 1b. Filter Actions by Step with Pagination

```javascript
// Get actions for a specific step with pagination
const stepId = "01JDQKST0000000001";
fetch(`/api/v1/workflow/actions/?step=${stepId}&limit=10&offset=0`, {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Total actions for step: ${data.data.count}`);
      console.log("Actions:", data.data.results);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Create Action

```javascript
const actionData = {
  name_ar: "الموافقة",
  name_en: "Approve",
  action_type: "step",
  status: "approved",
  step: "01JDQKST0000000001",
  next_step: "01JDQKST0000000002",
};

const token = "your-jwt-token";

fetch("/api/v1/workflow/actions/", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(actionData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Action created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Create Action Without Next Step (Terminal Action)

```javascript
const terminalActionData = {
  name_ar: "الرفض",
  name_en: "Reject",
  action_type: "complete_application",
  status: "rejected",
  step: "01JDQKST0000000001",
  next_step: null,
};

const token = "your-jwt-token";

fetch("/api/v1/workflow/actions/", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(terminalActionData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Terminal action created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Update Action (Full Update)

```javascript
const updatedActionData = {
  name_ar: "الموافقة المحدثة",
  name_en: "Updated Approve",
  action_type: "step",
  status: "approved",
  step: "01JDQKST0000000001",
  next_step: "01JDQKST0000000003",
};

const token = "your-jwt-token";
const actionId = "01JDQKAC0000000001";

fetch(`/api/v1/workflow/actions/${actionId}/`, {
  method: "PUT",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(updatedActionData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Action updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Partial Update Action

```javascript
const partialUpdate = {
  name_en: "Updated Action Name",
};

const token = "your-jwt-token";
const actionId = "01JDQKAC0000000001";

fetch(`/api/v1/workflow/actions/${actionId}/`, {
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
      console.log("Action partially updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 6. Retrieve Single Action

```javascript
const token = "your-jwt-token";
const actionId = "01JDQKAC0000000001";

fetch(`/api/v1/workflow/actions/${actionId}/`, {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Action:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 7. Delete Action

```javascript
const token = "your-jwt-token";
const actionId = "01JDQKAC0000000001";

fetch(`/api/v1/workflow/actions/${actionId}/`, {
  method: "DELETE",
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => {
    if (response.status === 204) {
      console.log("Action deleted successfully");
    } else {
      return response.json().then((data) => {
        console.error("Error:", data.error);
      });
    }
  });
```

---

## Validation Details

### Action Fields Validation

- **name_ar** (Arabic name):
  - **Required**: Yes
  - **Type**: String (CharField)
  - **Maximum length**: 255 characters
  - **Error codes**:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."

- **name_en** (English name):
  - **Required**: Yes
  - **Type**: String (CharField)
  - **Maximum length**: 255 characters
  - **Error codes**:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."

- **action_type** (Action type):
  - **Required**: No
  - **Type**: String (CharField with choices)
  - **Default**: `"step"`
  - **Choices**: `"step"`, `"complete_application"`, `"return_to_submitter"`
  - **Error codes**:
    - `invalid_choice`: "Invalid choice: {value}. Expected one of: step, complete_application, return_to_submitter."

- **status** (Action status):
  - **Required**: No
  - **Type**: String (CharField with choices)
  - **Default**: `"approved"`
  - **Choices**: `"approved"`, `"cancelled"`, `"rejected"`
  - **Error codes**:
    - `invalid_choice`: "Invalid choice: {value}. Expected one of: approved, cancelled, rejected."

- **step** (Step reference):
  - **Required**: Yes
  - **Type**: String (ULID) - ForeignKey to Step
  - **Error codes**:
    - `required`: "This field is required."
    - `does_not_exist`: "Invalid pk \"{value}\" - object does not exist."
    - `incorrect_type`: "Incorrect type. Expected pk value, received {type}."

- **next_step** (Next step reference):
  - **Required**: No
  - **Type**: String (ULID) or null - ForeignKey to Step
  - **Default**: `null`
  - **Special validation**: Cannot be the same as `step` (circular reference prevention)
  - **Error codes**:
    - `does_not_exist`: "Invalid pk \"{value}\" - object does not exist."
    - `incorrect_type`: "Incorrect type. Expected pk value, received {type}."
    - `invalid`: "Next step cannot be the same as the current step. This would create a circular reference."

---

## Notes

1. **Circular Reference Prevention**: The `next_step` field cannot be the same as the `step` field. This prevents creating actions that would create circular references in the workflow.

2. **Action Types**:
   - `"step"`: Transitions to another step in the workflow
   - `"complete_application"`: Completes the workflow (typically used for terminal actions)
   - `"return_to_submitter"`: Returns the application to the submitter with notes for correction

3. **Status Values**:
   - `"approved"`: Action results in approval
   - `"cancelled"`: Action results in cancellation
   - `"rejected"`: Action results in rejection

4. **Next Step Optional**: The `next_step` field is optional. When `null`, the action typically represents a terminal action (like `complete_application` with reject/cancel status) or a `return_to_submitter` action that doesn't transition to another step.

5. **Authentication**:
   - All endpoints require authentication with JWT token
   - All endpoints require superuser access (`is_superuser=True`)
   - No permission-based access control is used for these endpoints

6. **Read-only Fields**: `id`, `created_at`, and `updated_at` are automatically managed and cannot be set in requests.

7. **Multilingual Support**: The API supports both English and Arabic for action names.

8. **Response Format**: All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`

9. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, and `detail` for each error.

10. **Pagination**: The list endpoint uses limit/offset pagination:
    - Default limit is determined by the pagination class settings
    - Use `limit` and `offset` query parameters to control pagination
    - Response includes pagination metadata: `count`, `next`, `previous`, and `results`
    - `count` represents the total number of actions available
    - `next` and `previous` contain URLs to navigate between pages (null if no page exists)
    - `results` contains the paginated list of action objects
    - Actions are ordered by creation date (newest first)

11. **Filtering**: The list endpoint supports filtering by:
    - `step` (ULID): Filter actions by step ID
    - Filters can be combined with pagination parameters
    - Example: `?step=01JDQKST0000000001&limit=10`

12. **Partial Updates**: PATCH endpoint allows partial updates (only provided fields are updated), while PUT requires all fields.

13. **Delete Endpoint**: DELETE endpoint returns 204 No Content status with empty response body on success.

14. **Datetime Format**: All datetime fields are in ISO 8601 format (UTC).

15. **ID Format**: Action IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers).

16. **Step Relationship**: Each action must belong to a step. The step defines where this action is available in the workflow.

17. **Workflow Flow**: Actions define the transitions between steps in a workflow. An action with a `next_step` creates a transition from the current step to the next step.

18. **Field Types**:
    - Name fields use CharField (max 255 characters)
    - action_type and status fields use CharField with choices
    - step and next_step fields use ForeignKey (ULID strings)

19. **Ordering**: Actions are ordered by creation date in descending order (newest first) by default.
