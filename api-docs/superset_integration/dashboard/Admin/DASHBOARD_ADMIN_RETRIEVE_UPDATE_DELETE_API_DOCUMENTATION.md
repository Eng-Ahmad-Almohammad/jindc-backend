# Dashboard Admin Retrieve, Update & Delete API Documentation

This document describes the admin Dashboard retrieve, update, and delete endpoints and their validation rules. Use this as a reference for frontend validation implementation.

> **Breaking change (Multi-BI refactor):** The `superset_dashboard_id_en`, `superset_dashboard_id_ar`, `embed_uuid_en`, and `embed_uuid_ar` fields have been **removed** from all request and response bodies. They are replaced by the `providers` array, which supports multiple BI providers (Superset, Flourish, Metabase, Power BI).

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
  - `superset_integration.dashboard.write_dashboard` for PUT/PATCH/DELETE requests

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

Retrieve a specific Dashboard by its ID. Returns dashboard details including all active provider configurations.

**Path Parameters:**

- `id` (String, required)
  - Dashboard ID (ULID format)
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
    "providers": [
      {
        "id": "01JDQKPROV0000000001",
        "provider": "flourish",
        "language": "en",
        "embed_type": "script",
        "external_id": null,
        "embed_payload": {
          "html": "<div class='flourish-embed'...></div><script src='https://public.flourish.studio/resources/embed.js'></script>"
        },
        "is_active": true,
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      },
      {
        "id": "01JDQKPROV0000000002",
        "provider": "superset",
        "language": "en",
        "embed_type": "token",
        "external_id": "123",
        "embed_payload": {
          "embed_uuid": "abc123-def456-ghi789"
        },
        "is_active": true,
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      }
    ],
    "status": "draft",
    "created_by": {
      "email": "john.doe@example.com",
      "full_name": "John Doe"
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
    "version_number": 1,
    "is_archived": false,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the dashboard
- `name_en` / `name_ar`: String - Dashboard name
- `description_en` / `description_ar`: String (nullable) - Dashboard description
- `providers`: Array - Active provider configs (see [Provider Config Object](#provider-config-object))
- `status`: String - Workflow status (`"draft"`, `"submitted"`, `"active"`, `"paused"`, `"completed"`, `"cancelled"`)
- `created_by`: Object (nullable) - `{ email, full_name }`
- `shared_with_users`: Array - Users with restricted access
- `entity_type` / `entity_id` / `entity_info`: Entity placement info
- `version_number`: Integer - Version number of this dashboard record
- `is_archived`: Boolean - Whether this version has been archived
- `created_at` / `updated_at`: ISO 8601 datetime

**Error Responses:**

#### 404 Not Found:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [{ "attr": null, "code": "not_found", "detail": "Not found." }]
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

**Workflow rule:** Dashboard cannot be updated while workflow status is `submitted`, `active`, or `paused`. Updating a published dashboard (status=`completed`) creates a new version with the new provider configs.

**Important:** Sending a `providers` array on update **replaces all existing active provider configs** for the dashboard with the new list (previous configs are soft-deactivated). Omitting `providers` in a PATCH request preserves existing configs.

**Request Body (PUT — all fields):**

```json
{
  "name_en": "Updated Population Dashboard",
  "name_ar": "لوحة معلومات السكان المحدثة",
  "description_en": "Updated description",
  "description_ar": "وصف محدث",
  "entity_id": "01JDQKSECTION0000000001",
  "shared_with_users": [],
  "providers": [
    {
      "provider": "flourish",
      "language": "en",
      "embed_type": "script",
      "embed_payload": {
        "html": "<div class='flourish-embed'...></div><script src='https://public.flourish.studio/resources/embed.js'></script>"
      }
    }
  ]
}
```

**Request Body (PATCH — partial):**

```json
{
  "name_en": "Updated Population Dashboard"
}
```

**Validation Rules:**

Same provider-specific validation as the create endpoint applies when `providers` is included:

- **Flourish**: `embed_payload.html` required, max 10,000 chars, script src must come from approved Flourish domains
- **Superset**: `external_id` required and must be a valid integer that exists in Superset

#### Business Rules:

1. **Workflow Lock**: Cannot update if status is `submitted`, `active`, or `paused`
2. **Versioning**: If status is `completed`, updating creates a new version (old version archived)
3. **Provider Replace**: Supplying `providers` deactivates all current active configs and creates new ones atomically
4. **Partial Update (PATCH)**: Omitting `providers` leaves existing provider configs unchanged

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKDASH00000000001",
    "name_en": "Updated Population Dashboard",
    "name_ar": "لوحة معلومات السكان المحدثة",
    "providers": [
      {
        "id": "01JDQKPROV0000000003",
        "provider": "flourish",
        "language": "en",
        "embed_type": "script",
        "external_id": null,
        "embed_payload": {
          "html": "<div class='flourish-embed'...></div><script ...></script>"
        },
        "is_active": true,
        "created_at": "2024-01-15T10:30:00Z",
        "updated_at": "2024-01-15T10:30:00Z"
      }
    ],
    "status": "draft",
    "created_by": {
      "email": "john.doe@example.com",
      "full_name": "John Doe"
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
    "version_number": 1,
    "is_archived": false,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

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
        "detail": "Cannot update Dashboard while it is in workflow review. Withdraw or cancel the workflow first."
      }
    ]
  }
}
```

#### 400 Bad Request - Invalid Flourish script host:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "embed_payload",
        "code": "invalid",
        "detail": "Script src 'https://evil.example.com/inject.js' is not from an approved Flourish domain."
      }
    ]
  }
}
```

