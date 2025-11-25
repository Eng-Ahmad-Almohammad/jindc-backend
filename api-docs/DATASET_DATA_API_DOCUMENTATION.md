# Dataset Data API Documentation

This document describes the endpoint responsible for retrieving actual data from a published Superset dataset. Use this as a reference for frontend implementation.

## Base URL

All endpoints are under `/api/v1/superset/` (exact base path may vary based on your Django URL configuration).

**Note:** The actual endpoint path is `/api/v1/superset/datasets/<dataset_id>/data/` based on the current URL configuration.

---

## Dataset Data Endpoint

### Get Dataset Data

**GET** `/datasets/<dataset_id>/data/`

Retrieves actual data rows from a published Superset dataset. Supports optional query context for filtering, sorting, and customizing the data retrieval.

#### Path Parameters

| Parameter   | Type   | Required | Description                                    |
| ----------- | ------ | -------- | ---------------------------------------------- |
| `dataset_id` | string | Yes      | Dataset ID (ULID format) - Must be a published dataset |

#### Request Body (Optional)

The endpoint accepts an optional `query_context` in the request body to customize the data query. If not provided, the endpoint will use the dataset's `selected_columns` to build a default query context.

**Query Context Structure:**

```json
{
  "query_context": {
    "datasource": {
      "id": 12345,
      "type": "table"
    },
    "queries": [
      {
        "columns": ["column1", "column2"],
        "metrics": [],
        "orderby": [],
        "filters": [],
        "is_rowcount": false,
        "result_type": "results"
      }
    ],
    "result_format": "json",
    "result_type": "results"
  }
}
```

**Query Context Fields:**

- `datasource` (object, optional): Datasource configuration
  - `id` (integer): Superset dataset ID (automatically set from the dataset)
  - `type` (string): Datasource type, typically `"table"`
- `queries` (array, optional): Array of query objects
  - `columns` (array of strings): Column names to retrieve
  - `metrics` (array, optional): Metrics/aggregations to apply
  - `orderby` (array, optional): Sorting configuration
  - `filters` (array, optional): Filter conditions
  - `is_rowcount` (boolean, optional): Whether to return row count only
  - `result_type` (string, optional): Result type, typically `"results"`
- `result_format` (string, optional): Response format, typically `"json"`
- `result_type` (string, optional): Result type, typically `"results"`

**Note:** If `query_context` is not provided and the dataset has `selected_columns`, the endpoint will automatically build a query context using those columns.

#### Examples

**Example 1: Get data using default selected columns**

```http
GET /api/v1/superset/datasets/01JDQKDATASET0000000001/data/
```

**Example 2: Get data with custom query context**

```http
GET /api/v1/superset/datasets/01JDQKDATASET0000000001/data/
Content-Type: application/json

{
  "query_context": {
    "datasource": {
      "id": 12345,
      "type": "table"
    },
    "queries": [
      {
        "columns": ["population", "year", "governorate"],
        "metrics": [],
        "orderby": [["year", true]],
        "filters": [
          {
            "col": "year",
            "op": ">=",
            "val": 2020
          }
        ],
        "is_rowcount": false,
        "result_type": "results"
      }
    ],
    "result_format": "json",
    "result_type": "results"
  }
}
```

---

## Response

### 200 OK

Returns the dataset data as returned by Superset's chart/data API.

**Response Structure:**

```json
{
  "result": [
    {
      "data": [
        {
          "column1": "value1",
          "column2": "value2",
          "column3": "value3"
        },
        {
          "column1": "value4",
          "column2": "value5",
          "column3": "value6"
        }
      ],
      "rowcount": 2,
      "query": "...",
      "status": "success"
    }
  ],
  "cache_key": "...",
  "cache_timeout": 3600
}
```

**Response Fields:**

- `result` (array): Array of query results
  - `data` (array): Array of data rows, where each row is an object with column names as keys
  - `rowcount` (integer): Number of rows returned
  - `query` (string, optional): SQL query that was executed
  - `status` (string): Query status, typically `"success"`
- `cache_key` (string, optional): Cache key for the query result
- `cache_timeout` (integer, optional): Cache timeout in seconds

**Example Response:**

```json
{
  "result": [
    {
      "data": [
        {
          "population": 4500000,
          "year": 2023,
          "governorate": "Amman"
        },
        {
          "population": 1800000,
          "year": 2023,
          "governorate": "Irbid"
        },
        {
          "population": 650000,
          "year": 2023,
          "governorate": "Zarqa"
        }
      ],
      "rowcount": 3,
      "query": "SELECT population, year, governorate FROM governorate_data WHERE year >= 2020 ORDER BY year DESC",
      "status": "success"
    }
  ],
  "cache_key": "abc123def456",
  "cache_timeout": 3600
}
```

