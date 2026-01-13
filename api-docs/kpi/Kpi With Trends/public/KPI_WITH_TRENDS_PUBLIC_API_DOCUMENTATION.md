# KPI With Trends Public API Documentation

This document describes the public KPI With Trends endpoints and their validation rules. These endpoints are designed for public users to access KPI With Trends data without authentication.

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

**No authentication required** - All public endpoints are accessible without authentication tokens.

These endpoints are designed for public users and do not require any authentication or permissions.

---

## KPI With Trends Public Endpoints

### 1. List Topics with KPI With Trends

**GET** `/with-trends/public/topics/`

**Authentication:** Not required (public endpoint)

Returns a list of topics or sections that have at least one KPI With Trends placement, filtered by place. Each topic includes basic information (id, names, descriptions, icon) and its associated sections. This endpoint is lightweight and does not include KPI data to save bandwidth.

**Business Rules:**

- Main Page and Governorate: Only returns topics (type="topic"), not sections
- Topic detail pages: Only returns sections (type="section") where parent is the topic

**Query Parameters:**

- `place` (String, required)

  - Filter by placement type
  - Valid values: `"main"`, `"gov"`, `"topic"`
  - Error codes:
    - `required`: "This field is required."
    - `invalid_choice`: "Must be one of: main, gov, topic"

- `place_id` (String, conditional)

  - ID of Governorate or Topic ContentNode
  - Required when `place="gov"` and `gov_code` is not provided
  - Required when `place="topic"` (must be a topic ContentNode)
  - Optional when `place="main"` (only one main page exists)
  - Cannot be used together with `gov_code` when `place="gov"`
  - Error codes:
    - `required`: "place_id or gov_code is required when place='gov'" or "place_id is required when place='topic'"
    - `not_found`: "Governorate with id '{place_id}' not found" or "Topic with id '{place_id}' not found"
    - `invalid`: "Cannot provide both place_id and gov_code. Use one or the other."

- `gov_code` (String, conditional)
  - Code of Governorate (e.g., "AM", "IR")
  - Alternative to `place_id` when `place="gov"`
  - Required when `place="gov"` and `place_id` is not provided
  - Cannot be used together with `place_id`
  - Not applicable when `place="topic"`
  - Error codes:
    - `required`: "place_id or gov_code is required when place='gov'"
    - `not_found`: "Governorate with code '{gov_code}' not found"
    - `invalid`: "Cannot provide both place_id and gov_code. Use one or the other."

**Validation Rules:**

1. **Place Parameter Validation**

   - `place` is required
   - Must be one of: `"main"`, `"gov"`, `"topic"`
   - If `place="gov"`, either `place_id` or `gov_code` is required (not both)
   - If `place="topic"`, `place_id` is required (must be a topic ContentNode)

2. **Place ID / Governorate Code Validation**

   - When `place="gov"`, either `place_id` or `gov_code` must be provided
   - When `place="topic"`, `place_id` is required (must be a topic ContentNode)
   - `place_id` and `gov_code` cannot be provided together when `place="gov"`
   - When `place="main"`, `place_id` is optional (only one main page exists)
   - `place_id` must be a valid Governorate ID (ULID format) or Topic ContentNode ID (ULID format)
   - `gov_code` must be a valid Governorate code (string)

3. **Business Rules**
   - Main Page and Governorate: Only returns topics (type="topic"), not sections
   - Topic detail pages: Only returns sections (type="section") where parent is the topic

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "topics": [
      {
        "id": "01JDQKTOPIC00000000001",
        "name_en": "Economy",
        "name_ar": "الاقتصاد",
        "description_en": "Economic indicators and statistics",
        "description_ar": "مؤشرات وإحصائيات اقتصادية",
        "icon": "trending-up",
        "sections": [
          {
            "id": "01JDQKSECTION0000000001",
            "name_en": "GDP",
            "name_ar": "الناتج المحلي الإجمالي",
            "description_en": "Gross Domestic Product indicators",
            "description_ar": "مؤشرات الناتج المحلي الإجمالي",
            "icon": "chart-line"
          },
          {
            "id": "01JDQKSECTION0000000002",
            "name_en": "Inflation",
            "name_ar": "التضخم",
            "description_en": "Inflation rate indicators",
            "description_ar": "مؤشرات معدل التضخم",
            "icon": "trending-up"
          }
        ]
      }
    ]
  }
}
```

**Field Descriptions:**

- `topics`: Array - List of topics that have KPI With Trends
  - `id`: String (ULID) - Topic identifier
  - `name_en`: String - Topic name in English
  - `name_ar`: String - Topic name in Arabic
  - `description_en`: String (nullable) - Topic description in English
  - `description_ar`: String (nullable) - Topic description in Arabic
  - `icon`: String (nullable) - Lucide icon name from topic metadata
  - `sections`: Array - List of sections belonging to this topic
    - `id`: String (ULID) - Section identifier
    - `name_en`: String - Section name in English
    - `name_ar`: String - Section name in Arabic
    - `description_en`: String (nullable) - Section description in English
    - `description_ar`: String (nullable) - Section description in Arabic
    - `icon`: String (nullable) - Lucide icon name from section metadata

**Error Responses:**

#### 400 Bad Request - Missing Place Parameter

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "place",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

#### 400 Bad Request - Invalid Place Value

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "place",
        "code": "invalid_choice",
        "detail": "Must be one of: main, gov"
      }
    ]
  }
}
```

