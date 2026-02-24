# KPI Admin Retrieve, Update & Delete API Documentation

This document describes the admin KPI retrieve, update, and delete endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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
  - `kpi.kpi.read_kpi` for GET requests
  - `kpi.kpi.write_kpi` for PUT/PATCH requests
  - `kpi.kpi.write_kpi` for DELETE requests

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## KPI Admin Endpoints

### 1. Retrieve KPI

**GET** `/admin/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpi.read_kpi` with `EMPLOYEE` access context

Retrieve a specific KPI by its ID. Uses cached DB values for fast response.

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
    "description_en": "Total population count",
    "description_ar": "عدد السكان الإجمالي",
    "superset_chart_id": "123",
    "refresh_period": "year",
    "positive_change_color": "#10b981",
    "negative_change_color": "#ef4444",
    "current_value": "1000000.00",
    "previous_value": "950000.00",
    "current_year": 2024,
    "current_quarter": 1,
    "last_snapshot_date": "2024-01-01T00:00:00Z",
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
      },
      {
        "id": "01JDQKPLACE0000000002",
        "entity_type": "gov",
        "entity_id": "01JDQKGOV000000000001",
        "entity_info": {
          "id": "01JDQKGOV000000000001",
          "code": "AM",
          "name_en": "Amman",
          "name_ar": "عمان"
        },
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      }
    ],
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the KPI
- `name_en`: String - KPI name in English
- `name_ar`: String - KPI name in Arabic
- `description_en`: String - KPI description in English
- `description_ar`: String - KPI description in Arabic
- `superset_chart_id`: String - ID of the Superset chart
- `refresh_period`: String - Refresh period: `"year"` or `"quarter"`
- `positive_change_color`: String - Hex color code for positive changes
- `negative_change_color`: String - Hex color code for negative changes
- `current_value`: String (nullable) - Current snapshot value as decimal string (read-only)
- `previous_value`: String (nullable) - Previous snapshot value as decimal string
- `current_year`: Integer - Current year for the KPI (e.g., 2024)
- `current_quarter`: Integer - Current quarter (1, 2, 3, or 4)
- `last_snapshot_date`: String (nullable) - ISO 8601 datetime of last snapshot (read-only)
- `icon`: String - Lucide icon name
- `icon_color`: String - Hex color code for the icon (e.g., `"#10b981"`)
- `unit_en`: String - Unit of measurement in English
- `unit_ar`: String - Unit of measurement in Arabic
- `placements`: Array - List of placement objects
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

**Error Responses:**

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

### 2. Update KPI

**PUT** `/admin/<id>/` (Full Update)

**PATCH** `/admin/<id>/` (Partial Update)

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpi.write_kpi` with `EMPLOYEE` access context

Update a specific KPI. PUT requires all fields, PATCH allows partial updates.

**Workflow rule:** KPI cannot be updated while workflow status is `submitted`, `active`, or `paused`.

**Path Parameters:**

- `id` (String, required)
  - KPI ID (ULID format)
  - Must be a valid KPI ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Request Body:**

#### PUT (Full Update) - All fields required:

```json
{
  "name_en": "Updated Population",
  "name_ar": "السكان المحدث",
  "description_en": "Updated population count",
  "description_ar": "عدد السكان المحدث",
  "superset_chart_id": "123",
  "refresh_period": "quarter",
  "positive_change_color": "#10b981",
  "negative_change_color": "#ef4444",
  "icon": "users",
  "icon_color": "#10b981",
  "unit_en": "people",
  "unit_ar": "أشخاص",
  "current_year": 2024,
  "current_quarter": 2,
  "previous_value": "900000.00",
  "placements": [
    {
      "place": "main"
    },
    {
      "place": "gov",
      "id": "01JDQKGOV000000000001"
    }
  ]
}
```

#### PATCH (Partial Update) - Only include fields to update:

```json
{
  "name_en": "Updated Population",
  "refresh_period": "quarter",
  "placements": [
    {
      "place": "main"
    }
  ]
}
```

**Validation Rules:**

#### Required Fields (PUT only):

- `name_en` (String)
  - Required for PUT, optional for PATCH
  - Maximum length: 255 characters
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."

- `name_ar` (String)
  - Required for PUT, optional for PATCH
  - Maximum length: 255 characters
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."

- `superset_chart_id` (String)
  - Required for PUT, optional for PATCH
  - Must be a valid integer (Superset chart ID)
  - Chart must exist in Superset
  - Chart must have type `"big"` (big number chart)
  - Can be changed to a different chart (must be unique)
  - Error codes:
    - `required`: "This field is required."
    - `invalid_chart_id`: "Chart ID must be a valid integer." or "Chart not found in Superset" or "Chart must have type 'big', but found '{viz_type}'"
    - `unique`: "kpi with this superset chart id already exists."

- `icon` (String)
  - Required for PUT, optional for PATCH
  - Maximum length: 100 characters
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 100 characters."

- `icon_color` (String)
  - Optional
  - Default: `"#10b981"`
  - Must be a valid hex color code (format: `#RRGGBB`)
  - Error codes:
    - `invalid_color`: "Color must be a valid hex color code (e.g., #10b981)"

