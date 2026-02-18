# Dataset Public API Documentation

This document describes the public Dataset endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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

## Authentication Overview

**This is a public endpoint - no authentication required.**

All endpoints use `AllowAny` permission, meaning they can be accessed without authentication tokens. Only published datasets linked to folders (ContentNodes) are returned. Datasets shared with specific users are excluded from public endpoints.

---

## Dataset Public Endpoints

### 1. List Datasets

**GET** `/datasets/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

List all published datasets. Returns only the latest published versions of datasets that are linked to folders (not user-shared).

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

- `node` (String)

  - Filter datasets by folder ContentNode ID
  - Optional
  - Must be a valid ContentNode ID with type `"folder"`
  - Returns datasets linked to the specified folder
  - No error codes (optional field)

- `user` (String)
  - Filter datasets by creator user ID
  - Optional
  - Must be a valid user ID
  - Returns datasets created by the specified user
  - No error codes (optional field)

**Validation Rules:**

#### Query Parameter Validation:

1. **Pagination Validation**:

   - `limit`: Must be positive integer. Invalid values default to 20
   - `offset`: Must be non-negative integer. Invalid values default to 0

2. **Filter Validation**:
   - `node`: Must be a valid ContentNode ID with type `"folder"` (if provided)
   - `user`: Must be a valid user ID (if provided)

#### Business Rules:

1. **Published Datasets Only**:

   - Only returns datasets that are published (workflow status=`completed`)
   - Uses `get_latest_published_versions` to filter for latest published versions
   - Excludes archived versions

2. **Node-Linked Only**:

   - Only returns datasets that are linked to a folder (ContentNode)
   - Excludes datasets where `node` is null (user-shared datasets)
   - Public datasets are accessible to everyone

3. **Folder Filtering**:
   - `node`: Filters datasets by the folder ContentNode they are linked to
   - Only returns datasets where `node` matches the specified folder ID

4. **User Filtering**:
   - `user`: Filters datasets by the creator (`created_by`)
   - Useful for finding datasets created by a specific user

5. **Pagination**:
   - Uses limit/offset pagination
   - Response includes `count`, `next`, `previous`, and `results`

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 25,
    "next": "http://example.com/api/v1/superset/datasets/?limit=20&offset=20",
    "previous": null,
    "results": [
      {
        "id": "01JDQKDATASET0000000001",
        "superset_dataset_id": "32",
        "name_en": "Population Estimates",
        "name_ar": "تقديرات السكان",
        "node": "01JDQKFOLDER00000000001",
        "node_hierarchy": {
          "id": "01JDQKFOLDER00000000001",
          "type": "folder",
          "title_en": "Demographics Data",
          "title_ar": "بيانات التركيبة السكانية",
          "parent": {
            "id": "01JDQKSECTION0000000001",
            "type": "section",
            "title_en": "Demographics",
            "title_ar": "التركيبة السكانية",
            "parent": {
              "id": "01JDQKTOPIC00000000001",
              "type": "topic",
              "title_en": "Population",
              "title_ar": "السكان",
              "parent": null
            }
          }
        },
        "selected_columns": [
          {
            "name": "Governarate",
            "label": "Governorate"
          },
          {
            "name": "gender",
            "label": "Gender"
          },
          {
            "name": "population",
            "label": "Population"
          }
        ],
        "status": "completed",
        "created_by": {
          "id": "user123",
          "username": "john.doe",
          "first_name": "John",
          "last_name": "Doe"
        },
        "shared_with_users": [],
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      }
    ]
  }
}
```

**Field Descriptions:**

