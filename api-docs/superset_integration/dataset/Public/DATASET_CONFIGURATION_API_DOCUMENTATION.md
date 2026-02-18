# Dataset Configuration API Documentation

This document describes the Dataset Configuration endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/superset/` and `/api/v1/data/` (exact base path may vary based on your Django URL configuration).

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

**These are public endpoints - no authentication required.**

All endpoints use default DRF permissions, meaning they can be accessed without authentication tokens. Dataset configurations allow creating custom views of published datasets with selected columns.

---

## Dataset Configuration Endpoints

### 1. Create Dataset Configuration

**POST** `/dataset-configurations/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Create a new dataset configuration that selects specific columns from a published dataset. Configurations allow creating custom views of datasets with a subset of columns.

**Request Body:**

```json
{
  "dataset_id": "01JDQKDATASET0000000001",
  "columns": [
    "Governarate",
    "gender",
    "population"
  ]
}
```

**Alternative Format (with labels):**

```json
{
  "dataset_id": "01JDQKDATASET0000000001",
  "columns": [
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
  ]
}
```

**Validation Rules:**

#### Required Fields:

- `dataset_id` (String)

  - Must be provided
  - Must be a valid Dataset ID (ULID format)
  - Dataset must exist in the system
  - Dataset must be published (workflow status=`completed`)
  - Error codes:
    - `required`: "This field is required."
    - `does_not_exist`: "Invalid pk \"{id}\" - object does not exist."
    - `invalid`: "Dataset must be published to create a configuration."

- `columns` (Array)
  - Must be provided
  - Array of column names (strings) or column objects
  - Can be empty array (returns all columns)
  - Each column name must exist in the dataset's `selected_columns`
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Columns must be a list." or "Each column object must have a 'name' field (Superset column name)." or "Each column must be either a string or an object with 'name' field." or "The following columns are not in the dataset's selected_columns: {columns}. Available columns: {available_columns}"

#### Column Format:

The `columns` field accepts two formats:

1. **Simple Format** (list of strings):
   ```json
   ["column1", "column2", "column3"]
   ```

2. **Object Format** (list of objects with `name` and optional `label`):
   ```json
   [
     {"name": "column1", "label": "Column 1"},
     {"name": "column2", "label": "Column 2"}
   ]
   ```

   Note: Only the `name` field is stored. The `label` field is ignored (labels come from the dataset's `selected_columns`).

#### Business Rules:

1. **Published Dataset Only**:
   - Only published datasets (workflow status=`completed`) can have configurations
   - Returns 400 Bad Request if dataset is not published

2. **Column Validation**:
   - All column names must exist in the dataset's `selected_columns`
   - Columns that are not in the dataset's `selected_columns` are rejected
   - Error message includes the list of invalid columns and available columns

3. **Configuration Storage**:
   - Configuration stores only column names (strings)
   - Labels are not stored (they come from the dataset's `selected_columns` mapping)
   - Multiple configurations can be created for the same dataset with different column selections

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKCONFIG0000000001",
    "dataset_id": "01JDQKDATASET0000000001",
    "columns": [
      "Governarate",
      "gender",
      "population"
    ],
    "url": "/api/v1/data/01JDQKCONFIG0000000001/?limit=100&offset=0",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the configuration
- `dataset_id`: String (ULID) - ID of the dataset this configuration belongs to
- `columns`: Array - List of column names (strings) selected for this configuration
- `url`: String - URL to retrieve data using this configuration (includes default pagination parameters)
- `created_at`: String - ISO 8601 datetime
- `updated_at`: String - ISO 8601 datetime

**Error Responses:**

#### 400 Bad Request - Validation Error:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "dataset_id",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

#### 400 Bad Request - Dataset Not Published:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "dataset_id",
        "code": "invalid",
        "detail": "Dataset must be published to create a configuration."
      }
    ]
  }
}
```

#### 400 Bad Request - Invalid Columns:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "columns",
        "code": "invalid",
        "detail": "The following columns are not in the dataset's selected_columns: InvalidColumn1, InvalidColumn2. Available columns: Governarate, gender, population"
      }
    ]
  }
}
```

