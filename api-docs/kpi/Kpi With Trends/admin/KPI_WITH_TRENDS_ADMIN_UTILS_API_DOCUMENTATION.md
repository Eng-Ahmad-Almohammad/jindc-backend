# KPI With Trends Admin Utils API Documentation

This document describes the admin KPI With Trends utility endpoints and their validation rules. These endpoints provide helper functionality for the KPI With Trends creation and management workflow.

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
  - `kpi.kpiwithtrends.read_kpiwithtrends` for available placements endpoint
  - `kpi.kpiwithtrends.read_kpiwithtrends` for available topics endpoint
  - `kpi.kpiwithtrends.read_kpiwithtrends` for preview chart endpoint
  - `kpi.kpiwithtrends.write_kpiwithtrends` for submit-to-workflow endpoint

### Authentication Header

All authenticated requests must include:

```http
Authorization: Bearer <access_token>
```

---

## KPI With Trends Admin Utils Endpoints

### 1. Get Available Placements

**GET** `/with-trends/admin/available-placements/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpiwithtrends.read_kpiwithtrends` with `EMPLOYEE` access context

**Query Parameters:**

- `place_type` (String, optional)
  - Filter by placement type
  - Valid values: `"main"`, `"gov"`, `"topic"`, or `"all"`
  - Default: `"main"`
  - If `place_type=main`, returns only main page with available topics
  - If `place_type=gov`, returns only governorates with available topics
  - If `place_type=topic`, returns only topics with available sections
  - If `place_type=all`, returns all places (main, governorates, and topics)

Returns places (main page, governorates, and topics) with their available topics or sections for KPI With Trends placement. A topic/section is available for a place if the (place, topic/section) combination has less than 8 KPI With Trends.

**Business Rules:**

- Main Page and Governorate: Only topics (type="topic") are available
- Topic detail pages: Only sections (type="section") where parent is the topic are available

This endpoint is useful for populating placement selection in the frontend. The response is grouped by place, making it easy for users to:

