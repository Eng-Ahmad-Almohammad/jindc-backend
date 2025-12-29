# Dataset API Documentation

This document describes all dataset-related endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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

## Dataset Endpoints Overview

The Dataset API provides endpoints for:

- Listing available datasets from Superset
- Publishing datasets locally
- Managing published datasets (list, retrieve, update, delete)
- Fetching dataset data with column label mapping
- Managing dataset configurations

---

## Available Datasets Endpoints

### 1. List Available Datasets

**GET** `/datasets/available/`

**Authentication:** Not required (public endpoint)

Returns a paginated list of datasets available in Superset that are not yet published locally.

#### Query Parameters

| Param       | Type   | Required | Default | Description                          |
| ----------- | ------ | -------- | ------- | ------------------------------------ |
| `page`      | int    | No       | 1       | Page number (1-indexed).             |
| `page_size` | int    | No       | 10      | Number of items per page.            |
| `search`    | string | No       | —       | Search term to filter by table name. |

Examples:

- `GET /datasets/available/`
- `GET /datasets/available/?page=2&page_size=20`
- `GET /datasets/available/?search=employment`

#### Response (200 OK)

```json
{
  "success": true,
  "data": {
    "page": 1,
    "page_size": 10,
    "total": 45,
    "results": [
      {
        "id": 123,
        "table_name": "employment_by_sector"
      },
      {
        "id": 124,
        "table_name": "population_stats"
      }
    ]
  }
}
```

#### Field Descriptions

- `page`: Integer - Current page number
- `page_size`: Integer - Number of items per page
- `total`: Integer - Total number of available datasets
- `results`: Array - List of available datasets
  - `id`: Integer - Superset dataset ID
  - `table_name`: String - Dataset table name in Superset

#### Error Responses

- **500 Internal Server Error** - Superset connection failure:

  ```json
  {
    "success": false,
    "error": {
      "type": "server_error",
      "errors": [
        {
          "attr": null,
          "code": "server_error",
          "detail": "Failed to fetch datasets: <exception message>"
        }
      ]
    }
  }
  ```

---

### 2. Get Dataset Columns

**GET** `/datasets/available/<superset_id>/`

**Authentication:** Not required (public endpoint)

Returns the column names for a specific Superset dataset. Useful for selecting columns when publishing a dataset.

#### Path Parameters

| Param         | Type | Required | Description          |
| ------------- | ---- | -------- | -------------------- |
| `superset_id` | int  | Yes      | Superset dataset ID. |

Example:

- `GET /datasets/available/123/`

#### Response (200 OK)

```json
{
  "success": true,
  "data": {
    "superset_id": 123,
    "columns": ["country", "year", "value", "sector", "source"]
  }
}
```

#### Field Descriptions

- `superset_id`: Integer - Superset dataset ID
- `columns`: Array of strings - List of column names available in the dataset

#### Error Responses

- **500 Internal Server Error** - Failed to fetch dataset details:

  ```json
  {
    "success": false,
    "error": {
      "type": "server_error",
      "errors": [
        {
          "attr": null,
          "code": "server_error",
          "detail": "Failed to fetch dataset details: <exception message>"
        }
      ]
    }
  }
  ```

---

## Dataset Management Endpoints

### 3. List Published Datasets

**GET** `/datasets/`

**Authentication:** Not required (public endpoint)

Returns a paginated list of locally published datasets.

#### Query Parameters

| Param          | Type | Required | Default | Description                                   |
| -------------- | ---- | -------- | ------- | --------------------------------------------- |
| `limit`        | int  | No       | 10      | Max number of items to return.                |
| `offset`       | int  | No       | 0       | Number of items to skip (for pagination).     |
| `is_published` | bool | No       | —       | Filter by publish status (`true` or `false`). |

Examples:

- `GET /datasets/`
- `GET /datasets/?limit=20&offset=0`
- `GET /datasets/?is_published=true`

#### Response (200 OK)