- `count`: Integer - Total number of datasets matching the filters
- `next`: String (nullable) - URL to the next page of results, or `null` if no next page
- `previous`: String (nullable) - URL to the previous page of results, or `null` if no previous page
- `results`: Array - List of dataset objects
  - `id`: String (ULID) - Unique identifier for the dataset
  - `superset_dataset_id`: String - ID of the Superset dataset
  - `name_en`: String - Dataset name in English
  - `name_ar`: String - Dataset name in Arabic
  - `node`: String (nullable) - ID of the folder ContentNode this dataset is linked to (always present for public datasets)
  - `node_hierarchy`: Object (nullable) - Nested hierarchy of the folder (folder -> section -> topic)
    - `id`: String - ContentNode ID
    - `type`: String - ContentNode type (`"folder"`, `"section"`, or `"topic"`)
    - `title_en`: String - ContentNode name in English
    - `title_ar`: String - ContentNode name in Arabic
    - `parent`: Object (nullable) - Parent ContentNode (recursive structure)
  - `selected_columns`: Array - List of column mappings with `name` (Superset column) and `label` (admin alias)
    - `name`: String - Superset column name
    - `label`: String - Admin-defined display label
  - `status`: String - Dataset workflow status (always `"completed"` for published datasets)
  - `created_by`: Object (nullable) - User who created the dataset
    - `id`: String - User ID
    - `username`: String - Username
    - `first_name`: String - First name
    - `last_name`: String - Last name
  - `shared_with_users`: Array - Always empty array for public datasets (user-shared datasets are excluded)
  - `created_at`: String - ISO 8601 datetime
  - `updated_at`: String - ISO 8601 datetime

**Error Responses:**

#### 401 Unauthorized - Not applicable (public endpoint):

This endpoint does not require authentication, so 401 errors should not occur.

#### 500 Internal Server Error - Server error:

```json
{
  "success": false,
  "error": {
    "type": "server_error",
    "errors": [
      {
        "attr": null,
        "code": "server_error",
        "detail": "An error occurred while processing the request."
      }
    ]
  }
}
```

---

### 2. Retrieve Dataset

**GET** `/datasets/<id>/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Retrieve a specific published dataset by its ID. Returns only published datasets linked to folders.

**Path Parameters:**

- `id` (String, required)
  - Dataset ID (ULID format)
  - Must be a valid Dataset ID that exists in the system and is published
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKDATASET0000000001",
    "node": "01JDQKFOLDER00000000001",
    "node_hierarchy": {
      "id": "01JDQKFOLDER00000000001",
      "type": "folder",
      "title_en": "Demographics Data",
      "title_ar": "بيانات التركيبة السكانية",
      "parent": {
        "id": "01JDQKSECTION0000000001",
        "type": "section",
        "title_en": "Demographics",
        "title_ar": "التركيبة السكانية",
        "parent": {
          "id": "01JDQKTOPIC00000000001",
          "type": "topic",
          "title_en": "Population",
          "title_ar": "السكان",
          "parent": null
        }
      }
    },
    "superset_dataset_id": "32",
    "name_en": "Population Estimates",
    "name_ar": "تقديرات السكان",
    "selected_columns": [
      {
        "name": "Governarate",
        "label": "Governorate"
      },
      {
        "name": "gender",
        "label": "Gender"
      },
      {
        "name": "population",
        "label": "Population"
      }
    ],
    "status": "completed",
    "created_by": {
      "id": "user123",
      "username": "john.doe",
      "first_name": "John",
      "last_name": "Doe"
    },
    "shared_with_users": [],
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Field Descriptions:**

Same as the list endpoint. See [List Datasets](#1-list-datasets) for details.

**Error Responses:**

#### 404 Not Found - Dataset does not exist or is not published:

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

This error occurs when:
- The dataset ID does not exist
- The dataset is not published (workflow status is not `completed`)
- The dataset is not linked to a folder (`node` is null, user-shared datasets are excluded)

---

### 3. Get Dataset Data

**GET** `/datasets/<dataset_id>/data/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Get actual data from a published dataset. Returns data from Superset with column names mapped to admin-defined labels. Supports pagination via query parameters.

**Path Parameters:**

- `dataset_id` (String, required)
  - Dataset ID (ULID format)
  - Must be a valid Dataset ID that exists in the system and is published
  - Error codes:
    - `not_found`: "Not found." (404)

**Query Parameters:**

#### Pagination Parameters:

- `limit` (Integer)

  - Maximum number of rows to return
  - Optional
  - Must be a valid integer if provided
  - If provided, must be used together with `offset`
  - No error codes (optional field)