1. Select a place (main page, governorate, or topic)
2. See which topics or sections are available for that place
3. Select a topic or section

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "main": {
      "id": "01JDQKMAINPAGE0000000001",
      "name_en": "Main Page",
      "name_ar": "الصفحة الرئيسية",
      "topics": [
        {
          "id": "01JDQKTOPIC00000000001",
          "name_en": "Economy",
          "name_ar": "الاقتصاد",
          "current_count": 3,
          "available": true,
          "max_allowed": 8
        },
        {
          "id": "01JDQKTOPIC00000000002",
          "name_en": "Agriculture",
          "name_ar": "الزراعة",
          "current_count": 0,
          "available": true,
          "max_allowed": 8
        }
      ]
    },
    "governorates": [
      {
        "id": "01JDQKGOV000000000001",
        "name_en": "Amman",
        "name_ar": "عمان",
        "topics": [
          {
            "id": "01JDQKTOPIC00000000001",
            "name_en": "Economy",
            "name_ar": "الاقتصاد",
            "current_count": 5,
            "available": true,
            "max_allowed": 8
          }
        ]
      },
      {
        "id": "01JDQKGOV000000000002",
        "name_en": "Irbid",
        "name_ar": "إربد",
        "topics": [
          {
            "id": "01JDQKTOPIC00000000002",
            "name_en": "Agriculture",
            "name_ar": "الزراعة",
            "current_count": 2,
            "available": true,
            "max_allowed": 8
          }
        ]
      }
    ],
    "topics": [
      {
        "id": "01JDQKTOPIC00000000001",
        "name_en": "Economy",
        "name_ar": "الاقتصاد",
        "sections": [
          {
            "id": "01JDQKSECTION0000000001",
            "name_en": "GDP",
            "name_ar": "الناتج المحلي الإجمالي",
            "current_count": 2,
            "available": true,
            "max_allowed": 8
          },
          {
            "id": "01JDQKSECTION0000000002",
            "name_en": "Inflation",
            "name_ar": "التضخم",
            "current_count": 0,
            "available": true,
            "max_allowed": 8
          }
        ]
      }
    ]
  }
}
```

**Field Descriptions:**

- `main`: Object (nullable) - Main page with available topics

  - `id`: String (ULID) - Main page ID
  - `name_en`: String - Always "Main Page"
  - `name_ar`: String - Always "الصفحة الرئيسية"
  - `topics`: Array - List of available topics for main page
    - `id`: String (ULID) - Topic ID
    - `name_en`: String - Topic name in English
    - `name_ar`: String - Topic name in Arabic
    - `current_count`: Integer - Number of KPI With Trends currently placed for this (main, topic) combination
    - `available`: Boolean - Always `true` (only available topics are returned)
    - `max_allowed`: Integer - Always `8` (maximum KPI With Trends per place per topic)

- `governorates`: Array - List of governorates with available topics

  - `id`: String (ULID) - Governorate ID
  - `name_en`: String - Governorate name in English
  - `name_ar`: String - Governorate name in Arabic
  - `topics`: Array - List of available topics for this governorate
    - Same structure as topics in `main`

- `topics`: Array - List of topics with available sections (for topic detail pages)
  - `id`: String (ULID) - Topic ID
  - `name_en`: String - Topic name in English
  - `name_ar`: String - Topic name in Arabic
  - `sections`: Array - List of available sections for this topic
    - `id`: String (ULID) - Section ID
    - `name_en`: String - Section name in English
    - `name_ar`: String - Section name in Arabic
    - `current_count`: Integer - Number of KPI With Trends currently placed for this (topic, section) combination
    - `available`: Boolean - Always `true` (only available sections are returned)
    - `max_allowed`: Integer - Always `8` (maximum KPI With Trends per place per section)

**Business Rules:**

1. **Main Page and Governorate**: Only topics (type="topic") are returned
2. **Topic detail pages**: Only sections (type="section") where parent is the topic are returned
3. Only places with at least one available topic/section are returned
4. Only topics/sections with less than 8 KPI With Trends for a specific (place, topic/section) combination are returned
5. If a (place, topic/section) combination has exactly 8 KPI With Trends, it will not appear in the response
6. The `main` object will be `null` if there are no available topics for the main page
7. Empty arrays are returned for governorates/topics with no available topics/sections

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

### 2. Get Available Topics

**GET** `/with-trends/admin/available-topics/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpiwithtrends.read_kpiwithtrends` with `EMPLOYEE` access context

Returns a list of unique topics and sections that have at least one **published** KPI With Trends placement, separated into `topics` and `sections` arrays. This endpoint is useful for populating dropdowns in the frontend when filtering or searching for KPI With Trends by topic or section.

**Note:** This endpoint only returns topics and sections that have published KPI With Trends placements (workflow status = `completed`). Draft, submitted, or under-review KPI With Trends are excluded.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "topics": [
      {
        "id": "01JDQKTOPIC00000000001",
        "name_en": "Economy",
        "name_ar": "الاقتصاد"
      },
      {
        "id": "01JDQKTOPIC00000000002",
        "name_en": "Agriculture",
        "name_ar": "الزراعة"
      },
      {
        "id": "01JDQKTOPIC00000000003",
        "name_en": "Education",
        "name_ar": "التعليم"
      }
    ],
    "sections": [
      {
        "id": "01JDQKSECTION0000000001",
        "name_en": "GDP",
        "name_ar": "الناتج المحلي الإجمالي"
      },
      {
        "id": "01JDQKSECTION0000000002",
        "name_en": "Inflation",
        "name_ar": "التضخم"
      }
    ]
  }
}
```

**Field Descriptions:**

- `topics`: Array - List of topics (type="topic") that have KPI With Trends placements

  - `id`: String (ULID) - Topic ID
  - `name_en`: String - Topic name in English
  - `name_ar`: String - Topic name in Arabic