#### 404 Not Found - Dataset does not exist:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": "dataset_id",
        "code": "does_not_exist",
        "detail": "Invalid pk \"01JDQKDATASET0000000001\" - object does not exist."
      }
    ]
  }
}
```

---

### 2. Retrieve Dataset Data via Configuration

**GET** `/data/<config_id>/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Get actual data from a published dataset using a configuration. Returns data from Superset with only the columns specified in the configuration, with column names mapped to admin-defined labels. Supports pagination via query parameters.

**Path Parameters:**

- `config_id` (String, required)
  - Configuration ID (ULID format)
  - Must be a valid DatasetConfiguration ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Query Parameters:**

#### Pagination Parameters:

- `limit` (Integer)

  - Maximum number of rows to return
  - Optional
  - Default: `1000`
  - Maximum: `1000` (values greater than 1000 are capped at 1000)
  - Must be a valid integer if provided
  - No error codes (optional field)

- `offset` (Integer)
  - Number of rows to skip before starting to return results
  - Optional
  - Default: `0`
  - Must be a valid integer if provided
  - No error codes (optional field)

**Validation Rules:**

#### Query Parameter Validation:

1. **Pagination Validation**:
   - `limit`: Optional, defaults to 1000, maximum 1000
   - `offset`: Optional, defaults to 0
   - Must be valid integers if provided

#### Business Rules:

1. **Published Dataset Only**:
   - Only works for configurations of published datasets (workflow status=`completed`)
   - Returns 400 Bad Request if dataset is not published

2. **Column Filtering**:
   - Returns only the columns specified in the configuration
   - Column names are mapped to admin-defined labels (from dataset's `selected_columns`)
   - If no label is defined, uses the column name as the label

3. **Data Format**:
   - Data can be in columnar format (dict with lists) or row format (list of dicts)
   - Column names are mapped to labels in both formats

4. **Superset Integration**:
   - Fetches data from Superset API using the dataset's `superset_dataset_id`
   - Uses configuration's `columns` to determine which columns to fetch
   - Applies pagination if `limit` and `offset` are provided

5. **Response Format**:
   - Returns `count` (total row count) and `data` (the actual data)
   - `count` comes from Superset's rowcount
   - `data` is the mapped dataset data

**Response (200 OK):**

#### Columnar Format Example:

```json
{
  "success": true,
  "data": {
    "count": 150,
    "data": {
      "Governorate": ["Amman", "Irbid", "Zarqa"],
      "Gender": ["Male", "Female", "Male"],
      "Population": [1500000, 800000, 600000]
    }
  }
}
```

#### Row Format Example:

```json
{
  "success": true,
  "data": {
    "count": 150,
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
}
```

**Field Descriptions:**

- `count`: Integer - Total number of rows in the dataset (from Superset rowcount)
- `data`: Object or Array - Dataset data in either format:
  - **Columnar format**: Object with column labels as keys and arrays of values as values
  - **Row format**: Array of objects, where each object represents a row with column labels as keys
- Column names are mapped from Superset column names to admin-defined labels (from dataset's `selected_columns`)
- Only columns specified in the configuration are returned

**Error Responses:**

#### 400 Bad Request - Dataset Not Published:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "invalid",
        "detail": "Dataset is not published."
      }
    ]
  }
}
```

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

#### 404 Not Found - Configuration does not exist:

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

### 1. Create a Dataset Configuration

```javascript
const configData = {
  dataset_id: "01JDQKDATASET0000000001",
  columns: ["Governarate", "gender", "population"],
};

