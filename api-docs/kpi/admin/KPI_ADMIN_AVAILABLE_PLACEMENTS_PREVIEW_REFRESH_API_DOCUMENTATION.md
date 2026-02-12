# KPI Admin Available Placements, Preview, Refresh & Submit to Workflow API Documentation

This document describes the admin KPI available placements, preview, refresh, and submit-to-workflow endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/kpis/` (exact base path may vary based on your Django URL configuration).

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
  - `kpi.kpi.write_kpi` for available placements endpoint
  - `kpi.kpi.read_kpi` for preview endpoint
  - `kpi.kpi.write_kpi` for refresh endpoint
  - `kpi.kpi.write_kpi` for submit-to-workflow endpoint

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## KPI Admin Endpoints

### 1. Get Available Placements

**GET** `/admin/available-placements/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpi.write_kpi` with `EMPLOYEE` access context

Returns all placements that have less than 12 KPIs, grouped by type. This allows the frontend to show only available options in the KPI creation wizard, preventing users from selecting placements that are already full.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "main": [
      {
        "id": "01JDQKMAIN00000000001",
        "name_en": "Main Page",
        "name_ar": "الصفحة الرئيسية",
        "current_count": 5,
        "available": true,
        "max_allowed": 12
      }
    ],
    "governorates": [
      {
        "id": "01JDQKGOV000000000001",
        "name_en": "Amman",
        "name_ar": "عمان",
        "current_count": 8,
        "available": true,
        "max_allowed": 12
      },
      {
        "id": "01JDQKGOV000000000002",
        "name_en": "Irbid",
        "name_ar": "إربد",
        "current_count": 3,
        "available": true,
        "max_allowed": 12
      }
    ],
    "topics": [
      {
        "id": "01JDQKTOPIC00000000001",
        "name_en": "Education",
        "name_ar": "التعليم",
        "current_count": 11,
        "available": true,
        "max_allowed": 12
      }
    ],
    "sections": [
      {
        "id": "01JDQKSECTION0000000001",
        "name_en": "Primary Education",
        "name_ar": "التعليم الأساسي",
        "current_count": 0,
        "available": true,
        "max_allowed": 12
      }
    ]
  }
}
```

**Field Descriptions:**

- `main`: Array of main page placements (typically 0-1 items)

  - `id`: String (ULID) - Main page ID
  - `name_en`: String - Always "Main Page"
  - `name_ar`: String - Always "الصفحة الرئيسية"
  - `current_count`: Integer - Number of KPIs currently placed on main page
  - `available`: Boolean - Always `true` (only available placements are returned)
  - `max_allowed`: Integer - Always `12` (maximum KPIs per placement)

- `governorates`: Array of governorate placements

  - `id`: String (ULID) - Governorate ID
  - `name_en`: String - Governorate name in English
  - `name_ar`: String - Governorate name in Arabic
  - `current_count`: Integer - Number of KPIs currently placed on this governorate
  - `available`: Boolean - Always `true` (only available placements are returned)
  - `max_allowed`: Integer - Always `12`

- `topics`: Array of topic placements

  - `id`: String (ULID) - Topic (ContentNode) ID
  - `name_en`: String - Topic name in English
  - `name_ar`: String - Topic name in Arabic
  - `current_count`: Integer - Number of KPIs currently placed on this topic
  - `available`: Boolean - Always `true` (only available placements are returned)
  - `max_allowed`: Integer - Always `12`

- `sections`: Array of section placements
  - `id`: String (ULID) - Section (ContentNode) ID
  - `name_en`: String - Section name in English
  - `name_ar`: String - Section name in Arabic
  - `current_count`: Integer - Number of KPIs currently placed on this section
  - `available`: Boolean - Always `true` (only available placements are returned)
  - `max_allowed`: Integer - Always `12`

**Notes:**

- Only placements with `current_count < 12` are returned
- If a placement has exactly 12 KPIs, it will not appear in the response
- Empty arrays (`[]`) are returned for placement types that have no available options
- The `main` array will contain at most 1 item (there is typically only one main page)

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

### 2. Preview KPI Value

**GET** `/admin/<id>/preview/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpi.read_kpi` with `EMPLOYEE` access context

Fetches the real-time value from Superset for preview purposes. This does **not** update the KPI snapshot in the database. Use this endpoint to see what the current value would be if you refreshed the KPI, without actually performing the refresh.

**Path Parameters:**

- `id` (String, required)
  - KPI ID (ULID format)
  - Must be a valid KPI ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKKPI000000000001",
    "name_en": "Total Population",
    "name_ar": "إجمالي السكان",
    "superset_chart_id": "123",
    "preview_value": "1050000.00",
    "cached_current_value": "1000000.00",
    "cached_previous_value": "950000.00",
    "last_snapshot_date": "2024-01-01T00:00:00Z"
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) - KPI identifier
- `name_en`: String - KPI name in English
- `name_ar`: String - KPI name in Arabic
- `superset_chart_id`: String - ID of the Superset chart
- `preview_value`: String (nullable) - Real-time value fetched from Superset (as decimal string). This is the value that would be set as `current_value` if you refresh the KPI. `null` if the value could not be fetched.
- `cached_current_value`: String (nullable) - Current cached value in database (as decimal string). `null` if no value has been cached yet.
- `cached_previous_value`: String (nullable) - Previous cached value in database (as decimal string). `null` if no previous value exists.
- `last_snapshot_date`: String (nullable) - ISO 8601 datetime of last snapshot. `null` if no snapshot has been taken yet.

