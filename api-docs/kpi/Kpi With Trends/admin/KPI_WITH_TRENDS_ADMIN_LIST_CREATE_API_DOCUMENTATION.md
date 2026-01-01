# KPI With Trends Admin List & Create API Documentation

This document describes the admin KPI With Trends list and create endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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
  - `kpi.kpiwithtrends.list_kpiwithtrends` for GET requests
  - `kpi.kpiwithtrends.create_kpiwithtrends` for POST requests

### Authentication Header

All authenticated requests must include:

```http
Authorization: Bearer <access_token>
```

---

## KPI With Trends Admin Endpoints

### 1. List KPI With Trends

**GET** `/with-trends/admin/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpiwithtrends.list_kpiwithtrends` with `EMPLOYEE` access context

List all KPI With Trends with pagination, filtering, and search capabilities. Uses cached DB values for fast response.

**Query Parameters:**

#### Pagination Parameters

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

#### Filter Parameters

- `search` (String)

  - Search term to filter KPI With Trends
  - Optional, can be empty
  - Performs case-insensitive partial match on:
    - `name_en`
    - `name_ar`
    - `description_en`
    - `description_ar`
  - No error codes (optional field)

- `place` (String)

  - Filter by placement type
  - Optional
  - Valid values: `"main"`, `"gov"`
  - If `place=main`, returns all KPI With Trends placed on main page
  - If `place=gov`, returns all KPI With Trends placed on any governorate (or specific governorate if `place_id` is provided)
  - If not provided, returns all KPI With Trends

- `place_id` (String)

  - ID of MainPage or Governorate
  - Optional
  - Required when `place=gov` to filter by specific governorate
  - Not needed when `place=main` (only one main page exists)
  - No error codes (conditional field)

- `topic_id` (String)
  - ID of the topic ContentNode
  - Optional
  - Filters KPI With Trends by the topic they are associated with
  - No error codes (optional field)

**Validation Rules:**

#### Query Parameter Validation

1. **Pagination Validation**

   - `limit`: Must be positive integer. Invalid values default to 20
   - `offset`: Must be non-negative integer. Invalid values default to 0

2. **Search Validation**

   - Optional parameter
   - Empty strings are treated as no search
   - Whitespace is trimmed

3. **Filter Validation**

   - `place`: Must be one of: `"main"`, `"gov"` (if provided)
   - `place_id`: Required when `place=gov` for specific governorate filtering
   - `topic_id`: Must be a valid topic ContentNode ID (if provided)

#### Business Rules

1. **Placement Filtering**

   - `place="main"`: Returns KPI With Trends placed on the main page
   - `place="gov"`: Returns KPI With Trends placed on any governorate (or specific one if `place_id` provided)
   - `place="gov"&place_id="..."`: Returns KPI With Trends placed on specific governorate
   - `topic_id="..."`: Returns KPI With Trends associated with specific topic
   - Filters can be combined: `place=main&topic_id=...` returns KPI With Trends for a topic on main page

2. **Search**

   - Searches across multiple fields using OR logic
   - Case-insensitive partial matching

