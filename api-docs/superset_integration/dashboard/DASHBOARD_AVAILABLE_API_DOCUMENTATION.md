# Dashboard Available API Documentation

This document describes the available dashboards endpoint that lists dashboards from Superset that are not yet published in the system. Use this as a reference for frontend validation implementation.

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

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Dashboard Endpoints

### 1. List Available Dashboards from Superset

**GET** `/dashboards/available/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dashboard.view_dashboard` with `EMPLOYEE` access context

Get a list of all published dashboards available in Superset that can be imported into the system. This endpoint fetches dashboards directly from Superset API and returns only published dashboards.

**Query Parameters:**

None. This endpoint does not accept query parameters.

**Business Rules:**

1. **Superset Integration**:

   - Fetches dashboards directly from Superset API
   - Only returns dashboards that are published in Superset (`published = true`)
   - Does not filter by whether they're already imported into the system

2. **Response Structure**:

   - Returns dashboard information from Superset
   - Includes Superset-specific fields like `id`, `uuid`, `dashboard_title`, `url`, etc.

3. **Use Case**:
   - Used in dashboard creation wizard to show available dashboards from Superset
   - Helps users discover dashboards that can be imported
   - Frontend can filter out already-imported dashboards by comparing with the list endpoint

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "id": 123,
      "uuid": "550e8400-e29b-41d4-a716-446655440000",
      "dashboard_title": "Economic Indicators",
      "url": "/superset/dashboard/123/",
      "thumbnail_url": "/static/assets/images/dashboard-thumb.png",
      "owners": [
        {
          "id": 1,
          "username": "admin",
          "first_name": "Admin",
          "last_name": "User"
        }
      ],
      "created_on_delta_humanized": "2 days ago",
      "changed_on_delta_humanized": "1 day ago",
      "published": true,
      "status": "published"
    },
    {
      "id": 124,
      "uuid": "660e8400-e29b-41d4-a716-446655440001",
      "dashboard_title": "Population Statistics",
      "url": "/superset/dashboard/124/",
      "thumbnail_url": null,
      "owners": [],
      "created_on_delta_humanized": "1 week ago",
      "changed_on_delta_humanized": "3 days ago",
      "published": true,
      "status": "published"
    }
  ]
}
```

**Field Descriptions:**

- `id`: Integer - Superset dashboard ID (use this as `superset_dashboard_id` when creating)
- `uuid`: String (nullable) - Superset dashboard UUID
- `dashboard_title`: String - Dashboard title in Superset
- `url`: String (nullable) - Relative URL to the dashboard in Superset
- `thumbnail_url`: String (nullable) - URL to dashboard thumbnail image
- `owners`: Array - List of dashboard owners
  - `id`: Integer - Owner ID
  - `username`: String - Owner username
  - `first_name`: String - Owner first name
  - `last_name`: String - Owner last name
- `created_on_delta_humanized`: String - Human-readable time since creation (e.g., "2 days ago")
- `changed_on_delta_humanized`: String - Human-readable time since last change (e.g., "1 day ago")
- `published`: Boolean - Always `true` (only published dashboards are returned)
- `status`: String (nullable) - Dashboard status (e.g., "published", "draft")

**Error Responses:**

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
        "detail": "Failed to fetch dashboards: <error_message>"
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

## Notes

1. **Superset Integration**: This endpoint fetches dashboards directly from Superset API, not from the local database.

2. **Published Filter**: Only returns dashboards that are published in Superset (`published = true`).

3. **Not Filtered by Import Status**: This endpoint does not filter out dashboards that are already imported. The frontend should handle this by comparing with the list endpoint.

4. **Dashboard IDs**: The `id` field is the Superset dashboard ID (integer). Use this as `superset_dashboard_id` when creating a dashboard.

5. **URLs**: The `url` and `thumbnail_url` fields are relative URLs from Superset, not full URLs.

6. **Response Wrapping**: All responses are wrapped by middleware:

   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`

7. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error

8. **Authentication**: Requires valid JWT token with `EMPLOYEE` access context

9. **Permission**: Requires `superset_integration.dashboard.view_dashboard` permission

10. **Use Case**: This endpoint is typically used in dashboard creation wizards to show available dashboards from Superset that can be imported into the system.

11. **Performance**: The endpoint queries Superset API directly, so response time depends on Superset server performance.

12. **Error Handling**: If Superset API is unavailable or returns an error, the endpoint returns a 500 Internal Server Error with the error message.