```json
{
  "success": true,
  "data": {
    "count": 123,
    "next": "https://example.com/api/v1/superset/datasets/?limit=10&offset=10",
    "previous": null,
    "results": [
      {
        "id": "01J0DATASET123456789",
        "superset_dataset_id": "123",
        "name_en": "Employment by Sector",
        "name_ar": "التوظيف حسب القطاع",
        "is_published": true,
        "node": "01J0FOLDER123456789",
        "node_hierarchy": {
          "id": "01J0FOLDER123456789",
          "type": "folder",
          "title_en": "Employment Datasets",
          "title_ar": "مجلد بيانات التوظيف",
          "parent": {
            "id": "01J0SECTION987654321",
            "type": "section",
            "title_en": "Labor Market",
            "title_ar": "سوق العمل",
            "parent": {
              "id": "01J0TOPIC111222333",
              "type": "topic",
              "title_en": "Economy",
              "title_ar": "الاقتصاد",
              "parent": null
            }
          }
        },
        "selected_columns": [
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
        ],
        "created_at": "2025-11-10T11:35:21.742Z",
        "updated_at": "2025-11-10T11:35:21.742Z"
      }
    ]
  }
}
```

#### Field Descriptions

- `count`: Integer - Total number of datasets
- `next`: String (nullable) - URL to next page
- `previous`: String (nullable) - URL to previous page
- `results`: Array - List of dataset objects
  - `id`: String (ULID) - Local dataset identifier
  - `superset_dataset_id`: String - Superset dataset ID
  - `name_en`: String - English name
  - `name_ar`: String - Arabic name
  - `is_published`: Boolean - Publish status
  - `node`: String (ULID) - Folder node ULID the dataset is attached to
  - `node_hierarchy`: Object - Breadcrumb-style structure for folder → section → topic
  - `selected_columns`: Array - List of column mappings with `name` (Superset column) and `label` (admin alias)
  - `created_at`: String (ISO 8601) - Creation timestamp
  - `updated_at`: String (ISO 8601) - Last update timestamp

---

### 4. Get Dataset Detail

**GET** `/datasets/<id>/`

**Authentication:** Not required (public endpoint)

Returns a single dataset record with complete details including the node hierarchy breadcrumb.

#### Path Parameters

| Param | Type   | Required | Description         |
| ----- | ------ | -------- | ------------------- |
| `id`  | string | Yes      | Local dataset ULID. |

Example:

- `GET /datasets/01J0DATASET123456789/`

#### Response (200 OK)

```json
{
  "success": true,
  "data": {
    "id": "01J0DATASET123456789",
    "node": "01J0FOLDER123456789",
    "node_hierarchy": {
      "id": "01J0FOLDER123456789",
      "type": "folder",
      "title_en": "Employment Datasets",
      "title_ar": "مجلد بيانات التوظيف",
      "parent": {
        "id": "01J0SECTION987654321",
        "type": "section",
        "title_en": "Labor Market",
        "title_ar": "سوق العمل",
        "parent": {
          "id": "01J0TOPIC111222333",
          "type": "topic",
          "title_en": "Economy",
          "title_ar": "الاقتصاد",
          "parent": null
        }
      }
    },
    "superset_dataset_id": "123",
    "name_en": "Employment by Sector",
    "name_ar": "التوظيف حسب القطاع",
    "is_published": true,
    "selected_columns": [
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
      },
      {
        "name": "sector",
        "label": "Sector"
      }
    ],
    "created_at": "2025-11-10T11:35:21.742Z",
    "updated_at": "2025-11-10T11:35:21.742Z"
  }
}
```

#### Error Responses

- **404 Not Found** - Dataset does not exist:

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

---

### 5. Publish Dataset

**POST** `/datasets/`

**Authentication:** Not required (public endpoint)

Creates a `Dataset` record based on metadata fetched from Superset. The endpoint validates the incoming payload, retrieves Superset details, and persists the dataset if it is not already published.

#### Request Body (JSON)