---

## Error Responses

### 400 Bad Request - Invalid Superset Dataset ID

Occurs when the dataset's `superset_dataset_id` cannot be converted to an integer.

```json
{
  "error": "Invalid Superset dataset ID: invalid literal for int() with base 10: 'abc'"
}
```

### 404 Not Found - Dataset Not Found

Occurs when the dataset with the given ID does not exist or is not published.

```json
{
  "detail": "Not found."
}
```

### 500 Internal Server Error - Superset API Error

Occurs when there's an error communicating with Superset or processing the query.

```json
{
  "error": "Failed to fetch dataset data: Connection timeout"
}
```

**Common Error Scenarios:**

- Dataset is not published (`is_published=False`)
- Superset API is unavailable or returns an error
- Invalid query context structure
- Network timeout when fetching from Superset

---

## Frontend Implementation Guide

### Basic Data Retrieval

```javascript
// Get dataset data using default selected columns
const datasetId = "01JDQKDATASET0000000001";

fetch(`/api/v1/superset/datasets/${datasetId}/data/`, {
  method: "GET",
  headers: {
    "Content-Type": "application/json",
  },
})
  .then((response) => response.json())
  .then((data) => {
    const rows = data.result[0].data;
    console.log("Dataset rows:", rows);
    // Process and display the data
  })
  .catch((error) => {
    console.error("Error fetching dataset data:", error);
  });
```

### Data Retrieval with Custom Query Context

```javascript
// Get dataset data with filters and sorting
const datasetId = "01JDQKDATASET0000000001";

fetch(`/api/v1/superset/datasets/${datasetId}/data/`, {
  method: "GET",
  headers: {
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    query_context: {
      datasource: {
        id: 12345,
        type: "table",
      },
      queries: [
        {
          columns: ["population", "year", "governorate"],
          metrics: [],
          orderby: [["year", true]], // Sort by year descending
          filters: [
            {
              col: "year",
              op: ">=",
              val: 2020,
            },
            {
              col: "governorate",
              op: "==",
              val: "Amman",
            },
          ],
          is_rowcount: false,
          result_type: "results",
        },
      ],
      result_format: "json",
      result_type: "results",
    },
  }),
})
  .then((response) => response.json())
  .then((data) => {
    const rows = data.result[0].data;
    console.log("Filtered dataset rows:", rows);
  })
  .catch((error) => {
    console.error("Error fetching filtered dataset data:", error);
  });
```

### Using Async/Await

```javascript
// Async function to get dataset data
async function getDatasetData(datasetId, queryContext = null) {
  try {
    const requestOptions = {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    };

    if (queryContext) {
      requestOptions.body = JSON.stringify({ query_context: queryContext });
    }

    const response = await fetch(
      `/api/v1/superset/datasets/${datasetId}/data/`,
      requestOptions
    );

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || error.detail || "Failed to fetch data");
    }

    const data = await response.json();
    return data.result[0].data; // Return just the data rows
  } catch (error) {
    console.error("Error fetching dataset data:", error);
    throw error;
  }
}

// Usage
const rows = await getDatasetData("01JDQKDATASET0000000001");
console.log("Dataset rows:", rows);
```

### TypeScript Interfaces

```typescript
interface DatasetDataRow {
  [columnName: string]: any;
}

interface QueryResult {
  data: DatasetDataRow[];
  rowcount: number;
  query?: string;
  status: string;
}

interface DatasetDataResponse {
  result: QueryResult[];
  cache_key?: string;
  cache_timeout?: number;
}

interface QueryContext {
  datasource?: {
    id: number;
    type: string;
  };
  queries: Array<{
    columns: string[];
    metrics?: any[];
    orderby?: any[];
    filters?: Array<{
      col: string;
      op: string;
      val: any;
    }>;
    is_rowcount?: boolean;
    result_type?: string;
  }>;
  result_format?: string;
  result_type?: string;
}

interface DatasetDataRequest {
  query_context?: QueryContext;
}
```

### Error Handling

```javascript
async function getDatasetDataWithErrorHandling(datasetId) {
  try {
    const response = await fetch(
      `/api/v1/superset/datasets/${datasetId}/data/`
    );

    if (response.status === 404) {
      throw new Error("Dataset not found or not published");
    }

    if (response.status === 400) {
      const error = await response.json();
      throw new Error(`Invalid request: ${error.error}`);
    }

    if (response.status === 500) {
      const error = await response.json();
      throw new Error(`Server error: ${error.error}`);
    }

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const data = await response.json();
    return data.result[0].data;
  } catch (error) {
    console.error("Error fetching dataset data:", error);
    // Handle error appropriately (show user message, retry, etc.)
    throw error;
  }
}
```

