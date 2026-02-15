# KPI With Trends Admin Retrieve, Update & Delete API Documentation

This document describes the admin KPI With Trends retrieve, update, and delete endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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
  - `kpi.kpiwithtrends.read_kpiwithtrends` for GET requests
  - `kpi.kpiwithtrends.write_kpiwithtrends` for PUT/PATCH requests
  - `kpi.kpiwithtrends.write_kpiwithtrends` for DELETE requests

### Authentication Header

All authenticated requests must include:

```http
Authorization: Bearer <access_token>
```

---

## KPI With Trends Admin Endpoints

### 1. Retrieve KPI With Trends

**GET** `/with-trends/admin/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpiwithtrends.read_kpiwithtrends` with `EMPLOYEE` access context

Retrieve a specific KPI With Trends by its ID. Uses cached DB values for fast response.

**Path Parameters:**

- `id` (String, required)
  - KPI With Trends ID (ULID format)
  - Must be a valid KPI With Trends ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKKPIWT00000000001",
    "name_en": "GDP Growth Rate",
    "name_ar": "معدل نمو الناتج المحلي",
    "description_en": "Annual GDP growth rate with trend",
    "description_ar": "معدل نمو الناتج المحلي السنوي مع الاتجاه",
    "superset_chart_id": "456",
    "source_en": "Ministry of Economy",
    "source_ar": "وزارة الاقتصاد",
    "icon": "trending-up",
    "unit_en": "percentage",
    "unit_ar": "نسبة مئوية",
    "x_axis_label_en": "Year",
    "x_axis_label_ar": "السنة",
    "y_axis_label_en": "Growth Rate (%)",
    "y_axis_label_ar": "معدل النمو (%)",
    "positive_change_color": "#10b981",
    "negative_change_color": "#ef4444",
    "cached_value": "3.50",
    "cached_year": "2025",
    "cached_trend_points": [
      {
        "date": "2021-01-01",
        "value": "2.10"
      },
      {
        "date": "2022-01-01",
        "value": "2.50"
      },
      {
        "date": "2023-01-01",
        "value": "3.00"
      },
      {
        "date": "2024-01-01",
        "value": "3.20"
      },
      {
        "date": "2025-01-01",
        "value": "3.50"
      }
    ],
    "cached_trend_color": "#10b981",
    "last_cached_at": "2025-01-15T10:30:00Z",
    "cache_refresh_interval_hours": 24,
    "max_cached_trend_points": 10,
    "placements": [
      {
        "id": "01JDQKPLACE0000000001",
        "place_type": "main",
        "place_id": "01JDQKMAIN00000000001",
        "place_info": {
          "id": "01JDQKMAIN00000000001",
          "type": "mainpage"
        },
        "topic_id": "01JDQKTOPIC00000000001",
        "topic_info": {
          "id": "01JDQKTOPIC00000000001",
          "type": "topic",
          "name_en": "Economy",
          "name_ar": "الاقتصاد"
        },
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      },
      {
        "id": "01JDQKPLACE0000000002",
        "place_type": "gov",
        "place_id": "01JDQKGOV000000000001",
        "place_info": {
          "id": "01JDQKGOV000000000001",
          "code": "AM",
          "name_en": "Amman",
          "name_ar": "عمان"
        },
        "topic_id": "01JDQKTOPIC00000000001",
        "topic_info": {
          "id": "01JDQKTOPIC00000000001",
          "type": "topic",
          "name_en": "Economy",
          "name_ar": "الاقتصاد"
        },
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      }
    ],
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z",
    "created_by": {
      "email": "user@example.com",
      "full_name": "John Doe"
    }
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the KPI With Trends
- `name_en`: String - KPI name in English
- `name_ar`: String - KPI name in Arabic
- `description_en`: String (nullable) - KPI description in English
- `description_ar`: String (nullable) - KPI description in Arabic
- `superset_chart_id`: String - ID of the Superset chart (big_number type)
- `source_en`: String (nullable) - Information source in English
- `source_ar`: String (nullable) - Information source in Arabic
- `icon`: String - Lucide icon name (e.g., `"trending-up"`, `"home"`, `"settings"`)
- `unit_en`: String (nullable) - Unit of measurement in English
- `unit_ar`: String (nullable) - Unit of measurement in Arabic
- `x_axis_label_en`: String (nullable) - X-axis label in English
- `x_axis_label_ar`: String (nullable) - X-axis label in Arabic
- `y_axis_label_en`: String (nullable) - Y-axis label in English
- `y_axis_label_ar`: String (nullable) - Y-axis label in Arabic
- `positive_change_color`: String - Hex color code for positive changes (e.g., `"#10b981"`)
- `negative_change_color`: String - Hex color code for negative changes (e.g., `"#ef4444"`)
- `cached_value`: String (nullable) - Cached big number value as decimal string (read-only)
- `cached_year`: String - Year extracted from cached data (e.g., `"2025"`) (read-only)
- `cached_trend_points`: Array - Last 5-10 data points for drawing mock trend line. Format: `[{"date": "YYYY-MM-DD", "value": "..."}, ...]` (read-only)
- `cached_trend_color`: String - Hex color code for cached trend line
- `last_cached_at`: String (nullable) - ISO 8601 datetime of last cache update (read-only)
- `cache_refresh_interval_hours`: Integer - How often to refresh cached value (in hours). Default: 24
- `max_cached_trend_points`: Integer - Maximum number of trend points to cache. Default: 10
- `placements`: Array - List of placement objects
  - `id`: String (ULID) - Placement identifier
  - `place_type`: String - Type of place: `"main"`, `"gov"`, or `"topic"`
  - `place_id`: String - ID of the place (MainPage, Governorate, or Topic ContentNode)
  - `place_info`: Object - Additional information about the place
  - `topic_id`: String - ID of the topic or section ContentNode
  - `topic_info`: Object - Additional information about the topic or section
  - `created_at`: String - ISO 8601 datetime
  - `updated_at`: String - ISO 8601 datetime
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)
- `created_by`: Object (nullable) - User who created the KPI With Trends (read-only)
  - `email`: String - User's email address
  - `full_name`: String - User's full name

