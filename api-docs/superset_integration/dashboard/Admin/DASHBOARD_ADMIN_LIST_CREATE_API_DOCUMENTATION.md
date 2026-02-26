# Dashboard Admin List & Create API Documentation

This document describes the admin Dashboard list and create endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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
  - `superset_integration.dashboard.write_dashboard` for POST requests

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Dashboard Admin Endpoints

### 1. List Dashboards

**GET** `/admin/dashboards/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dashboard.read_dashboard` with `EMPLOYEE` access context

List all dashboards with pagination, filtering, and search capabilities. Returns dashboards visible to the current user based on sharing rules.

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

- `section_id` (String)

  - Filter by section ContentNode ID
  - Optional
  - Must be a valid ContentNode ID with type `"section"`
  - Returns dashboards placed on the specified section
  - No error codes (optional field)

- `workflow_status` (String)

  - Filter by workflow status from Dashboard perspective
  - Optional
  - Valid values:
    - `"published"`: completed workflow
    - `"draft"`: no workflow instance yet OR returned to submitter
    - `"submitted"`: submitted and waiting to be claimed
    - `"under_review"`: active or paused workflow
    - `"rejected"`: cancelled workflow
  - Example: `?workflow_status=draft`

- `shared_with_user_id` (String)
  - Filter by user ID to find dashboards shared with a specific user
  - Optional
  - Must be a valid user ID
  - Returns dashboards where the specified user is in `shared_with_users`
  - No error codes (optional field)

**Validation Rules:**

#### Query Parameter Validation:

1. **Pagination Validation**:

   - `limit`: Must be positive integer. Invalid values default to 20
   - `offset`: Must be non-negative integer. Invalid values default to 0

2. **Filter Validation**:
   - `section_id`: Must be a valid ContentNode ID with type `"section"` (if provided)
   - `workflow_status`: Must be one of: `"published"`, `"draft"`, `"submitted"`, `"under_review"`, `"rejected"` (if provided)
   - `shared_with_user_id`: Must be a valid user ID (if provided)

#### Business Rules:

1. **Visibility Rules**:

   - Open dashboards (no `shared_with_users`) are visible to all users with read permission
   - Shared dashboards are visible only to:
     - Creator (`created_by`)
     - Users in `shared_with_users`
     - Superusers
   - Superusers can see all dashboards

2. **Workflow Status Filtering**:

   - `published`: includes latest published Dashboard versions only
   - `draft`: includes Dashboards with no workflow instance and returned-to-submitter Dashboards (workflow status=`draft`)
   - `submitted`: includes Dashboards with workflow status=`submitted`
   - `under_review`: includes Dashboards with workflow status in `active`, `paused`
   - `rejected`: includes Dashboards with workflow status=`cancelled`

3. **Section Filtering**:
   - `section_id`: Filters dashboards by the section ContentNode they are placed on
   - Only returns dashboards where `content_type` is ContentNode and `object_id` matches the section ID