#### 400 Bad Request - Missing Place ID or Governorate Code for Governorate

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "place_id",
        "code": "required",
        "detail": "place_id or gov_code is required when place='gov'"
      }
    ]
  }
}
```

#### 400 Bad Request - Both Place ID and Governorate Code Provided

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "place_id",
        "code": "invalid",
        "detail": "Cannot provide both place_id and gov_code. Use one or the other."
      }
    ]
  }
}
```

#### 400 Bad Request - Governorate Not Found (by ID)

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "place_id",
        "code": "not_found",
        "detail": "Governorate with id '01JDQKGOV000000000001' not found"
      }
    ]
  }
}
```

#### 400 Bad Request - Governorate Not Found (by Code)

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "gov_code",
        "code": "not_found",
        "detail": "Governorate with code 'AM' not found"
      }
    ]
  }
}
```

---

### 2. Get KPIs for a Topic

**GET** `/with-trends/public/topic-kpis/`

**Authentication:** Not required (public endpoint)

Returns KPI With Trends data for a specific topic, filtered by place. This endpoint is called after the user selects a topic from the topics list. Uses cached DB values for fast response.

**Query Parameters:**

- `place` (String, required)

  - Filter by placement type
  - Valid values: `"main"`, `"gov"`, `"topic"`
  - Error codes:
    - `required`: "This field is required."
    - `invalid_choice`: "Must be one of: main, gov, topic"

- `place_id` (String, conditional)

  - ID of Governorate or Topic ContentNode
  - Required when `place="gov"` and `gov_code` is not provided
  - Required when `place="topic"` (must be a topic ContentNode)
  - Optional when `place="main"` (only one main page exists)
  - Cannot be used together with `gov_code` when `place="gov"`
  - Error codes:
    - `required`: "place_id or gov_code is required when place='gov'" or "place_id is required when place='topic'"
    - `not_found`: "Governorate with id '{place_id}' not found" or "Topic with id '{place_id}' not found"
    - `invalid`: "Cannot provide both place_id and gov_code. Use one or the other."

- `gov_code` (String, conditional)

  - Code of Governorate (e.g., "AM", "IR")
  - Alternative to `place_id` when `place="gov"`
  - Required when `place="gov"` and `place_id` is not provided
  - Cannot be used together with `place_id`
  - Not applicable when `place="topic"`
  - Error codes:
    - `required`: "place_id or gov_code is required when place='gov'"
    - `not_found`: "Governorate with code '{gov_code}' not found"
    - `invalid`: "Cannot provide both place_id and gov_code. Use one or the other."

- `topic_id` (String, required)
  - ID of the topic or section ContentNode
  - Must be a valid topic or section that exists in the system
  - Business rules:
    - For `place="main"` or `"gov"`: must be a topic (type="topic")
    - For `place="topic"`: must be a section (type="section") where parent is the topic (place_id)
  - Error codes:
    - `required`: "This field is required."
    - `not_found`: "Topic with id '{topic_id}' not found" or "Section with id '{topic_id}' not found"
    - `invalid`: "ContentNode with id '{topic_id}' is not a topic" or "Section with id '{topic_id}' is not a child of topic '{place_id}'"

**Validation Rules:**

1. **Place Parameter Validation**

   - `place` is required
   - Must be one of: `"main"`, `"gov"`, `"topic"`
   - If `place="gov"`, either `place_id` or `gov_code` is required (not both)
   - If `place="topic"`, `place_id` is required (must be a topic ContentNode)

2. **Topic ID Validation**

   - `topic_id` is required
   - Must be a valid ContentNode
   - Business rules:
     - For `place="main"` or `"gov"`: must be a topic (type="topic")
     - For `place="topic"`: must be a section (type="section") where parent is the topic (place_id)

