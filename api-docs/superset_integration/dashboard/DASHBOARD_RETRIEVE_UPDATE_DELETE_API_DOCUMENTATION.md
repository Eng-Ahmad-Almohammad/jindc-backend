# Dashboard Retrieve, Update & Delete API Documentation

This document describes the dashboard retrieve, update, and delete endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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
  - `superset_integration.dashboard.change_dashboard` for PUT/PATCH requests
  - `superset_integration.dashboard.delete_dashboard` for DELETE requests

### Authentication Header

All authenticated requests must include:

```text
Authorization: Bearer <access_token>
```

---

## Dashboard Endpoints

### 1. Retrieve Dashboard

**GET** `/dashboards/<dashboard_id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dashboard.view_dashboard` with `EMPLOYEE` access context

Retrieve detailed information about a specific dashboard by its ID.

**URL Parameters:**

- `dashboard_id` (String, required)
  - Dashboard ID (ULID format)
  - Must be a valid dashboard ID that exists in the system

**Response (200 OK):**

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

#### 404 Not Found - Dashboard not found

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

### 2. Update Dashboard (Full Update)

**PUT** `/dashboards/<dashboard_id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dashboard.change_dashboard` with `EMPLOYEE` access context

Perform a full update of a dashboard. All fields must be provided (except read-only fields).

**URL Parameters:**

- `dashboard_id` (String, required)
  - Dashboard ID (ULID format)
  - Must be a valid dashboard ID that exists in the system

**Request Body:**

```json
{
  "name_en": "Updated Economic Dashboard",
  "name_ar": "لوحة الاقتصاد المحدثة",
  "description_en": "Updated economic indicators dashboard",
  "description_ar": "لوحة مؤشرات اقتصادية محدثة",
  "superset_dashboard_id": "123",
  "is_published": true,
  "entity_id": "01KDWN24ES262ZAKER5ATD945X"
}
```

### Update Validation Rules

#### Required Fields

- `entity_id` (String)
  - Required for PUT (full update)
  - Section ContentNode ID (ULID format)
  - Must be a valid ContentNode that exists in the system
  - Must be of type "section"
  - Each section can have only one dashboard (one-to-one relationship)
  - Error codes:
    - `required`: "Entity ID is required for full update (PUT)"
    - `invalid`: "ContentNode with id '{entity_id}' not found"
    - `invalid`: "ContentNode with id '{entity_id}' is not a section"
    - `invalid`: "This section already has a dashboard. Each section can only have one dashboard."

#### Optional Fields

- `name_en` (String)

  - Dashboard name in English
  - Maximum length: 255 characters
  - Error codes:
    - `max_length`: "Ensure this field has no more than 255 characters."

- `name_ar` (String)

  - Dashboard name in Arabic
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
  - Optional
  - Must be a valid integer
  - Dashboard must exist in Superset
  - Must be unique (not already published by another dashboard)
  - Error codes:
    - `invalid`: "Dashboard ID must be a valid integer."
    - `invalid`: "Dashboard not found in Superset"
    - `invalid`: "Dashboard already published"

- `is_published` (Boolean)
  - Whether the dashboard is published
  - Optional
  - Error codes:
    - `invalid`: "Must be a valid boolean."

### Response (200 OK)

Same structure as Retrieve Dashboard response.

### Update Error Responses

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
        "detail": "Entity ID is required for full update (PUT)"
      }
    ]
  }
}
```

---

### 3. Update Dashboard (Partial Update)

**PATCH** `/dashboards/<dashboard_id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dashboard.change_dashboard` with `EMPLOYEE` access context

Perform a partial update of a dashboard. Only provided fields will be updated.

**URL Parameters:**

- `dashboard_id` (String, required)
  - Dashboard ID (ULID format)
  - Must be a valid dashboard ID that exists in the system

**Request Body:**

```json
{
  "is_published": true
}
```

### PATCH Validation Rules

#### PATCH Optional Fields

All fields are optional for PATCH requests. However, if `entity_id` is provided, it must be valid:

- `entity_id` (String)

  - Optional for PATCH (partial update)
  - If provided, must be a valid section ContentNode ID
  - Must be of type "section"
  - Each section can have only one dashboard (one-to-one relationship)
  - Error codes:
    - `invalid`: "ContentNode with id '{entity_id}' not found"
    - `invalid`: "ContentNode with id '{entity_id}' is not a section"
    - `invalid`: "This section already has a dashboard. Each section can only have one dashboard."

- `name_en`, `name_ar`, `description_en`, `description_ar`, `superset_dashboard_id`, `is_published`
  - Same validation rules as PUT request
  - All optional for PATCH

**Response (200 OK):**

Same structure as Retrieve Dashboard response.

### PATCH Error Responses

Same as PUT request validation errors.

---

### 4. Delete Dashboard

**DELETE** `/dashboards/<dashboard_id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dashboard.delete_dashboard` with `EMPLOYEE` access context

Delete a dashboard by its ID.

**URL Parameters:**

- `dashboard_id` (String, required)
  - Dashboard ID (ULID format)
  - Must be a valid dashboard ID that exists in the system

### Response (204 No Content)

Empty response body on successful deletion.

### Delete Error Responses

#### 404 Not Found - Dashboard not found (Delete)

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

### Example 1: Retrieve Dashboard

```javascript
const dashboardId = "01KDWN24ES262ZAKER5ATD945A";
fetch(`/api/v1/superset/dashboards/${dashboardId}/`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Dashboard:", data.data);
    }
  });