```json
{
  "superset_id": 123,
  "node": "01J0FOLDER123456789",
  "name_en": "Custom English Name",
  "name_ar": "اسم مخصص بالعربية",
  "selected_columns": [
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

#### Field Reference

| Field              | Type   | Required | Description                                                                                                                             |
| ------------------ | ------ | -------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `superset_id`      | int    | Yes      | Superset dataset ID to publish. Must exist remotely.                                                                                    |
| `node`             | string | Yes      | Folder ID (`ContentNode` with `type="folder"`) under which the dataset will be created.                                                 |
| `name_en`          | string | Yes      | English display name.                                                                                                                   |
| `name_ar`          | string | Yes      | Arabic display name.                                                                                                                    |
| `selected_columns` | array  | Yes      | List of column mappings. Each must have `name` (Superset column) and optionally `label` (admin alias). Must contain at least one entry. |

#### Validation Rules

##### Required Fields:

- `superset_id` (Integer)

  - Must be provided
  - Must be a valid integer
  - Must exist in Superset
  - Must not be already published locally
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Invalid value."
    - `invalid`: "Dataset not found in Superset"
    - `invalid`: "Dataset already published"

- `node` (String)

  - Must be provided
  - Must be a valid ULID
  - Must reference a `ContentNode` with `type="folder"`
  - Error codes:
    - `required`: "This field is required."
    - `does_not_exist`: "Invalid pk \"<id>\" - object does not exist."
    - `invalid`: "Datasets can only be linked to folders."

- `name_en` (String)

  - Must be provided
  - Must not be blank
  - Error codes:
    - `required`: "This field is required."
    - `blank`: "This field may not be blank."

- `name_ar` (String)

  - Must be provided
  - Must not be blank
  - Error codes:
    - `required`: "This field is required."
    - `blank`: "This field may not be blank."

- `selected_columns` (Array)
  - Must be provided
  - Must not be empty
  - Each item must be an object with:
    - `name` (String, required) - Superset column name
    - `label` (String, optional) - Admin-defined alias (defaults to `name` if not provided)
  - Error codes:
    - `required`: "This field is required."
    - `empty`: "This list may not be empty."
    - `invalid`: "Each column must be an object with 'name' and 'label' fields."
    - `invalid`: "Each column must have a 'name' field (Superset column name)."

#### Business Rules:

1. **Dataset Must Exist in Superset**: The `superset_id` must reference a valid dataset in Superset
2. **No Duplicates**: A dataset cannot be published twice (checked by `superset_dataset_id`)
3. **Folder Validation**: The `node` must be a folder type (`ContentNode` with `type="folder"`)
4. **Auto-labeling**: If `label` is not provided for a column, it defaults to the `name` value
5. **Name Fallback**: If `name_en` is not provided, it falls back to Superset's `table_name` or `Dataset {superset_id}`

#### Response (201 Created)

```json
{
  "success": true,
  "data": {
    "id": "01J0DATASET123456789",
    "node": "01J0FOLDER123456789",
    "node_hierarchy": {
      "id": "01J0FOLDER123456789",
      "type": "folder",
      "title_en": "Employment Datasets",
      "title_ar": "مجلد بيانات التوظيف",
      "parent": {
        "id": "01J0SECTION987654321",
        "type": "section",
        "title_en": "Labor Market",
        "title_ar": "سوق العمل",
        "parent": {
          "id": "01J0TOPIC111222333",
          "type": "topic",
          "title_en": "Economy",
          "title_ar": "الاقتصاد",
          "parent": null
        }
      }
    },
    "superset_dataset_id": "123",
    "name_en": "Custom English Name",
    "name_ar": "اسم مخصص بالعربية",
    "is_published": true,
    "selected_columns": [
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
    ],
    "created_at": "2025-11-10T11:35:21.742Z",
    "updated_at": "2025-11-10T11:35:21.742Z"
  }
}
```

#### Error Responses

- **400 Bad Request** - Validation errors:

  ```json
  {
    "success": false,
    "error": {
      "type": "validation_error",
      "errors": [
        {
          "attr": "superset_id",
          "code": "invalid",
          "detail": "Dataset already published"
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
          "attr": "node",
          "code": "does_not_exist",
          "detail": "Invalid pk \"01INVALID\" - object does not exist."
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
          "attr": "superset_id",
          "code": "invalid",
          "detail": "Dataset not found in Superset"
        }
      ]
    }
  }
  ```

- **500 Internal Server Error** - Superset connection failure:

  ```json
  {
    "success": false,
    "error": {
      "type": "server_error",
      "errors": [
        {
          "attr": null,
          "code": "server_error",
          "detail": "Failed to fetch dataset details: <exception message>"
        }
      ]
    }
  }
  ```

---

### 6. Update Dataset

**PUT** `/datasets/<id>/`

**PATCH** `/datasets/<id>/`

**Authentication:** Not required (public endpoint)

Updates a `Dataset` record by its local identifier. This operation modifies only the local representation (name(s), publish flag, selected columns, folder linkage). It does not modify the underlying dataset in Apache Superset.

#### Path Parameters

| Param | Type   | Required | Description         |
| ----- | ------ | -------- | ------------------- |
| `id`  | string | Yes      | Local dataset ULID. |

#### Request Body (JSON)

At least one updatable field should be provided:

```json
{
  "node": "01J0FOLDER123456789",
  "name_en": "Updated English Name",
  "name_ar": "اسم محدث بالعربية",
  "is_published": true,
  "selected_columns": [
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
    },
    {
      "name": "source",
      "label": "Data Source"
    }
  ]
}
```

#### Field Reference (updatable)

| Field              | Type   | Required | Description                                                                    |
| ------------------ | ------ | -------- | ------------------------------------------------------------------------------ |
| `node`             | string | No       | Folder ID (`ContentNode` with `type="folder"`). Must be a valid folder.        |
| `name_en`          | string | No       | English display name.                                                          |
| `name_ar`          | string | No       | Arabic display name.                                                           |
| `is_published`     | bool   | No       | Publish status.                                                                |
| `selected_columns` | array  | No       | Updated list of column mappings. Each must have `name` and optionally `label`. |

Fields not intended to change here (e.g., `superset_dataset_id`, timestamps) are ignored if provided.

#### Validation Rules

- `node`: Must reference a valid folder if provided
- `name_en`: Must not be blank if provided
- `name_ar`: Must not be blank if provided
- `selected_columns`: Must follow the same format as publish endpoint (array of objects with `name` and optional `label`)

#### Response (200 OK)

```json
{
  "success": true,
  "data": {
    "id": "01J0DATASET123456789",
    "node": "01J0FOLDER123456789",
    "node_hierarchy": {
      "id": "01J0FOLDER123456789",
      "type": "folder",
      "title_en": "Employment Datasets",
      "title_ar": "مجلد بيانات التوظيف",
      "parent": {
        "id": "01J0SECTION987654321",
        "type": "section",
        "title_en": "Labor Market",
        "title_ar": "سوق العمل",
        "parent": {
          "id": "01J0TOPIC111222333",
          "type": "topic",
          "title_en": "Economy",
          "title_ar": "الاقتصاد",
          "parent": null
        }
      }
    },
    "superset_dataset_id": "123",
    "name_en": "Updated English Name",
    "name_ar": "اسم محدث بالعربية",
    "is_published": true,
    "selected_columns": [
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
      },
      {
        "name": "source",
        "label": "Data Source"
      }
    ],
    "created_at": "2025-11-10T11:35:21.742Z",
    "updated_at": "2025-11-16T10:15:02.001Z"
  }
}
```

#### Error Responses

- **400 Bad Request** - Validation errors:

  ```json
  {
    "success": false,
    "error": {
      "type": "validation_error",
      "errors": [
        {
          "attr": "node",
          "code": "invalid",
          "detail": "Datasets can only be linked to folders."
        }
      ]
    }
  }
  ```

- **404 Not Found** - Dataset does not exist:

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

---

### 7. Delete Dataset

**DELETE** `/datasets/<id>/`

**Authentication:** Not required (public endpoint)

Deletes a `Dataset` record by its local identifier. This action removes the local linkage and configuration only; it does not modify or delete any dataset in Apache Superset.

#### Path Parameters

| Param | Type   | Required | Description         |
| ----- | ------ | -------- | ------------------- |
| `id`  | string | Yes      | Local dataset ULID. |

Example:

- `DELETE /datasets/01J0DATASET123456789/`

#### Response (204 No Content)

Returned when the dataset is successfully deleted. The response body is empty.

```
(no body)
```

#### Error Responses

- **404 Not Found** - Dataset does not exist:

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

---

### 8. Get Datasets by Folder

**GET** `/datasets/by-folder/<folder_id>/`

**Authentication:** Not required (public endpoint)

Returns all datasets linked to a specific folder.

#### Path Parameters

| Param       | Type   | Required | Description       |
| ----------- | ------ | -------- | ----------------- |
| `folder_id` | string | Yes      | Folder node ULID. |

Example:

- `GET /datasets/by-folder/01J0FOLDER123456789/`

#### Response (200 OK)

```json
{
  "success": true,
  "data": [
    {
      "id": "01J0DATASET123456789",
      "superset_dataset_id": "123",
      "name_en": "Employment by Sector",
      "name_ar": "التوظيف حسب القطاع",
      "is_published": true,
      "node": "01J0FOLDER123456789",
      "node_hierarchy": {
        "id": "01J0FOLDER123456789",
        "type": "folder",
        "title_en": "Employment Datasets",
        "title_ar": "مجلد بيانات التوظيف",
        "parent": {
          "id": "01J0SECTION987654321",
          "type": "section",
          "title_en": "Labor Market",
          "title_ar": "سوق العمل",
          "parent": {
            "id": "01J0TOPIC111222333",
            "type": "topic",
            "title_en": "Economy",
            "title_ar": "الاقتصاد",
            "parent": null
          }
        }
      },
      "selected_columns": [
        {
          "name": "country",
          "label": "Country Name"
        },
        {
          "name": "year",
          "label": "Year"
        }
      ],
      "created_at": "2025-11-10T11:35:21.742Z",
      "updated_at": "2025-11-10T11:35:21.742Z"
    }
  ]
}
```

---

## Dataset Data Endpoints

### 9. Get Dataset Data

**GET** `/datasets/<dataset_id>/data/`

**Authentication:** Not required (public endpoint)

Returns the actual data from a published dataset. Column names are automatically mapped to admin-defined labels.

#### Path Parameters

| Param        | Type   | Required | Description         |
| ------------ | ------ | -------- | ------------------- |
| `dataset_id` | string | Yes      | Local dataset ULID. |

#### Query Parameters

| Param    | Type | Required | Default | Description                              |
| -------- | ---- | -------- | ------- | ---------------------------------------- |
| `limit`  | int  | No       | —       | Maximum number of rows to return.        |
| `offset` | int  | No       | —       | Number of rows to skip (for pagination). |

Examples:

- `GET /datasets/01J0DATASET123456789/data/`
- `GET /datasets/01J0DATASET123456789/data/?limit=100&offset=0`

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
    },
    {
      "Country Name": "France",
      "Year": 2022,
      "Employment Value": 350
    }
  ]
}
```