3. **Place ID / Governorate Code Validation**

   - When `place="gov"`, either `place_id` or `gov_code` must be provided
   - When `place="topic"`, `place_id` is required (must be a topic ContentNode)
   - `place_id` and `gov_code` cannot be provided together when `place="gov"`
   - When `place="main"`, `place_id` is optional
   - `place_id` must be a valid Governorate ID (ULID format) or Topic ContentNode ID (ULID format)
   - `gov_code` must be a valid Governorate code (string)

4. **Business Rules**
   - Main Page and Governorate: Only returns KPI With Trends with topics (type="topic")
   - Topic detail pages: Only returns KPI With Trends with sections (type="section") where parent is the topic

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "kpis": [
      {
        "id": "01JDQKKPIWT00000000001",
        "name_en": "GDP Growth Rate",
        "name_ar": "معدل نمو الناتج المحلي",
        "description_en": "Annual GDP growth rate with trend",
        "description_ar": "معدل نمو الناتج المحلي السنوي مع الاتجاه",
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
        "cached_trend_color": "#10b981"
      }
    ]
  }
}
```

**Field Descriptions:**

- `kpis`: Array - List of KPI With Trends for the specified topic and place
  - `id`: String (ULID) - Unique identifier for the KPI With Trends
  - `name_en`: String - KPI name in English
  - `name_ar`: String - KPI name in Arabic
  - `description_en`: String (nullable) - KPI description in English
  - `description_ar`: String (nullable) - KPI description in Arabic
  - `source_en`: String (nullable) - Information source in English
  - `source_ar`: String (nullable) - Information source in Arabic
  - `icon`: String (nullable) - Lucide icon name
  - `unit_en`: String (nullable) - Unit of measurement in English
  - `unit_ar`: String (nullable) - Unit of measurement in Arabic
  - `x_axis_label_en`: String (nullable) - X-axis label in English
  - `x_axis_label_ar`: String (nullable) - X-axis label in Arabic
  - `y_axis_label_en`: String (nullable) - Y-axis label in English
  - `y_axis_label_ar`: String (nullable) - Y-axis label in Arabic
  - `positive_change_color`: String - Hex color code for positive changes
  - `negative_change_color`: String - Hex color code for negative changes
  - `cached_value`: String (nullable) - Cached big number value as decimal string
  - `cached_year`: String (nullable) - Year extracted from cached data
  - `cached_trend_points`: Array - Last 5-10 data points for drawing mock trend line. Format: `[{"date": "2024-01-01", "value": "1000"}, ...]`
  - `cached_trend_color`: String (nullable) - Hex color code for cached trend line

**Error Responses:**

#### 400 Bad Request - Missing Required Parameters

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "place",
        "code": "required",
        "detail": "This field is required."
      },
      {
        "attr": "topic_id",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

#### 400 Bad Request - Topic Not Found

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "topic_id",
        "code": "not_found",
        "detail": "Topic with id '01JDQKTOPIC00000000001' not found"
      }
    ]
  }
}
```

---

### 3. Get KPI With Trends Detail with Real-Time Trend

**GET** `/with-trends/public/<id>/`

**Authentication:** Not required (public endpoint)

