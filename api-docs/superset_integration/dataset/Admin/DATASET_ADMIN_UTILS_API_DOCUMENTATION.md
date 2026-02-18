# Dataset Admin Utils API Documentation

This document describes the admin Dataset utility endpoints (available datasets, dataset columns, and submit-to-workflow) and their validation rules. Use this as a reference for frontend validation implementation.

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

This API uses **JWT (JSON Web Tokens)** for authentication. All endpoints require:

- **Access Token**: Short-lived token (1 hour) used for API requests
- **Access Context**: Must be `EMPLOYEE` context
- **Permissions**:
  - `EMPLOYEE` access context for available datasets endpoint (no specific permission required)
  - `EMPLOYEE` access context for dataset columns endpoint (no specific permission required)
  - `superset_integration.dataset.write_dataset` for submit-to-workflow endpoint

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Dataset Admin Endpoints

### 1. Get Available Datasets

**GET** `/admin/datasets/available/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `EMPLOYEE` access context (no specific permission code required)

List datasets available from Superset that are not yet published locally. This endpoint is used in the dataset creation wizard to show available Superset datasets.

**Query Parameters:**

#### Pagination Parameters:

- `page` (Integer)

  - Page number for pagination
  - Default: `1`
  - Must be non-negative integer (>= 0)
  - If invalid or missing, defaults to 1

- `page_size` (Integer)
  - Number of results per page
  - Default: `10`
  - Must be positive integer (> 0)
  - If invalid or missing, defaults to 10

#### Filter Parameters:

- `search` (String)
  - Search term to filter datasets by table name
  - Optional, can be empty
  - Performs case-insensitive partial match on `table_name`
  - No error codes (optional field)

**Validation Rules:**

#### Query Parameter Validation:

1. **Pagination Validation**:

   - `page`: Must be non-negative integer. Invalid values default to 1
   - `page_size`: Must be positive integer. Invalid values default to 10

2. **Search Validation**:
   - Optional parameter
   - Empty strings are treated as no search
   - Whitespace is trimmed

#### Business Rules:

1. **Superset Filtering**:
   - Returns datasets from Superset that are not yet published locally
   - Excludes datasets that already exist in the local database (by `superset_dataset_id`)
   - Uses Superset API filter: `{"col": "table_name", "opr": "ct", "value": search_term}` (if search is provided)
   - Uses Superset API filter: `{"col": "id", "opr": "neq", "value": published_ids}` (excludes already published datasets)

2. **Use Case**:
   - This endpoint is typically used in the dataset creation wizard
   - Frontend displays available Superset datasets
   - User selects a dataset from the list
   - Frontend uses the dataset `id` when creating the Dataset record

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "page": 1,
    "page_size": 10,
    "total": 25,
    "results": [
      {
        "id": 32,
        "table_name": "population_estimates_per_gov_lat"
      },
      {
        "id": 33,
        "table_name": "economic_indicators"
      }
    ]
  }
}
```

**Field Descriptions:**

- `page`: Integer - Current page number
- `page_size`: Integer - Number of results per page
- `total`: Integer - Total number of available datasets
- `results`: Array - List of dataset objects
  - `id`: Integer - Superset dataset ID
  - `table_name`: String - Dataset table name in Superset

**Error Responses:**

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
        "detail": "Failed to fetch datasets: <error_message>"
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

#### 403 Forbidden - Missing EMPLOYEE context:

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

### 2. Get Dataset Columns

**GET** `/admin/datasets/available/<int:superset_id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `EMPLOYEE` access context (no specific permission code required)

Retrieve column names for a specific Superset dataset. This endpoint is used to get available columns when creating or updating a dataset, so users can select which columns to include.

**Path Parameters:**

- `superset_id` (Integer, required)
  - Superset dataset ID
  - Must be a valid Superset dataset ID that exists in Superset
  - Error codes:
    - `not_found`: Returns 500 if dataset not found in Superset

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "superset_id": 32,
    "columns": [
      "Governarate",
      "Male",
      "Female",
      "Total",
      "   Total  %",
      "Code",
      "Latitude",
      "Longitude"
    ]
  }
}
```

**Field Descriptions:**

- `superset_id`: Integer - Superset dataset ID
- `columns`: Array - List of column names (strings) available in the Superset dataset

**Business Rules:**

1. **Superset Integration**:
   - Fetches dataset details from Superset API
   - Extracts column names from the dataset metadata
   - Returns only column names (not full column metadata)

2. **Use Case**:
   - This endpoint is typically used in the dataset creation/update wizard
   - Frontend displays available columns
   - User selects columns to include in `selected_columns`
   - Frontend validates that selected columns exist in this list

**Error Responses:**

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
        "detail": "Failed to fetch dataset details: <error_message>"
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

#### 403 Forbidden - Missing EMPLOYEE context:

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

### 3. Submit Dataset to Workflow

**POST** `/admin/datasets/<id>/submit-to-workflow/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dataset.write_dataset` with `EMPLOYEE` access context

Submit a dataset to the workflow for review and publication. This endpoint handles both initial submission and resubmission after being returned to the submitter.

