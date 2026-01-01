# Dashboard Published & Embed Token API Documentation

This document describes the published dashboards and embed token endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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

This API uses **JWT (JSON Web Tokens)** for authentication. However, some endpoints may be publicly accessible depending on your configuration.

### Authentication Header

For authenticated requests, include:

```text
Authorization: Bearer <access_token>
```

---

## Dashboard Endpoints

### 1. List Published Dashboards

**GET** `/dashboards/published/`

**Authentication:** Optional (may be public)

**Permission:** None required (public endpoint)

Get a list of all published dashboards that are available for embedding in the public portal. Only returns dashboards that have been successfully published and have embed UUIDs.

**Query Parameters:**

None. This endpoint does not accept query parameters.

**Business Rules**

1. **Published Filter**

   - Only returns dashboards where `is_published=True`
   - Only returns dashboards that have a valid `embed_uuid` (not null and not empty)
   - These are dashboards ready for public embedding

2. **Response Structure**

   - Returns a lightweight list of published dashboards
   - Includes only essential fields needed for public portal display
   - Does not include sensitive information like entity details

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "id": "01KDWN24ES262ZAKER5ATD945A",
      "superset_dashboard_id": "123",
      "embed_uuid": "550e8400-e29b-41d4-a716-446655440000",
      "name_en": "Economic Dashboard",
      "name_ar": "لوحة الاقتصاد",
      "is_published": true,
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-15T10:30:00Z"
    },
    {
      "id": "01KDWN24ES262ZAKER5ATD945B",
      "superset_dashboard_id": "124",
      "embed_uuid": "660e8400-e29b-41d4-a716-446655440001",
      "name_en": "Population Statistics",
      "name_ar": "إحصائيات السكان",
      "is_published": true,
      "created_at": "2024-01-02T00:00:00Z",
      "updated_at": "2024-01-16T10:30:00Z"
    }
  ]
}
```

**Field Descriptions**

- `id`: String (ULID) - Unique identifier for the dashboard
- `superset_dashboard_id`: String - Superset dashboard ID
- `embed_uuid`: String - UUID for embedding the dashboard in Superset
- `name_en`: String - Dashboard name in English
- `name_ar`: String - Dashboard name in Arabic
- `is_published`: Boolean - Always `true` (only published dashboards are returned)
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

**Error Responses**

This endpoint typically does not return errors. If there are no published dashboards, it returns an empty array.

---

### 2. Generate Embed Token

**GET** `/dashboards/<dashboard_id>/embed-token/`

**Authentication:** Optional (works for both authenticated and anonymous users)

**Permission:** None required (public endpoint)

Generate an embed token for a published dashboard. This token is used to embed the dashboard in external applications (e.g., public portal, iframe).

**URL Parameters:**

- `dashboard_id` (String, required)
  - Dashboard ID (ULID format)
  - Must be a valid dashboard ID that exists in the system
  - Dashboard must be published (`is_published=True`)
  - Dashboard must have an `embed_uuid`

**Business Rules**

1. **Dashboard Requirements**

   - Dashboard must exist in the system
   - Dashboard must be published (`is_published=True`)
   - Dashboard must have a valid `embed_uuid` (not null and not empty)

2. **Token Generation**

   - Generates a guest token from Superset
   - Token includes user information (authenticated user or "guest")
   - Token has an expiration time set by Superset

3. **User Information**

   - If user is authenticated: Uses actual user information (username, user_id)
   - If user is anonymous: Uses "guest" as username and user_id

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
    "expires_at": "2024-01-15T11:30:00Z",
    "dashboard_id": "01KDWN24ES262ZAKER5ATD945A"
  }
}
```

**Field Descriptions**

- `token`: String - JWT token for embedding the dashboard in Superset
- `expires_at`: String - ISO 8601 datetime when the token expires
- `dashboard_id`: String - Dashboard ID (ULID format)

**Error Responses**

#### 400 Bad Request - Dashboard not published

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "bad_request",
        "detail": "Dashboard does not have embed UUID. Please enable embedding first."
      }
    ]
  }
}
```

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
        "detail": "Failed to generate embed token: <error_message>"
      }
    ]
  }
}
```

---

## Example Use Cases

### 1. List Published Dashboards

```javascript
fetch("/api/v1/superset/dashboards/published/", {
  headers: {
    // Optional: Authorization header if endpoint requires authentication
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Published dashboards:", data.data);
      // Display dashboards in public portal
    }
  });
```

### 2. Generate Embed Token for Authenticated User

```javascript
const dashboardId = "01KDWN24ES262ZAKER5ATD945A";
fetch(`/api/v1/superset/dashboards/${dashboardId}/embed-token/`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Embed token:", data.data.token);
      console.log("Expires at:", data.data.expires_at);
      // Use token to embed dashboard in iframe
      embedDashboard(data.data.token, data.data.dashboard_id);
    }
  });
```

### 3. Generate Embed Token for Anonymous User

```javascript
const dashboardId = "01KDWN24ES262ZAKER5ATD945A";
fetch(`/api/v1/superset/dashboards/${dashboardId}/embed-token/`)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Guest embed token:", data.data.token);
      // Use token to embed dashboard in public portal
      embedDashboard(data.data.token, data.data.dashboard_id);
    }
  });
```