- `sections`: Array - List of sections (type="section") that have KPI With Trends placements
  - `id`: String (ULID) - Section ID
  - `name_en`: String - Section name in English
  - `name_ar`: String - Section name in Arabic

**Business Rules:**

1. Only topics and sections that have at least one **published** KPI With Trends placement are returned
2. Topics and sections are sorted alphabetically by `name_en`
3. Empty arrays are returned if no topics or sections have published KPI With Trends placements
4. Topics and sections are returned in separate arrays for clarity
5. Only published KPI With Trends (workflow status = `completed`) are considered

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

### 3. Preview Chart Data

**GET** `/with-trends/admin/preview-chart/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpiwithtrends.read_kpiwithtrends` with `EMPLOYEE` access context

Fetches real-time data from a Superset chart for preview purposes before creating a KPI With Trends record. This endpoint allows users to see what the data would look like during the creation process, without actually creating the record.

**Query Parameters:**

- `superset_chart_id` (String, required)
  - Superset chart ID to preview
  - Must be a valid integer
  - Chart must exist in Superset
  - Chart must be of type `"big_number"` (big number with trend chart)
  - Error codes:
    - `required`: "This field is required." (if missing)
    - `invalid`: "Must be a valid integer." (if not a valid integer)
    - `chart_not_found`: "Chart not found in Superset or could not be accessed."
    - `invalid_chart_type`: "Chart must be of type 'big_number'. Found type: '{chart_type}'"
    - `chart_data_fetch_failed`: "Failed to fetch chart data. The chart may be deleted or have invalid query context."

**Validation Rules:**

1. **Chart ID Validation**

   - Must be provided as query parameter
   - Must be a valid integer
   - Chart must exist in Superset

2. **Chart Type Validation**

   - Chart must be of type `"big_number"` (for big number with trend charts)
   - Other chart types will be rejected

3. **Data Extraction**
   - Chart must have valid `query_context`
   - Chart data must be accessible and parseable
   - Time series data must be extractable

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "superset_chart_id": "456",
    "chart_name": "GDP Growth Rate",
    "preview_value": "3.50",
    "preview_year": "2025",
    "preview_previous_value": "3.20",
    "preview_trend_points": [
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
    ]
  }
}
```

**Field Descriptions:**

- `superset_chart_id`: String - The Superset chart ID that was previewed
- `chart_name`: String - Name of the chart from Superset
- `preview_value`: String (nullable) - Current value (big number) from the time series. This is the last value in the trend points. `null` if extraction fails.
- `preview_year`: String - Year extracted from the last data point (e.g., `"2025"`). Empty string if extraction fails.
- `preview_previous_value`: String (nullable) - Previous value (second-to-last value) from the time series. `null` if there's only one data point or extraction fails.
- `preview_trend_points`: Array - Full time series data points. Format: `[{"date": "YYYY-MM-DD", "value": "..."}, ...]`. Empty array if extraction fails.

**Business Rules:**

1. **Chart Validation**

   - Chart must exist in Superset
   - Chart must be of type `"big_number"`
   - Chart must have valid `query_context`

2. **Data Extraction**

   - Time series data is extracted from Superset chart data
   - Dates are formatted as `YYYY-MM-DD`
   - Values are returned as strings
   - Trend points are sorted chronologically by date

3. **Error Handling**
   - If chart is not found, returns validation error
   - If chart type is invalid, returns validation error
   - If data extraction fails, returns validation error
   - All errors include helpful messages for debugging

**Error Responses:**

#### 400 Bad Request - Missing chart ID:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "superset_chart_id",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

#### 400 Bad Request - Invalid chart ID format:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "superset_chart_id",
        "code": "invalid",
        "detail": "Must be a valid integer."
      }
    ]
  }
}
```

#### 400 Bad Request - Chart not found:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "superset_chart_id",
        "code": "chart_not_found",
        "detail": "Chart not found in Superset or could not be accessed."
      }
    ]
  }
}
```

#### 400 Bad Request - Invalid chart type:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "superset_chart_id",
        "code": "invalid_chart_type",
        "detail": "Chart must be of type 'big_number'. Found type: 'line'"
      }
    ]
  }
}
```