4. **Pagination**:
   - Uses limit/offset pagination
   - Response includes `count`, `next`, `previous`, and `results`

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 25,
    "next": "http://example.com/api/v1/superset/admin/dashboards/?limit=20&offset=20",
    "previous": null,
    "results": [
      {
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
    ]
  }
}
```

**Field Descriptions:**

- `count`: Integer - Total number of dashboards matching the filters
- `next`: String (nullable) - URL to the next page of results, or `null` if no next page
- `previous`: String (nullable) - URL to the previous page of results, or `null` if no previous page
- `results`: Array - List of dashboard objects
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

---

### 2. Create Dashboard

**POST** `/admin/dashboards/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dashboard.write_dashboard` with `EMPLOYEE` access context

Create a new Dashboard with a section placement. The system will automatically enable embedding in Superset and fetch dashboard details if `superset_dashboard_id_en` is provided.

**Request Body:**

```json
{
  "name_en": "Population Dashboard",
  "name_ar": "لوحة معلومات السكان",
  "description_en": "Dashboard showing population statistics",
  "description_ar": "لوحة معلومات تعرض إحصائيات السكان",
  "superset_dashboard_id_en": "123",
  "superset_dashboard_id_ar": null,
  "entity_id": "01JDQKSECTION0000000001",
  "shared_with_users": []
}
```

**Validation Rules:**

#### Required Fields:

- `entity_id` (String)

  - Must be provided for create (POST)
  - Must be a valid ContentNode ID with type `"section"`
  - The section must be published
  - Each section can have only one dashboard (one-to-one relationship)
  - Error codes:
    - `required`: "Entity ID is required for creating a dashboard"
    - `invalid`: "ContentNode with id '{entity_id}' is not a section" or "ContentNode with id '{entity_id}' not found" or "Cannot create a dashboard under an unpublished section. The section must be published first." or "This section already has a dashboard. Each section can only have one dashboard."

#### Optional Fields:

- `name_en` (String)

  - Optional
  - Maximum length: 255 characters
  - If not provided and `superset_dashboard_id_en` is provided, will be auto-filled from Superset dashboard title
  - Error codes:
    - `max_length`: "Ensure this field has no more than 255 characters."

- `name_ar` (String)

  - Optional
  - Maximum length: 255 characters
  - If not provided and `superset_dashboard_id_en` is provided, will default to `name_en`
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

- `superset_dashboard_id_en` (String, required)

  - Required
  - Must be a valid integer (Superset dashboard ID)
  - Dashboard must exist in Superset
  - Must be unique among published dashboards (no other published dashboard can use the same `superset_dashboard_id_en`)
  - The system will:
    - Validate the dashboard exists in Superset
    - Enable embedding and generate `embed_uuid`
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Dashboard ID must be a valid integer." or "Dashboard not found in Superset" or "Another published dashboard already uses this Superset dashboard ID."

- `superset_dashboard_id_ar` (String, optional)

  - Optional
  - Must be a valid integer (Superset dashboard ID) if provided
  - Dashboard must exist in Superset
  - Must be unique among published dashboards (no other published dashboard can use the same `superset_dashboard_id_ar`)
  - Error codes:
    - `invalid`: "Dashboard ID must be a valid integer." or "Dashboard not found in Superset" or "Another published dashboard already uses this Superset dashboard ID."
    - Auto-fill `name_en` and `name_ar` if not provided
  - Error codes:
    - `invalid`: "Dashboard ID must be a valid integer." or "Dashboard not found in Superset" or "Another published dashboard already uses this Superset dashboard ID."

- `shared_with_users` (Array)
  - Optional
  - Array of user IDs (strings)
  - Users who will have access to this dashboard when sharing is restricted
  - Mutually exclusive with `entity_id` placement (cannot have both entity placement and user sharing)
  - Error codes:
    - `invalid`: "Invalid user ID" (if user doesn't exist)

#### Business Rules:

1. **Entity Validation**:

   - `entity_id` must be a ContentNode with type `"section"`
   - The section must be published (`is_published=True`)
   - Each section can have only one dashboard (one-to-one relationship enforced)

2. **Superset Integration**:

   - If `superset_dashboard_id_en` is provided:
     - System validates the dashboard exists in Superset
     - System enables embedding and generates `embed_uuid`
     - System auto-fills `name_en` from Superset dashboard title if not provided
     - System auto-fills `name_ar` from `name_en` if not provided

3. **Published Uniqueness**:
   - No two published dashboards can have the same `superset_dashboard_id_en` or `superset_dashboard_id_ar`
   - This check is performed during creation and update

4. **User Sharing**:
   - `shared_with_users` allows restricting dashboard access to specific users
   - When `shared_with_users` is set, the dashboard is not placed on a section
   - Mutually exclusive with `entity_id` placement

**Response (201 Created):**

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

**Error Responses:**

#### 400 Bad Request - Validation Error:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "entity_id",
        "code": "required",
        "detail": "Entity ID is required for creating a dashboard"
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

#### 400 Bad Request - Unpublished Section:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "entity_id",
        "code": "invalid",
        "detail": "Cannot create a dashboard under an unpublished section. The section must be published first."
      }
    ]
  }
}
```

