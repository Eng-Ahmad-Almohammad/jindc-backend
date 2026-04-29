# Dashboard Admin List & Create API Documentation

This document describes the admin Dashboard list and create endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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
   - `draft`: includes Dashboards with no workflow instance and returned-to-submitter Dashboards
   - `submitted`: includes Dashboards with workflow status=`submitted`
   - `under_review`: includes Dashboards with workflow status in `active`, `paused`
   - `rejected`: includes Dashboards with workflow status=`cancelled`

3. **Section Filtering**:
   - `section_id`: Filters dashboards by the section ContentNode they are placed on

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
  - `providers`: Array - Active provider configs for this dashboard (see [Provider Config Object](#provider-config-object))
  - `status`: String - Dashboard workflow status
  - `created_by`: Object (nullable) - User who created the dashboard (`email`, `full_name`)
  - `shared_with_users`: Array - Users who have access when sharing is restricted
  - `entity_type`: String - Type of entity (`"section"`, `"main"`, `"gov"`, etc.)
  - `entity_id`: String - ID of the entity
  - `entity_info`: Object (nullable) - Basic entity information
  - `created_at`: String - ISO 8601 datetime
  - `updated_at`: String - ISO 8601 datetime

---

### 2. Create Dashboard

**POST** `/admin/dashboards/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dashboard.write_dashboard` with `EMPLOYEE` access context

Create a new Dashboard with a section placement and one or more provider configurations (e.g. Flourish script embeds, Superset token embeds).

**Request Body:**

```json
{
  "name_en": "Population Dashboard",
  "name_ar": "لوحة معلومات السكان",
  "description_en": "Dashboard showing population statistics",
  "description_ar": "لوحة معلومات تعرض إحصائيات السكان",
  "entity_id": "01JDQKSECTION0000000001",
  "shared_with_users": [],
  "providers": [
    {
      "provider": "flourish",
      "language": "en",
      "embed_type": "script",
      "embed_payload": {
        "html": "<div class='flourish-embed flourish-chart' data-src='visualisation/123'></div><script src='https://public.flourish.studio/resources/embed.js'></script>"
      }
    },
    {
      "provider": "flourish",
      "language": "ar",
      "embed_type": "script",
      "embed_payload": {
        "html": "<div class='flourish-embed flourish-chart' data-src='visualisation/456'></div><script src='https://public.flourish.studio/resources/embed.js'></script>"
      }
    }
  ]
}
```

**Validation Rules:**

#### Required Fields:

- `entity_id` (String)

  - Must be provided for create (POST)
  - Must be a valid ContentNode ID with type `"section"`
  - The section must be published
  - Error codes:
    - `required`: "Entity ID is required for creating a dashboard"
    - `invalid`: "ContentNode with id '{entity_id}' is not a section" or "ContentNode with id '{entity_id}' not found" or "Cannot create a dashboard under an unpublished section. The section must be published first."

- `providers` (Array)

  - Must be provided for create (POST)
  - Must contain at least one provider config object
  - Error codes:
    - `required`: "At least one provider config is required to create a dashboard."

#### Optional Fields:

- `name_en` (String)

  - Optional
  - Maximum length: 255 characters

- `name_ar` (String)

  - Optional
  - Maximum length: 255 characters

- `description_en` (String)

  - Optional

- `description_ar` (String)

  - Optional

- `shared_with_users` (Array)

  - Optional - array of user IDs (strings)

- `providers` (Array)

  - Required for create (POST) - list of provider config objects (see below)
  - Each item must have:
    - `provider` (String, required): One of `"superset"`, `"flourish"`, `"metabase"`, `"power_bi"`
    - `language` (String, required): Language code: `"en"`, `"ar"`, or `"multi"`
    - `embed_type` (String, required): One of `"script"`, `"iframe"`, `"token"`
    - `external_id` (String, optional): Provider-specific external ID (required for Superset: integer dashboard ID)
    - `embed_payload` (Object, optional): Provider-specific payload

#### Provider-Specific Validation:

**Flourish (`provider: "flourish"`):**
- `embed_payload.html` is **required** and must be non-empty
- `embed_payload.html` must not exceed 10,000 characters
- Any `<script src="...">` in the HTML must load from an approved Flourish domain: `public.flourish.studio`, `cdn.flourish.studio`, or `flo.uri.sh`
- Scripts from unknown domains are rejected with error code `invalid`

**Superset (`provider: "superset"`):**
- `external_id` is **required** and must be a valid integer (Superset dashboard ID)
- The system validates the dashboard exists in Superset
- The system calls Superset to enable embedding and stores the resulting `embed_uuid` in `embed_payload`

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
    "providers": [
      {
        "id": "01JDQKPROV0000000001",
        "provider": "flourish",
        "language": "en",
        "embed_type": "script",
        "external_id": null,
        "embed_payload": {
          "html": "<div class='flourish-embed'...></div><script ...></script>"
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

**Error Responses:**

#### 400 Bad Request - Missing entity_id:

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

#### 400 Bad Request - Missing providers:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "providers",
        "code": "required",
        "detail": "At least one provider config is required to create a dashboard."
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
        "detail": "Script src 'https://evil.example.com/inject.js' is not from an approved Flourish domain. Allowed domains: cdn.flourish.studio, flo.uri.sh, public.flourish.studio."
      }
    ]
  }
}
```

#### 400 Bad Request - Invalid Superset external_id:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "external_id",
        "code": "invalid",
        "detail": "Dashboard not found in Superset (ID: 999)."
      }
    ]
  }
}
```

#### 400 Bad Request - Unsupported provider:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "provider",
        "code": "invalid_choice",
        "detail": "\"unknown_bi\" is not a valid choice."
      }
    ]
  }
}
```

#### 401 Unauthorized:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [{ "attr": null, "code": "authentication_failed", "detail": "Authentication credentials were not provided." }]
  }
}
```

