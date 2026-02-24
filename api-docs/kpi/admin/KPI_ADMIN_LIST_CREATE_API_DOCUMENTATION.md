# KPI Admin List & Create API Documentation

This document describes the admin KPI list and create endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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
  - `kpi.kpi.write_kpi` for POST requests

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## KPI Admin Endpoints

### 1. List KPIs

**GET** `/admin/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpi.read_kpi` with `EMPLOYEE` access context

List all KPIs with pagination, filtering, and search capabilities. Uses cached DB values for fast response.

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

- `search` (String)

  - Search term to filter KPIs
  - Optional, can be empty
  - Performs case-insensitive partial match on:
    - `name_en`
    - `name_ar`
    - `description_en`
    - `description_ar`
    - `superset_chart_id`
  - No error codes (optional field)

- `refresh_period` (String)

  - Filter by refresh period
  - Optional
  - Valid values: `"year"`, `"quarter"`
  - Exact match filter
  - No error codes (optional field)

- `workflow_status` (String)

  - Filter by workflow status from KPI perspective
  - Optional
  - Valid values:
    - `"published"`: completed workflow
    - `"draft"`: no workflow instance yet OR returned to submitter
    - `"submitted"`: submitted and waiting to be claimed
    - `"under_review"`: active or paused workflow
    - `"rejected"`: cancelled workflow
  - Example: `?workflow_status=draft`

- `place` (String)

  - Filter by placement type
  - Optional
  - Valid values: `"main"`, `"gov"`, `"topic"`, `"section"`
  - If not provided, returns all KPIs

- `id` (String)
  - Entity ID for placement filtering
  - Required when `place` is `"gov"`, `"topic"`, or `"section"`
  - Not needed when `place` is `"main"`
  - No error codes (conditional field)

**Validation Rules:**

#### Query Parameter Validation:

1. **Pagination Validation**:

   - `limit`: Must be positive integer. Invalid values default to 20
   - `offset`: Must be non-negative integer. Invalid values default to 0

2. **Search Validation**:

   - Optional parameter
   - Empty strings are treated as no search
   - Whitespace is trimmed

3. **Filter Validation**:
   - `refresh_period`: Must be one of: `"year"`, `"quarter"` (if provided)
   - `workflow_status`: Must be one of: `"published"`, `"draft"`, `"submitted"`, `"under_review"`, `"rejected"` (if provided)
   - `place`: Must be one of: `"main"`, `"gov"`, `"topic"`, `"section"` (if provided)
   - `id`: Required when `place` is `"gov"`, `"topic"`, or `"section"`

#### Business Rules:

1. **Placement Filtering**:

   - `place="main"`: Returns KPIs placed on the main page
   - `place="gov"`: Returns KPIs placed on a specific governorate (requires `id`)
   - `place="topic"`: Returns KPIs placed on a specific topic (requires `id`)
   - `place="section"`: Returns KPIs placed on a specific section (requires `id`)

2. **Workflow Status Filtering**:

   - `published`: includes latest published KPI versions only
   - `draft`: includes KPIs with no workflow instance and returned-to-submitter KPIs (workflow status=`draft`)
   - `submitted`: includes KPIs with workflow status=`submitted`
   - `under_review`: includes KPIs with workflow status in `active`, `paused`
   - `rejected`: includes KPIs with workflow status=`cancelled`

3. **Search**:

   - Searches across multiple fields using OR logic
   - Case-insensitive partial matching

