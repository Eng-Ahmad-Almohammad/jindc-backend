# Dashboard Admin Retrieve, Update & Delete API Documentation

This document describes the admin Dashboard retrieve, update, and delete endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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
  - `superset_integration.dashboard.read_dashboard` for GET requests
  - `superset_integration.dashboard.write_dashboard` for PUT/PATCH requests
  - `superset_integration.dashboard.write_dashboard` for DELETE requests

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Dashboard Admin Endpoints

### 1. Retrieve Dashboard

**GET** `/admin/dashboards/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dashboard.read_dashboard` with `EMPLOYEE` access context

Retrieve a specific Dashboard by its ID. Returns dashboard details including entity information and sharing settings.

**Path Parameters:**

- `id` (String, required)
  - Dashboard ID (ULID format)
  - Must be a valid Dashboard ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKDASH00000000001",
    "name_en": "Population Dashboard",
    "name_ar": "لوحة معلومات السكان",
    "description_en": "Dashboard showing population statistics",
    "description_ar": "لوحة معلومات تعرض إحصائيات السكان",
    "superset_dashboard_id_en": "123",
    "superset_dashboard_id_ar": null,
    "embed_uuid_en": "abc123-def456-ghi789",
    "embed_uuid_ar": "abc123-def456-ghi789",
    "status": "draft",
    "created_by": {
      "id": "user123",
      "username": "john.doe",
      "first_name": "John",
      "last_name": "Doe"
    },
    "shared_with_users": [],
    "entity_type": "section",
    "entity_id": "01JDQKSECTION0000000001",
    "entity_info": {
      "id": "01JDQKSECTION0000000001",
      "type": "section",
      "name_en": "Demographics",
      "name_ar": "التركيبة السكانية"
    },
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the dashboard
- `name_en`: String - Dashboard name in English
- `name_ar`: String - Dashboard name in Arabic
- `description_en`: String (nullable) - Dashboard description in English
- `description_ar`: String (nullable) - Dashboard description in Arabic
- `superset_dashboard_id_en`: String - ID of the Superset dashboard (English)
- `superset_dashboard_id_ar`: String (nullable) - ID of the Superset dashboard (Arabic, optional)
- `embed_uuid_en`: String (nullable) - Superset embed UUID for embedding the dashboard
- `embed_uuid_ar`: String (nullable) - Superset embed UUID for embedding the dashboard
- `status`: String - Dashboard workflow status:
  - `"draft"` when Dashboard has no workflow instance or was returned to submitter
  - `"submitted"` when waiting for claim
  - `"active"` / `"paused"` during review
  - `"completed"` when published
  - `"cancelled"` when rejected
- `created_by`: Object (nullable) - User who created the dashboard
  - `id`: String - User ID
  - `username`: String - Username
  - `first_name`: String - First name
  - `last_name`: String - Last name
- `shared_with_users`: Array - List of users who have access to this dashboard (when sharing is restricted)
- `entity_type`: String - Type of entity this dashboard belongs to: `"section"` (only sections are supported)
- `entity_id`: String - ID of the entity (section ContentNode ID)
- `entity_info`: Object (nullable) - Additional information about the entity
  - `id`: String - Entity ID
  - `type`: String - Entity type (e.g., `"section"`)
  - `name_en`: String - Entity name in English
  - `name_ar`: String - Entity name in Arabic
- `created_at`: String - ISO 8601 datetime
- `updated_at`: String - ISO 8601 datetime

**Error Responses:**

#### 404 Not Found - Dashboard does not exist:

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

### 2. Update Dashboard

**PUT** `/admin/dashboards/<id>/` (Full Update)

