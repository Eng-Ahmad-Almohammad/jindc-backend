# Dashboard Public API Documentation

This document describes the public Dashboard endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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

**This is a public endpoint - no authentication required.**

All endpoints use `AllowAny` permission, meaning they can be accessed without authentication tokens. Only published dashboards with embed UUIDs are returned. Dashboards shared with specific users are excluded from public endpoints.

---

## Dashboard Public Endpoints

### 1. List Dashboards

**GET** `/dashboards/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

List all published dashboards. Returns only the latest published versions of dashboards that have embed UUIDs and are not restricted to specific users.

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

- `node` (String)

  - Filter dashboards by section ContentNode ID
  - Optional
  - Must be a valid ContentNode ID with type `"section"`
  - Returns dashboards placed on the specified section
  - No error codes (optional field)

- `user` (String)
  - Filter dashboards by creator user ID
  - Optional
  - Must be a valid user ID
  - Returns dashboards created by the specified user
  - No error codes (optional field)

**Validation Rules:**

#### Query Parameter Validation:

1. **Pagination Validation**:

   - `limit`: Must be positive integer. Invalid values default to 20
   - `offset`: Must be non-negative integer. Invalid values default to 0

2. **Filter Validation**:
   - `node`: Must be a valid ContentNode ID with type `"section"` (if provided)
   - `user`: Must be a valid user ID (if provided)

#### Business Rules:

1. **Published Dashboards Only**:

   - Only returns dashboards that are published (workflow status=`completed`)
   - Uses `get_latest_published_versions` to filter for latest published versions
   - Excludes archived versions

2. **Embed UUID Requirement**:

   - Only returns dashboards that have a non-empty `embed_uuid`
   - Dashboards without embed UUIDs cannot be embedded and are excluded

3. **Public Access Only**:

   - Only returns dashboards that are not restricted to specific users
   - Excludes dashboards where `shared_with_users` is not empty
   - Public dashboards are accessible to everyone

4. **Section Filtering**:
   - `node`: Filters dashboards by the section ContentNode they are placed on
   - Only returns dashboards where `content_type` is ContentNode and `object_id` matches the section ID

5. **User Filtering**:
   - `user`: Filters dashboards by the creator (`created_by`)
   - Useful for finding dashboards created by a specific user

6. **Pagination**:
   - Uses limit/offset pagination
   - Response includes `count`, `next`, `previous`, and `results`

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 25,
    "next": "http://example.com/api/v1/superset/dashboards/?limit=20&offset=20",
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
        "status": "completed",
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
  - `status`: String - Dashboard workflow status (always `"completed"` for published dashboards)
  - `created_by`: Object (nullable) - User who created the dashboard
    - `id`: String - User ID
    - `username`: String - Username
    - `first_name`: String - First name
    - `last_name`: String - Last name
  - `shared_with_users`: Array - Always empty array for public dashboards (shared dashboards are excluded)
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

#### 401 Unauthorized - Not applicable (public endpoint):

This endpoint does not require authentication, so 401 errors should not occur.

#### 500 Internal Server Error - Server error:

```json
{
  "success": false,
  "error": {
    "type": "server_error",
    "errors": [
      {
        "attr": null,
        "code": "server_error",
        "detail": "An error occurred while processing the request."
      }
    ]
  }
}
```

---

### 2. Retrieve Dashboard

**GET** `/dashboards/<id>/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Retrieve a specific published dashboard by its ID. Returns only published dashboards with embed UUIDs.

**Path Parameters:**

- `id` (String, required)
  - Dashboard ID (ULID format)
  - Must be a valid Dashboard ID that exists in the system and is published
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
    "superset_dashboard_id_ar": "123",
    "embed_uuid_en": "abc123-def456-ghi789",
    "embed_uuid_ar": "abc123-def456-ghi789",
    "status": "completed",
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

Same as the list endpoint. See [List Dashboards](#1-list-dashboards) for details.

**Error Responses:**

#### 404 Not Found - Dashboard does not exist or is not published:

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

This error occurs when:
- The dashboard ID does not exist
- The dashboard is not published (workflow status is not `completed`)
- The dashboard does not have an embed UUID
- The dashboard is restricted to specific users (`shared_with_users` is not empty)

---

### 3. Get Embed Token

**GET** `/dashboards/<dashboard_id>/embed-token/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Generate an embed token for a published dashboard. This token is required to embed the dashboard in an iframe or external application. The token can be used by both authenticated and anonymous users.

**Path Parameters:**

- `dashboard_id` (String, required)
  - Dashboard ID (ULID format)
  - Must be a valid Dashboard ID that exists in the system and is published
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "expires_at": "2024-01-01T12:00:00Z",
    "dashboard_id": "01JDQKDASH00000000001"
  }
}
```

**Field Descriptions:**

- `token`: String - JWT token for embedding the dashboard in Superset
- `expires_at`: String - ISO 8601 datetime when the token expires
- `dashboard_id`: String (ULID) - Dashboard ID for reference

**Business Rules:**

1. **Published Dashboard Only**:
   - Only works for published dashboards (workflow status=`completed`)
   - Uses `get_latest_published_versions` to ensure latest published version

2. **Embed UUID Requirement**:
   - Dashboard must have a non-empty `embed_uuid`
   - Returns 400 Bad Request if embed UUID is missing

3. **Public Access Only**:
   - Only works for dashboards that are not restricted to specific users
   - Excludes dashboards where `shared_with_users` is not empty

4. **User Information**:
   - For authenticated users: Uses actual user information (`username`, `user_id`)
   - For anonymous users: Uses guest information (`username: "guest"`, `user_id: "guest"`)

5. **Token Generation**:
   - Token is generated by Superset API using `generate_guest_token`
   - Token includes permissions to access the specific dashboard
   - Token has an expiration time

**Error Responses:**

#### 400 Bad Request - Missing embed UUID:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "invalid",
        "detail": "Dashboard does not have embed UUID. Please enable embedding first."
      }
    ]
  }
}
```

#### 404 Not Found - Dashboard does not exist or is not published:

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
        "detail": "Failed to generate embed token: <error_message>"
      }
    ]
  }
}
```