**Note:** Column names from Superset are automatically replaced with the admin-defined labels from `selected_columns`. For example, if the dataset has:

- Superset column: `country` → Label: `Country Name`
- Superset column: `year` → Label: `Year`
- Superset column: `value` → Label: `Employment Value`

The response will use the labels instead of the original column names.

#### Business Rules:

1. **Dataset Must Be Published**: Only published datasets (`is_published=True`) can return data
2. **Column Mapping**: Column names are automatically mapped to labels using the dataset's `selected_columns` configuration
3. **Query Context**: If `selected_columns` are configured, they are used to build the Superset query context
4. **Pagination**: `limit` and `offset` are passed to Superset for server-side pagination

#### Error Responses

- **400 Bad Request** - Invalid dataset ID:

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

- **404 Not Found** - Dataset does not exist or is not published:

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

### Publish Dataset Validation Checklist

Before sending a POST request to `/datasets/`:

- [ ] **superset_id validation:**

  - [ ] Field is present and not empty
  - [ ] Field is a valid integer
  - [ ] Field is a number (not string)

- [ ] **node validation:**

  - [ ] Field is present and not empty
  - [ ] Field is a valid ULID format
  - [ ] Field references a folder (not section or topic)

- [ ] **name_en validation:**

  - [ ] Field is present and not empty
  - [ ] Field is a string

