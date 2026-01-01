# Dashboard List & Create API Documentation

This document describes the dashboard list and create endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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
  - `superset_integration.dashboard.view_dashboard` for GET requests
  - `superset_integration.dashboard.create_dashboard` for POST requests

### Authentication Header

All authenticated requests must include:

```text
Authorization: Bearer <access_token>
```

---

## Dashboard Endpoints

### 1. List Dashboards

**GET** `/dashboards/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dashboard.view_dashboard` with `EMPLOYEE` access context

List all dashboards with optional filtering by section ID and published status.

### Query Parameters

#### Optional Parameters

- `section_id` (String)

  - Filter by section ContentNode ID
  - ULID format
  - Must be a valid section ContentNode ID
  - If the ID doesn't exist or is not a section, returns empty results
  - No error codes (optional field)

- `is_published` (Boolean)

  - Filter by published status
  - Optional
  - Values: `true`, `false`, `1`, `0`
  - No error codes (optional field)

### Validation Rules

#### Query Parameter Validation

1. **section_id Validation**

   - Optional parameter
   - Must be a valid ULID
   - Must correspond to an existing ContentNode of type "section"
   - If invalid or not a section, returns empty results (no error)

2. **is_published Validation**

   - Optional boolean filter
   - Filters dashboards by their published status

#### Business Rules

1. **Section Filtering**

   - `section_id`: Returns dashboards associated with the specified section
   - If section doesn't exist or is not a section type, returns empty array
   - Each section can have only one dashboard (one-to-one relationship)

