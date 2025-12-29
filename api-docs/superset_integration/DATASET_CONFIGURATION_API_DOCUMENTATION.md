# Dataset Configuration API Documentation

This document describes all dataset configuration-related endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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

## Dataset Configuration Endpoints Overview

The Dataset Configuration API provides endpoints for:

- Creating dataset configurations with custom column selections
- Fetching dataset data using configurations with automatic column label mapping

---

## Dataset Configuration Endpoints

### 1. Create Dataset Configuration

**POST** `/dataset-configurations/`

**Authentication:** Not required (public endpoint)

Creates a configuration for a dataset with custom column selection. Configurations allow you to create different views of the same dataset with different column subsets.

#### Request Body (JSON)

The `columns` field accepts two formats:

**Format 1: Array of objects (recommended, consistent with `selected_columns`):**

```json
{
  "dataset_id": "01J0DATASET123456789",
  "columns": [
    {
      "name": "country",
      "label": "Country Name"
    },
    {
      "name": "year",
      "label": "Year"
    },
    {
      "name": "value",
      "label": "Employment Value"
    }
  ]
}
```

**Format 2: Array of strings (simpler, backward compatible):**

```json
{
  "dataset_id": "01J0DATASET123456789",
  "columns": ["country", "year", "value"]
}
```

**Note:** When using Format 1, only the `name` values are stored. The `label` field is ignored (labels come from the dataset's `selected_columns`).

#### Field Reference

| Field        | Type   | Required | Description                                                                                                                                       |
| ------------ | ------ | -------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| `dataset_id` | string | Yes      | Local dataset ULID to create configuration for.                                                                                                   |
| `columns`    | array  | Yes      | List of column mappings. Can be objects with `name` (and optionally `label`) or simple strings. Must be a subset of dataset's `selected_columns`. |

#### Validation Rules

##### Required Fields:

- `dataset_id` (String)

  - Must be provided
  - Must be a valid ULID
  - Must reference an existing dataset
  - Dataset must be published (`is_published=True`)
  - Error codes:
    - `required`: "This field is required."
    - `does_not_exist`: "Invalid pk \"<id>\" - object does not exist."
    - `invalid`: "Dataset must be published (is_published=True) to create a configuration."

- `columns` (Array)
  - Must be provided
  - Must be an array
  - Can be either:
    - Array of objects: `[{"name": "col1", "label": "Label1"}, ...]` - Only `name` is used
    - Array of strings: `["col1", "col2", ...]`
  - All column names (from `name` field or direct strings) must exist in the dataset's `selected_columns` (by `name` field)
  - Can be empty only if dataset has no `selected_columns`
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Columns must be a list."
    - `invalid`: "Each column must be either a string or an object with 'name' field."
    - `invalid`: "Each column object must have a 'name' field (Superset column name)."
    - `invalid`: "The following columns are not in the dataset's selected_columns: <columns>. Available columns: <available>"

#### Business Rules:

1. **Dataset Must Be Published**: Only published datasets can have configurations
2. **Column Subset**: All columns in the configuration must be present in the dataset's `selected_columns` (checked by column `name`)
3. **Empty Columns**: Empty array is allowed only if the dataset has no `selected_columns`
4. **Multiple Configurations**: You can create multiple configurations for the same dataset with different column selections
5. **Column Format**: When using object format, only the `name` field is stored; `label` is ignored (labels come from dataset's `selected_columns`)

#### Response (201 Created)

```json
{
  "success": true,
  "data": {
    "id": "01J0CONFIG123456789",
    "dataset_id": "01J0DATASET123456789",
    "columns": ["country", "year", "value"],
    "url": "/api/v1/data/01J0CONFIG123456789/?limit=100&offset=0",
    "created_at": "2025-11-10T12:00:00.000Z",
    "updated_at": "2025-11-10T12:00:00.000Z"
  }
}
```

#### Field Descriptions

- `id`: String (ULID) - Configuration identifier
- `dataset_id`: String (ULID) - Associated dataset identifier
- `columns`: Array of strings - List of column names from the dataset's `selected_columns` (the `name` field values). Stored as strings regardless of input format.
- `url`: String - URL endpoint for retrieving data using this configuration (format: `/api/v1/data/<config_id>/?limit=100&offset=0`)
- `created_at`: String (ISO 8601) - Creation timestamp
- `updated_at`: String (ISO 8601) - Last update timestamp

#### Error Responses

- **400 Bad Request** - Validation errors:

  ```json
  {
    "success": false,
    "error": {
      "type": "validation_error",
      "errors": [
        {
          "attr": "dataset_id",
          "code": "invalid",
          "detail": "Dataset must be published (is_published=True) to create a configuration."
        }
      ]
    }
  }
  ```

  ```json
  {
    "success": false,
    "error": {
      "type": "validation_error",
      "errors": [
        {
          "attr": "columns",
          "code": "invalid",
          "detail": "Each column must be either a string or an object with 'name' field."
        }
      ]
    }
  }
  ```

  ```json
  {
    "success": false,
    "error": {
      "type": "validation_error",
      "errors": [
        {
          "attr": "columns",
          "code": "invalid",
          "detail": "Each column object must have a 'name' field (Superset column name)."
        }
      ]
    }
  }
  ```

  ```json
  {
    "success": false,
    "error": {
      "type": "validation_error",
      "errors": [
        {
          "attr": "columns",
          "code": "invalid",
          "detail": "The following columns are not in the dataset's selected_columns: invalid_col. Available columns: country, year, value, sector"
        }
      ]
    }
  }
  ```

---

### 2. Get Dataset Data via Configuration

**GET** `/api/v1/data/<config_id>/`

**Authentication:** Not required (public endpoint)

Returns the actual data from a published dataset using a specific configuration. Column names are automatically mapped to admin-defined labels, and only the columns specified in the configuration are returned.

#### Path Parameters

| Param       | Type   | Required | Description                 |
| ----------- | ------ | -------- | --------------------------- |
| `config_id` | string | Yes      | Dataset configuration ULID. |

#### Query Parameters

| Param    | Type | Required | Default | Description                                  |
| -------- | ---- | -------- | ------- | -------------------------------------------- |
| `limit`  | int  | No       | 1000    | Maximum number of rows to return (max 1000). |
| `offset` | int  | No       | 0       | Number of rows to skip (for pagination).     |

Examples:

- `GET /api/v1/data/01J0CONFIG123456789/`
- `GET /api/v1/data/01J0CONFIG123456789/?limit=100&offset=0`

#### Response (200 OK)

The response format depends on Superset's data format. It can be either:

**Columnar Format (dict with arrays):**

```json
{
  "success": true,
  "data": {
    "Country Name": ["USA", "UK", "France"],
    "Year": [2020, 2021, 2022],
    "Employment Value": [330, 340, 350]
  }
}
```

**Row Format (array of objects):**

```json
{
  "success": true,
  "data": [
    {
      "Country Name": "USA",
      "Year": 2020,
      "Employment Value": 330
    },
    {
      "Country Name": "UK",
      "Year": 2021,
      "Employment Value": 340
    }
  ]
}
```

**Note:**

- Only columns specified in the configuration are returned
- Column names from Superset are automatically replaced with the admin-defined labels from the dataset's `selected_columns`
- The response uses the same format as the regular dataset data endpoint

#### Business Rules:

1. **Configuration Must Exist**: The configuration ID must reference a valid configuration
2. **Dataset Must Be Published**: The associated dataset must be published (`is_published=True`)
3. **Column Filtering**: Only columns specified in the configuration are included in the query
4. **Column Mapping**: Column names are automatically mapped to labels using the dataset's `selected_columns` configuration
5. **Limit Cap**: Maximum limit is 1000 rows

#### Error Responses

- **400 Bad Request** - Dataset not published:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": null,
          "code": "invalid",
          "detail": "Dataset is not published (is_published=False)"
        }
      ]
    }
  }
  ```

- **400 Bad Request** - Invalid Superset dataset ID:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": null,
          "code": "invalid",
          "detail": "Invalid Superset dataset ID: <error>"
        }
      ]
    }
  }
  ```