- [ ] **name_ar validation:**

  - [ ] Field is present and not empty
  - [ ] Field is a string

- [ ] **selected_columns validation:**
  - [ ] Field is present and not empty
  - [ ] Field is an array
  - [ ] Array contains at least one item
  - [ ] Each item is an object
  - [ ] Each item has a `name` field (string, not empty)
  - [ ] Each item optionally has a `label` field (string)
  - [ ] If `label` is not provided, use `name` as `label`

### Update Dataset Validation Checklist

Before sending a PUT/PATCH request to `/datasets/<id>/`:

- [ ] **At least one field is provided** (PUT requires all fields, PATCH allows partial)
- [ ] **node validation** (if provided):
  - [ ] Field is a valid ULID format
  - [ ] Field references a folder
- [ ] **name_en validation** (if provided):
  - [ ] Field is not blank
- [ ] **name_ar validation** (if provided):
  - [ ] Field is not blank
- [ ] **selected_columns validation** (if provided):
  - [ ] Follows same format as publish endpoint

### Dataset Configuration Validation Checklist

Before sending a POST request to `/dataset-configurations/`:

- [ ] **dataset_id validation:**

  - [ ] Field is present and not empty
  - [ ] Field is a valid ULID format
  - [ ] Dataset exists and is published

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
        "attr": "superset_id",
        "code": "required",
        "detail": "This field is required.",
        "type": "validation_error"
      },
      {
        "attr": "node",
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
- `blank`: "This field may not be blank."
- `empty`: "This list may not be empty."
- `does_not_exist`: "Invalid pk \"<id>\" - object does not exist."

#### Client Errors:

- `not_found`: "Not found."

#### Server Errors:

- `server_error`: "Failed to fetch datasets: <exception message>"
- `server_error`: "Failed to fetch dataset details: <exception message>"
- `server_error`: "Failed to fetch dataset data: <exception message>"

---

## Integration Notes

1. **Column Mapping Format**: The `selected_columns` field uses a new format with `name` and `label`:

   ```json
   [
     {"name": "superset_column", "label": "Display Name"},
     ...
   ]
   ```

2. **Column Label Mapping**: When fetching dataset data, column names are automatically replaced with labels. This happens transparently in the `/datasets/<id>/data/` endpoint.

3. **Dataset IDs**: All dataset IDs are ULIDs (not integers), except for Superset dataset IDs which are integers.

4. **Node Hierarchy**: The `node_hierarchy` field provides a ready-to-render breadcrumb structure for folder → section → topic navigation.

5. **Pagination**: List endpoints use limit/offset pagination. Available datasets endpoint uses page/page_size pagination.

6. **Superset Integration**: The API fetches metadata from Superset but only stores local configuration. Deleting a dataset locally does not affect Superset.

7. **Data Format**: The `/data/` endpoint returns data in the format provided by Superset (either columnar or row format), with column names mapped to labels.

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Dataset IDs are ULIDs (not integers)
3. Superset dataset IDs are integers
4. Column names from Superset are automatically mapped to admin-defined labels in data responses
5. Only published datasets can return data or have configurations
6. All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`
7. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
8. The `selected_columns` format changed from a simple array of strings to an array of objects with `name` and `label` fields