- `offset` (Integer)
  - Number of rows to skip before starting to return results
  - Optional
  - Must be a valid integer if provided
  - If provided, must be used together with `limit`
  - No error codes (optional field)

**Validation Rules:**

#### Query Parameter Validation:

1. **Pagination Validation**:
   - `limit` and `offset` are optional
   - If one is provided, both should be provided for proper pagination
   - Must be valid integers if provided

#### Business Rules:

1. **Published Dataset Only**:
   - Only works for published datasets (workflow status=`completed`)
   - Uses `get_latest_published_versions` to ensure latest published version

2. **Node-Linked Only**:
   - Only works for datasets linked to a folder (ContentNode)
   - User-shared datasets are excluded

3. **Column Mapping**:
   - Returns data with column names mapped to admin-defined labels
   - Uses `selected_columns` field to map Superset column names to labels
   - If no label is defined, uses the column name as the label

4. **Data Format**:
   - Data can be in columnar format (dict with lists) or row format (list of dicts)
   - Column names are mapped to labels in both formats

5. **Superset Integration**:
   - Fetches data from Superset API using the dataset's `superset_dataset_id`
   - Uses `selected_columns` to determine which columns to fetch
   - Applies pagination if `limit` and `offset` are provided

**Response (200 OK):**

#### Columnar Format Example:

```json
{
  "success": true,
  "data": {
    "Governorate": ["Amman", "Irbid", "Zarqa"],
    "Gender": ["Male", "Female", "Male"],
    "Population": [1500000, 800000, 600000]
  }
}
```

#### Row Format Example:

```json
{
  "success": true,
  "data": [
    {
      "Governorate": "Amman",
      "Gender": "Male",
      "Population": 1500000
    },
    {
      "Governorate": "Irbid",
      "Gender": "Female",
      "Population": 800000
    },
    {
      "Governorate": "Zarqa",
      "Gender": "Male",
      "Population": 600000
    }
  ]
}
```

**Field Descriptions:**

- Data format depends on Superset response format:
  - **Columnar format**: Object with column labels as keys and arrays of values as values
  - **Row format**: Array of objects, where each object represents a row with column labels as keys
- Column names are mapped from Superset column names to admin-defined labels (from `selected_columns`)
- If no label is defined for a column, the column name is used as the label

**Error Responses:**

#### 400 Bad Request - Invalid Superset Dataset ID:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "invalid",
        "detail": "Invalid Superset dataset ID: <error_message>"
      }
    ]
  }
}
```

#### 404 Not Found - Dataset does not exist or is not published:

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
        "detail": "Failed to fetch dataset data: <error_message>"
      }
    ]
  }
}
```

---

## Example Use Cases

### 1. List All Published Datasets

```javascript
fetch("/api/v1/superset/datasets/", {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Datasets:", data.data.results);
    console.log("Total:", data.data.count);
  });
```

### 2. List Datasets with Pagination

```javascript
fetch("/api/v1/superset/datasets/?limit=10&offset=0", {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Datasets:", data.data.results);
    console.log("Next page:", data.data.next);
  });
```

### 3. Filter Datasets by Folder

```javascript
const folderId = "01JDQKFOLDER00000000001";
fetch(`/api/v1/superset/datasets/?node=${folderId}`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Folder datasets:", data.data.results);
  });
```

### 4. Filter Datasets by Creator

```javascript
const userId = "user123";
fetch(`/api/v1/superset/datasets/?user=${userId}`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    console.log("User datasets:", data.data.results);
  });
```

### 5. Retrieve a Specific Dataset

```javascript
const datasetId = "01JDQKDATASET0000000001";
fetch(`/api/v1/superset/datasets/${datasetId}/`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Dataset:", data.data);
  });
```

### 6. Get Dataset Data

```javascript
const datasetId = "01JDQKDATASET0000000001";
fetch(`/api/v1/superset/datasets/${datasetId}/data/`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Dataset data:", data.data);
    // Data format can be columnar or row-based
    if (Array.isArray(data.data)) {
      // Row format
      console.log("Row format:", data.data);
    } else {
      // Columnar format
      console.log("Columnar format:", data.data);
    }
  });
```