- **404 Not Found** - Configuration does not exist:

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

- **500 Internal Server Error** - Failed to fetch data from Superset:

  ```json
  {
    "success": false,
    "error": {
      "type": "server_error",
      "errors": [
        {
          "attr": null,
          "code": "server_error",
          "detail": "Failed to fetch dataset data: <exception message>"
        }
      ]
    }
  }
  ```

---

## Frontend Validation Implementation Guide

### Dataset Configuration Creation Validation Checklist

Before sending a POST request to `/dataset-configurations/`:

- [ ] **dataset_id validation:**

  - [ ] Field is present and not empty
  - [ ] Field is a valid ULID format
  - [ ] Dataset exists and is published

- [ ] **columns validation:**
  - [ ] Field is present
  - [ ] Field is an array
  - [ ] Each item is either:
    - A string (column name)
    - An object with `name` field (and optionally `label`)
  - [ ] If object format, each object has a `name` field (string, not empty)
  - [ ] All column names exist in dataset's `selected_columns` (by `name` field from the objects)
  - [ ] Array can be empty only if dataset has no `selected_columns`
  - [ ] Each column name must match the `name` field from one of the dataset's `selected_columns` objects

---

## Common Error Response Format

All validation errors follow the DRF Standardized Errors format wrapped by middleware:

```json
{
  "success": false,
  "error": {
    "type": "validation_error" | "client_error" | "server_error",
    "errors": [
      {
        "attr": "field_name",
        "code": "error_code",
        "detail": "Error message",
        "type": "validation_error"
      }
    ]
  }
}
```

For multiple field errors:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "dataset_id",
        "code": "required",
        "detail": "This field is required.",
        "type": "validation_error"
      },
      {
        "attr": "columns",
        "code": "required",
        "detail": "This field is required.",
        "type": "validation_error"
      }
    ]
  }
}
```

### Common Error Codes

#### Validation Errors:

- `required`: "This field is required."
- `invalid`: "Invalid value."
- `does_not_exist`: "Invalid pk \"<id>\" - object does not exist."

#### Client Errors:

- `not_found`: "Not found."

#### Server Errors:

- `server_error`: "Failed to fetch dataset data: <exception message>"

---

## Integration Notes

1. **Column Format Flexibility**: The `columns` field accepts two formats:

   - **Object format**: `[{"name": "col1", "label": "Label1"}, ...]` - Only `name` is stored
   - **String format**: `["col1", "col2", ...]` - Simpler, backward compatible

2. **Column Storage**: Regardless of input format, only column names (strings) are stored in the database

3. **Column Label Mapping**: When fetching data via configuration, column names are automatically mapped to labels using the dataset's `selected_columns` configuration

4. **Configuration URL**: The `url` field in the response provides a ready-to-use endpoint for fetching data

5. **Multiple Configurations**: You can create multiple configurations for the same dataset with different column selections

6. **Dataset Requirement**: The dataset must be published (`is_published=True`) before creating a configuration

7. **Column Validation**: All columns in a configuration must exist in the dataset's `selected_columns` (checked by the `name` field)

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Configuration IDs are ULIDs (not integers)
3. Dataset IDs are ULIDs (not integers)
4. Column names from Superset are automatically mapped to admin-defined labels in data responses
5. Only published datasets can have configurations
6. All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`
7. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
8. The `columns` field accepts both object and string formats for flexibility, but only stores column names (strings)