#### 404 Not Found:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [{ "attr": null, "code": "not_found", "detail": "Not found." }]
  }
}
```

---

### 3. Delete Dashboard

**DELETE** `/admin/dashboards/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dashboard.write_dashboard` with `EMPLOYEE` access context

Delete a specific Dashboard. The dashboard must not be in workflow review. All associated `DashboardProviderConfig` rows are cascade-deleted.

**Workflow rule:** Dashboard cannot be deleted while workflow status is `submitted`, `active`, or `paused`.

**Path Parameters:**

- `id` (String, required) - Dashboard ID (ULID format)

**Response (204 No Content):**

No response body.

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

#### 404 Not Found:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [{ "attr": null, "code": "not_found", "detail": "Not found." }]
  }
}
```

---

## Provider Config Object

| Field | Type | Description |
|---|---|---|
| `id` | String (ULID) | Unique identifier |
| `provider` | String | `"superset"`, `"flourish"`, `"metabase"`, `"power_bi"` |
| `language` | String | `"en"`, `"ar"`, or `"multi"` |
| `embed_type` | String | `"script"`, `"iframe"`, or `"token"` |
| `external_id` | String (nullable) | Provider-specific external ID |
| `embed_payload` | Object | Provider-specific data (see shapes below) |
| `is_active` | Boolean | Always `true` in responses |
| `created_at` / `updated_at` | String | ISO 8601 datetime |

**embed_payload for Flourish (`embed_type: "script"`):**
```json
{ "html": "<div class='flourish-embed'...></div><script ...></script>" }
```

**embed_payload for Superset (`embed_type: "token"`):**
```json
{ "embed_uuid": "abc123-def456-ghi789" }
```

---

## Example Use Cases

### 1. Retrieve a Dashboard

```javascript
fetch(`/api/v1/superset/admin/dashboards/01JDQKDASH00000000001/`, {
  headers: { Authorization: "Bearer <access_token>" },
})
  .then((r) => r.json())
  .then((data) => console.log("Dashboard:", data.data));
```

### 2. Partial Update (PATCH) — rename only

```javascript
fetch(`/api/v1/superset/admin/dashboards/01JDQKDASH00000000001/`, {
  method: "PATCH",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify({ name_en: "Updated Population Dashboard" }),
})
  .then((r) => r.json())
  .then((data) => {
    if (data.success) console.log("Dashboard updated:", data.data);
    else console.error("Error:", data.error);
  });
```

### 3. Full Update (PUT) — replace providers

```javascript
const body = {
  name_en: "Updated Population Dashboard",
  name_ar: "لوحة معلومات السكان المحدثة",
  entity_id: "01JDQKSECTION0000000001",
  shared_with_users: [],
  providers: [
    {
      provider: "flourish",
      language: "en",
      embed_type: "script",
      embed_payload: {
        html: "<div class='flourish-embed flourish-chart' data-src='visualisation/789'></div><script src='https://public.flourish.studio/resources/embed.js'></script>",
      },
    },
  ],
};

fetch(`/api/v1/superset/admin/dashboards/01JDQKDASH00000000001/`, {
  method: "PUT",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(body),
})
  .then((r) => r.json())
  .then((data) => {
    if (data.success) console.log("Dashboard updated:", data.data);
    else console.error("Error:", data.error);
  });
```

### 4. Delete a Dashboard

```javascript
fetch(`/api/v1/superset/admin/dashboards/01JDQKDASH00000000001/`, {
  method: "DELETE",
  headers: { Authorization: "Bearer <access_token>" },
}).then((r) => {
  if (r.status === 204) console.log("Dashboard deleted successfully");
});
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Dashboard IDs are ULIDs
3. `EMPLOYEE` access context is required
4. `providers` in responses always contains **only active** configs (`is_active=true`)
5. Sending `providers` on PUT/PATCH replaces all active configs atomically (old ones are soft-deactivated, not hard-deleted)
6. **Workflow Lock Rules**: Cannot update/delete if status is `submitted`, `active`, or `paused`
7. **Versioning Behavior**: Updating a published dashboard creates a new version; the old version is archived
8. Deletion cascade-removes all associated `DashboardProviderConfig` rows
9. All responses are wrapped: `{success: true, data: ...}` or `{success: false, error: ...}`