### 7. Get Dataset Data with Pagination

```javascript
const datasetId = "01JDQKDATASET0000000001";
const limit = 100;
const offset = 0;

fetch(
  `/api/v1/superset/datasets/${datasetId}/data/?limit=${limit}&offset=${offset}`,
  {
    method: "GET",
  }
)
  .then((response) => response.json())
  .then((data) => {
    console.log("Dataset data (paginated):", data.data);
  });
```

### 8. Complete Dataset Data Display Flow

```javascript
async function displayDatasetData(datasetId) {
  try {
    // Step 1: Get dataset details
    const datasetResponse = await fetch(
      `/api/v1/superset/datasets/${datasetId}/`
    );
    const datasetData = await datasetResponse.json();

    if (!datasetData.success) {
      console.error("Dataset not found");
      return;
    }

    const dataset = datasetData.data;
    console.log("Dataset:", dataset.name_en);

    // Step 2: Get dataset data
    const dataResponse = await fetch(
      `/api/v1/superset/datasets/${datasetId}/data/`
    );
    const dataResult = await dataResponse.json();

    if (!dataResult.success) {
      console.error("Failed to fetch data");
      return;
    }

    const data = dataResult.data;

    // Step 3: Display data (handle both formats)
    if (Array.isArray(data)) {
      // Row format: display as table
      console.log("Displaying as table:", data);
      // Render table with rows
    } else {
      // Columnar format: convert to rows or display as columns
      console.log("Displaying columnar data:", data);
      // Convert to rows or display as columns
    }
  } catch (error) {
    console.error("Error displaying dataset:", error);
  }
}

// Usage
displayDatasetData("01JDQKDATASET0000000001");
```

### 9. Paginated Dataset Data Fetching

```javascript
async function fetchAllDatasetData(datasetId, pageSize = 1000) {
  let allData = [];
  let offset = 0;
  let hasMore = true;

  while (hasMore) {
    const response = await fetch(
      `/api/v1/superset/datasets/${datasetId}/data/?limit=${pageSize}&offset=${offset}`
    );
    const result = await response.json();

    if (!result.success) {
      console.error("Failed to fetch data");
      break;
    }

    const data = result.data;
    if (Array.isArray(data)) {
      // Row format
      allData = allData.concat(data);
      hasMore = data.length === pageSize;
    } else {
      // Columnar format - check if we have data
      const firstColumn = Object.keys(data)[0];
      if (firstColumn && data[firstColumn].length > 0) {
        // Convert columnar to rows for accumulation
        const rowCount = data[firstColumn].length;
        const rows = [];
        for (let i = 0; i < rowCount; i++) {
          const row = {};
          Object.keys(data).forEach((col) => {
            row[col] = data[col][i];
          });
          rows.push(row);
        }
        allData = allData.concat(rows);
        hasMore = rowCount === pageSize;
      } else {
        hasMore = false;
      }
    }

    offset += pageSize;
  }

  return allData;
}

// Usage
fetchAllDatasetData("01JDQKDATASET0000000001").then((allData) => {
  console.log("All dataset data:", allData);
});
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Dataset IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. **Public Access**: All endpoints are public and do not require authentication
4. **Published Only**: Only published datasets (workflow status=`completed`) are returned
5. **Node-Linked Only**: Only datasets linked to a folder (ContentNode) are returned. User-shared datasets are excluded from public endpoints
6. **Latest Versions**: Only the latest published versions are returned (archived versions are excluded)
7. **Folder Placement**: Datasets are linked to folders (ContentNode with type=`"folder"`)
8. **Column Mapping**: The data endpoint returns column names mapped to admin-defined labels (from `selected_columns` field)
9. **Data Format**: Dataset data can be in columnar format (dict with lists) or row format (list of dicts). The system handles both formats
10. **Pagination**: The data endpoint supports optional `limit` and `offset` parameters for pagination
11. **Superset Integration**: The data endpoint fetches data from Superset API using the dataset's `superset_dataset_id` and `selected_columns`
12. Response format uses limit/offset pagination for list endpoint
13. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
14. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