2. **Entity Type**

   - All dashboards are associated with sections
   - The response includes `entity_type` field which will always be `"section"`
   - The `entity_info` contains section information: `{id, type, name_en, name_ar}`

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "id": "01KDWN24ES262ZAKER5ATD945A",
      "name_en": "Economic Dashboard",
      "name_ar": "لوحة الاقتصاد",
      "description_en": "Economic indicators dashboard",
      "description_ar": "لوحة مؤشرات اقتصادية",
      "superset_dashboard_id": "123",
      "embed_uuid": "550e8400-e29b-41d4-a716-446655440000",
      "is_published": true,
      "entity_type": "section",
      "entity_id": "01KDWN24ES262ZAKER5ATD945X",
      "entity_info": {
        "id": "01KDWN24ES262ZAKER5ATD945X",
        "type": "section",
        "name_en": "GDP Statistics",
        "name_ar": "إحصائيات الناتج المحلي"
      },
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-15T10:30:00Z"
    }
  ]
}
```

### Field Descriptions

- `id`: String (ULID) - Unique identifier for the dashboard
- `name_en`: String - Dashboard name in English
- `name_ar`: String - Dashboard name in Arabic
- `description_en`: String (nullable) - Dashboard description in English
- `description_ar`: String (nullable) - Dashboard description in Arabic
- `superset_dashboard_id`: String - Superset dashboard ID
- `embed_uuid`: String (nullable) - UUID for embedding the dashboard in Superset
- `is_published`: Boolean - Whether the dashboard is published
- `entity_type`: String - Type of entity (always `"section"` for dashboards)
- `entity_id`: String - ID of the associated section
- `entity_info`: Object (nullable) - Information about the associated section
  - Structure: `{id, type, name_en, name_ar}`
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

### Error Responses

#### 401 Unauthorized - Missing or invalid authentication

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

#### 403 Forbidden - Missing permission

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

### 2. Create Dashboard

**POST** `/dashboards/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dashboard.create_dashboard` with `EMPLOYEE` access context

Create a new dashboard and optionally enable embedding in Superset.

**Request Body:**

```json
{
  "name_en": "Economic Dashboard",
  "name_ar": "لوحة الاقتصاد",
  "description_en": "Economic indicators dashboard",
  "description_ar": "لوحة مؤشرات اقتصادية",
  "superset_dashboard_id": "123",
  "is_published": false,
  "entity_id": "01KDWN24ES262ZAKER5ATD945X"
}
```

### Create Validation Rules

#### Required Fields

- `entity_id` (String)
  - Required for POST (create)
  - Section ContentNode ID (ULID format)
  - Must be a valid ContentNode that exists in the system
  - Must be of type "section"
  - Each section can have only one dashboard (one-to-one relationship)
  - Error codes:
    - `required`: "Entity ID is required for creating a dashboard"
    - `invalid`: "ContentNode with id '{entity_id}' not found"
    - `invalid`: "ContentNode with id '{entity_id}' is not a section"
    - `invalid`: "This section already has a dashboard. Each section can only have one dashboard."

#### Optional Fields

- `name_en` (String)

  - Dashboard name in English
  - If not provided and `superset_dashboard_id` is provided, will be set from Superset dashboard title
  - Maximum length: 255 characters
  - Error codes:
    - `max_length`: "Ensure this field has no more than 255 characters."

- `name_ar` (String)

  - Dashboard name in Arabic
  - If not provided and `superset_dashboard_id` is provided, will be set from `name_en` or Superset dashboard title
  - Maximum length: 255 characters
  - Error codes:
    - `max_length`: "Ensure this field has no more than 255 characters."

- `description_en` (String)

  - Dashboard description in English
  - Optional
  - Maximum length: 1000 characters
  - Error codes:
    - `max_length`: "Ensure this field has no more than 1000 characters."

- `description_ar` (String)

  - Dashboard description in Arabic
  - Optional
  - Maximum length: 1000 characters
  - Error codes:
    - `max_length`: "Ensure this field has no more than 1000 characters."

- `superset_dashboard_id` (String)

  - Superset dashboard ID
  - Optional, but recommended
  - Must be a valid integer
  - Dashboard must exist in Superset
  - Must be unique (not already published)
  - If provided, enables embedding in Superset and retrieves embed UUID
  - If provided, automatically sets `name_en` and `name_ar` from Superset if not provided
  - Error codes:
    - `invalid`: "Dashboard ID must be a valid integer."
    - `invalid`: "Dashboard not found in Superset"
    - `invalid`: "Dashboard already published"

- `is_published` (Boolean)
  - Whether the dashboard is published
  - Default: `false`
  - If `superset_dashboard_id` is provided, defaults to `false` (can be published later)
  - Error codes:
    - `invalid`: "Must be a valid boolean."

### Create Business Rules

1. **Superset Integration** (if `superset_dashboard_id` is provided)

   - Validates the dashboard exists in Superset
   - Enables embedding in Superset and retrieves `embed_uuid`
   - Automatically sets `name_en` from Superset dashboard title if not provided
   - Automatically sets `name_ar` from `name_en` if not provided
   - Checks that the dashboard is not already published (by `superset_dashboard_id`)

2. **Section Validation**

   - `entity_id` must be a valid ContentNode
   - ContentNode must be of type "section"
   - Each section can have only one dashboard (one-to-one relationship)

3. **Name Auto-fill**
   - If `superset_dashboard_id` is provided and `name_en` is not provided, it will be set from Superset
   - If `superset_dashboard_id` is provided and `name_ar` is not provided, it will be set from `name_en` or Superset title

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01KDWN24ES262ZAKER5ATD945A",
    "name_en": "Economic Dashboard",
    "name_ar": "لوحة الاقتصاد",
    "description_en": "Economic indicators dashboard",
    "description_ar": "لوحة مؤشرات اقتصادية",
    "superset_dashboard_id": "123",
    "embed_uuid": "550e8400-e29b-41d4-a716-446655440000",
    "is_published": false,
    "entity_type": "section",
    "entity_id": "01KDWN24ES262ZAKER5ATD945X",
    "entity_info": {
      "id": "01KDWN24ES262ZAKER5ATD945X",
      "type": "section",
      "name_en": "GDP Statistics",
      "name_ar": "إحصائيات الناتج المحلي"
    },
    "created_at": "2024-01-15T10:30:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

### Create Error Responses

#### 400 Bad Request - Validation Error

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

#### 400 Bad Request - Section already has dashboard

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

#### 400 Bad Request - Invalid section

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "entity_id",
        "code": "invalid",
        "detail": "ContentNode with id 'invalid-id' is not a section"
      }
    ]
  }
}
```