3. **Pagination**

   - Uses limit/offset pagination
   - Response includes `count`, `next`, `previous`, and `results`

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 15,
    "next": "http://example.com/api/v1/kpis/with-trends/admin/?limit=20&offset=20",
    "previous": null,
    "results": [
      {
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
        "placements_count": 2,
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
        "updated_at": "2024-01-15T10:30:00Z"
      }
    ]
  }
}
```

**Field Descriptions:**

- `count`: Integer - Total number of KPI With Trends matching the filters
- `next`: String (nullable) - URL to the next page of results, or `null` if no next page
- `previous`: String (nullable) - URL to the previous page of results, or `null` if no previous page
- `results`: Array - List of KPI With Trends objects
  - `id`: String (ULID) - Unique identifier for the KPI With Trends
  - `name_en`: String - KPI name in English
  - `name_ar`: String - KPI name in Arabic
  - `description_en`: String - KPI description in English
  - `description_ar`: String - KPI description in Arabic
  - `superset_chart_id`: String - ID of the Superset chart (big_number type)
  - `source_en`: String - Information source in English
  - `source_ar`: String - Information source in Arabic
  - `icon`: String - Lucide icon name (e.g., `"trending-up"`, `"home"`, `"settings"`)
  - `unit_en`: String - Unit of measurement in English
  - `unit_ar`: String - Unit of measurement in Arabic
  - `x_axis_label_en`: String - X-axis label in English
  - `x_axis_label_ar`: String - X-axis label in Arabic
  - `y_axis_label_en`: String - Y-axis label in English
  - `y_axis_label_ar`: String - Y-axis label in Arabic
  - `positive_change_color`: String - Hex color code for positive changes (e.g., `"#10b981"`)
  - `negative_change_color`: String - Hex color code for negative changes (e.g., `"#ef4444"`)
  - `cached_value`: String (nullable) - Cached big number value as decimal string
  - `cached_year`: String - Year extracted from cached data (e.g., `"2025"`)
  - `cached_trend_points`: Array - Last 5-10 data points for drawing mock trend line. Format: `[{"date": "2024-01-01", "value": "1000"}, ...]`
  - `cached_trend_color`: String - Hex color code for cached trend line
  - `last_cached_at`: String (nullable) - ISO 8601 datetime of last cache update
  - `cache_refresh_interval_hours`: Integer - How often to refresh cached value (in hours). Default: 24
  - `max_cached_trend_points`: Integer - Maximum number of trend points to cache. Default: 10
  - `placements_count`: Integer - Number of placements for this KPI With Trends
  - `placements`: Array - List of placement objects
    - `id`: String (ULID) - Placement identifier
    - `place_type`: String - Type of place: `"main"` or `"gov"`
    - `place_id`: String - ID of the place (MainPage or Governorate)
    - `place_info`: Object - Additional information about the place
    - `topic_id`: String - ID of the topic ContentNode
    - `topic_info`: Object - Additional information about the topic
    - `created_at`: String - ISO 8601 datetime
    - `updated_at`: String - ISO 8601 datetime
  - `created_at`: String - ISO 8601 datetime
  - `updated_at`: String - ISO 8601 datetime

---

### 2. Create KPI With Trends

**POST** `/with-trends/admin/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpiwithtrends.create_kpiwithtrends` with `EMPLOYEE` access context

Create a new KPI With Trends with one or more placements. The system uses cached values for fast page loading.

**Request Body:**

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
    },
    {
      "place": "gov",
      "place_id": "01JDQKGOV000000000001",
      "topic_id": "01JDQKTOPIC00000000001"
    }
  ]
}
```

**Validation Rules:**

#### Required Fields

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
  - Chart must have type `"big_number"` (big number with trend chart)
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Chart ID must be a valid integer." or "Chart not found in Superset" or "Chart must have type 'big_number', but found '{viz_type}'"

- `icon` (String)

  - Must be provided
  - Maximum length: 100 characters
  - Lucide icon name (e.g., `"trending-up"`, `"home"`, `"settings"`)
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 100 characters."

- `placements` (Array)
  - Must be provided
  - Must contain at least one placement
  - Each placement must be valid
  - Maximum 8 KPI With Trends per place per topic combination
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "At least one placement is required." or "Maximum of 8 KPI With Trends allowed per place per topic. '{topic_name}' on '{place_name}' ({place}) already has 8 KPI With Trends."

#### Optional Fields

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

- `source_en` (String)

  - Optional
  - Maximum length: 255 characters
  - Information source in English (e.g., `"Ministry of Economy"`)
  - Error codes:
    - `max_length`: "Ensure this field has no more than 255 characters."

- `source_ar` (String)

  - Optional
  - Maximum length: 255 characters
  - Information source in Arabic (e.g., `"وزارة الاقتصاد"`)
  - Error codes:
    - `max_length`: "Ensure this field has no more than 255 characters."

- `unit_en` (String)

  - Optional
  - Maximum length: 50 characters
  - Unit of measurement in English (e.g., `"percentage"`, `"USD"`, `"kg"`)
  - Error codes:
    - `max_length`: "Ensure this field has no more than 50 characters."