#### 400 Bad Request - Failed to fetch chart data:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "superset_chart_id",
        "code": "chart_data_fetch_failed",
        "detail": "Failed to fetch chart data. The chart may be deleted or have invalid query context."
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

### 4. Submit KPI With Trends to Workflow

**POST** `/with-trends/admin/<id>/submit-to-workflow/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpiwithtrends.write_kpiwithtrends` with `EMPLOYEE` access context

Submit a KPI With Trends to the workflow for review. This endpoint handles both initial submission and resubmission after being returned to the submitter.

**Path Parameters:**

- `id` (String, required)
  - KPI With Trends ID (ULID format)
  - Must be a valid KPI With Trends ID that exists in the system
  - Error codes:
    - `not_found`: "KPI With Trends not found." (400)

**Request Body:**

None required.

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "detail": "KPI With Trends submitted to workflow successfully."
  }
}
```

**Error Responses:**

#### 400 Bad Request - KPI With Trends not found:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "id",
        "code": "not_found",
        "detail": "KPI With Trends not found."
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

**Notes:**

- This endpoint handles both initial submission and resubmission:
  - **Initial submission**: Creates a new workflow instance with status `SUBMITTED`
  - **Resubmission**: If the KPI With Trends was returned to submitter (status `DRAFT`), it resubmits and sets status to `SUBMITTED`
- The submitter must be the owner of the KPI With Trends (enforced by `IsOwnerOrReadOnly` permission)
- After submission, the KPI With Trends cannot be updated or deleted until the workflow is cancelled or completed
- The workflow instance is automatically created based on the content type mapping

---

## Example Use Cases

### 1. Get Available Placements for KPI With Trends Creation

```javascript
// Get all available placements (default: place_type=main)
fetch("/api/v1/kpis/with-trends/admin/available-placements/", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const placements = data.data;

      // Show main page with available topics
      if (placements.main) {
        console.log("Main page:", placements.main);
        console.log("Available topics:", placements.main.topics);
      }

      // Show governorates with available topics
      placements.governorates.forEach((gov) => {
        console.log(`Governorate: ${gov.name_en}`);
        console.log("Available topics:", gov.topics);
      });

      // Show topics with available sections (for topic detail pages)
      placements.topics.forEach((topic) => {
        console.log(`Topic: ${topic.name_en}`);
        console.log("Available sections:", topic.sections);
      });

      // Use this data to populate dropdowns in the creation form
    } else {
      console.error("Error:", data.error);
    }
  });

// Get only main page placements
fetch("/api/v1/kpis/with-trends/admin/available-placements/?place_type=main", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    // Only main page data will be returned
  });

// Get only governorate placements
fetch("/api/v1/kpis/with-trends/admin/available-placements/?place_type=gov", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    // Only governorates data will be returned
  });

// Get only topic detail page placements (sections)
fetch("/api/v1/kpis/with-trends/admin/available-placements/?place_type=topic", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    // Only topics with sections data will be returned
  });

// Get all placements (main, governorates, and topics)
fetch("/api/v1/kpis/with-trends/admin/available-placements/?place_type=all", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    // All placement types will be returned
  });