#### 400 Bad Request - Section Already Has Dashboard:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "entity_id",
        "code": "invalid",
        "detail": "This section already has a dashboard. Each section can only have one dashboard."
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

#### 500 Internal Server Error - Superset API failure:

```json
{
  "success": false,
  "error": {
    "type": "server_error",
    "errors": [
      {
        "attr": null,
        "code": "server_error",
        "detail": "Failed to publish dashboard: <error_message>"
      }
    ]
  }
}
```

---

## Example Use Cases

### 1. List All Dashboards with Pagination

```javascript
fetch("/api/v1/superset/admin/dashboards/?limit=10&offset=0", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Dashboards:", data.data.results);
    console.log("Total:", data.data.count);
  });
```

### 2. Filter by Section

```javascript
const sectionId = "01JDQKSECTION0000000001";
fetch(`/api/v1/superset/admin/dashboards/?section_id=${sectionId}`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Section dashboards:", data.data.results);
  });
```

### 3. Filter by Workflow Status

```javascript
fetch("/api/v1/superset/admin/dashboards/?workflow_status=draft", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Draft dashboards:", data.data.results);
  });
```

### 4. Filter by Shared User

```javascript
const userId = "user123";
fetch(`/api/v1/superset/admin/dashboards/?shared_with_user_id=${userId}`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Shared dashboards:", data.data.results);
  });
```

### 5. Combined Filters

```javascript
fetch(
  "/api/v1/superset/admin/dashboards/?section_id=01JDQKSECTION0000000001&workflow_status=draft&limit=20&offset=0",
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  }
)
  .then((response) => response.json())
  .then((data) => {
    console.log("Filtered dashboards:", data.data.results);
  });
```

### 6. Create a Dashboard

```javascript
const dashboardData = {
  name_en: "Population Dashboard",
  name_ar: "لوحة معلومات السكان",
  description_en: "Dashboard showing population statistics",
  description_ar: "لوحة معلومات تعرض إحصائيات السكان",
  superset_dashboard_id_en: "123",
  superset_dashboard_id_ar: null,
  entity_id: "01JDQKSECTION0000000001",
  shared_with_users: [],
};

fetch("/api/v1/superset/admin/dashboards/", {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(dashboardData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Dashboard created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 7. Create Dashboard with Auto-filled Names

```javascript
// Only provide superset_dashboard_id_en and entity_id
// System will auto-fill name_en and name_ar from Superset
const dashboardData = {
  superset_dashboard_id_en: "123",
  entity_id: "01JDQKSECTION0000000001",
};

fetch("/api/v1/superset/admin/dashboards/", {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(dashboardData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Dashboard created with auto-filled names:", data.data);
    } else {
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
   - `superset_integration.dashboard.write_dashboard` for POST requests
5. Response format uses limit/offset pagination
6. Dashboard placement is restricted to sections only (`entity_type` must be `"section"`)
7. Each section can have only one dashboard (one-to-one relationship)
8. The section must be published before a dashboard can be created on it
9. `superset_dashboard_id_en` is required and must be unique among published dashboards
10. `superset_dashboard_id_ar` is optional and must be unique among published dashboards if provided
11. If `superset_dashboard_id_en` is provided, the system automatically enables embedding and generates `embed_uuid`
11. `workflow_status` filter values:
    - `published`: completed workflow
    - `draft`: no workflow instance OR returned to submitter
    - `submitted`: submitted and waiting to be claimed
    - `under_review`: active or paused workflow
    - `rejected`: cancelled workflow
12. Dashboard visibility is controlled by `shared_with_users`:
    - Empty `shared_with_users` means the dashboard is open to all users with read permission
    - Non-empty `shared_with_users` restricts access to creator, shared users, and superusers
13. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
14. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