- `unit_ar` (String)

  - Optional
  - Maximum length: 50 characters
  - Unit of measurement in Arabic (e.g., `"نسبة مئوية"`, `"دولار"`, `"كجم"`)
  - Error codes:
    - `max_length`: "Ensure this field has no more than 50 characters."

- `x_axis_label_en` (String)

  - Optional
  - Maximum length: 100 characters
  - X-axis label in English (e.g., `"Year"`, `"Month"`)
  - Error codes:
    - `max_length`: "Ensure this field has no more than 100 characters."

- `x_axis_label_ar` (String)

  - Optional
  - Maximum length: 100 characters
  - X-axis label in Arabic (e.g., `"السنة"`, `"الشهر"`)
  - Error codes:
    - `max_length`: "Ensure this field has no more than 100 characters."

- `y_axis_label_en` (String)

  - Optional
  - Maximum length: 100 characters
  - Y-axis label in English (e.g., `"Growth Rate (%)"`, `"Million JOD"`)
  - Error codes:
    - `max_length`: "Ensure this field has no more than 100 characters."

- `y_axis_label_ar` (String)

  - Optional
  - Maximum length: 100 characters
  - Y-axis label in Arabic (e.g., `"معدل النمو (%)"`, `"مليون دينار"`)
  - Error codes:
    - `max_length`: "Ensure this field has no more than 100 characters."

- `positive_change_color` (String)

  - Optional
  - Default: `"#10b981"`
  - Must be a valid hex color code (format: `#RRGGBB`)
  - Error codes:
    - `invalid`: "Color must be a valid hex color code (e.g., #10b981)"

- `negative_change_color` (String)

  - Optional
  - Default: `"#ef4444"`
  - Must be a valid hex color code (format: `#RRGGBB`)
  - Error codes:
    - `invalid`: "Color must be a valid hex color code (e.g., #ef4444)"

- `cached_trend_color` (String)

  - Optional
  - Default: `"#10b981"`
  - Must be a valid hex color code (format: `#RRGGBB`)
  - Error codes:
    - `invalid`: "Color must be a valid hex color code (e.g., #10b981)"

- `cache_refresh_interval_hours` (Integer)

  - Optional
  - Default: `24`
  - How often to refresh cached value (in hours)
  - Error codes:
    - `invalid`: "A valid integer is required."

- `max_cached_trend_points` (Integer)
  - Optional
  - Default: `10`
  - Maximum number of trend points to cache (for mock trend line)
  - Error codes:
    - `invalid`: "A valid integer is required."

#### Placement Object Validation

Each placement object in the `placements` array must have:

- `place` (String, required)

  - Must be one of: `"main"`, `"gov"`
  - Error codes:
    - `required`: "This field is required."
    - `invalid_choice`: "Invalid choice. Must be one of: main, gov"

- `place_id` (String, conditional)

  - Required when `place` is `"gov"`
  - Optional when `place` is `"main"` (only one main page exists, automatically used if not provided)
  - Must be a valid entity ID that exists in the system
  - Error codes:
    - `required`: "place_id is required when place='gov'"
    - `invalid`: "MainPage with id '{place_id}' not found" or "Governorate with id '{place_id}' not found"

- `topic_id` (String, required)
  - Must be provided
  - Must be a valid topic ContentNode ID that exists in the system
  - Must be of type `"topic"`
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Topic with id '{topic_id}' not found" or "ContentNode with id '{topic_id}' is not a topic"

#### Create Business Rules

1. **Chart Validation**

   - Chart must exist in Superset
   - Chart must be of type `"big_number"` (big number with trend chart)
   - Chart ID does not need to be unique (multiple KPI With Trends can use the same chart)

2. **Placement Validation**

   - At least one placement is required
   - Maximum 8 KPI With Trends per place per topic combination
   - For `place="main"`, `place_id` is optional (only one main page exists)
   - For `place="gov"`, `place_id` is required
   - `topic_id` is always required
   - Entity must exist and be of the correct type:
     - `place="main"`: MainPage entity (automatically resolved if `place_id` not provided)
     - `place="gov"`: Governorate entity
     - `topic_id`: ContentNode with type `"topic"`