#### 403 Forbidden:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [{ "attr": null, "code": "permission_denied", "detail": "You do not have permission to perform this action." }]
  }
}
```

#### 500 Internal Server Error - Provider API failure:

```json
{
  "success": false,
  "error": {
    "type": "server_error",
    "errors": [{ "attr": null, "code": "server_error", "detail": "Failed to create dashboard: <error_message>" }]
  }
}
```

---

## Provider Config Object

The `providers` array in every dashboard response contains zero or more **active** provider config objects with the following shape:

| Field | Type | Description |
|---|---|---|
| `id` | String (ULID) | Unique identifier for this config row |
| `provider` | String | Provider name: `"superset"`, `"flourish"`, `"metabase"`, `"power_bi"` |
| `language` | String | Language scope: `"en"`, `"ar"`, or `"multi"` |
| `embed_type` | String | Embed mechanism: `"script"`, `"iframe"`, or `"token"` |
| `external_id` | String (nullable) | Provider-specific external identifier (e.g. Superset integer dashboard ID) |
| `embed_payload` | Object | Provider-specific embed data (see below) |
| `is_active` | Boolean | Always `true` in list/detail responses (inactive configs are excluded) |
| `created_at` | String | ISO 8601 datetime |
| `updated_at` | String | ISO 8601 datetime |

### embed_payload shapes by provider

**Flourish (`embed_type: "script"`):**
```json
{
  "html": "<div class='flourish-embed flourish-chart' data-src='visualisation/123'></div><script src='https://public.flourish.studio/resources/embed.js'></script>"
}
```

**Superset (`embed_type: "token"`):**
```json
{
  "embed_uuid": "abc123-def456-ghi789"
}
```
Use this `embed_uuid` with the `/embed-token/` endpoint to generate a Superset guest token.

---

## Example Use Cases

### 1. List All Dashboards with Pagination

```javascript
fetch("/api/v1/superset/admin/dashboards/?limit=10&offset=0", {
  headers: { Authorization: "Bearer <access_token>" },
})
  .then((r) => r.json())
  .then((data) => {
    console.log("Dashboards:", data.data.results);
    console.log("Total:", data.data.count);
  });
```

### 2. Create a Flourish Dashboard (English + Arabic)

```javascript
const dashboardData = {
  name_en: "Population Dashboard",
  name_ar: "لوحة معلومات السكان",
  entity_id: "01JDQKSECTION0000000001",
  providers: [
    {
      provider: "flourish",
      language: "en",
      embed_type: "script",
      embed_payload: {
        html: "<div class='flourish-embed flourish-chart' data-src='visualisation/123'></div><script src='https://public.flourish.studio/resources/embed.js'></script>",
      },
    },
    {
      provider: "flourish",
      language: "ar",
      embed_type: "script",
      embed_payload: {
        html: "<div class='flourish-embed flourish-chart' data-src='visualisation/456'></div><script src='https://public.flourish.studio/resources/embed.js'></script>",
      },
    },
  ],
};

fetch("/api/v1/superset/admin/dashboards/", {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(dashboardData),
})
  .then((r) => r.json())
  .then((data) => {
    if (data.success) console.log("Dashboard created:", data.data);
    else console.error("Error:", data.error);
  });
```

### 3. Create a Superset Dashboard

```javascript
const dashboardData = {
  name_en: "Economy Dashboard",
  name_ar: "لوحة الاقتصاد",
  entity_id: "01JDQKSECTION0000000001",
  providers: [
    {
      provider: "superset",
      language: "en",
      embed_type: "token",
      external_id: "123", // Superset dashboard integer ID
    },
    {
      provider: "superset",
      language: "ar",
      embed_type: "token",
      external_id: "124",
    },
  ],
};

fetch("/api/v1/superset/admin/dashboards/", {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(dashboardData),
})
  .then((r) => r.json())
  .then((data) => {
    if (data.success) console.log("Dashboard created:", data.data);
    else console.error("Error:", data.error);
  });
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Dashboard IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. The endpoint requires `EMPLOYEE` access context
4. Permissions: `read_dashboard` for GET, `write_dashboard` for POST
5. `providers` array in the response shows **only active** configs (`is_active=true`)
6. `providers` is required on create (POST) and must include at least one provider config
7. Provider configs are created and validated atomically with the dashboard in a single transaction
8. **Flourish security**: script `src` attributes must come from an approved Flourish domain. Subdomain tricks (e.g. `public.flourish.studio.evil.com`) are rejected
9. **Superset**: the system calls Superset's API to validate the dashboard and enable embedding; the resulting `embed_uuid` is stored in `embed_payload`
10. Response format uses limit/offset pagination
11. All responses are wrapped: `{success: true, data: ...}` or `{success: false, error: ...}`
