# Superset Chart API Documentation

This document describes the Superset chart listing endpoint and its validation rules. Use this as a reference for frontend validation implementation.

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

## Chart Endpoints

### 1. List Available Charts

**GET** `/chart/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.chart.list_superset_charts` with `EMPLOYEE` access context

List charts available in Superset filtered by chart type and search term. Returns paginated results in standard REST framework format.

**Query Parameters:**

#### Optional Parameters:

- `chart_type` (String)

  - Chart type filter
  - Default: `"big_number"`
  - Valid values: `"big_number"`, `"line"`
  - Error codes:
    - `invalid_chart_type`: "Invalid chart_type. Must be one of: big_number, line"

- `search` (String)

  - Search term to filter charts by name
  - Optional, can be empty
  - Performs case-insensitive partial match on chart name (`slice_name`)
  - No error codes (optional field)

- `page` (Integer)

  - Page number for pagination
  - Default: `1`
  - Must be non-negative integer (>= 1)
  - If invalid or missing, defaults to 1

- `page_size` (Integer)
  - Number of results per page
  - Default: `10`
  - Must be positive integer (> 0)
  - If invalid or missing, defaults to 10

**Validation Rules:**

#### Query Parameter Validation:

1. **chart_type Validation**:

   - If provided, must be one of: `"big_number"`, `"line"`
   - Case-sensitive
   - If invalid, returns 400 Bad Request with error code `invalid_chart_type`

2. **Pagination Validation**:

   - `page`: Must be non-negative integer (0 or positive). Invalid values default to 1
   - `page_size`: Must be positive integer. Invalid values default to 10

3. **Search Validation**:
   - Optional parameter
   - Empty strings are treated as no search
   - Whitespace is trimmed

#### Business Rules:

1. **Chart Type Mapping**:

   - `"big_number"` → Filters Superset charts with `viz_type = "big_number_total"`
   - `"line"` → Filters Superset charts with `viz_type = "line"`

2. **Search Filtering**:

   - If `search` parameter is provided, filters charts where `slice_name` contains the search term (case-insensitive, partial match)
   - Uses Superset filter operator `"ct"` (contains)

3. **Response Columns**:

   - Only returns specific columns: `id`, `slice_name`, `viz_type`
   - This reduces response size and improves performance

4. **Pagination**:
   - Uses Superset's pagination (page and page_size)
   - Response includes standard REST framework pagination format with `count`, `next`, `previous`, and `results`

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 25,
    "next": "http://example.com/api/v1/superset/chart/?chart_type=big_number&search=population&page=2&page_size=10",
    "previous": null,
    "results": [
      {
        "id": 123,
        "slice_name": "Total Population",
        "viz_type": "big_number_total"
      },
      {
        "id": 124,
        "slice_name": "Population Growth",
        "viz_type": "big_number_total"
      }
    ],
    "chart_type": "big_number"
  }
}
```

**Field Descriptions:**

- `count`: Integer - Total number of charts matching the filters
- `next`: String (nullable) - URL to the next page of results, or `null` if no next page
- `previous`: String (nullable) - URL to the previous page of results, or `null` if no previous page
- `results`: Array - List of chart objects
  - `id`: Integer - Superset chart ID
  - `slice_name`: String - Chart name in Superset
  - `viz_type`: String - Visualization type in Superset (e.g., "big_number_total", "line")
- `chart_type`: String - The chart type filter that was applied (for reference)

**Error Responses:**

#### 400 Bad Request - Invalid chart_type:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "chart_type",
        "code": "invalid_chart_type",
        "detail": "Invalid chart_type. Must be one of: big_number, line"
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
        "detail": "Failed to fetch charts: <error_message>"
      }
    ]
  }
}
```

---

## Example Use Cases

### 1. List All Big Number Charts

```javascript
fetch("/api/v1/superset/chart/?chart_type=big_number", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Charts:", data.data.results);
    console.log("Total:", data.data.count);
  });
```

### 2. Search for Charts by Name

```javascript
const searchTerm = "population";
fetch(`/api/v1/superset/chart/?chart_type=big_number&search=${searchTerm}`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Matching charts:", data.data.results);
  });
```

### 3. Paginated Results

```javascript
async function fetchAllCharts(chartType = "big_number") {
  let allCharts = [];
  let nextUrl = `/api/v1/superset/chart/?chart_type=${chartType}&page_size=50`;

  while (nextUrl) {
    const response = await fetch(nextUrl, {
      headers: {
        Authorization: "Bearer <access_token>",
      },
    });
    const data = await response.json();
    allCharts = allCharts.concat(data.data.results);
    nextUrl = data.data.next;
  }

  return allCharts;
}
```

### 4. List Line Charts

```javascript
fetch("/api/v1/superset/chart/?chart_type=line", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Line charts:", data.data.results);
  });
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Chart IDs are integers (Superset chart IDs)
3. The endpoint requires `EMPLOYEE` access context
4. Permission required: `superset_integration.chart.list_superset_charts`
5. Response format follows standard REST framework pagination
6. Only specific columns are returned (`id`, `slice_name`, `viz_type`) to reduce response size
7. Search is case-insensitive and performs partial matching
8. Chart type `"big_number"` maps to Superset `viz_type` of `"big_number_total"`
9. All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`
10. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error

---

## Integration with KPI Creation

This endpoint is typically used in the KPI creation wizard:

1. **Step 1**: Frontend calls this endpoint to list available charts
2. **Step 2**: User selects a chart from the list
3. **Step 3**: Frontend uses the chart `id` when creating the KPI
4. **Step 4**: Backend validates the chart exists and has type "big" during KPI creation

**Recommended Frontend Flow:**

```javascript
// Step 1: Fetch available big number charts
const chartsResponse = await fetch(
  "/api/v1/superset/chart/?chart_type=big_number",
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  }
);
const chartsData = await chartsResponse.json();

// Step 2: Display charts in dropdown/select
const chartOptions = chartsData.data.results.map((chart) => ({
  value: chart.id,
  label: chart.slice_name,
}));

// Step 3: User selects chart, use chart.id in KPI creation
const selectedChartId = chartOptions[0].value;
```