#### 400 Bad Request - Dashboard already published

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "superset_dashboard_id",
        "code": "invalid",
        "detail": "Dashboard already published"
      }
    ]
  }
}
```

#### 500 Internal Server Error - Superset API failure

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

### 1. List All Dashboards

```javascript
fetch("/api/v1/superset/dashboards/", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Dashboards:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. List Dashboards for a Specific Section

```javascript
const sectionId = "01KDWN24ES262ZAKER5ATD945X";
fetch(`/api/v1/superset/dashboards/?section_id=${sectionId}`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Section dashboards:", data.data);
    }
  });
```

### 3. List Published Dashboards Only

```javascript
fetch("/api/v1/superset/dashboards/?is_published=true", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Published dashboards:", data.data);
    }
  });
```

### 4. Create Dashboard with Superset Integration

```javascript
const dashboardData = {
  name_en: "Economic Dashboard",
  name_ar: "لوحة الاقتصاد",
  description_en: "Economic indicators dashboard",
  description_ar: "لوحة مؤشرات اقتصادية",
  superset_dashboard_id: "123",
  is_published: false,
  entity_id: "01KDWN24ES262ZAKER5ATD945X", // Section ID
};

fetch("/api/v1/superset/dashboards/", {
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
      console.log("Embed UUID:", data.data.embed_uuid);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Create Dashboard Without Superset ID (Manual Entry)

```javascript
const dashboardData = {
  name_en: "Custom Dashboard",
  name_ar: "لوحة مخصصة",
  description_en: "Custom dashboard without Superset integration",
  description_ar: "لوحة مخصصة بدون تكامل Superset",
  is_published: false,
  entity_id: "01KDWN24ES262ZAKER5ATD945X", // Section ID
};

fetch("/api/v1/superset/dashboards/", {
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
    }
  });
```

### 6. Create Dashboard with Auto-filled Names from Superset

```javascript
// Only provide superset_dashboard_id and entity_id
// Names will be auto-filled from Superset
const dashboardData = {
  superset_dashboard_id: "123",
  entity_id: "01KDWN24ES262ZAKER5ATD945X", // Section ID
  is_published: false,
};

fetch("/api/v1/superset/dashboards/", {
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
      console.log("Name EN:", data.data.name_en); // From Superset
      console.log("Name AR:", data.data.name_ar); // From name_en or Superset
    }
  });
```

---

## Notes

1. **Section Requirement**: Dashboards can only be placed on sections. The `entity_id` must be a valid section ContentNode ID.

2. **One-to-One Relationship**: Each section can have only one dashboard. Attempting to create a second dashboard for the same section will result in a validation error.

3. **Superset Integration**

   - If `superset_dashboard_id` is provided, the endpoint validates the dashboard exists in Superset
   - Enables embedding and retrieves `embed_uuid` automatically
   - Auto-fills `name_en` and `name_ar` if not provided

4. **Name Auto-fill Logic**

   - If `superset_dashboard_id` is provided and `name_en` is missing → Set from Superset dashboard title
   - If `superset_dashboard_id` is provided and `name_ar` is missing → Set from `name_en` or Superset title

5. **Published Status**

   - New dashboards are created with `is_published=false` by default
   - Can be published later using the update endpoint

6. **Section Filtering**

   - The `section_id` filter allows filtering dashboards by section
   - Only sections are supported for dashboard placement

7. **Entity Info**

   - The response includes `entity_info` with details about the associated section
   - Useful for displaying context in the frontend

8. **Response Wrapping**: All responses are wrapped by middleware:

   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`

9. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error

10. **Authentication**: Requires valid JWT token with `EMPLOYEE` access context

11. **Permissions**

    - `superset_integration.dashboard.view_dashboard` for GET requests
    - `superset_integration.dashboard.create_dashboard` for POST requests

12. **Dashboard IDs**: All dashboard IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)

13. **Superset Dashboard ID**: Must be a valid integer that exists in Superset and is not already published

14. **Embed UUID**: Automatically generated when `superset_dashboard_id` is provided and embedding is enabled in Superset