4. **Pagination**:
   - Uses limit/offset pagination
   - Response includes `count`, `next`, `previous`, and `results`

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 25,
    "next": "http://example.com/api/v1/kpis/admin/?limit=20&offset=20",
    "previous": null,
    "results": [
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
        "last_snapshot_date": "2024-01-01T00:00:00Z",
        "icon": "users",
        "icon_color": "#10b981",
        "unit_en": "people",
        "unit_ar": "أشخاص",
        "status": "draft",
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
}
```

**Field Descriptions:**

- `count`: Integer - Total number of KPIs matching the filters
- `next`: String (nullable) - URL to the next page of results, or `null` if no next page
- `previous`: String (nullable) - URL to the previous page of results, or `null` if no previous page
- `results`: Array - List of KPI objects
  - `id`: String (ULID) - Unique identifier for the KPI
  - `name_en`: String - KPI name in English
  - `name_ar`: String - KPI name in Arabic
  - `description_en`: String - KPI description in English
  - `description_ar`: String - KPI description in Arabic
  - `superset_chart_id`: String - ID of the Superset chart
  - `refresh_period`: String - Refresh period: `"year"` or `"quarter"`
  - `positive_change_color`: String - Hex color code for positive changes (e.g., `"#10b981"`)
  - `negative_change_color`: String - Hex color code for negative changes (e.g., `"#ef4444"`)
  - `current_value`: String (nullable) - Current snapshot value as decimal string
  - `previous_value`: String (nullable) - Previous snapshot value as decimal string
  - `current_year`: Integer - Current year for the KPI (e.g., 2024)
  - `current_quarter`: Integer - Current quarter (1, 2, 3, or 4)
  - `last_snapshot_date`: String (nullable) - ISO 8601 datetime of last snapshot
  - `icon`: String - Lucide icon name (e.g., `"users"`, `"home"`, `"settings"`)
  - `icon_color`: String - Hex color code for the icon (e.g., `"#10b981"`)
  - `unit_en`: String - Unit of measurement in English
  - `unit_ar`: String - Unit of measurement in Arabic
  - `status`: String - KPI workflow status from list perspective:
    - `"draft"` when KPI has no workflow instance or was returned to submitter
    - `"submitted"` when waiting for claim
    - `"active"` / `"paused"` during review
    - `"completed"` when published
    - `"cancelled"` when rejected
  - `placements_count`: Integer - Number of placements for this KPI
  - `placements`: Array - List of placement objects
    - `id`: String (ULID) - Placement identifier
    - `entity_type`: String - Type of entity: `"main"`, `"gov"`, `"topic"`, or `"section"`
    - `entity_id`: String - ID of the entity
    - `entity_info`: Object - Additional information about the entity
    - `created_at`: String - ISO 8601 datetime
    - `updated_at`: String - ISO 8601 datetime
  - `created_at`: String - ISO 8601 datetime
  - `updated_at`: String - ISO 8601 datetime

---

### 2. Create KPI

**POST** `/admin/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpi.write_kpi` with `EMPLOYEE` access context

Create a new KPI with one or more placements. The system will automatically fetch the initial value from Superset upon creation.

**Request Body:**

```json
{
  "name_en": "Total Population",
  "name_ar": "إجمالي السكان",
  "description_en": "Total population count",
  "description_ar": "عدد السكان الإجمالي",
  "superset_chart_id": "123",
  "refresh_period": "year",
  "positive_change_color": "#10b981",
  "negative_change_color": "#ef4444",
  "icon": "users",
  "icon_color": "#10b981",
  "unit_en": "people",
  "unit_ar": "أشخاص",
  "current_year": 2024,
  "current_quarter": 1,
  "previous_value": null,
  "placements": [
    {
      "place": "main"
    },
    {
      "place": "gov",
      "id": "01JDQKGOV000000000001"
    },
    {
      "place": "topic",
      "id": "01JDQKTOPIC00000000001"
    }
  ]
}
```

**Validation Rules:**

#### Required Fields:

- `name_en` (String)

  - Must be provided
  - Maximum length: 255 characters
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."

- `name_ar` (String)

  - Must be provided
  - Maximum length: 255 characters
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."

- `superset_chart_id` (String)

  - Must be provided
  - Must be a valid integer (Superset chart ID)
  - Chart must exist in Superset
  - Chart must have type `"big"` (big number chart)
  - Must be unique (not already used by another KPI)
  - Error codes:
    - `required`: "This field is required."
    - `invalid_chart_id`: "Chart ID must be a valid integer." or "Chart not found in Superset" or "Chart must have type 'big', but found '{viz_type}'"
    - `unique`: "kpi with this superset chart id already exists."

- `icon` (String)

  - Must be provided
  - Maximum length: 100 characters
  - Lucide icon name (e.g., `"users"`, `"home"`, `"settings"`)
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
  - Must be provided
  - Must contain at least one placement
  - Each placement must be valid
  - Maximum 12 KPIs per placement entity
  - Error codes:
    - `required`: "This field is required."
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
  - Default: `"year"`
  - Valid values: `"year"`, `"quarter"`
  - Error codes:
    - `invalid_choice`: "Invalid choice. Must be one of: year, quarter"

- `positive_change_color` (String)

  - Optional
  - Default: `"#10b981"`
  - Must be a valid hex color code (format: `#RRGGBB`)
  - Error codes:
    - `invalid_color`: "Color must be a valid hex color code (e.g., #10b981)"

- `negative_change_color` (String)

  - Optional
  - Default: `"#ef4444"`
  - Must be a valid hex color code (format: `#RRGGBB`)
  - Error codes:
    - `invalid_color`: "Color must be a valid hex color code (e.g., #ef4444)"

- `current_year` (Integer)

  - Required
  - Current year for the KPI (e.g., 2024)
  - Must be a valid integer
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "A valid integer is required."

- `current_quarter` (Integer)

  - Required
  - Current quarter (1, 2, 3, or 4)
  - Must be one of: `1`, `2`, `3`, `4`
  - Error codes:
    - `required`: "This field is required."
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
  - Unit of measurement in English (e.g., `"people"`, `"USD"`, `"kg"`)
  - Error codes:
    - `max_length`: "Ensure this field has no more than 50 characters."

- `unit_ar` (String)
  - Optional
  - Maximum length: 50 characters
  - Unit of measurement in Arabic (e.g., `"أشخاص"`, `"دولار"`, `"كجم"`)
  - Error codes:
    - `max_length`: "Ensure this field has no more than 50 characters."