**Use Cases:**

- Preview what the new value would be before refreshing
- Compare real-time value with cached value
- Verify that the Superset chart is accessible and returning data
- Debug issues with chart data extraction

**Error Responses:**

#### 400 Bad Request - Failed to fetch value from Superset:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": null,
        "code": "chart_could_be_deleted",
        "detail": "Failed to preview KPI, it could be a technical issue or the chart is deleted."
      }
    ]
  }
}
```

This error occurs when:

- The Superset chart has been deleted
- The chart's `query_context` is invalid or missing
- There is a network/connectivity issue with Superset
- The chart data extraction fails

#### 404 Not Found - KPI does not exist:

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

### 3. Refresh KPI Snapshot

**PUT** `/admin/<id>/refresh/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpi.write_kpi` with `EMPLOYEE` access context

Refreshes the KPI snapshot by fetching the current value from Superset and updating the database. This endpoint allows you to control whether the current value should be saved as the previous value before fetching the new value.

**Path Parameters:**

- `id` (String, required)
  - KPI ID (ULID format)
  - Must be a valid KPI ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Request Body:**

```json
{
  "save_current_as_previous": true
}
```

**Request Body Fields:**

- `save_current_as_previous` (Boolean, optional)
  - Default: `true`
  - If `true`:
    - Moves `current_value` → `previous_value`
    - Fetches new value from Superset → `current_value`
    - Updates `last_snapshot_date` to current timestamp
    - This is the normal snapshot behavior (used by periodic jobs)
  - If `false`:
    - Only fetches new value from Superset → `current_value`
    - `previous_value` remains unchanged
    - `last_snapshot_date` remains unchanged
    - Use this when you just want to sync the current value without affecting the snapshot history

**Validation Rules:**

- `save_current_as_previous`:
  - Type: Boolean
  - Optional (defaults to `true` if not provided)
  - Error codes:
    - `invalid`: "Must be a valid boolean."

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKKPI000000000001",
    "name_en": "Total Population",
    "name_ar": "إجمالي السكان",
    "description_en": "Total population count",
    "description_ar": "عدد السكان الإجمالي",
    "superset_chart_id": "123",
    "refresh_period": "year",
    "positive_change_color": "#10b981",
    "negative_change_color": "#ef4444",
    "current_value": "1050000.00",
    "previous_value": "1000000.00",
    "last_snapshot_date": "2024-01-15T10:30:00Z",
    "icon": "users",
    "icon_color": "#10b981",
    "unit_en": "people",
    "unit_ar": "أشخاص",
    "placements": [
      {
        "id": "01JDQKPLACE0000000001",
        "entity_type": "main",
        "entity_id": "01JDQKMAIN00000000001",
        "entity_info": {
          "id": "01JDQKMAIN00000000001",
          "type": "mainpage"
        },
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      }
    ],
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

**Field Descriptions:**

Same as the KPI detail response. See [KPI Admin Retrieve, Update & Delete API Documentation](./KPI_ADMIN_RETRIEVE_UPDATE_DELETE_API_DOCUMENTATION.md) for details.

**Use Cases:**

#### Normal Snapshot (save_current_as_previous=true):

```json
{
  "save_current_as_previous": true
}
```

- Use when taking a periodic snapshot (yearly/quarterly)
- Preserves value history for percentage change calculations
- Updates `last_snapshot_date` so periodic jobs know when the last snapshot occurred
- Example: Moving from Q1 to Q2, you want to save Q1 value as previous and fetch Q2 value as current

#### Sync Current Value Only (save_current_as_previous=false):

```json
{
  "save_current_as_previous": false
}
```

- Use when you just want to sync the current value from Superset
- Does not affect the snapshot history
- Does not update `last_snapshot_date`
- Example: The Superset query was updated and you want to refresh the current value without affecting the previous snapshot

**Error Responses:**

#### 400 Bad Request - Validation Error:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "save_current_as_previous",
        "code": "invalid",
        "detail": "Must be a valid boolean."
      }
    ]
  }
}
```

#### 400 Bad Request - Failed to fetch value from Superset:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": null,
        "code": "chart_could_be_deleted",
        "detail": "Failed to refresh KPI snapshot, it could be a technical issue or the chart is deleted."
      }
    ]
  }
}
```

This error occurs when:

- The Superset chart has been deleted
- The chart's `query_context` is invalid or missing
- There is a network/connectivity issue with Superset
- The chart data extraction fails
- The extracted value is `null`

#### 404 Not Found - KPI does not exist:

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

#### 405 Method Not Allowed - Wrong HTTP method:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "method_not_allowed",
        "detail": "Method 'PATCH' not allowed."
      }
    ]
  }
}
```

This endpoint only accepts `PUT` requests. `PATCH` and other methods are not allowed.

