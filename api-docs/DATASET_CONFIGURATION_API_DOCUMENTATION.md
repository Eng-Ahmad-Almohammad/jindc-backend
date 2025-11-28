# Dataset Configuration API Documentation

This document describes the dataset configuration endpoint and its validation rules. Use this as a reference for frontend implementation.

## Base URL

All endpoints are under `/api/v1/superset/` (exact base path may vary based on your Django URL configuration).

---

## Dataset Configuration Endpoints

### 1. Create Dataset Configuration

**POST** `/dataset-configurations/`

Creates a new dataset configuration that specifies which columns to use when querying a published dataset. This allows you to create multiple configurations for the same dataset with different column selections.

**Request Body:**

```json
{
  "dataset_id": "01KATFPEBC7YC1WYJK2RN07W24",
  "columns": ["column1", "column2", "column3"]
}
```

**Validation Rules:**

#### Required Fields:

- `dataset_id` (String, ULID format)

  - Must be provided
  - Must reference an existing Dataset
  - The dataset must be published (`is_published=True`)
  - Error if dataset doesn't exist: `{"dataset_id": ["Invalid pk \"...\" - object does not exist."]}`
  - Error if dataset is not published:
    ```json
    {
      "dataset_id": [
        "Dataset must be published (is_published=True) to create a configuration."
      ]
    }
    ```

- `columns` (Array of strings)
  - Must be provided
  - Must be a list/array
  - Cannot be null
  - Each column name must be a string
  - All columns must exist in the dataset's `selected_columns`
  - Error if not a list:
    ```json
    {
      "columns": ["Columns must be a list."]
    }
    ```
  - Error if columns are not in dataset's selected_columns:
    ```json
    {
      "columns": [
        "The following columns are not in the dataset's selected_columns: column1, column2. Available columns: column3, column4, column5"
      ]
    }
    ```

#### Optional Fields:

None - all fields are required.

#### Forbidden Fields:

- `id`: MUST NOT be provided (read-only, auto-generated)
- `created_at`: MUST NOT be provided (read-only)
- `updated_at`: MUST NOT be provided (read-only)
- `url`: MUST NOT be provided (read-only, auto-generated)

#### Business Rules:

1. **Dataset Must Be Published**: The dataset referenced by `dataset_id` must have `is_published=True`. If the dataset exists but is not published, validation will fail.

2. **Columns Must Be Subset**: All columns specified in the `columns` array must be present in the dataset's `selected_columns` array. If the dataset has no `selected_columns` (empty array), then the configuration's `columns` must also be empty.

3. **Multiple Configurations Per Dataset**: You can create multiple configurations for the same dataset, each with different column selections.

**Response (201 Created):**

```json
{
  "id": "01KATFPEBC7YC1WYJK2RN07W25",
  "dataset_id": "01KATFPEBC7YC1WYJK2RN07W24",
  "columns": ["column1", "column2", "column3"],
  "url": "/api/v1/data/01KATFPEBC7YC1WYJK2RN07W25/?limit=100&offset=0",
  "created_at": "2024-01-01T00:00:00Z",
  "updated_at": "2024-01-01T00:00:00Z"
}
```

**Field Descriptions:**

- `id`: String (ULID format, read-only, auto-generated) - Unique identifier for the configuration
- `dataset_id`: String (ULID format, read-only) - ID of the associated dataset
- `columns`: Array of strings (read-only) - List of column names for this configuration
- `url`: String (read-only, auto-generated) - URL endpoint for retrieving data using this configuration
  - Format: `/api/v1/data/{configuration_id}/?limit=100&offset=0`
  - This URL can be used to fetch dataset data filtered by the configuration's columns
- `created_at`: ISO 8601 datetime (read-only) - Timestamp when configuration was created
- `updated_at`: ISO 8601 datetime (read-only) - Timestamp when configuration was last updated

**Error Responses:**

- **400 Bad Request** - Validation errors:

  ```json
  {
    "dataset_id": ["This field is required."]
  }
  ```

  ```json
  {
    "columns": ["This field is required."]
  }
  ```

  ```json
  {
    "dataset_id": ["Invalid pk \"invalid_id\" - object does not exist."]
  }
  ```

  ```json
  {
    "dataset_id": [
      "Dataset must be published (is_published=True) to create a configuration."
    ]
  }
  ```

  ```json
  {
    "columns": ["Columns must be a list."]
  }
  ```

  ```json
  {
    "columns": [
      "The following columns are not in the dataset's selected_columns: invalid_col. Available columns: column1, column2, column3"
    ]
  }
  ```

- **500 Internal Server Error** - Server error (rare, indicates system issue)

---

## Frontend Validation Implementation Guide

### Dataset Configuration Creation Validation Checklist

Before sending a POST request to `/dataset-configurations/`:

- [ ] **dataset_id validation:**

  - [ ] Field is present and not empty
  - [ ] Field is a string (ULID format)
  - [ ] Dataset exists (call GET `/api/v1/superset/datasets/{dataset_id}/` to verify)
  - [ ] Dataset is published (`is_published: true`)
  - [ ] If dataset doesn't exist, show error: "Dataset not found"
  - [ ] If dataset is not published, show error: "Dataset must be published to create a configuration"

