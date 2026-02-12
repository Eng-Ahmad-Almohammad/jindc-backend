# Step API Documentation

This document describes the Step API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/workflow/steps/` (exact base path may vary based on your Django URL configuration).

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
- **GET** `/steps/` - Requires superuser access
- **POST** `/steps/` - Requires superuser access
- **GET** `/steps/<pk>/` - Requires superuser access
- **PUT/PATCH** `/steps/<pk>/` - Requires superuser access
- **DELETE** `/steps/<pk>/` - Requires superuser access

**Access Control:**
- All endpoints require the user to be a superuser (`is_superuser=True`)
- No permission-based access control is used for these endpoints

---

## Step Endpoints

### 1. List Steps

**GET** `/steps/`

**Authentication:** Required (JWT token)

**Access:** Superuser only

Retrieve all steps with pagination. Returns a paginated list of steps ordered by creation date (newest first).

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
  - Filter steps by workflow ID
  - Optional
  - Must be a valid workflow ULID
  - Returns only steps belonging to the specified workflow
  - Example: `?workflow=01JDQKWF0000000001`

- `is_initial` (Boolean)
  - Filter steps by initial step status
  - Optional
  - Must be `true` or `false` (case-insensitive)
  - Returns only steps that match the initial status
  - Example: `?is_initial=true` - Get only initial steps
  - Example: `?is_initial=false` - Get only non-initial steps

**Note:** Filter parameters can be combined with pagination parameters. Multiple filters can be used together.

**Example Requests:**

- `GET /steps/` - Get first page (default limit)
- `GET /steps/?limit=10&offset=0` - Get first 10 steps
- `GET /steps/?limit=10&offset=10` - Get next 10 steps
- `GET /steps/?workflow=01JDQKWF0000000001` - Get all steps for a specific workflow
- `GET /steps/?is_initial=true` - Get only initial steps
- `GET /steps/?workflow=01JDQKWF0000000001&is_initial=false` - Get non-initial steps for a specific workflow
- `GET /steps/?workflow=01JDQKWF0000000001&limit=10&offset=0` - Get first 10 steps for a workflow with pagination

**Response (200 OK) - With records:**

```json
{
  "success": true,
  "data": {
    "count": 25,
    "next": "http://example.com/api/v1/workflow/steps/?limit=10&offset=10",
    "previous": null,
    "results": [
      {
        "id": "01JDQKST0000000001",
        "workflow": "01JDQKWF0000000001",
        "name_ar": "المراجعة الأولية",
        "name_en": "Initial Review",
        "is_initial": true,
        "role": "01JDQKRL0000000001",
        "x_position": 100.5,
        "y_position": 200.0,
        "action_count": 2,
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      },
      {
        "id": "01JDQKST0000000002",
        "workflow": "01JDQKWF0000000001",
        "name_ar": "الموافقة النهائية",
        "name_en": "Final Approval",
        "is_initial": false,
        "role": "01JDQKRL0000000002",
        "x_position": 300.0,
        "y_position": 200.0,
        "action_count": 1,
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

- `count`: Integer - Total number of steps available (before pagination)
- `next`: String or null - URL to the next page of results (null if no next page)
- `previous`: String or null - URL to the previous page of results (null if no previous page)
- `results`: Array - Paginated list of step objects

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the step
- `workflow`: String (ULID) - The workflow this step belongs to
- `name_ar`: String - Step name in Arabic (max 255 characters, required)
- `name_en`: String - Step name in English (max 255 characters, required)
- `is_initial`: Boolean - Whether this is the initial step of the workflow (default: false)
- `role`: String (ULID) - The role assigned to this step (required)
- `x_position`: Float or null - X coordinate position for frontend visualization (optional)
- `y_position`: Float or null - Y coordinate position for frontend visualization (optional)
- `action_count`: Integer - Number of actions available from this step (read-only)
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

---

### 2. Create Step

**POST** `/steps/`

**Authentication:** Required (JWT token)

**Access:** Superuser only

Create a new step.

**Request Body:**

```json
{
  "workflow": "01JDQKWF0000000001",
  "name_ar": "المراجعة الأولية",
  "name_en": "Initial Review",
  "is_initial": true,
  "role": "01JDQKRL0000000001",
  "x_position": 100.5,
  "y_position": 200.0
}
```

**Validation Rules:**

#### Required Fields:

- `workflow` (String, ULID)
  - Required
  - Must be a valid workflow ID
  - The workflow this step belongs to
  - Error codes:
    - `required`: "This field is required."
    - `does_not_exist`: "Invalid pk \"{value}\" - object does not exist."
    - `incorrect_type`: "Incorrect type. Expected pk value, received {type}."

- `name_ar` (String)
  - Required
  - Maximum length: 255 characters
  - Step name in Arabic
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."

- `name_en` (String)
  - Required
  - Maximum length: 255 characters
  - Step name in English
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."

- `role` (String, ULID)
  - Required
  - Must be a valid role ID
  - The role assigned to this step
  - Error codes:
    - `required`: "This field is required."
    - `does_not_exist`: "Invalid pk \"{value}\" - object does not exist."
    - `incorrect_type`: "Incorrect type. Expected pk value, received {type}."

#### Optional Fields:

- `x_position` (Float or null)
  - Optional
  - X coordinate position for frontend visualization
  - Used to store the step's position when drawn on the frontend
  - Error codes:
    - `invalid`: "A valid number is required."

- `y_position` (Float or null)
  - Optional
  - Y coordinate position for frontend visualization
  - Used to store the step's position when drawn on the frontend
  - Error codes:
    - `invalid`: "A valid number is required."

- `is_initial` (Boolean)
  - Optional
  - Default: `false`
  - Whether this is the initial step of the workflow
  - **Important**: Only one step can be initial per workflow. If you set a step as initial, any other initial step in the same workflow will be automatically set to non-initial.
  - Error codes:
    - `invalid`: "Must be a valid boolean."
    - `invalid_choice`: "Only one step can be initial per workflow. Please set another step as non-initial first."

#### Read-Only Fields (Cannot be set in request):

- `id` - Step identifier (automatically generated)
- `action_count` - Number of actions (automatically calculated, read-only)
- `created_at` - Creation timestamp (automatically set)
- `updated_at` - Last update timestamp (automatically updated)

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKST0000000001",
    "workflow": "01JDQKWF0000000001",
    "name_ar": "المراجعة الأولية",
    "name_en": "Initial Review",
    "is_initial": true,
    "role": "01JDQKRL0000000001",
    "x_position": 100.5,
    "y_position": 200.0,
    "action_count": 0,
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
        "attr": "is_initial",
        "code": "invalid_choice",
        "detail": "Only one step can be initial per workflow. Please set another step as non-initial first."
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
        "attr": "workflow",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

---

### 3. Retrieve Step

**GET** `/steps/<pk>/`

**Authentication:** Required (JWT token)

**Access:** Superuser only

**Parameters:**
- `pk` (String, ULID) - The unique identifier of the step

Retrieve a specific step by its ID.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKST0000000001",
    "workflow": "01JDQKWF0000000001",
    "name_ar": "المراجعة الأولية",
    "name_en": "Initial Review",
    "is_initial": true,
    "role": "01JDQKRL0000000001",
    "x_position": 100.5,
    "y_position": 200.0,
    "action_count": 2,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Responses:**

#### 404 Not Found - Step does not exist:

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

### 4. Update Step

**PUT** `/steps/<pk>/` or **PATCH** `/steps/<pk>/`

**Authentication:** Required (JWT token)

**Access:** Superuser only

**Parameters:**
- `pk` (String, ULID) - The unique identifier of the step

Update an existing step. PUT requires all fields, PATCH allows partial updates.

**Request Body (PUT - all fields required):**

```json
{
  "workflow": "01JDQKWF0000000001",
  "name_ar": "المراجعة الأولية المحدثة",
  "name_en": "Updated Initial Review",
  "is_initial": true,
  "role": "01JDQKRL0000000001",
  "x_position": 150.0,
  "y_position": 250.0
}
```

**Request Body (PATCH - partial update):**

```json
{
  "name_en": "Updated Step Name",
  "x_position": 150.0,
  "y_position": 250.0
}
```

**Validation Rules:**

Same as Create endpoint - all field validation rules apply. When updating `is_initial` to `true`, any other initial step in the same workflow will be automatically set to non-initial.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKST0000000001",
    "workflow": "01JDQKWF0000000001",
    "name_ar": "المراجعة الأولية المحدثة",
    "name_en": "Updated Initial Review",
    "is_initial": true,
    "role": "01JDQKRL0000000001",
    "x_position": 150.0,
    "y_position": 250.0,
    "action_count": 2,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

**Error Responses:**

Same as Create endpoint, plus:

#### 404 Not Found - Step does not exist:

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

### 5. Delete Step

**DELETE** `/steps/<pk>/`

**Authentication:** Required (JWT token)

**Access:** Superuser only

**Parameters:**
- `pk` (String, ULID) - The unique identifier of the step

Delete a step entry.

**Important**: You cannot delete a step that is marked as `is_initial: true`. You must first set another step as initial before deleting the current initial step.

**Response (204 No Content):**

Empty response body with 204 status code.

**Error Responses:**

#### 400 Bad Request - Cannot delete initial step:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "invalid",
        "detail": "Cannot delete initial step. Please set another step as initial first."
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

#### 404 Not Found - Step does not exist:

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

### 1. Retrieve All Steps with Pagination

```javascript
// Get first page
fetch("/api/v1/workflow/steps/?limit=10&offset=0", {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Total steps: ${data.data.count}`);
      console.log("Steps:", data.data.results);
      data.data.results.forEach((step) => {
        console.log(`Step: ${step.name_en} (${step.action_count} actions)`);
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

### 1a. Filter Steps by Workflow

```javascript
// Get all steps for a specific workflow
const workflowId = "01JDQKWF0000000001";
fetch(`/api/v1/workflow/steps/?workflow=${workflowId}`, {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Steps for workflow ${workflowId}:`, data.data.results);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 1b. Filter Steps by Initial Status

```javascript
// Get only initial steps
fetch("/api/v1/workflow/steps/?is_initial=true", {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Initial steps:", data.data.results);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 1c. Combine Filters with Pagination

```javascript
// Get non-initial steps for a specific workflow with pagination
const workflowId = "01JDQKWF0000000001";
fetch(
  `/api/v1/workflow/steps/?workflow=${workflowId}&is_initial=false&limit=10&offset=0`,
  {
    headers: {
      Authorization: `Bearer ${token}`,
    },
  },
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Total non-initial steps: ${data.data.count}`);
      console.log("Steps:", data.data.results);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Create Step

```javascript
const stepData = {
  workflow: "01JDQKWF0000000001",
  name_ar: "المراجعة الأولية",
  name_en: "Initial Review",
  is_initial: true,
  role: "01JDQKRL0000000001",
  x_position: 100.5,
  y_position: 200.0,
};

const token = "your-jwt-token";

fetch("/api/v1/workflow/steps/", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(stepData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Step created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Update Step (Full Update)

```javascript
const updatedStepData = {
  workflow: "01JDQKWF0000000001",
  name_ar: "المراجعة الأولية المحدثة",
  name_en: "Updated Initial Review",
  is_initial: true,
  role: "01JDQKRL0000000001",
  x_position: 150.0,
  y_position: 250.0,
};

const token = "your-jwt-token";
const stepId = "01JDQKST0000000001";

fetch(`/api/v1/workflow/steps/${stepId}/`, {
  method: "PUT",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(updatedStepData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Step updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Partial Update Step

```javascript
const partialUpdate = {
  name_en: "Updated Step Name",
  x_position: 150.0,
  y_position: 250.0,
};

const token = "your-jwt-token";
const stepId = "01JDQKST0000000001";

fetch(`/api/v1/workflow/steps/${stepId}/`, {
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
      console.log("Step partially updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Retrieve Single Step

```javascript
const token = "your-jwt-token";
const stepId = "01JDQKST0000000001";

fetch(`/api/v1/workflow/steps/${stepId}/`, {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Step:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 6. Delete Step

```javascript
const token = "your-jwt-token";
const stepId = "01JDQKST0000000001";

fetch(`/api/v1/workflow/steps/${stepId}/`, {
  method: "DELETE",
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => {
    if (response.status === 204) {
      console.log("Step deleted successfully");
    } else {
      return response.json().then((data) => {
        console.error("Error:", data.error);
      });
    }
  });
```

### 7. Set Step as Initial (Automatically Updates Other Steps)

```javascript
// When setting a step as initial, any other initial step in the same workflow
// will be automatically set to non-initial
const setAsInitial = {
  is_initial: true,
};

const token = "your-jwt-token";
const stepId = "01JDQKST0000000001";

fetch(`/api/v1/workflow/steps/${stepId}/`, {
  method: "PATCH",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(setAsInitial),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Step set as initial:", data.data);
      console.log("Other initial steps in the workflow were automatically updated");
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Validation Details

### Step Fields Validation

- **workflow** (Workflow reference):
  - **Required**: Yes
  - **Type**: String (ULID) - ForeignKey to Workflow
  - **Error codes**:
    - `required`: "This field is required."
    - `does_not_exist`: "Invalid pk \"{value}\" - object does not exist."
    - `incorrect_type`: "Incorrect type. Expected pk value, received {type}."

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

- **is_initial** (Initial step flag):
  - **Required**: No
  - **Type**: Boolean
  - **Default**: `false`
  - **Special validation**: Only one step can be initial per workflow. Setting a step as initial automatically sets other initial steps in the same workflow to non-initial.
  - **Error codes**:
    - `invalid`: "Must be a valid boolean."
    - `invalid_choice`: "Only one step can be initial per workflow. Please set another step as non-initial first."

- **role** (Role reference):
  - **Required**: Yes
  - **Type**: String (ULID) - ForeignKey to Role
  - **Error codes**:
    - `required`: "This field is required."
    - `does_not_exist`: "Invalid pk \"{value}\" - object does not exist."
    - `incorrect_type`: "Incorrect type. Expected pk value, received {type}."

- **x_position** (X coordinate):
  - **Required**: No
  - **Type**: Float or null
  - **Purpose**: X coordinate position for frontend visualization
  - **Error codes**:
    - `invalid`: "A valid number is required."

- **y_position** (Y coordinate):
  - **Required**: No
  - **Type**: Float or null
  - **Purpose**: Y coordinate position for frontend visualization
  - **Error codes**:
    - `invalid`: "A valid number is required."

---

## Notes

1. **Initial Step Constraint**: Only one step can be marked as `is_initial: true` per workflow. When you set a step as initial, the system automatically sets any other initial step in the same workflow to non-initial.

2. **Cannot Delete Initial Steps**: You cannot delete a step that is marked as initial. You must first set another step as initial before deleting the current initial step.

3. **Action Count**: The `action_count` field is read-only and automatically calculated based on the number of actions associated with the step.

4. **Authentication**:
   - All endpoints require authentication with JWT token
   - All endpoints require superuser access (`is_superuser=True`)
   - No permission-based access control is used for these endpoints

5. **Read-only Fields**: `id`, `action_count`, `created_at`, and `updated_at` are automatically managed and cannot be set in requests.

6. **Multilingual Support**: The API supports both English and Arabic for step names.

7. **Response Format**: All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`

8. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, and `detail` for each error.

9. **Pagination**: The list endpoint uses limit/offset pagination:
   - Default limit is determined by the pagination class settings
   - Use `limit` and `offset` query parameters to control pagination
   - Response includes pagination metadata: `count`, `next`, `previous`, and `results`
   - `count` represents the total number of steps available
   - `next` and `previous` contain URLs to navigate between pages (null if no page exists)
   - `results` contains the paginated list of step objects
   - Steps are ordered by creation date (newest first)

10. **Filtering**: The list endpoint supports filtering by:
    - `workflow` (ULID): Filter steps by workflow ID
    - `is_initial` (Boolean): Filter steps by initial status (`true` or `false`)
    - Filters can be combined with each other and with pagination parameters
    - Example: `?workflow=01JDQKWF0000000001&is_initial=true&limit=10`

11. **Partial Updates**: PATCH endpoint allows partial updates (only provided fields are updated), while PUT requires all fields.

12. **Delete Endpoint**: DELETE endpoint returns 204 No Content status with empty response body on success, unless the step is initial (returns 400 Bad Request).

13. **Datetime Format**: All datetime fields are in ISO 8601 format (UTC).

14. **ID Format**: Step IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers).

15. **Workflow Relationship**: Each step must belong to a workflow. The workflow cannot be changed after creation (it's part of the step's identity).

16. **Role Assignment**: Each step must have a role assigned. This role determines who can perform actions at this step.

17. **Field Types**:
    - Name fields use CharField (max 255 characters)
    - is_initial field uses BooleanField
    - workflow and role fields use ForeignKey (ULID strings)
    - x_position and y_position fields use FloatField (for frontend visualization)

18. **Ordering**: Steps are ordered by creation date in descending order (newest first) by default.

19. **Position Fields**: The `x_position` and `y_position` fields are optional and used to store the step's position when drawn on the frontend workflow visualization. These fields can be set during creation or updated later to reposition steps in the UI.