---

### 4. Submit KPI to Workflow

**POST** `/admin/<id>/submit-to-workflow/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpi.write_kpi` with `EMPLOYEE` access context

Submit a KPI to workflow. This endpoint handles both:

- Initial submission of a draft KPI
- Resubmission when the KPI was returned to the submitter

**Path Parameters:**

- `id` (String, required)
  - KPI ID (ULID format)
  - Must be a valid KPI ID that exists in the system

**Request Body:**

No request body is required.

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "detail": "KPI submitted to workflow successfully."
  }
}
```

**Error Responses:**

#### 404 Not Found - KPI does not exist:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "id",
        "code": "not_found",
        "detail": "KPI not found."
      }
    ]
  }
}
```

#### 400 Bad Request - KPI already in active workflow state:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": null,
        "code": "workflow_active",
        "detail": "KPI is already in workflow review."
      }
    ]
  }
}
```

#### 403 Forbidden - Not owner or missing permission:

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

### 1. Get Available Placements for KPI Creation Wizard

```javascript
fetch("/api/v1/kpis/admin/available-placements/", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const placements = data.data;

      // Show only available placements in the wizard
      console.log("Available main pages:", placements.main);
      console.log("Available governorates:", placements.governorates);
      console.log("Available topics:", placements.topics);
      console.log("Available sections:", placements.sections);

      // Filter out full placements (they won't be in the response anyway)
      // This prevents users from selecting placements that are already full
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Preview KPI Value Before Refresh

```javascript
const kpiId = "01JDQKKPI000000000001";
fetch(`/api/v1/kpis/admin/${kpiId}/preview/`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const preview = data.data;

      console.log("Real-time value:", preview.preview_value);
      console.log("Cached value:", preview.cached_current_value);
      console.log("Previous value:", preview.cached_previous_value);

      // Show comparison to user before they decide to refresh
      if (preview.preview_value !== preview.cached_current_value) {
        console.log("Value has changed! Consider refreshing.");
      }
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Refresh KPI with Normal Snapshot Behavior

```javascript
const kpiId = "01JDQKKPI000000000001";
fetch(`/api/v1/kpis/admin/${kpiId}/refresh/`, {
  method: "PUT",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    save_current_as_previous: true,
  }),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("KPI refreshed:", data.data);
      console.log("New current value:", data.data.current_value);
      console.log("Previous value (old current):", data.data.previous_value);
      console.log("Snapshot date updated:", data.data.last_snapshot_date);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Sync Current Value Without Affecting Snapshot

```javascript
const kpiId = "01JDQKKPI000000000001";
fetch(`/api/v1/kpis/admin/${kpiId}/refresh/`, {
  method: "PUT",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    save_current_as_previous: false,
  }),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Current value synced:", data.data.current_value);
      console.log("Previous value unchanged:", data.data.previous_value);
      console.log("Snapshot date unchanged:", data.data.last_snapshot_date);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Refresh KPI with Default Behavior (save_current_as_previous=true)

```javascript
const kpiId = "01JDQKKPI000000000001";
// Omitting save_current_as_previous defaults to true
fetch(`/api/v1/kpis/admin/${kpiId}/refresh/`, {
  method: "PUT",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify({}),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("KPI refreshed with default behavior");
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 6. Submit KPI to Workflow

```javascript
const kpiId = "01JDQKKPI000000000001";

fetch(`/api/v1/kpis/admin/${kpiId}/submit-to-workflow/`, {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(data.data.detail);
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. KPI IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. All endpoints require `EMPLOYEE` access context
4. **Available Placements Endpoint**:
   - Only returns placements with less than 12 KPIs
   - Empty arrays are returned for placement types with no available options
   - The `main` array typically contains 0-1 items
5. **Preview Endpoint**:
   - Does not modify the database
   - Fetches real-time data from Superset
   - Use this to check what the value would be before refreshing
   - Returns `null` for `preview_value` if the value cannot be fetched
6. **Refresh Endpoint**:
   - Only accepts `PUT` requests (not `PATCH` or `GET`)
   - `save_current_as_previous` defaults to `true` if not provided
   - When `save_current_as_previous=true`, this is a "snapshot" operation that updates `last_snapshot_date`
   - When `save_current_as_previous=false`, this is a "sync" operation that only updates `current_value`
   - The `last_snapshot_date` is only updated when `save_current_as_previous=true`
   - This allows periodic jobs to correctly determine when the last snapshot occurred
7. **Value Extraction**:
   - Values are extracted from Superset chart data using the chart's `query_context`
   - If the chart is deleted or inaccessible, both preview and refresh will fail
   - Values are returned as decimal strings (e.g., `"1000000.00"`)
8. **Error Handling**:
   - Both preview and refresh endpoints return the same error code (`chart_could_be_deleted`) when Superset access fails
   - This error indicates either a technical issue or that the chart has been deleted
9. **Submit to Workflow**:
   - Endpoint: `POST /admin/<id>/submit-to-workflow/`
   - Handles both initial submission and resubmission
   - Requires KPI ownership (`IsOwnerOrReadOnly`)
   - Returns 201 with success detail message
10. All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`
11. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