- [ ] **columns validation:**

  - [ ] Field is present
  - [ ] Field is an array/list
  - [ ] Array is not null
  - [ ] All array elements are strings
  - [ ] Array is not empty (if dataset has selected_columns)
  - [ ] All columns exist in dataset's `selected_columns`:
    - [ ] Fetch dataset details to get `selected_columns`
    - [ ] Verify each column in request exists in `selected_columns`
    - [ ] If any column is invalid, show which columns are invalid and list available columns

- [ ] **Read-only fields validation:**
  - [ ] `id` MUST NOT be included in request
  - [ ] `created_at` MUST NOT be included in request
  - [ ] `updated_at` MUST NOT be included in request
  - [ ] `url` MUST NOT be included in request

### Example Frontend Validation Code Structure

```javascript
// Dataset configuration validation function
async function validateDatasetConfiguration(data) {
  const errors = {};

  // dataset_id validation
  if (!data.dataset_id || data.dataset_id.trim() === "") {
    errors.dataset_id = ["Dataset ID is required"];
  } else {
    // Verify dataset exists and is published
    try {
      const response = await fetch(
        `/api/v1/superset/datasets/${data.dataset_id}/`
      );
      if (!response.ok) {
        if (response.status === 404) {
          errors.dataset_id = ["Dataset not found"];
        } else {
          errors.dataset_id = ["Failed to verify dataset"];
        }
      } else {
        const dataset = await response.json();
        if (!dataset.is_published) {
          errors.dataset_id = [
            "Dataset must be published (is_published=True) to create a configuration.",
          ];
        } else {
          // Store dataset for columns validation
          data._dataset = dataset;
        }
      }
    } catch (error) {
      errors.dataset_id = ["Failed to verify dataset"];
    }
  }

  // columns validation
  if (!data.columns) {
    errors.columns = ["Columns are required"];
  } else if (!Array.isArray(data.columns)) {
    errors.columns = ["Columns must be a list"];
  } else if (data.columns.length === 0) {
    // Empty array is allowed only if dataset has no selected_columns
    if (data._dataset && data._dataset.selected_columns?.length > 0) {
      errors.columns = ["At least one column must be selected"];
    }
  } else {
    // Validate all columns are strings
    const invalidTypes = data.columns.filter((col) => typeof col !== "string");
    if (invalidTypes.length > 0) {
      errors.columns = ["All column names must be strings"];
    }

    // Validate columns exist in dataset's selected_columns
    if (data._dataset) {
      const selectedColumns = data._dataset.selected_columns || [];
      const invalidColumns = data.columns.filter(
        (col) => !selectedColumns.includes(col)
      );
      if (invalidColumns.length > 0) {
        errors.columns = [
          `The following columns are not in the dataset's selected_columns: ${invalidColumns.join(
            ", "
          )}. Available columns: ${selectedColumns.join(", ")}`,
        ];
      }
    }
  }

  // Ensure read-only fields are not included
  const readOnlyFields = ["id", "created_at", "updated_at", "url"];
  readOnlyFields.forEach((field) => {
    if (field in data) {
      errors[field] = [`${field} is read-only and must not be included`];
    }
  });

  return errors;
}

// Usage example
async function createDatasetConfiguration(formData) {
  // Validate before submission
  const errors = await validateDatasetConfiguration(formData);
  if (Object.keys(errors).length > 0) {
    // Display errors to user
    displayValidationErrors(errors);
    return;
  }

  // Submit to API
  try {
    const response = await fetch("/api/v1/superset/dataset-configurations/", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        dataset_id: formData.dataset_id,
        columns: formData.columns,
      }),
    });

    if (!response.ok) {
      const errorData = await response.json();
      // Handle API validation errors
      displayValidationErrors(errorData);
      return;
    }

    const configuration = await response.json();
    // Success - use configuration.url to fetch data
    console.log("Configuration created:", configuration);
    console.log("Data URL:", configuration.url);
  } catch (error) {
    console.error("Failed to create configuration:", error);
  }
}
```

---

## Using Dataset Configurations

After creating a dataset configuration, you can use the returned `url` field to fetch data:

**GET** `{configuration.url}`

Example: `GET /api/v1/data/01KATFPEBC7YC1WYJK2RN07W25/?limit=100&offset=0`

**Query Parameters:**

- `limit` (optional, default: 1000, max: 1000) - Maximum number of rows to return
- `offset` (optional, default: 0) - Number of rows to skip

**Response:**

Returns data from Superset filtered by the configuration's columns. The response format matches Superset's chart/data API response format.

**Note:** The dataset must be published (`is_published=True`) for the data endpoint to work. If the dataset is not published, the endpoint will return a 400 error.

---

## Common Error Response Format

All validation errors follow this format:

```json
{
  "field_name": ["Error message 1", "Error message 2"]
}
```

For nested validation errors:

```json
{
  "columns": [
    "The following columns are not in the dataset's selected_columns: col1, col2. Available columns: col3, col4, col5"
  ]
}
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Dataset IDs use ULID format (26 characters, alphanumeric)
3. Configuration IDs use ULID format (26 characters, alphanumeric)
4. The `columns` array can be empty only if the dataset's `selected_columns` is also empty
5. Multiple configurations can be created for the same dataset with different column selections
6. The `url` field in the response is a relative path that can be used to fetch data
7. Dataset must be published before creating a configuration
8. Column names are case-sensitive and must match exactly with the dataset's `selected_columns`