```

### 2. Full Update Dashboard

```javascript
const dashboardId = "01KDWN24ES262ZAKER5ATD945A";
const updateData = {
  name_en: "Updated Economic Dashboard",
  name_ar: "لوحة الاقتصاد المحدثة",
  description_en: "Updated economic indicators dashboard",
  description_ar: "لوحة مؤشرات اقتصادية محدثة",
  superset_dashboard_id: "123",
  is_published: true,
  entity_id: "01KDWN24ES262ZAKER5ATD945X",
};

fetch(`/api/v1/superset/dashboards/${dashboardId}/`, {
  method: "PUT",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(updateData),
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

### 3. Partial Update Dashboard (Publish)

```javascript
const dashboardId = "01KDWN24ES262ZAKER5ATD945A";
fetch(`/api/v1/superset/dashboards/${dashboardId}/`, {
  method: "PATCH",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    is_published: true,
  }),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Dashboard published:", data.data);
    }
  });
```

### 4. Partial Update Dashboard (Change Section)

```javascript
const dashboardId = "01KDWN24ES262ZAKER5ATD945A";
const newSectionId = "01KDWN24ES262ZAKER5ATD945Y";

fetch(`/api/v1/superset/dashboards/${dashboardId}/`, {
  method: "PATCH",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    entity_id: newSectionId,
  }),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Dashboard section updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Delete Dashboard

```javascript
const dashboardId = "01KDWN24ES262ZAKER5ATD945A";
fetch(`/api/v1/superset/dashboards/${dashboardId}/`, {
  method: "DELETE",
  headers: {
    Authorization: "Bearer <access_token>",
  },
}).then((response) => {
  if (response.status === 204) {
    console.log("Dashboard deleted successfully");
  } else {
    return response.json().then((data) => {
      console.error("Error:", data.error);
    });
  }
});
```

---

## Notes

1. **Dashboard IDs**: All dashboard IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)

2. **Section Requirement**: Dashboards can only be placed on sections. The `entity_id` must be a valid section ContentNode ID.

3. **One-to-One Relationship**: Each section can have only one dashboard. Attempting to update a dashboard to a section that already has a dashboard will result in a validation error.

4. **PUT vs PATCH**:

   - PUT requires all fields (except read-only) to be provided
   - PATCH allows partial updates - only provided fields are updated
   - `entity_id` is required for PUT, optional for PATCH

5. **Superset Dashboard ID**

   - Must be a valid integer that exists in Superset
   - Must be unique (not already published by another dashboard)
   - If changed, the system will validate the new dashboard exists in Superset

6. **Publishing**

   - Set `is_published=true` to publish a dashboard
   - Published dashboards can be retrieved via the published dashboards endpoint
   - Published dashboards can generate embed tokens

7. **Deletion**

   - Deleting a dashboard permanently removes it from the system
   - This action cannot be undone
   - The associated section will become available for new dashboard placement

8. **Response Wrapping**: All responses are wrapped by middleware:

   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`

9. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error

10. **Authentication**: Requires valid JWT token with `EMPLOYEE` access context

11. **Permissions**:

    - `superset_integration.dashboard.view_dashboard` for GET requests
    - `superset_integration.dashboard.change_dashboard` for PUT/PATCH requests
    - `superset_integration.dashboard.delete_dashboard` for DELETE requests

12. **Read-only Fields**: `id`, `created_at`, and `updated_at` are read-only and cannot be updated

13. **Entity Info**: The response includes `entity_info` with details about the associated section, useful for displaying context in the frontend