---

## Example Use Cases

### 1. List All Published Dashboards

```javascript
fetch("/api/v1/superset/dashboards/", {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Dashboards:", data.data.results);
    console.log("Total:", data.data.count);
  });
```

### 2. List Dashboards with Pagination

```javascript
fetch("/api/v1/superset/dashboards/?limit=10&offset=0", {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Dashboards:", data.data.results);
    console.log("Next page:", data.data.next);
  });
```

### 3. Filter Dashboards by Section

```javascript
const sectionId = "01JDQKSECTION0000000001";
fetch(`/api/v1/superset/dashboards/?node=${sectionId}`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Section dashboards:", data.data.results);
  });
```

### 4. Filter Dashboards by Creator

```javascript
const userId = "user123";
fetch(`/api/v1/superset/dashboards/?user=${userId}`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    console.log("User dashboards:", data.data.results);
  });
```

### 5. Retrieve a Specific Dashboard

```javascript
const dashboardId = "01JDQKDASH00000000001";
fetch(`/api/v1/superset/dashboards/${dashboardId}/`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Dashboard:", data.data);
  });
```

### 6. Get Embed Token and Embed Dashboard

```javascript
const dashboardId = "01JDQKDASH00000000001";

// Step 1: Get embed token
fetch(`/api/v1/superset/dashboards/${dashboardId}/embed-token/`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const token = data.data.token;
      const embedUuid = data.data.dashboard_id;

      // Step 2: Embed dashboard in iframe
      const iframe = document.createElement("iframe");
      iframe.src = `https://superset.example.com/superset/dashboard/${embedUuid}/?standalone=true&guest_token=${token}`;
      iframe.width = "100%";
      iframe.height = "600px";
      document.body.appendChild(iframe);
    }
  });
```

### 7. Complete Dashboard Embedding Flow

```javascript
async function embedDashboard(dashboardId) {
  try {
    // Step 1: Get dashboard details
    const dashboardResponse = await fetch(
      `/api/v1/superset/dashboards/${dashboardId}/`
    );
    const dashboardData = await dashboardResponse.json();

    if (!dashboardData.success) {
      console.error("Dashboard not found");
      return;
    }

    const dashboard = dashboardData.data;
    console.log("Dashboard:", dashboard.name_en);

    // Step 2: Get embed token
    const tokenResponse = await fetch(
      `/api/v1/superset/dashboards/${dashboardId}/embed-token/`
    );
    const tokenData = await tokenResponse.json();

    if (!tokenData.success) {
      console.error("Failed to get embed token");
      return;
    }

    const token = tokenData.data.token;
    const embedUuid = dashboard.embed_uuid;

    // Step 3: Create iframe with embed URL
    const iframe = document.createElement("iframe");
    iframe.src = `https://superset.example.com/superset/dashboard/${embedUuid}/?standalone=true&guest_token=${token}`;
    iframe.width = "100%";
    iframe.height = "600px";
    iframe.frameBorder = "0";
    iframe.allowFullscreen = true;

    // Step 4: Add iframe to page
    const container = document.getElementById("dashboard-container");
    container.appendChild(iframe);

    console.log("Dashboard embedded successfully");
  } catch (error) {
    console.error("Error embedding dashboard:", error);
  }
}

// Usage
embedDashboard("01JDQKDASH00000000001");
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Dashboard IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. **Public Access**: All endpoints are public and do not require authentication
4. **Published Only**: Only published dashboards (workflow status=`completed`) are returned
5. **Embed UUID Required**: Only dashboards with non-empty `embed_uuid` are returned
6. **No User Sharing**: Dashboards restricted to specific users (`shared_with_users` is not empty) are excluded from public endpoints
7. **Latest Versions**: Only the latest published versions are returned (archived versions are excluded)
8. **Section Placement**: Dashboard placement is restricted to sections only (`entity_type` must be `"section"`)
9. **Embed Token**: The embed token is a JWT token that expires after a certain time. Frontend should handle token expiration and refresh if needed
10. **Superset Integration**: The embed token is generated by Superset API and includes permissions to access the specific dashboard
11. Response format uses limit/offset pagination for list endpoint
12. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
13. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