- `placements` (Array)
  - Required for PUT, optional for PATCH
  - Must contain at least one placement when provided
  - Maximum 12 KPIs per placement entity
  - Error codes:
    - `required`: "This field is required." (PUT only)
    - `invalid`: "At least one placement is required." or "Placements array cannot be empty."

#### Optional Fields:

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

- `refresh_period` (String)
  - Optional
  - Valid values: `"year"`, `"quarter"`
  - Error codes:
    - `invalid_choice`: "Invalid choice. Must be one of: year, quarter"

- `positive_change_color` (String)
  - Optional
  - Must be a valid hex color code (format: `#RRGGBB`)
  - Error codes:
    - `invalid_color`: "Color must be a valid hex color code (e.g., #10b981)"

- `negative_change_color` (String)
  - Optional
  - Must be a valid hex color code (format: `#RRGGBB`)
  - Error codes:
    - `invalid_color`: "Color must be a valid hex color code (e.g., #ef4444)"

- `current_year` (Integer)
  - Required for PUT, optional for PATCH
  - Current year for the KPI (e.g., 2024)
  - Must be a valid integer
  - Error codes:
    - `required`: "This field is required." (PUT only)
    - `invalid`: "A valid integer is required."

- `current_quarter` (Integer)
  - Required for PUT, optional for PATCH
  - Current quarter (1, 2, 3, or 4)
  - Must be one of: `1`, `2`, `3`, `4`
  - Error codes:
    - `required`: "This field is required." (PUT only)
    - `invalid_choice`: "Invalid choice. Must be one of: 1, 2, 3, 4"

- `previous_value` (Decimal/String)
  - Optional
  - Previous snapshot value for comparison
  - Can be null
  - Must be a valid decimal number if provided
  - Error codes:
    - `invalid`: "A valid number is required."

- `unit_en` (String)
  - Optional
  - Maximum length: 50 characters
  - Error codes:
    - `max_length`: "Ensure this field has no more than 50 characters."

- `unit_ar` (String)
  - Optional
  - Maximum length: 50 characters
  - Error codes:
    - `max_length`: "Ensure this field has no more than 50 characters."

#### Read-Only Fields (Cannot be updated):

- `id` - KPI identifier
- `created_at` - Creation timestamp
- `updated_at` - Last update timestamp (automatically updated)
- `current_value` - Current snapshot value (use refresh endpoint to update)
- `last_snapshot_date` - Last snapshot timestamp (use refresh endpoint to update)

#### Placement Object Validation:

Same as create endpoint. See [KPI Admin List & Create API Documentation](./KPI_ADMIN_LIST_CREATE_API_DOCUMENTATION.md) for details.

#### Business Rules:

1. **Chart Validation** (if `superset_chart_id` is provided):
   - Chart must exist in Superset
   - Chart must be of type `"big"` (big number chart)
   - Chart ID must be unique (if changed to a different chart)

2. **Placement Validation** (if `placements` is provided):
   - At least one placement is required
   - Maximum 12 KPIs per placement entity
   - Entity must exist and be of the correct type

3. **Partial Update (PATCH)**:
   - Only provided fields are updated
   - Omitted fields remain unchanged
   - `placements` field: If provided, replaces all existing placements