#### Placement Object Validation:

Each placement object in the `placements` array must have:

- `place` (String, required)

  - Must be one of: `"main"`, `"gov"`, `"topic"`, `"section"`
  - Error codes:
    - `required`: "This field is required."
    - `invalid_choice`: "Invalid choice. Must be one of: main, gov, topic, section"

- `id` (String, conditional)
  - Required when `place` is `"gov"`, `"topic"`, or `"section"`
  - Not needed when `place` is `"main"`
  - Must be a valid entity ID that exists in the system
  - Error codes:
    - `required`: "Entity ID is required for this placement type."
    - `invalid`: "Entity not found."

#### Business Rules:

1. **Chart Validation**:

   - Chart must exist in Superset
   - Chart must be of type `"big"` (big number chart)
   - Chart ID must be unique across all KPIs

2. **Placement Validation**:

   - At least one placement is required
   - Maximum 12 KPIs per placement entity
   - Entity must exist and be of the correct type:
     - `place="main"`: MainPage entity
     - `place="gov"`: Governorate entity
     - `place="topic"`: ContentNode with type `"topic"`
     - `place="section"`: ContentNode with type `"section"`

3. **Initial Value Fetching**:

   - Upon creation, the system automatically fetches the current value from Superset
   - The fetched value is stored in `current_value`
   - If fetching fails, `current_value` remains `null`

4. **Color Validation**:
   - Colors must be valid hex color codes (6-digit hexadecimal)
   - Format: `#RRGGBB` (e.g., `#10b981`, `#ef4444`)

**Response (201 Created):**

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
    "previous_value": null,
    "current_year": 2024,
    "current_quarter": 1,
    "last_snapshot_date": null,
    "icon": "users",
    "icon_color": "#10b981",
    "unit_en": "people",
    "unit_ar": "أشخاص",
    "placements_count": 3,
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
      },
      {
        "id": "01JDQKPLACE0000000003",
        "entity_type": "topic",
        "entity_id": "01JDQKTOPIC00000000001",
        "entity_info": {
          "id": "01JDQKTOPIC00000000001",
          "type": "topic",
          "name_en": "Demographics",
          "name_ar": "التركيبة السكانية"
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
        "code": "invalid_chart_id",
        "detail": "Chart must have type 'big', but found 'line'"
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
        "detail": "Maximum 12 KPIs allowed per placement. This placement already has 12 KPIs."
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

### 1. List All KPIs with Pagination

```javascript
fetch("/api/v1/kpis/admin/?limit=10&offset=0", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("KPIs:", data.data.results);
    console.log("Total:", data.data.count);
  });
```

### 2. Search KPIs by Name

```javascript
const searchTerm = "population";
fetch(`/api/v1/kpis/admin/?search=${searchTerm}`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Matching KPIs:", data.data.results);
  });
```

### 3. Filter by Refresh Period

```javascript
fetch("/api/v1/kpis/admin/?refresh_period=year", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Yearly KPIs:", data.data.results);
  });
```

### 4. Filter by Placement

```javascript
// Filter KPIs on main page
fetch("/api/v1/kpis/admin/?place=main", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Main page KPIs:", data.data.results);
  });

// Filter KPIs on a specific governorate
fetch("/api/v1/kpis/admin/?place=gov&id=01JDQKGOV000000000001", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Governorate KPIs:", data.data.results);
  });
```

### 5. Combined Filters and Search

```javascript
fetch(
  "/api/v1/kpis/admin/?search=population&refresh_period=year&limit=20&offset=0",
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  }
)
  .then((response) => response.json())
  .then((data) => {
    console.log("Filtered KPIs:", data.data.results);
  });
```

### 6. Create a KPI

```javascript
const kpiData = {
  name_en: "Total Population",
  name_ar: "إجمالي السكان",
  description_en: "Total population count",
  description_ar: "عدد السكان الإجمالي",
  superset_chart_id: "123",
  refresh_period: "year",
  positive_change_color: "#10b981",
  negative_change_color: "#ef4444",
  icon: "users",
  icon_color: "#10b981",
  unit_en: "people",
  unit_ar: "أشخاص",
  placements: [
    { place: "main" },
    { place: "gov", id: "01JDQKGOV000000000001" },
  ],
};

fetch("/api/v1/kpis/admin/", {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(kpiData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("KPI created:", data.data);
    } else {
      console.error("Error:", data.error);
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
   - `kpi.kpi.write_kpi` for POST requests
5. Response format uses limit/offset pagination
6. Search is case-insensitive and performs partial matching across multiple fields
7. Chart validation ensures the chart exists in Superset and is of type "big"
8. Maximum 12 KPIs allowed per placement entity
9. Initial value is automatically fetched from Superset upon KPI creation
10. `workflow_status` filter values:
   - `published`: completed workflow
   - `draft`: no workflow instance OR returned to submitter
   - `submitted`: submitted and waiting to be claimed
   - `under_review`: active or paused workflow
   - `rejected`: cancelled workflow
11. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
12. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