**PATCH** `/admin/dashboards/<id>/` (Partial Update)

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dashboard.write_dashboard` with `EMPLOYEE` access context

Update a specific Dashboard. PUT requires all fields, PATCH allows partial updates.

**Workflow rule:** Dashboard cannot be updated while workflow status is `submitted`, `active`, or `paused`. If the dashboard is published (workflow status=`completed`), updating it will create a new version.

**Path Parameters:**

- `id` (String, required)
  - Dashboard ID (ULID format)
  - Must be a valid Dashboard ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Request Body:**

#### PUT (Full Update) - All fields required:

```json
{
  "name_en": "Updated Population Dashboard",
  "name_ar": "لوحة معلومات السكان المحدثة",
  "description_en": "Updated dashboard showing population statistics",
  "description_ar": "لوحة معلومات محدثة تعرض إحصائيات السكان",
  "superset_dashboard_id_en": "123",
  "entity_id": "01JDQKSECTION0000000001",
  "shared_with_users": []
}
```

#### PATCH (Partial Update) - Only include fields to update:

```json
{
  "name_en": "Updated Population Dashboard",
  "description_en": "Updated dashboard showing population statistics"
}
```

**Validation Rules:**

#### Required Fields (PUT only):

- `entity_id` (String)

  - Required for PUT, optional for PATCH
  - Must be a valid ContentNode ID with type `"section"`
  - The section must be published
  - Each section can have only one dashboard (one-to-one relationship)
  - For PATCH: If not provided, the existing entity relationship is preserved
  - Error codes:
    - `required`: "Entity ID is required for full update (PUT)"
    - `invalid`: "ContentNode with id '{entity_id}' is not a section" or "ContentNode with id '{entity_id}' not found" or "Cannot create a dashboard under an unpublished section. The section must be published first." or "This section already has a dashboard. Each section can only have one dashboard."

#### Optional Fields:

- `name_en` (String)

  - Optional
  - Maximum length: 255 characters
  - Error codes:
    - `max_length`: "Ensure this field has no more than 255 characters."

- `name_ar` (String)

  - Optional
  - Maximum length: 255 characters
  - Error codes:
    - `max_length`: "Ensure this field has no more than 255 characters."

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

- `superset_dashboard_id_en` (String)

  - Optional (for updates)
  - Must be a valid integer (Superset dashboard ID)
  - Dashboard must exist in Superset
  - Must be unique among published dashboards (no other published dashboard can use the same `superset_dashboard_id_en`)
  - Error codes:
    - `invalid`: "Dashboard ID must be a valid integer." or "Dashboard not found in Superset" or "Another published dashboard already uses this Superset dashboard ID."

- `superset_dashboard_id_ar` (String, optional)

  - Optional
  - Must be a valid integer (Superset dashboard ID) if provided
  - Dashboard must exist in Superset
  - Must be unique among published dashboards (no other published dashboard can use the same `superset_dashboard_id_ar`)
  - Error codes:
    - `invalid`: "Dashboard ID must be a valid integer." or "Dashboard not found in Superset" or "Another published dashboard already uses this Superset dashboard ID."

- `shared_with_users` (Array)
  - Optional
  - Array of user IDs (strings)
  - Users who will have access to this dashboard when sharing is restricted
  - Mutually exclusive with `entity_id` placement (cannot have both entity placement and user sharing)
  - Error codes:
    - `invalid`: "Invalid user ID" (if user doesn't exist)

#### Read-Only Fields (Cannot be updated):

- `id` - Dashboard identifier
- `created_at` - Creation timestamp
- `updated_at` - Last update timestamp (automatically updated)
- `embed_uuid` - Superset embed UUID (automatically generated when `superset_dashboard_id_en` is set)

#### Business Rules:

1. **Workflow Lock Guards**:

   - Dashboard cannot be updated if workflow status is `submitted`, `active`, or `paused`
   - Returns 400 Bad Request with error code `workflow_locked` if attempted
   - Error message: "Cannot update Dashboard while it is in workflow review. Withdraw or cancel the workflow first."

2. **Versioning for Published Dashboards**:

   - If workflow status is `completed` (published), updating the dashboard creates a new version
   - The old version is archived (`is_archived=True`)
   - The new version has incremented `version_number`
   - The new version is submitted to workflow automatically

3. **Entity Validation** (if `entity_id` is provided):

   - `entity_id` must be a ContentNode with type `"section"`
   - The section must be published (`is_published=True`)
   - Each section can have only one dashboard (one-to-one relationship enforced)
   - For PATCH: If `entity_id` is not provided, the existing entity relationship is preserved

4. **Superset Integration** (if `superset_dashboard_id_en` is provided):

   - System validates the dashboard exists in Superset
   - System enables embedding and generates `embed_uuid` if not already set
   - System does not auto-fill `name_en` or `name_ar` on update (only on create)

5. **Published Uniqueness**:
   - No two published dashboards can have the same `superset_dashboard_id_en` or `superset_dashboard_id_ar`
   - This check is performed during update

6. **User Sharing**:
   - `shared_with_users` allows restricting dashboard access to specific users
   - When `shared_with_users` is set, the dashboard is not placed on a section
   - Mutually exclusive with `entity_id` placement

7. **Partial Update (PATCH)**:
   - Only provided fields are updated
   - Omitted fields remain unchanged
   - `entity_id` can be omitted to preserve existing entity relationship

8. **Full Update (PUT)**:
   - All fields must be provided
   - Missing fields will cause validation errors

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKDASH00000000001",
    "name_en": "Updated Population Dashboard",
    "name_ar": "لوحة معلومات السكان المحدثة",
    "description_en": "Updated dashboard showing population statistics",
    "description_ar": "لوحة معلومات محدثة تعرض إحصائيات السكان",
    "superset_dashboard_id_en": "123",
    "superset_dashboard_id_ar": null,
    "embed_uuid_en": "abc123-def456-ghi789",
    "embed_uuid_ar": "abc123-def456-ghi789",
    "status": "draft",
    "created_by": {
      "id": "user123",
      "username": "john.doe",
      "first_name": "John",
      "last_name": "Doe"
    },
    "shared_with_users": [],
    "entity_type": "section",
    "entity_id": "01JDQKSECTION0000000001",
    "entity_info": {
      "id": "01JDQKSECTION0000000001",
      "type": "section",
      "name_en": "Demographics",
      "name_ar": "التركيبة السكانية"
    },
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
        "detail": "Cannot update Dashboard while it is in workflow review. Withdraw or cancel the workflow first."
      }
    ]
  }
}
```