Returns detailed KPI With Trends data for a specific KPI, including real-time trend data fetched from Superset. This endpoint is called when a user clicks on a KPI card to see the full trend line. Fetches live data from Superset (not cached) to provide the most up-to-date trend information.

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
    "current_value": "3.75",
    "year": "2025",
    "previous_value": "3.50",
    "trend_points": [
      {
        "date": "2020-01-01",
        "value": "2.5"
      },
      {
        "date": "2021-01-01",
        "value": "2.8"
      },
      {
        "date": "2022-01-01",
        "value": "3.0"
      },
      {
        "date": "2023-01-01",
        "value": "3.2"
      },
      {
        "date": "2024-01-01",
        "value": "3.5"
      },
      {
        "date": "2025-01-01",
        "value": "3.75"
      }
    ]
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the KPI With Trends
- `name_en`: String - KPI name in English
- `name_ar`: String - KPI name in Arabic
- `description_en`: String (nullable) - KPI description in English
- `description_ar`: String (nullable) - KPI description in Arabic
- `source_en`: String (nullable) - Information source in English
- `source_ar`: String (nullable) - Information source in Arabic
- `icon`: String (nullable) - Lucide icon name
- `unit_en`: String (nullable) - Unit of measurement in English
- `unit_ar`: String (nullable) - Unit of measurement in Arabic
- `x_axis_label_en`: String (nullable) - X-axis label in English
- `x_axis_label_ar`: String (nullable) - X-axis label in Arabic
- `y_axis_label_en`: String (nullable) - Y-axis label in English
- `y_axis_label_ar`: String (nullable) - Y-axis label in Arabic
- `positive_change_color`: String - Hex color code for positive changes
- `negative_change_color`: String - Hex color code for negative changes
- `cached_value`: String (nullable) - Cached big number value as decimal string (fallback)
- `cached_year`: String (nullable) - Year extracted from cached data (fallback)
- `cached_trend_points`: Array - Last 5-10 cached data points (fallback)
- `cached_trend_color`: String (nullable) - Hex color code for cached trend line
- `current_value`: String (nullable) - Real-time current value from Superset (preferred) or cached value (fallback)
- `year`: String (nullable) - Year from real-time data (preferred) or cached year (fallback)
- `previous_value`: String (nullable) - Previous value from real-time Superset data (only available if Superset fetch succeeds)
- `trend_points`: Array - Full time series trend points from Superset (preferred) or cached points (fallback). Format: `[{"date": "2024-01-01", "value": "1000"}, ...]`

**Business Rules:**

1. **Real-Time Data Fetching**

   - Attempts to fetch real-time data from Superset
   - If Superset fetch succeeds, uses real-time data for `current_value`, `year`, `previous_value`, and `trend_points`
   - If Superset fetch fails, falls back to cached values

2. **Fallback Behavior**

   - If Superset is unavailable or returns an error, cached values are used
   - `previous_value` is only available when Superset fetch succeeds
   - Cached values are always included for comparison and fallback purposes

3. **Data Priority**
   - Real-time Superset data takes priority over cached data
   - Cached data is used as fallback when Superset is unavailable

**Error Responses:**

#### 404 Not Found - KPI With Trends Not Found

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

**Note:** If Superset fetch fails, the endpoint does not return an error. Instead, it gracefully falls back to cached values and returns a successful response with cached data.

---

## Example Use Cases

### 1. Get Topics for Main Page

```javascript
fetch("/api/v1/kpis/with-trends/public/topics/?place=main")
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Topics with KPIs on main page:", data.data.topics);
      // Display topics list to user
    }
  });
```

### 2. Get Topics for a Governorate (using place_id)

```javascript
const governorateId = "01JDQKGOV000000000001";
fetch(
  `/api/v1/kpis/with-trends/public/topics/?place=gov&place_id=${governorateId}`
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Topics with KPIs for governorate:", data.data.topics);
      // Display topics list to user
    }
  });
```

### 2b. Get Topics for a Governorate (using gov_code)

```javascript
const governorateCode = "AM"; // e.g., "AM" for Amman, "IR" for Irbid
fetch(
  `/api/v1/kpis/with-trends/public/topics/?place=gov&gov_code=${governorateCode}`
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Topics with KPIs for governorate:", data.data.topics);
      // Display topics list to user
    }
  });
```

### 2c. Get Sections for a Topic Detail Page

```javascript
const topicId = "01JDQKTOPIC00000000001";
fetch(`/api/v1/kpis/with-trends/public/topics/?place=topic&place_id=${topicId}`)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Sections with KPIs for topic:", data.data.topics);
      // Note: Returns sections (type="section"), not topics
      // Display sections list to user
    }
  });
```

### 3. Get KPIs for a Selected Topic (using place_id)

```javascript
const topicId = "01JDQKTOPIC00000000001";
const place = "main"; // or "gov"
const placeId = place === "gov" ? "01JDQKGOV000000000001" : undefined;

const url = `/api/v1/kpis/with-trends/public/topic-kpis/?place=${place}&topic_id=${topicId}${
  placeId ? `&place_id=${placeId}` : ""
}`;

fetch(url)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("KPIs for topic:", data.data.kpis);
      // Display KPI cards to user (collapsed state with cached values)
    }
  });
```

### 3b. Get KPIs for a Selected Topic (using gov_code)

```javascript
const topicId = "01JDQKTOPIC00000000001";
const place = "gov";
const govCode = "AM"; // e.g., "AM" for Amman

const url = `/api/v1/kpis/with-trends/public/topic-kpis/?place=${place}&topic_id=${topicId}&gov_code=${govCode}`;

fetch(url)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("KPIs for topic:", data.data.kpis);
      // Display KPI cards to user (collapsed state with cached values)
    }
  });
```

