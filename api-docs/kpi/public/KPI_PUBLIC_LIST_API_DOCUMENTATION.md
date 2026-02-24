# KPI Public List API Documentation

This document describes the public KPI list endpoint and its validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/kpis/` (exact base path may vary based on your Django URL configuration).

## Response Format

All API responses are wrapped by middleware in the following format:

**Success Response (2xx status codes):**

```json
{
  "success": true,
  "data": [ ... ]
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

The endpoint uses `AllowAny` permission, meaning it can be accessed without authentication tokens.

---

## KPI Public Endpoints

### List KPIs

**GET** `/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

List all KPIs with optional place-based filtering. Returns all KPIs by default, or filtered by placement type if provided. Uses cached DB values for fast response.

**Query Parameters:**

#### Filter Parameters:

- `place` (String, optional)
  - Filter KPIs by placement type
  - Valid values: `"main"`, `"gov"`, `"topic"`, `"section"`
  - If not provided, returns all KPIs
  - If provided, filters KPIs to only those placed on entities of the specified type
  - Error codes:
    - `invalid`: Returns empty list if invalid place value is provided

- `id` (String, conditional)
  - Required when `place` is `"gov"`, `"topic"`, or `"section"`
  - Entity ID (ULID format) to filter by
  - Ignored when `place` is `"main"` or not provided
  - If `place` is `"gov"`, `"topic"`, or `"section"` and `id` is not provided, returns empty list
  - Error codes:
    - `not_found`: Returns empty list if entity with given ID doesn't exist

- `search` (String, optional)
  - Search term to filter KPIs
  - Optional, can be empty
  - Performs case-insensitive partial match on:
    - `name_en`
    - `name_ar`
    - `description_en`
    - `description_ar`
    - `superset_chart_id`
  - If provided, returns KPIs matching any of these fields
  - If empty or not provided, no search filtering is applied

- `refresh_period` (String, optional)
  - Filter KPIs by refresh period
  - Valid values: `"year"`, `"quarter"`
  - Exact match (case-sensitive)
  - If provided, returns only KPIs with the specified refresh period
  - If not provided, returns KPIs with any refresh period

**Filtering Logic:**

1. **No filters**: Returns all KPIs
2. **`place` only**:
   - `place=main`: Returns KPIs placed on main page
   - `place=gov`: Requires `id` parameter, returns KPIs for specific governorate
   - `place=topic`: Requires `id` parameter, returns KPIs for specific topic
   - `place=section`: Requires `id` parameter, returns KPIs for specific section
3. **Multiple filters**: All filters are combined with AND logic
   - Example: `place=gov&id=123&refresh_period=quarter` returns quarterly KPIs for governorate 123

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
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
      "icon": "users",
      "icon_color": "#10b981",
      "unit_en": "people",
      "unit_ar": "أشخاص",
      "placements_count": 2,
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
  ]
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
- `current_value`: String (nullable) - Current snapshot value as decimal string
- `previous_value`: String (nullable) - Previous snapshot value as decimal string
- `current_year`: Integer - Current year for the KPI (e.g., 2024)
- `current_quarter`: Integer - Current quarter (1, 2, 3, or 4)
- `icon`: String - Lucide icon name
- `icon_color`: String - Hex color code for the icon (e.g., `"#10b981"`)
- `unit_en`: String - Unit of measurement in English
- `unit_ar`: String - Unit of measurement in Arabic
- `placements_count`: Integer - Number of placements for this KPI
- `placements`: Array - List of placement objects
  - `id`: String (ULID) - Placement identifier
  - `entity_type`: String - Type of entity: `"main"`, `"gov"`, `"topic"`, or `"section"`
  - `entity_id`: String (ULID) - ID of the entity
  - `entity_info`: Object - Entity information (varies by type)
    - For `main`: `{id, type: "mainpage"}`
    - For `gov`: `{id, code, name_en, name_ar}`
    - For `topic`/`section`: `{id, name_en, name_ar, type, ...}`
  - `created_at`: String - ISO 8601 datetime
  - `updated_at`: String - ISO 8601 datetime
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

**Empty Response (200 OK):**

If no KPIs match the filters, an empty array is returned:

```json
{
  "success": true,
  "data": []
}
```

**Error Responses:**

This endpoint typically doesn't return error responses (4xx/5xx) for invalid filters. Instead:
- Invalid `place` values result in empty array
- Missing `id` when required results in empty array
- Non-existent entity IDs result in empty array

However, server errors (5xx) may occur for unexpected issues:

#### 500 Internal Server Error:

```json
{
  "success": false,
  "error": {
    "type": "server_error",
    "errors": [
      {
        "attr": null,
        "code": "server_error",
        "detail": "A server error occurred."
      }
    ]
  }
}
```

---

## Example Use Cases

### 1. Get All KPIs

```javascript
fetch("/api/v1/kpis/", {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("All KPIs:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Get KPIs for Main Page

```javascript
fetch("/api/v1/kpis/?place=main", {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Main page KPIs:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Get KPIs for Specific Governorate

```javascript
const governorateId = "01JDQKGOV000000000001";
fetch(`/api/v1/kpis/?place=gov&id=${governorateId}`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Governorate KPIs:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Get KPIs for Specific Topic

```javascript
const topicId = "01JDQKTOPIC00000000001";
fetch(`/api/v1/kpis/?place=topic&id=${topicId}`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Topic KPIs:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Get KPIs for Specific Section

```javascript
const sectionId = "01JDQKSECTION0000000001";
fetch(`/api/v1/kpis/?place=section&id=${sectionId}`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Section KPIs:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 6. Search KPIs

```javascript
const searchTerm = "population";
fetch(`/api/v1/kpis/?search=${encodeURIComponent(searchTerm)}`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Search results:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 7. Filter by Refresh Period

```javascript
// Get only yearly KPIs
fetch("/api/v1/kpis/?refresh_period=year", {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Yearly KPIs:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });

// Get only quarterly KPIs
fetch("/api/v1/kpis/?refresh_period=quarter", {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Quarterly KPIs:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 8. Combine Multiple Filters

```javascript
// Get quarterly KPIs for a specific governorate
const governorateId = "01JDQKGOV000000000001";
fetch(
  `/api/v1/kpis/?place=gov&id=${governorateId}&refresh_period=quarter`,
  {
    method: "GET",
  },
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Filtered KPIs:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 9. Search Within Specific Placement

```javascript
// Search for "population" KPIs in a specific governorate
const governorateId = "01JDQKGOV000000000001";
const searchTerm = "population";
fetch(
  `/api/v1/kpis/?place=gov&id=${governorateId}&search=${encodeURIComponent(searchTerm)}`,
  {
    method: "GET",
  },
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Search results:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Notes

1. **Public Access**: This endpoint does not require authentication. It's designed for public consumption.
2. **Cached Values**: All values are from the database cache (fast response). No real-time Superset calls are made.
3. **Read-Only**: This is a read-only endpoint. No create, update, or delete operations are available.
4. **Default Behavior**: If no `place` filter is provided, all KPIs are returned.
5. **Filtering Logic**:
   - `place` filter is optional
   - When `place=gov`, `place=topic`, or `place=section`, the `id` parameter is required
   - When `place=main`, the `id` parameter is ignored
   - Invalid filters result in empty arrays, not error responses
6. **Search**: The search filter performs case-insensitive partial matching across multiple fields
7. **Placement Information**: Each KPI includes full placement details, allowing frontend to display where KPIs are placed
8. **Placements Count**: The `placements_count` field provides a quick count without needing to iterate through the `placements` array
9. **Ordering**: Results are ordered by `created_at` in descending order (newest first)
10. **No Pagination**: This endpoint does not support pagination. All matching results are returned in a single response.
11. All datetime fields are in ISO 8601 format (UTC)
12. KPI IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
13. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: [...]}`
    - Error responses: `{success: false, error: ...}`
14. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error

