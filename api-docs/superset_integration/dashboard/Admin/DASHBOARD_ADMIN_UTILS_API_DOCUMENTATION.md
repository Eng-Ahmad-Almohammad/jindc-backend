# Dashboard Admin Utils API Documentation

This document describes the admin Dashboard utility endpoints (available dashboards, available sections, and submit-to-workflow) and their validation rules. Use this as a reference for frontend validation implementation.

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
  - `EMPLOYEE` access context for available dashboards endpoint (no specific permission required)
  - `EMPLOYEE` access context for available sections endpoint (no specific permission required)
  - `superset_integration.dashboard.write_dashboard` for submit-to-workflow endpoint

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Dashboard Admin Endpoints

### 1. Get Available Dashboards

**GET** `/admin/dashboards/available/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `EMPLOYEE` access context (no specific permission code required)

List dashboards available from Superset that are published but not yet published locally. This endpoint is used in the dashboard creation wizard to show available Superset dashboards.

**Query Parameters:**

- `limit` (Integer)

  - Maximum number of dashboards to return per request (Superset `page_size`)
  - Optional; default **100**
  - Must be a **positive** integer (`> 0`). Invalid or missing values fall back to the default

- `offset` (Integer)

  - Zero-based offset into the full result set, used with `limit` for pagination
  - Optional; default **0**
  - Must be a **non-negative** integer (`>= 0`). Invalid or missing values fall back to the default

**Pagination behavior:**

The backend calls the Superset list API with `page = offset // limit` and `page_size = limit`. For predictable “pages”, use `offset` values that are multiples of `limit` (e.g. `limit=50` and `offset=0`, `50`, `100`, …).

**Example:**

```http
GET /api/v1/superset/admin/dashboards/available/?limit=50&offset=0
```

**Validation Rules:**

#### Query parameter validation

1. **limit**: If absent, not an integer, or `<= 0`, it defaults to **100**.
2. **offset**: If absent, not an integer, or `< 0`, it defaults to **0**.

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "id": 123,
      "uuid": "abc123-def456-ghi789",
      "dashboard_title": "Population Dashboard",
      "url": "/superset/dashboard/123/",
      "thumbnail_url": "/static/assets/images/dashboard-thumb.png",
      "owners": [
        {
          "id": 1,
          "first_name": "Admin",
          "last_name": "User"
        }
      ],
      "created_on_delta_humanized": "2 months ago",
      "changed_on_delta_humanized": "1 week ago",
      "published": true,
      "status": "published"
    },
    {
      "id": 124,
      "uuid": "xyz789-abc123-def456",
      "dashboard_title": "Economic Indicators",
      "url": "/superset/dashboard/124/",
      "thumbnail_url": null,
      "owners": [],
      "created_on_delta_humanized": "1 month ago",
      "changed_on_delta_humanized": "3 days ago",
      "published": true,
      "status": "published"
    }
  ]
}
```

**Field Descriptions:**

- `id`: Integer - Superset dashboard ID
- `uuid`: String (nullable) - Superset dashboard UUID
- `dashboard_title`: String - Dashboard title in Superset
- `url`: String (nullable) - Relative URL to the dashboard in Superset
- `thumbnail_url`: String (nullable) - Relative URL to the dashboard thumbnail image
- `owners`: Array - List of dashboard owners (from Superset)
  - Each owner object contains `id`, `first_name`, `last_name`
- `created_on_delta_humanized`: String (nullable) - Human-readable time since creation (e.g., "2 months ago")
- `changed_on_delta_humanized`: String (nullable) - Human-readable time since last change (e.g., "1 week ago")
- `published`: Boolean - Whether the dashboard is published in Superset
- `status`: String (nullable) - Dashboard status in Superset (e.g., "published", "draft")

**Business Rules:**

1. **Superset Filtering**:
   - Only returns dashboards that are published in Superset (`published=true`)
   - Uses Superset API filter: `{"col": "published", "opr": "eq", "value": true}`

2. **Use Case**:
   - This endpoint is typically used in the dashboard creation wizard
   - Frontend displays available Superset dashboards
   - User selects a dashboard from the list
   - Frontend uses the dashboard `id` when creating the Dashboard record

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

#### 403 Forbidden - Missing EMPLOYEE context:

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

### 2. Get Available Sections

**GET** `/admin/dashboards/available-sections/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `EMPLOYEE` access context (no specific permission code required)

Get all available sections (sections without dashboards) that are published. Returns sections that don't have a dashboard yet, so frontend can show only available options in the dashboard creation wizard.

**Query Parameters:**

- `search` (String)

  - Search term to filter sections by name
  - Optional, can be empty
  - Performs case-insensitive partial match on `name_en` or `name_ar`
  - No error codes (optional field)

**Validation Rules:**

#### Query Parameter Validation:

1. **Search Validation**:
   - Optional parameter
   - Empty strings are treated as no search
   - Whitespace is trimmed

#### Business Rules:

1. **Published Sections Only**:
   - Only returns published sections (`is_published=True`)
   - Uses `get_latest_published_versions` to filter for latest published versions

2. **Available Sections**:
   - Returns all published sections (`is_published=True`)
   - Each section is marked as `available: true` (multiple dashboards per section are allowed)