**Error Responses:**

#### 404 Not Found - KPI With Trends does not exist:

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

### 2. Update KPI With Trends

**PUT** `/with-trends/admin/<id>/` (Full Update)

**PATCH** `/with-trends/admin/<id>/` (Partial Update)

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpiwithtrends.write_kpiwithtrends` with `EMPLOYEE` access context

Update a specific KPI With Trends. PUT requires all fields, PATCH allows partial updates.

**Workflow Rules:**
- If the KPI With Trends has a workflow instance with status `COMPLETED` (published), updating will create a new version and submit it to workflow
- If the KPI With Trends has a workflow instance with status `SUBMITTED`, `ACTIVE`, or `PAUSED`, updates are blocked with a 400 error
- If the KPI With Trends has no workflow instance or status is `DRAFT` (returned to submitter), normal update is allowed

**Path Parameters:**

- `id` (String, required)
  - KPI With Trends ID (ULID format)
  - Must be a valid KPI With Trends ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Request Body:**

#### PUT (Full Update) - All fields required:

```json
{
  "name_en": "GDP Growth Rate",
  "name_ar": "معدل نمو الناتج المحلي",
  "description_en": "Annual GDP growth rate with trend",
  "description_ar": "معدل نمو الناتج المحلي السنوي مع الاتجاه",
  "superset_chart_id": "456",
  "source_en": "Ministry of Economy",
  "source_ar": "وزارة الاقتصاد",
  "icon": "trending-up",
  "unit_en": "percentage",
  "unit_ar": "نسبة مئوية",
  "x_axis_label_en": "Year",
  "x_axis_label_ar": "السنة",
  "y_axis_label_en": "Growth Rate (%)",
  "y_axis_label_ar": "معدل النمو (%)",
  "positive_change_color": "#10b981",
  "negative_change_color": "#ef4444",
  "cached_trend_color": "#10b981",
  "cache_refresh_interval_hours": 24,
  "max_cached_trend_points": 10,
  "placements": [
    {
      "place": "main",
      "topic_id": "01JDQKTOPIC00000000001"
    }
  ]
}
```

#### PATCH (Partial Update) - Only include fields to update:

```json
{
  "name_en": "Updated GDP Growth Rate",
  "icon": "chart-line",
  "placements": [
    {
      "place": "main",
      "topic_id": "01JDQKTOPIC00000000001"
    }
  ]
}
```

**Validation Rules:**

#### Field Validation (Same as Create)

All field validation rules from the create endpoint apply. See [KPI With Trends Admin List & Create API Documentation](./KPI_WITH_TRENDS_ADMIN_LIST_CREATE_API_DOCUMENTATION.md) for detailed validation rules.

#### Update-Specific Rules

1. **PUT vs PATCH**

   - **PUT**: All fields are required (same as POST)
   - **PATCH**: Only provided fields are updated, others remain unchanged

2. **Placements Field**

   - **PUT**: `placements` is required and must contain at least one placement
   - **PATCH**: `placements` is optional
     - If provided, must not be empty
     - If omitted, existing placements are kept unchanged
     - If provided, all existing placements are deleted and replaced with new ones

3. **Entity ID Field**

   - **PUT**: `entity_id` is required (same as POST)
   - **PATCH**: `entity_id` is optional (can be omitted for partial updates)

4. **Placement Limit**
   - Maximum 8 KPI With Trends per place per topic combination
   - When updating, the current KPI With Trends is excluded from the count

**Response (200 OK):**

Same structure as Retrieve response. Returns the updated KPI With Trends with all fields.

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

#### 400 Bad Request - Invalid Chart:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "superset_chart_id",
        "code": "invalid",
        "detail": "Chart must have type 'big_number', but found 'line'"
      }
    ]
  }
}
```