```

### 2. Get Available Topics for Filtering

```javascript
fetch("/api/v1/kpis/with-trends/admin/available-topics/", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const topics = data.data.topics;

      // Populate topic filter dropdown
      topics.forEach((topic) => {
        console.log(`${topic.name_en} (${topic.id})`);
      });
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Preview Chart Data Before Creating KPI With Trends

```javascript
const chartId = "456";
fetch(
  `/api/v1/kpis/with-trends/admin/preview-chart/?superset_chart_id=${chartId}`,
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  }
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const preview = data.data;

      console.log("Chart name:", preview.chart_name);
      console.log("Current value:", preview.preview_value);
      console.log("Year:", preview.preview_year);
      console.log("Previous value:", preview.preview_previous_value);
      console.log("Trend points:", preview.preview_trend_points);

      // Display preview to user before creating the KPI With Trends
      // User can verify the data looks correct before submitting
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Submit KPI With Trends to Workflow

```javascript
const kpiWithTrendsId = "01JDQKKPIWT00000000001";

fetch(`/api/v1/kpis/with-trends/admin/${kpiWithTrendsId}/submit-to-workflow/`, {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("KPI With Trends submitted to workflow:", data.data.detail);
      // The KPI With Trends is now in workflow review
      // Status will be 'submitted' until claimed by a reviewer
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Complete Creation Workflow

```javascript
// Step 1: Get available placements
fetch("/api/v1/kpis/with-trends/admin/available-placements/", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    // Show available places and topics to user
    const placements = data.data;
    // User selects: main page, Economy topic
  })
  .then(() => {
    // Step 2: Preview chart data
    const chartId = "456";
    return fetch(
      `/api/v1/kpis/with-trends/admin/preview-chart/?superset_chart_id=${chartId}`,
      {
        headers: {
          Authorization: "Bearer <access_token>",
        },
      }
    );
  })
  .then((response) => response.json())
  .then((data) => {
    // Show preview to user
    const preview = data.data;
    // User confirms the data looks correct
  })
  .then(() => {
    // Step 3: Create KPI With Trends
    const kpiData = {
      name_en: "GDP Growth Rate",
      name_ar: "معدل نمو الناتج المحلي",
      superset_chart_id: "456",
      icon: "trending-up",
      placements: [
        {
          place: "main",
          topic_id: "01JDQKTOPIC00000000001",
        },
      ],
    };

    return fetch("/api/v1/kpis/with-trends/admin/", {
      method: "POST",
      headers: {
        Authorization: "Bearer <access_token>",
        "Content-Type": "application/json",
      },
      body: JSON.stringify(kpiData),
    });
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
2. Topic IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. All endpoints require `EMPLOYEE` access context
4. **Available Placements Endpoint**:
   - Only returns places with at least one available topic/section
   - Only returns topics/sections with less than 8 KPI With Trends for the (place, topic/section) combination
   - Empty arrays/objects are returned for places with no available topics/sections
   - The `main` object will be `null` if there are no available topics for the main page
   - Business rules:
     - Main Page and Governorate: Only topics (type="topic") are returned
     - Topic detail pages: Only sections (type="section") where parent is the topic are returned
5. **Available Topics Endpoint**:
   - Returns both topics and sections that have at least one **published** KPI With Trends placement
   - Only published KPI With Trends (workflow status = `completed`) are considered
   - Topics and sections are returned in separate arrays (`topics` and `sections`)
   - Topics and sections are sorted alphabetically by `name_en`
   - Empty arrays are returned if no topics or sections have published placements
6. **Preview Chart Endpoint**:
   - Does not create any records in the database
   - Fetches real-time data from Superset
   - Validates chart exists and is of correct type before fetching data
   - Returns `null` values if data extraction fails
   - Useful for verifying chart data before creating a KPI With Trends
7. **Submit to Workflow Endpoint**:
   - Handles both initial submission and resubmission after being returned to submitter
   - Creates workflow instance with status `SUBMITTED` (initial) or transitions from `DRAFT` to `SUBMITTED` (resubmission)
   - Requires ownership of the KPI With Trends (enforced by `IsOwnerOrReadOnly`)
   - After submission, the KPI With Trends is protected from updates/deletions until workflow is cancelled or completed
7. **Chart Type Requirement**:
   - Charts must be of type `"big_number"` (big number with trend chart)
   - Other chart types will be rejected with validation error
8. **Time Series Data**:
   - Dates are formatted as `YYYY-MM-DD`
   - Values are returned as strings
   - Trend points are sorted chronologically
   - Unix timestamps in milliseconds are automatically converted to dates
9. All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`
10. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