4. **Full Update (PUT)**:
   - All fields must be provided
   - Missing fields will cause validation errors

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKKPI000000000001",
    "name_en": "Updated Population",
    "name_ar": "السكان المحدث",
    "description_en": "Updated population count",
    "description_ar": "عدد السكان المحدث",
    "superset_chart_id": "123",
    "refresh_period": "quarter",
    "positive_change_color": "#10b981",
    "negative_change_color": "#ef4444",
    "current_value": "1000000.00",
    "previous_value": "900000.00",
    "current_year": 2024,
    "current_quarter": 2,
    "last_snapshot_date": "2024-01-01T00:00:00Z",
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

**Error Responses:**

#### 400 Bad Request - Validation Error:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "name_en",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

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

### 3. Delete KPI

**DELETE** `/admin/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpi.write_kpi` with `EMPLOYEE` access context

Delete a specific KPI. This will also delete all associated placements.

**Workflow rule:** KPI cannot be deleted while workflow status is `submitted`, `active`, or `paused`.

**Path Parameters:**

- `id` (String, required)
  - KPI ID (ULID format)
  - Must be a valid KPI ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (204 No Content):**

Empty response body on successful deletion.

**Error Responses:**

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

## Example Use Cases

### 1. Retrieve a KPI

```javascript
const kpiId = "01JDQKKPI000000000001";
fetch(`/api/v1/kpis/admin/${kpiId}/`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("KPI:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Update a KPI (Full Update - PUT)

```javascript
const kpiId = "01JDQKKPI000000000001";
const updateData = {
  name_en: "Updated Population",
  name_ar: "السكان المحدث",
  description_en: "Updated population count",
  description_ar: "عدد السكان المحدث",
  superset_chart_id: "123",
  refresh_period: "quarter",
  positive_change_color: "#10b981",
  negative_change_color: "#ef4444",
  icon: "users",
  icon_color: "#10b981",
  unit_en: "people",
  unit_ar: "أشخاص",
  previous_value: "900000.00",
  placements: [
    { place: "main" },
    { place: "gov", id: "01JDQKGOV000000000001" },
  ],
};

fetch(`/api/v1/kpis/admin/${kpiId}/`, {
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
      console.log("KPI updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Partial Update a KPI (PATCH)

```javascript
const kpiId = "01JDQKKPI000000000001";
const partialUpdate = {
  name_en: "New Name",
  refresh_period: "quarter",
};

fetch(`/api/v1/kpis/admin/${kpiId}/`, {
  method: "PATCH",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(partialUpdate),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("KPI partially updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Update Only Placements

```javascript
const kpiId = "01JDQKKPI000000000001";
const placementUpdate = {
  placements: [
    { place: "main" },
    { place: "topic", id: "01JDQKTOPIC00000000001" },
  ],
};

fetch(`/api/v1/kpis/admin/${kpiId}/`, {
  method: "PATCH",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(placementUpdate),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Placements updated:", data.data.placements);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Delete a KPI

```javascript
const kpiId = "01JDQKKPI000000000001";
fetch(`/api/v1/kpis/admin/${kpiId}/`, {
  method: "DELETE",
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => {
    if (response.status === 204) {
      console.log("KPI deleted successfully");
    } else {
      return response.json().then((data) => {
        console.error("Error:", data.error);
      });
    }
  });
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. KPI IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. The endpoint requires `EMPLOYEE` access context
4. Permissions required:
   - `kpi.kpi.read_kpi` for GET requests
   - `kpi.kpi.write_kpi` for PUT/PATCH requests
   - `kpi.kpi.write_kpi` for DELETE requests
5. **PUT vs PATCH**:
   - PUT requires all fields (full update)
   - PATCH allows partial updates (only provided fields are updated)
6. **Read-only fields**: `id`, `created_at`, `updated_at`, `current_value`, `last_snapshot_date` cannot be updated via this endpoint
   - Use the refresh endpoint to update `current_value` and `last_snapshot_date`
7. **Placements update**: When `placements` is provided in PATCH, it replaces all existing placements
8. Chart validation ensures the chart exists in Superset and is of type "big" (if `superset_chart_id` is provided)
9. Maximum 12 KPIs allowed per placement entity
10. Deleting a KPI also deletes all associated placements
11. KPIs cannot be updated/deleted while they are in active workflow review (`submitted`, `active`, or `paused`)
12. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
13. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error