**Path Parameters:**

- `id` (String, required)
  - Dataset ID (ULID format)
  - Must be a valid Dataset ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Request Body:**

None (empty body)

**Validation Rules:**

#### Business Rules:

1. **Ownership Requirement**:
   - Only the creator (`created_by`) or superusers can submit a dataset
   - Returns 403 Forbidden if user is not the owner

2. **Initial Submission**:
   - If the dataset has no workflow instance, creates a new workflow instance
   - Sets workflow status to `submitted`
   - Creates `StepExecution` records for all workflow steps
   - Creates `ActionExecution` records for each step

3. **Resubmission**:
   - If the dataset was returned to submitter (workflow status=`draft`), resubmits it
   - Sets workflow status to `submitted`
   - Creates a new `StepExecution` for the initial step
   - Creates `ActionExecution` records

4. **Workflow Status Transitions**:
   - `draft` → `submitted` (resubmission)
   - No workflow instance → `submitted` (initial submission)

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "detail": "Dataset submitted to workflow successfully."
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
        "attr": null,
        "code": "invalid",
        "detail": "Dataset cannot be submitted to workflow: <error_message>"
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

---

## Example Use Cases

### 1. List Available Datasets from Superset

```javascript
fetch("/api/v1/superset/admin/datasets/available/", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Available datasets:", data.data.results);
    console.log("Total:", data.data.total);
    // Display datasets in dropdown/select
    const datasetOptions = data.data.results.map((dataset) => ({
      value: dataset.id,
      label: dataset.table_name,
    }));
  });
```

### 2. Search Available Datasets

```javascript
const searchTerm = "population";
fetch(
  `/api/v1/superset/admin/datasets/available/?search=${searchTerm}&page=1&page_size=20`,
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  }
)
  .then((response) => response.json())
  .then((data) => {
    console.log("Matching datasets:", data.data.results);
  });
```

### 3. Get Dataset Columns

```javascript
const supersetId = 32;
fetch(`/api/v1/superset/admin/datasets/available/${supersetId}/`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Available columns:", data.data.columns);
    // Display columns in multi-select
    const columnOptions = data.data.columns.map((column) => ({
      value: column,
      label: column,
    }));
  });
```

### 4. Submit Dataset to Workflow

```javascript
const datasetId = "01JDQKDATASET0000000001";
fetch(`/api/v1/superset/admin/datasets/${datasetId}/submit-to-workflow/`, {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Dataset submitted:", data.data.detail);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Complete Dataset Creation Flow

```javascript
// Step 1: Fetch available datasets from Superset
const datasetsResponse = await fetch(
  "/api/v1/superset/admin/datasets/available/?page=1&page_size=50",
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  }
);
const datasetsData = await datasetsResponse.json();
const availableDatasets = datasetsData.data.results;

// Step 2: User selects a dataset
const selectedDatasetId = availableDatasets[0].id;

// Step 3: Get columns for the selected dataset
const columnsResponse = await fetch(
  `/api/v1/superset/admin/datasets/available/${selectedDatasetId}/`,
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  }
);
const columnsData = await columnsResponse.json();
const availableColumns = columnsData.data.columns;

// Step 4: User selects columns and creates Dataset
const selectedColumns = availableColumns.slice(0, 3).map((col) => ({
  name: col,
  label: col,
}));

const datasetData = {
  superset_dataset_id: selectedDatasetId.toString(),
  name_en: "Population Estimates",
  name_ar: "تقديرات السكان",
  node: "01JDQKFOLDER00000000001",
  selected_columns: selectedColumns,
};

const createResponse = await fetch("/api/v1/superset/admin/datasets/", {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(datasetData),
});
const createData = await createResponse.json();

if (createData.success) {
  const datasetId = createData.data.id;
  console.log("Dataset created:", datasetId);

  // Step 5: Submit to workflow
  const submitResponse = await fetch(
    `/api/v1/superset/admin/datasets/${datasetId}/submit-to-workflow/`,
    {
      method: "POST",
      headers: {
        Authorization: "Bearer <access_token>",
        "Content-Type": "application/json",
      },
    }
  );
  const submitData = await submitResponse.json();
  if (submitData.success) {
    console.log("Dataset submitted to workflow");
  }
}
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Dataset IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. Superset dataset IDs are integers
4. The endpoints require `EMPLOYEE` access context
5. **Available Datasets Endpoint**:
   - Returns only datasets from Superset that are not yet published locally
   - Excludes datasets that already exist in the local database
   - Uses Superset pagination (page and page_size)
   - Search is case-insensitive and performs partial matching on table name
6. **Dataset Columns Endpoint**:
   - Returns column names for a specific Superset dataset
   - Used to validate `selected_columns` during dataset creation/update
   - Column names are used in `selected_columns` field when creating/updating datasets
7. **Submit to Workflow Endpoint**:
   - Handles both initial submission and resubmission
   - Only the creator or superusers can submit
   - Sets workflow status to `submitted` upon submission
   - Creates workflow instance, step executions, and action executions
8. All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`
9. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