#### 400 Bad Request - Workflow Active Error:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "detail",
        "code": "workflow_active",
        "detail": "Cannot update KPI With Trends while it is in workflow review. Withdraw or cancel the workflow first."
      }
    ]
  }
}
```

#### 400 Bad Request - Placement Limit Exceeded:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "placements",
        "code": "invalid",
        "detail": "Maximum of 8 KPI With Trends allowed per place per topic. 'Economy' on 'Main Page' (main) already has 8 KPI With Trends."
      }
    ]
  }
}
```

#### 404 Not Found - KPI With Trends does not exist:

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

### 3. Delete KPI With Trends

**DELETE** `/with-trends/admin/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpiwithtrends.write_kpiwithtrends` with `EMPLOYEE` access context

Delete a specific KPI With Trends. This will also delete all associated placements.

**Workflow Rules:**
- If the KPI With Trends has a workflow instance with status `SUBMITTED`, `ACTIVE`, or `PAUSED`, deletion is blocked with a 400 error
- If the KPI With Trends has no workflow instance or status is `DRAFT` (returned to submitter), deletion is allowed

**Path Parameters:**

- `id` (String, required)
  - KPI With Trends ID (ULID format)
  - Must be a valid KPI With Trends ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Request Body:**

None required.

**Response (204 No Content):**

Empty response body on successful deletion.

**Error Responses:**

#### 404 Not Found - KPI With Trends does not exist:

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

### 1. Retrieve a KPI With Trends

```javascript
const kpiId = "01JDQKKPIWT00000000001";
fetch(`/api/v1/kpis/with-trends/admin/${kpiId}/`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("KPI With Trends:", data.data);
      console.log("Cached value:", data.data.cached_value);
      console.log("Placements:", data.data.placements);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Update KPI With Trends (Full Update - PUT)

```javascript
const kpiId = "01JDQKKPIWT00000000001";
const updateData = {
  name_en: "Updated GDP Growth Rate",
  name_ar: "معدل نمو الناتج المحلي المحدث",
  description_en: "Updated annual GDP growth rate with trend",
  description_ar: "معدل نمو الناتج المحلي السنوي المحدث مع الاتجاه",
  superset_chart_id: "456",
  source_en: "Ministry of Economy",
  source_ar: "وزارة الاقتصاد",
  icon: "trending-up",
  unit_en: "percentage",
  unit_ar: "نسبة مئوية",
  x_axis_label_en: "Year",
  x_axis_label_ar: "السنة",
  y_axis_label_en: "Growth Rate (%)",
  y_axis_label_ar: "معدل النمو (%)",
  positive_change_color: "#10b981",
  negative_change_color: "#ef4444",
  cached_trend_color: "#10b981",
  cache_refresh_interval_hours: 24,
  max_cached_trend_points: 10,
  placements: [
    {
      place: "main",
      topic_id: "01JDQKTOPIC00000000001",
    },
  ],
};