### 4. Embed Dashboard in iframe

```javascript
async function embedDashboard(dashboardId) {
  // Step 1: Get embed token
  const tokenResponse = await fetch(
    `/api/v1/superset/dashboards/${dashboardId}/embed-token/`
  );
  const tokenData = await tokenResponse.json();

  if (!tokenData.success) {
    console.error("Failed to get embed token:", tokenData.error);
    return;
  }

  // Step 2: Get dashboard details
  const dashboardResponse = await fetch(
    `/api/v1/superset/dashboards/published/`
  );
  const dashboardData = await dashboardResponse.json();
  const dashboard = dashboardData.data.find((d) => d.id === dashboardId);

  if (!dashboard) {
    console.error("Dashboard not found");
    return;
  }

  // Step 3: Build Superset embed URL
  const supersetBaseUrl = "https://superset.example.com"; // Your Superset URL
  const embedUrl = `${supersetBaseUrl}/superset/dashboard/${dashboard.embed_uuid}/?standalone=true`;

  // Step 4: Create iframe
  const iframe = document.createElement("iframe");
  iframe.src = embedUrl;
  iframe.width = "100%";
  iframe.height = "800px";
  iframe.frameBorder = "0";

  // Step 5: Add iframe to page
  document.getElementById("dashboard-container").appendChild(iframe);

  // Step 6: Post message with token to iframe (Superset will handle this)
  iframe.onload = () => {
    iframe.contentWindow.postMessage(
      {
        type: "guestToken",
        token: tokenData.data.token,
      },
      supersetBaseUrl
    );
  };
}
```

### 5. Display Published Dashboards List

```javascript
async function loadPublishedDashboards() {
  const response = await fetch("/api/v1/superset/dashboards/published/");
  const data = await response.json();

  if (data.success) {
    const dashboardList = document.getElementById("dashboard-list");
    data.data.forEach((dashboard) => {
      const item = document.createElement("div");
      item.innerHTML = `
        <h3>${dashboard.name_en}</h3>
        <p>${dashboard.name_ar}</p>
        <button onclick="embedDashboard('${dashboard.id}')">
          View Dashboard
        </button>
      `;
      dashboardList.appendChild(item);
    });
  }
}
```

---

## Notes

1. **Published Dashboards**: Only dashboards with `is_published=True` and a valid `embed_uuid` are returned by the published dashboards endpoint.

2. **Embed Token**:

   - Tokens are generated on-demand from Superset
   - Tokens have expiration times set by Superset
   - Tokens should be refreshed before expiration for long-lived embedded dashboards

3. **Authentication**:

   - The published dashboards endpoint may be public (no authentication required)
   - The embed token endpoint works for both authenticated and anonymous users
   - Authenticated users get tokens with their user information
   - Anonymous users get tokens with "guest" user information

4. **Embedding**:

   - Use the `embed_uuid` from the dashboard to build the Superset embed URL
   - Use the token from the embed token endpoint to authenticate the iframe
   - Superset handles the token validation and dashboard rendering

5. **Public Portal**:

   - These endpoints are designed for public-facing portals
   - They return only essential information needed for embedding
   - Sensitive information like entity details is excluded

6. **Response Wrapping**: All responses are wrapped by middleware:

   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`

7. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error

8. **Dashboard IDs**: All dashboard IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)

9. **Superset Integration**:

   - Embed tokens are generated via Superset API
   - The `embed_uuid` is used to identify the dashboard in Superset
   - The token provides access control and user context

10. **Token Expiration**:

    - Tokens have expiration times set by Superset
    - Frontend should handle token refresh before expiration
    - Expired tokens will cause embedding to fail

11. **Use Case**:
    - Published dashboards endpoint: List all available dashboards for public portal
    - Embed token endpoint: Get authentication token for embedding a specific dashboard

---

## Integration with Public Portal

These endpoints are typically used in public-facing portals:

1. **Step 1**: Frontend calls `/dashboards/published/` to get list of available dashboards
2. **Step 2**: User selects a dashboard from the list
3. **Step 3**: Frontend calls `/dashboards/<dashboard_id>/embed-token/` to get embed token
4. **Step 4**: Frontend uses `embed_uuid` and token to embed dashboard in iframe

**Recommended Frontend Flow:**

```javascript
// Step 1: Load published dashboards
const dashboardsResponse = await fetch(
  "/api/v1/superset/dashboards/published/"
);
const dashboardsData = await dashboardsResponse.json();

// Step 2: Display dashboards
const dashboardOptions = dashboardsData.data.map((dashboard) => ({
  id: dashboard.id,
  name: dashboard.name_en,
  nameAr: dashboard.name_ar,
}));

// Step 3: User clicks on dashboard, get embed token
async function viewDashboard(dashboardId) {
  const tokenResponse = await fetch(
    `/api/v1/superset/dashboards/${dashboardId}/embed-token/`
  );
  const tokenData = await tokenResponse.json();

  if (tokenData.success) {
    // Step 4: Embed dashboard
    const dashboard = dashboardsData.data.find((d) => d.id === dashboardId);
    embedSupersetDashboard(
      dashboard.embed_uuid,
      tokenData.data.token,
      tokenData.data.expires_at
    );
  }
}
```