3. **Caching**

   - Cached values are used for fast page loading
   - Mock trend line is drawn from `cached_trend_points`
   - Full trend data is fetched from Superset when user expands the card

4. **Color Validation**

   - Colors must be valid hex color codes (6-digit hexadecimal)
   - Format: `#RRGGBB` (e.g., `#10b981`, `#ef4444`)

**Response (201 Created):**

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
    "cached_value": null,
    "cached_year": "",
    "cached_trend_points": [],
    "cached_trend_color": "#10b981",
    "last_cached_at": null,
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
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Responses:**

#### 400 Bad Request - Validation Error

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

#### 400 Bad Request - Invalid Chart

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

#### 400 Bad Request - Placement Limit Exceeded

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

#### 401 Unauthorized - Missing or Invalid Authentication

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

#### 403 Forbidden - Missing Permission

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

### 1. List All KPI With Trends with Pagination

```javascript
fetch("/api/v1/kpis/with-trends/admin/?limit=10&offset=0", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("KPI With Trends:", data.data.results);
    console.log("Total:", data.data.count);
  });
```

### 2. Search KPI With Trends by Name

```javascript
const searchTerm = "GDP";
fetch(`/api/v1/kpis/with-trends/admin/?search=${searchTerm}`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Matching KPI With Trends:", data.data.results);
  });
```

### 3. Filter by Place

```javascript
// Filter KPI With Trends on main page
fetch("/api/v1/kpis/with-trends/admin/?place=main", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Main page KPI With Trends:", data.data.results);
  });

// Filter KPI With Trends on a specific governorate
fetch(
  "/api/v1/kpis/with-trends/admin/?place=gov&place_id=01JDQKGOV000000000001",
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  }
)
  .then((response) => response.json())
  .then((data) => {
    console.log("Governorate KPI With Trends:", data.data.results);
  });
```

### 4. Filter by Topic

```javascript
fetch("/api/v1/kpis/with-trends/admin/?topic_id=01JDQKTOPIC00000000001", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Topic KPI With Trends:", data.data.results);
  });
```

### 5. Combined Filters

```javascript
// Filter by place and topic
fetch(
  "/api/v1/kpis/with-trends/admin/?place=main&topic_id=01JDQKTOPIC00000000001",
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  }
)
  .then((response) => response.json())
  .then((data) => {
    console.log("Filtered KPI With Trends:", data.data.results);
  });
```

### 6. Create a KPI With Trends

```javascript
const kpiWithTrendsData = {
  name_en: "GDP Growth Rate",
  name_ar: "معدل نمو الناتج المحلي",
  description_en: "Annual GDP growth rate with trend",
  description_ar: "معدل نمو الناتج المحلي السنوي مع الاتجاه",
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
  placements: [
    { place: "main", topic_id: "01JDQKTOPIC00000000001" },
    {
      place: "gov",
      place_id: "01JDQKGOV000000000001",
      topic_id: "01JDQKTOPIC00000000001",
    },
  ],
};

fetch("/api/v1/kpis/with-trends/admin/", {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(kpiWithTrendsData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("KPI With Trends created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. KPI With Trends IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. The endpoint requires `EMPLOYEE` access context
4. Permissions required:
   - `kpi.kpiwithtrends.list_kpiwithtrends` for GET requests
   - `kpi.kpiwithtrends.create_kpiwithtrends` for POST requests
5. Response format uses limit/offset pagination
6. Search is case-insensitive and performs partial matching across multiple fields
7. Chart validation ensures the chart exists in Superset and is of type "big_number"
8. Maximum 8 KPI With Trends allowed per place per topic combination
9. For `place="main"`, `place_id` is optional (only one main page exists)
10. For `place="gov"`, `place_id` is required
11. `topic_id` is always required in placements
12. Cached values are used for fast page loading; full trend data is fetched on-demand when user expands the card
13. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
14. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