3. **Search Filtering**:
   - If `search` parameter is provided, filters sections where `name_en` or `name_ar` contains the search term (case-insensitive, partial match)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "sections": [
      {
        "id": "01JDQKSECTION0000000001",
        "name_en": "Demographics",
        "name_ar": "التركيبة السكانية",
        "description_en": "Demographics section",
        "description_ar": "قسم التركيبة السكانية",
        "available": true
      },
      {
        "id": "01JDQKSECTION0000000002",
        "name_en": "Economy",
        "name_ar": "الاقتصاد",
        "description_en": "Economy section",
        "description_ar": "قسم الاقتصاد",
        "available": true
      }
    ]
  }
}
```

**Field Descriptions:**

- `sections`: Array - List of available section objects
  - `id`: String (ULID) - Section ContentNode ID
  - `name_en`: String - Section name in English
  - `name_ar`: String - Section name in Arabic
  - `description_en`: String (nullable) - Section description in English
  - `description_ar`: String (nullable) - Section description in Arabic
  - `available`: Boolean - Always `true` (only available sections are returned)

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

#### 403 Forbidden - Missing EMPLOYEE context:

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

### 3. Submit Dashboard to Workflow

**POST** `/admin/dashboards/<id>/submit-to-workflow/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dashboard.write_dashboard` with `EMPLOYEE` access context

Submit a dashboard to the workflow for review and publication. This endpoint handles both initial submission and resubmission after being returned to the submitter.

**Path Parameters:**

- `id` (String, required)
  - Dashboard ID (ULID format)
  - Must be a valid Dashboard ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Request Body:**

None (empty body)

**Validation Rules:**

#### Business Rules:

1. **Ownership Requirement**:
   - Only the creator (`created_by`) or superusers can submit a dashboard
   - Returns 403 Forbidden if user is not the owner

2. **Initial Submission**:
   - If the dashboard has no workflow instance, creates a new workflow instance
   - Sets workflow status to `submitted`
   - Creates `StepExecution` records for all workflow steps
   - Creates `ActionExecution` records for each step

3. **Resubmission**:
   - If the dashboard was returned to submitter (workflow status=`draft`), resubmits it
   - Sets workflow status to `submitted`
   - Creates a new `StepExecution` for the initial step
   - Creates `ActionExecution` records

4. **Workflow Status Transitions**:
   - `draft` → `submitted` (resubmission)
   - No workflow instance → `submitted` (initial submission)

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "detail": "Dashboard submitted to workflow successfully."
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
        "attr": null,
        "code": "invalid",
        "detail": "Dashboard cannot be submitted to workflow: <error_message>"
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

### 1. List Available Dashboards from Superset

```javascript
fetch("/api/v1/superset/admin/dashboards/available/", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Available dashboards:", data.data);
    // Display dashboards in dropdown/select
    const dashboardOptions = data.data.map((dashboard) => ({
      value: dashboard.id,
      label: dashboard.dashboard_title,
    }));
  });
```

### 2. Get Available Sections

```javascript
fetch("/api/v1/superset/admin/dashboards/available-sections/", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Available sections:", data.data.sections);
    // Display sections in dropdown/select
    const sectionOptions = data.data.sections.map((section) => ({
      value: section.id,
      label: section.name_en,
    }));
  });
```

### 3. Search Available Sections

```javascript
const searchTerm = "demographics";
fetch(
  `/api/v1/superset/admin/dashboards/available-sections/?search=${searchTerm}`,
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  }
)
  .then((response) => response.json())
  .then((data) => {
    console.log("Matching sections:", data.data.sections);
  });
```

### 4. Submit Dashboard to Workflow

```javascript
const dashboardId = "01JDQKDASH00000000001";
fetch(`/api/v1/superset/admin/dashboards/${dashboardId}/submit-to-workflow/`, {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Dashboard submitted:", data.data.detail);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Complete Dashboard Creation Flow

```javascript
// Step 1: Fetch available dashboards from Superset
const dashboardsResponse = await fetch(
  "/api/v1/superset/admin/dashboards/available/",
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  }
);
const dashboardsData = await dashboardsResponse.json();
const availableDashboards = dashboardsData.data;

// Step 2: Fetch available sections
const sectionsResponse = await fetch(
  "/api/v1/superset/admin/dashboards/available-sections/",
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  }
);
const sectionsData = await sectionsResponse.json();
const availableSections = sectionsData.data.sections;

// Step 3: User selects dashboard and section, create Dashboard
const selectedDashboardId = availableDashboards[0].id;
const selectedSectionId = availableSections[0].id;

const dashboardData = {
  superset_dashboard_id_en: selectedDashboardId.toString(),
  superset_dashboard_id_ar: null,
  entity_id: selectedSectionId,
};

const createResponse = await fetch("/api/v1/superset/admin/dashboards/", {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(dashboardData),
});
const createData = await createResponse.json();

if (createData.success) {
  const dashboardId = createData.data.id;
  console.log("Dashboard created:", dashboardId);

  // Step 4: Submit to workflow
  const submitResponse = await fetch(
    `/api/v1/superset/admin/dashboards/${dashboardId}/submit-to-workflow/`,
    {
      method: "POST",
      headers: {
        Authorization: "Bearer <access_token>",
        "Content-Type": "application/json",
      },
    }
  );
  const submitData = await submitResponse.json();
  if (submitData.success) {
    console.log("Dashboard submitted to workflow");
  }
}
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Dashboard IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. The endpoints require `EMPLOYEE` access context
4. **Available Dashboards Endpoint**:
   - Returns only published dashboards from Superset
   - Used in dashboard creation wizard
   - Dashboard data comes directly from Superset API (not from local database)
5. **Available Sections Endpoint**:
   - Returns only published sections
   - Multiple dashboards can be created per section
   - Search is case-insensitive and performs partial matching
6. **Submit to Workflow Endpoint**:
   - Handles both initial submission and resubmission
   - Only the creator or superusers can submit
   - Sets workflow status to `submitted` upon submission
   - Creates workflow instance, step executions, and action executions
7. All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`
8. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