### 3c. Get KPIs for a Selected Section on Topic Detail Page

```javascript
const topicId = "01JDQKTOPIC00000000001"; // The topic (place_id)
const sectionId = "01JDQKSECTION0000000001"; // The section (topic_id)
fetch(
  `/api/v1/kpis/with-trends/public/topic-kpis/?place=topic&place_id=${topicId}&topic_id=${sectionId}`
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("KPIs for section:", data.data.kpis);
      // Display KPI cards to user (collapsed state with cached values)
      // Note: topic_id is actually a section ID when place="topic"
    }
  });
```

### 4. Get Full KPI Detail with Real-Time Trend

```javascript
const kpiId = "01JDQKKPIWT00000000001";
fetch(`/api/v1/kpis/with-trends/public/${kpiId}/`)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const kpi = data.data;
      console.log("Current value:", kpi.current_value);
      console.log("Trend points:", kpi.trend_points);
      // Expand KPI card and draw full trend line with real-time data
      // If Superset fetch failed, use cached values
      if (kpi.previous_value === null) {
        console.log("Using cached data (Superset unavailable)");
      }
    }
  });
```

### 5. Complete User Flow

```javascript
// Step 1: Get topics for main page
fetch("/api/v1/kpis/with-trends/public/topics/?place=main")
  .then((response) => response.json())
  .then((data) => {
    const topics = data.data.topics;
    // Display topics to user
    return topics[0]; // User selects first topic
  })
  .then((selectedTopic) => {
    // Step 2: Get KPIs for selected topic
    return fetch(
      `/api/v1/kpis/with-trends/public/topic-kpis/?place=main&topic_id=${selectedTopic.id}`
    )
      .then((response) => response.json())
      .then((data) => {
        const kpis = data.data.kpis;
        // Display KPI cards (collapsed) with cached values
        return kpis[0]; // User clicks on first KPI
      });
  })
  .then((selectedKpi) => {
    // Step 3: Get full detail with real-time trend
    return fetch(`/api/v1/kpis/with-trends/public/${selectedKpi.id}/`)
      .then((response) => response.json())
      .then((data) => {
        const kpi = data.data;
        // Expand card and draw full trend line with real-time data
        drawTrendChart(kpi.trend_points, kpi.current_value);
      });
  });
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. KPI With Trends IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. **No authentication required** - All endpoints are public and accessible without tokens
4. **Topics Endpoint** (`/with-trends/public/topics/`):
   - Returns only basic topic/section information (no KPI data) to save bandwidth
   - Includes sections for each topic
   - Business rules:
     - Main Page and Governorate: Only returns topics (type="topic")
     - Topic detail pages: Only returns sections (type="section") where parent is the topic
   - Topics/sections are ordered by `created_at`
   - When filtering by governorate (`place="gov"`), you can use either `place_id` (ULID) or `gov_code` (string code like "AM", "IR")
   - When filtering by topic (`place="topic"`), you must provide `place_id` (topic ContentNode ID)
   - `place_id` and `gov_code` cannot be used together
5. **Topic KPIs Endpoint** (`/with-trends/public/topic-kpis/`):
   - Returns KPI data for a specific topic or section and place
   - Uses cached values for fast response
   - Called when user selects a topic or section from the list
   - Business rules:
     - Main Page and Governorate: `topic_id` must be a topic (type="topic")
     - Topic detail pages: `topic_id` must be a section (type="section") where parent is the topic
   - When filtering by governorate (`place="gov"`), you can use either `place_id` (ULID) or `gov_code` (string code like "AM", "IR")
   - When filtering by topic (`place="topic"`), you must provide `place_id` (topic ContentNode ID)
   - `place_id` and `gov_code` cannot be used together
6. **Detail Endpoint** (`/with-trends/public/<id>/`):
   - Fetches real-time data from Superset when user clicks on a KPI card
   - Falls back to cached values if Superset is unavailable
   - Provides both real-time and cached data for comparison
   - `previous_value` is only available when Superset fetch succeeds
7. **Data Strategy**:
   - Initial page load: Use topics endpoint (lightweight)
   - Topic selection: Use topic-kpis endpoint (cached KPI data)
   - KPI card click: Use detail endpoint (real-time Superset data)
8. **Error Handling**:
   - Superset fetch failures do not cause endpoint errors
   - Endpoints gracefully fall back to cached data
   - Only validation errors and not-found errors are returned
9. All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`
10. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
11. **Security**: Public endpoints do not expose sensitive information like `superset_chart_id` or admin-only fields