#### 400 Bad Request - Invalid Section:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "entity_id",
        "code": "invalid",
        "detail": "ContentNode with id '01JDQKSECTION0000000001' is not a section"
      }
    ]
  }
}
```

#### 400 Bad Request - Duplicate Published Dashboard ID:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "superset_dashboard_id_en",
        "code": "invalid",
        "detail": "Another published dashboard already uses this Superset dashboard ID."
      }
    ]
  }
}
```

#### 404 Not Found - Dashboard does not exist:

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

### 3. Delete Dashboard

**DELETE** `/admin/dashboards/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dashboard.write_dashboard` with `EMPLOYEE` access context

Delete a specific Dashboard. The dashboard must not be in workflow review.

**Workflow rule:** Dashboard cannot be deleted while workflow status is `submitted`, `active`, or `paused`.

**Path Parameters:**

- `id` (String, required)
  - Dashboard ID (ULID format)
  - Must be a valid Dashboard ID that exists in the system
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
        "detail": "Cannot delete Dashboard while it is in workflow review. Withdraw or cancel the workflow first."
      }
    ]
  }
}
```

#### 404 Not Found - Dashboard does not exist:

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

### 1. Retrieve a Dashboard

```javascript
const dashboardId = "01JDQKDASH00000000001";
fetch(`/api/v1/superset/admin/dashboards/${dashboardId}/`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Dashboard:", data.data);
  });
```

### 2. Update Dashboard (Full Update - PUT)

```javascript
const dashboardId = "01JDQKDASH00000000001";
const dashboardData = {
  name_en: "Updated Population Dashboard",
  name_ar: "لوحة معلومات السكان المحدثة",
  description_en: "Updated dashboard showing population statistics",
  description_ar: "لوحة معلومات محدثة تعرض إحصائيات السكان",
  superset_dashboard_id_en: "123",
  entity_id: "01JDQKSECTION0000000001",
  shared_with_users: [],
};

fetch(`/api/v1/superset/admin/dashboards/${dashboardId}/`, {
  method: "PUT",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(dashboardData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Dashboard updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Update Dashboard (Partial Update - PATCH)

```javascript
const dashboardId = "01JDQKDASH00000000001";
const dashboardData = {
  name_en: "Updated Population Dashboard",
  description_en: "Updated dashboard showing population statistics",
};

fetch(`/api/v1/superset/admin/dashboards/${dashboardId}/`, {
  method: "PATCH",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(dashboardData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Dashboard updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Delete a Dashboard

```javascript
const dashboardId = "01JDQKDASH00000000001";
fetch(`/api/v1/superset/admin/dashboards/${dashboardId}/`, {
  method: "DELETE",
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => {
    if (response.status === 204) {
      console.log("Dashboard deleted successfully");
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
2. Dashboard IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. The endpoint requires `EMPLOYEE` access context
4. Permissions required:
   - `superset_integration.dashboard.read_dashboard` for GET requests
   - `superset_integration.dashboard.write_dashboard` for PUT/PATCH/DELETE requests
5. Dashboard placement is restricted to sections only (`entity_type` must be `"section"`)
6. Each section can have only one dashboard (one-to-one relationship)
7. The section must be published before a dashboard can be created/updated on it
8. `superset_dashboard_id_en` must be unique among published dashboards
9. `superset_dashboard_id_ar` must be unique among published dashboards if provided
9. **Workflow Lock Rules**:
   - Dashboard cannot be updated or deleted if workflow status is `submitted`, `active`, or `paused`
   - Returns 400 Bad Request with error code `workflow_locked` if attempted
10. **Versioning Behavior**:
    - If a published dashboard (workflow status=`completed`) is updated, a new version is created
    - The old version is archived (`is_archived=True`)
    - The new version has incremented `version_number`
    - The new version is automatically submitted to workflow
11. **Ownership**: Only the creator (`created_by`) or superusers can update/delete dashboards
12. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
13. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