fetch(`/api/v1/kpis/with-trends/admin/${kpiId}/`, {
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
      console.log("KPI With Trends updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Update KPI With Trends (Partial Update - PATCH)

```javascript
const kpiId = "01JDQKKPIWT00000000001";
const partialUpdate = {
  name_en: "Updated Name Only",
  icon: "chart-line",
};

fetch(`/api/v1/kpis/with-trends/admin/${kpiId}/`, {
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
      console.log("KPI With Trends partially updated:", data.data);
      // Only name_en and icon were updated, other fields remain unchanged
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Update Placements Only (PATCH)

```javascript
const kpiId = "01JDQKKPIWT00000000001";
const placementUpdate = {
  placements: [
    {
      place: "main",
      topic_id: "01JDQKTOPIC00000000001",
    },
    {
      place: "gov",
      place_id: "01JDQKGOV000000000001",
      topic_id: "01JDQKTOPIC00000000002",
    },
  ],
};

fetch(`/api/v1/kpis/with-trends/admin/${kpiId}/`, {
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
      // All existing placements were deleted and replaced with new ones
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Delete a KPI With Trends

```javascript
const kpiId = "01JDQKKPIWT00000000001";
fetch(`/api/v1/kpis/with-trends/admin/${kpiId}/`, {
  method: "DELETE",
  headers: {
    Authorization: "Bearer <access_token>",
  },
}).then((response) => {
  if (response.status === 204) {
    console.log("KPI With Trends deleted successfully");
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
2. KPI With Trends IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. All endpoints require `EMPLOYEE` access context
4. Permissions required:
   - `kpi.kpiwithtrends.read_kpiwithtrends` for GET requests
   - `kpi.kpiwithtrends.write_kpiwithtrends` for PUT/PATCH/DELETE requests
5. **Retrieve Endpoint**:
   - Uses cached DB values for fast response
   - Returns all fields including cached values and placements
   - Read-only fields: `id`, `created_at`, `updated_at`, `cached_value`, `cached_year`, `cached_trend_points`, `last_cached_at`
6. **Update Endpoint**:
   - PUT requires all fields (same as POST)
   - PATCH allows partial updates
   - `placements` field behavior:
     - PUT: Required, must contain at least one placement
     - PATCH: Optional, if provided replaces all existing placements, if omitted keeps existing placements
   - Maximum 8 KPI With Trends per place per topic/section combination
   - When updating, the current KPI With Trends is excluded from the placement limit count
   - Business rules apply:
     - Main Page and Governorate: Only topics (type="topic") are allowed in placements
     - Topic detail pages: Only sections (type="section") where parent is the topic are allowed in placements
   - **Workflow Rules**:
     - If workflow status is `COMPLETED` (published): Creates a new version and submits to workflow
     - If workflow status is `SUBMITTED`, `ACTIVE`, or `PAUSED`: Update is blocked (400 error)
     - If no workflow instance or status is `DRAFT`: Normal update allowed
7. **Delete Endpoint**:
   - Deletes the KPI With Trends and all associated placements
   - Returns 204 No Content on success
   - Cascading delete removes all related placements
   - **Workflow Rules**:
     - If workflow status is `SUBMITTED`, `ACTIVE`, or `PAUSED`: Deletion is blocked (400 error)
     - If no workflow instance or status is `DRAFT`: Deletion allowed
8. **Field Validation**:
   - All validation rules from the create endpoint apply
   - Chart must exist in Superset and be of type `"big_number"`
   - Colors must be valid hex color codes
   - See [KPI With Trends Admin List & Create API Documentation](./KPI_WITH_TRENDS_ADMIN_LIST_CREATE_API_DOCUMENTATION.md) for detailed validation rules
9. **Cached Fields**:
   - `cached_value`, `cached_year`, `cached_trend_points`, and `last_cached_at` are read-only
   - These fields are updated by cache refresh jobs, not by update requests
10. All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`
11. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
12. **Versioning**: When updating published content (workflow status `COMPLETED`), a new version is automatically created and submitted to workflow. The previous version is archived when the new version is approved.