fetch("/api/v1/superset/dataset-configurations/", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
  },
  body: JSON.stringify(configData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Configuration created:", data.data);
      console.log("Data URL:", data.data.url);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Create Configuration with Object Format

```javascript
const configData = {
  dataset_id: "01JDQKDATASET0000000001",
  columns: [
    { name: "Governarate", label: "Governorate" },
    { name: "gender", label: "Gender" },
    { name: "population", label: "Population" },
  ],
};

fetch("/api/v1/superset/dataset-configurations/", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
  },
  body: JSON.stringify(configData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Configuration created:", data.data);
    }
  });
```

### 3. Retrieve Dataset Data via Configuration

```javascript
const configId = "01JDQKCONFIG0000000001";
fetch(`/api/v1/data/${configId}/`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Total rows:", data.data.count);
      console.log("Data:", data.data.data);
      // Handle both columnar and row formats
      if (Array.isArray(data.data.data)) {
        // Row format
        console.log("Row format:", data.data.data);
      } else {
        // Columnar format
        console.log("Columnar format:", data.data.data);
      }
    }
  });
```

### 4. Retrieve Dataset Data with Pagination

```javascript
const configId = "01JDQKCONFIG0000000001";
const limit = 100;
const offset = 0;

fetch(`/api/v1/data/${configId}/?limit=${limit}&offset=${offset}`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Total rows:", data.data.count);
      console.log("Current page data:", data.data.data);
    }
  });
```

### 5. Complete Configuration Flow

```javascript
async function createAndUseConfiguration(datasetId, selectedColumns) {
  try {
    // Step 1: Create configuration
    const createResponse = await fetch(
      "/api/v1/superset/dataset-configurations/",
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          dataset_id: datasetId,
          columns: selectedColumns,
        }),
      }
    );
    const createData = await createResponse.json();

    if (!createData.success) {
      console.error("Failed to create configuration:", createData.error);
      return;
    }

    const configId = createData.data.id;
    console.log("Configuration created:", configId);

    // Step 2: Retrieve data using configuration
    const dataResponse = await fetch(
      `/api/v1/data/${configId}/?limit=100&offset=0`
    );
    const dataResult = await dataResponse.json();

    if (dataResult.success) {
      console.log("Total rows:", dataResult.data.count);
      console.log("Data:", dataResult.data.data);
      return dataResult.data;
    } else {
      console.error("Failed to fetch data:", dataResult.error);
    }
  } catch (error) {
    console.error("Error:", error);
  }
}

// Usage
createAndUseConfiguration("01JDQKDATASET0000000001", [
  "Governarate",
  "gender",
  "population",
]);
```

### 6. Paginated Data Fetching

```javascript
async function fetchAllConfigurationData(configId, pageSize = 1000) {
  let allData = [];
  let offset = 0;
  let hasMore = true;

  while (hasMore) {
    const response = await fetch(
      `/api/v1/data/${configId}/?limit=${pageSize}&offset=${offset}`
    );
    const result = await response.json();

    if (!result.success) {
      console.error("Failed to fetch data");
      break;
    }

    const data = result.data.data;
    const count = result.data.count;

    if (Array.isArray(data)) {
      // Row format
      allData = allData.concat(data);
      hasMore = data.length === pageSize && offset + pageSize < count;
    } else {
      // Columnar format - convert to rows for accumulation
      const firstColumn = Object.keys(data)[0];
      if (firstColumn && data[firstColumn].length > 0) {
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
        hasMore = rowCount === pageSize && offset + pageSize < count;
      } else {
        hasMore = false;
      }
    }

    offset += pageSize;
  }

  return allData;
}

// Usage
fetchAllConfigurationData("01JDQKCONFIG0000000001").then((allData) => {
  console.log("All data:", allData);
});
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Configuration IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. **Public Access**: All endpoints are public and do not require authentication
4. **Published Dataset Only**: Only published datasets (workflow status=`completed`) can have configurations
5. **Column Selection**: Configurations allow selecting a subset of columns from a dataset's `selected_columns`
6. **Column Validation**: All columns in a configuration must exist in the dataset's `selected_columns`
7. **Column Mapping**: Column names are mapped to admin-defined labels (from dataset's `selected_columns`) when retrieving data
8. **Data Format**: Dataset data can be in columnar format (dict with lists) or row format (list of dicts). The system handles both formats
9. **Pagination**: The retrieve endpoint supports `limit` and `offset` parameters. Maximum `limit` is 1000
10. **Multiple Configurations**: Multiple configurations can be created for the same dataset with different column selections
11. **URL Generation**: The create endpoint returns a `url` field with the endpoint URL for retrieving data using the configuration
12. **Superset Integration**: Data is fetched from Superset API using the dataset's `superset_dataset_id` and configuration's `columns`
13. Response format includes `count` (total rows) and `data` (the actual data)
14. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
15. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