---

## Validation Checklist

Before sending a GET request to `/datasets/<dataset_id>/data/`:

- [ ] **Dataset ID validation:**
  - [ ] Dataset ID is provided in the URL path
  - [ ] Dataset ID is a valid ULID format (26 characters)
  - [ ] Dataset exists and is published (`is_published=True`)

- [ ] **Query Context validation (if provided):**
  - [ ] `query_context` is a valid JSON object
  - [ ] `queries` array is present and contains at least one query object
  - [ ] `columns` array in each query contains valid column names
  - [ ] Filter operators are valid Superset filter operators
  - [ ] Sort order format is correct (e.g., `[["column", true]]` for descending)

- [ ] **Error handling:**
  - [ ] Handle 404 errors (dataset not found)
  - [ ] Handle 400 errors (invalid dataset ID)
  - [ ] Handle 500 errors (Superset API errors)
  - [ ] Handle network errors and timeouts

---

## Notes

1. The endpoint requires the dataset to be **published** (`is_published=True`). Unpublished datasets will return a 404 error.

2. If `query_context` is not provided, the endpoint will automatically use the dataset's `selected_columns` to build a query context.

3. The response structure matches Superset's `/api/v1/chart/data` endpoint response format.

4. Large datasets may take significant time to return. Consider implementing:
   - Loading indicators
   - Timeout handling
   - Pagination (if supported by your query context)
   - Caching on the frontend

5. The `query_context` parameter allows full control over the Superset query, including:
   - Column selection
   - Filtering
   - Sorting
   - Aggregations (via metrics)
   - Row limits

6. All data is returned as JSON. Column values maintain their original data types from Superset.

7. The endpoint forwards the request to Superset's API, so any Superset-specific query context features are supported.

8. Error messages from Superset are passed through in the `error` field of the response.

9. The response may include caching information (`cache_key`, `cache_timeout`) which can be used for client-side caching strategies.

10. For very large datasets (10,000+ rows), consider implementing pagination or limiting the number of rows returned via the query context.

---

## Example Use Cases

### 1. Display Dataset Table

```javascript
// Fetch and display dataset data in a table
async function displayDatasetTable(datasetId) {
  try {
    const rows = await getDatasetData(datasetId);
    
    // Create table HTML
    const table = document.createElement("table");
    const thead = document.createElement("thead");
    const tbody = document.createElement("tbody");
    
    // Get column names from first row
    if (rows.length > 0) {
      const columns = Object.keys(rows[0]);
      
      // Create header row
      const headerRow = document.createElement("tr");
      columns.forEach((col) => {
        const th = document.createElement("th");
        th.textContent = col;
        headerRow.appendChild(th);
      });
      thead.appendChild(headerRow);
      
      // Create data rows
      rows.forEach((row) => {
        const tr = document.createElement("tr");
        columns.forEach((col) => {
          const td = document.createElement("td");
          td.textContent = row[col] || "";
          tr.appendChild(td);
        });
        tbody.appendChild(tr);
      });
    }
    
    table.appendChild(thead);
    table.appendChild(tbody);
    document.getElementById("dataset-container").appendChild(table);
  } catch (error) {
    console.error("Error displaying dataset:", error);
  }
}
```

### 2. Filter Dataset Data

```javascript
// Filter dataset by specific criteria
async function getFilteredData(datasetId, filters) {
  const queryContext = {
    queries: [
      {
        columns: ["*"], // Get all columns
        filters: filters.map((filter) => ({
          col: filter.column,
          op: filter.operator, // e.g., "==", ">=", "<=", "!="
          val: filter.value,
        })),
        result_type: "results",
      },
    ],
    result_format: "json",
    result_type: "results",
  };

  return await getDatasetData(datasetId, queryContext);
}

// Usage
const filteredRows = await getFilteredData("01JDQKDATASET0000000001", [
  { column: "year", operator: ">=", value: 2020 },
  { column: "governorate", operator: "==", value: "Amman" },
]);
```

### 3. Sort Dataset Data

```javascript
// Get sorted dataset data
async function getSortedData(datasetId, sortColumn, ascending = true) {
  const queryContext = {
    queries: [
      {
        columns: ["*"],
        orderby: [[sortColumn, !ascending]], // true = descending, false = ascending
        result_type: "results",
      },
    ],
    result_format: "json",
    result_type: "results",
  };

  return await getDatasetData(datasetId, queryContext);
}

// Usage: Sort by population descending
const sortedRows = await getSortedData(
  "01JDQKDATASET0000000001",
  "population",
  false
);
```

