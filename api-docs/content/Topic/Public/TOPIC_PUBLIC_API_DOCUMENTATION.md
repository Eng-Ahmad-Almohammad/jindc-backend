# Topic Public API Documentation

This document describes the public Topic endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/content/` (exact base path may vary based on your Django URL configuration).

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

All endpoints use `AllowAny` permission, meaning they can be accessed without authentication tokens. Only published content is returned.

---

## Topic Public Endpoints

### 1. List Topics

**GET** `/topics/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

List all published topics. Returns only the latest published versions of topics.

**Query Parameters:**

None. This endpoint does not support filtering or pagination.

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "id": "01JDQKTOPIC00000000001",
      "type": "topic",
      "name_en": "Demographics",
      "name_ar": "التركيبة السكانية",
      "description_en": "Demographic statistics and information",
      "description_ar": "إحصائيات ومعلومات التركيبة السكانية",
      "parent": null,
      "children_count": 5,
      "has_metadata": true,
      "topic_metadata": {
        "id": "01JDQKMETA00000000001",
        "icon": "users",
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      },
      "status": "completed",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    }
  ]
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the topic
- `type`: String - Content node type, always `"topic"`
- `name_en`: String - Topic name in English
- `name_ar`: String - Topic name in Arabic
- `description_en`: String (nullable) - Topic description in English
- `description_ar`: String (nullable) - Topic description in Arabic
- `parent`: null - Topics always have `null` parent
- `children_count`: Integer - Number of direct child sections
- `has_metadata`: Boolean - Whether the topic has associated metadata
- `topic_metadata`: Object (nullable) - Topic metadata object if exists
  - `id`: String (ULID) - Metadata identifier
  - `icon`: String - Lucide icon name
  - `created_at`: String - ISO 8601 datetime
  - `updated_at`: String - ISO 8601 datetime
- `status`: String - Topic workflow status (always `"completed"` for published topics)
- `created_at`: String - ISO 8601 datetime
- `updated_at`: String - ISO 8601 datetime

**Empty Response (200 OK):**

If no published topics exist, an empty array is returned:

```json
{
  "success": true,
  "data": []
}
```

---

### 2. Retrieve Topic

**GET** `/topics/<id>/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Retrieve a specific published topic by its ID. Returns the topic with its full hierarchy (sections, folders, datasets, dashboards, KPIs).

**Path Parameters:**

- `id` (String, required)
  - Topic ID (ULID format)
  - Must be a valid published topic ID
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKTOPIC00000000001",
    "type": "topic",
    "name_en": "Demographics",
    "name_ar": "التركيبة السكانية",
    "description_en": "Demographic statistics and information",
    "description_ar": "إحصائيات ومعلومات التركيبة السكانية",
    "parent": null,
    "metadata": {},
    "children_count": 5,
    "folder_count": 0,
    "dataset_count": 0,
    "topic_metadata": {
      "id": "01JDQKMETA00000000001",
      "icon": "users",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    "children_hierarchy": [
      {
        "id": "01JDQKSECTION0000000001",
        "name_en": "Population Growth",
        "name_ar": "نمو السكان",
        "description_en": "Population growth statistics",
        "description_ar": "إحصائيات نمو السكان",
        "metadata": {
          "id": "01JDQKSECMETA00000001",
          "icon": "trending-up",
          "created_at": "2024-01-01T00:00:00Z",
          "updated_at": "2024-01-01T00:00:00Z"
        },
        "folders": [
          {
            "id": "01JDQKFOLDER0000000001",
            "name_en": "Annual Reports",
            "name_ar": "التقارير السنوية",
            "datasets": [
              {
                "id": "01JDQKDATASET00000001",
                "name_en": "Population Data",
                "name_ar": "بيانات السكان",
                "superset_dataset_id": "123",
                "is_published": true,
                "selected_columns": ["year", "population"]
              }
            ],
            "dashboards": []
          }
        ],
        "dashboards": []
      }
    ],
    "status": "completed",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z",
    "is_following": false
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the topic
- `type`: String - Content node type, always `"topic"`
- `name_en`: String - Topic name in English
- `name_ar`: String - Topic name in Arabic
- `description_en`: String (nullable) - Topic description in English
- `description_ar`: String (nullable) - Topic description in Arabic
- `parent`: null - Topics always have `null` parent
- `metadata`: Object - JSON object for additional metadata
- `children_count`: Integer - Number of direct child sections
- `folder_count`: Integer - Always 0 for topics (folders are under sections)
- `dataset_count`: Integer - Always 0 for topics (datasets are under folders)
- `topic_metadata`: Object (nullable) - Topic metadata object if exists
- `children_hierarchy`: Array (nullable) - Nested structure of sections, folders, datasets, and dashboards
  - Each section includes its folders, datasets, dashboards, and metadata
  - Only published content is included
- `status`: String - Topic workflow status (always `"completed"` for published topics)
- `created_at`: String - ISO 8601 datetime
- `updated_at`: String - ISO 8601 datetime
- `is_following`: Boolean - Whether the **current authenticated user** is following this topic. For unauthenticated requests or when the user does not follow the topic, this value is `false`.

**Error Responses:**

#### 404 Not Found - Topic does not exist or is not published:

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

### 3. List Sections for Topic

**GET** `/topics/<topic_id>/sections/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

List all published sections for a specific topic.

**Path Parameters:**

- `topic_id` (String, required)
  - Topic ID (ULID format)
  - Must be a valid published topic ID
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "id": "01JDQKSECTION0000000001",
      "type": "section",
      "name_en": "Population Growth",
      "name_ar": "نمو السكان",
      "description_en": "Population growth statistics",
      "description_ar": "إحصائيات نمو السكان",
      "parent": {
        "id": "01JDQKTOPIC00000000001",
        "type": "topic",
        "name_en": "Demographics",
        "name_ar": "التركيبة السكانية"
      },
      "children_count": 3,
      "has_metadata": true,
      "topic_metadata": null,
      "status": "completed",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    }
  ]
}
```

**Field Descriptions:**

Same as topic list response, but:
- `type`: Always `"section"`
- `parent`: Object containing parent topic information
- `children_count`: Number of direct child folders

**Error Responses:**

#### 404 Not Found - Topic does not exist or is not published:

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

### 4. Retrieve Section

**GET** `/topics/<topic_id>/sections/<section_id>/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Retrieve a specific published section for a topic.

**Path Parameters:**

- `topic_id` (String, required) - Parent topic ID
- `section_id` (String, required) - Section ID

**Response (200 OK):**

Same structure as topic detail, but for a section with folders, datasets, and dashboards.

---

### 5. List Folders for Section

**GET** `/topics/<topic_id>/sections/<section_id>/folders/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

List all published folders for a specific section.

**Path Parameters:**

- `topic_id` (String, required) - Parent topic ID
- `section_id` (String, required) - Parent section ID

**Response (200 OK):**

Similar to sections list, but for folders.

---

### 6. Get Topic Metadata

**GET** `/topics/<topic_id>/metadata/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Get metadata for a specific published topic.

**Path Parameters:**

- `topic_id` (String, required) - Topic ID

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "id": "01JDQKMETA00000000001",
      "node": "01JDQKTOPIC00000000001",
      "icon": "users",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    }
  ]
}
```

**Field Descriptions:**

- `id`: String (ULID) - Metadata identifier
- `node`: String (ULID) - Topic ID this metadata belongs to
- `icon`: String - Lucide icon name
- `created_at`: String - ISO 8601 datetime
- `updated_at`: String - ISO 8601 datetime

**Empty Response (200 OK):**

If topic has no metadata, returns empty array:

```json
{
  "success": true,
  "data": []
}
```

---

### 7. Get Content Tree

**GET** `/tree/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Get the full content hierarchy (all topics) or a sub-tree starting from a specific node. Returns only published content.

**Query Parameters:**

- `node_id` (String, optional)
  - ID of a specific node to get sub-tree for
  - If provided, returns sub-tree starting from that node (as single object)
  - If not provided, returns full tree (all topics as array)
  - Must be a valid published node ID
  - Error codes:
    - `not_found`: "Node with id '<id>' not found." (404)

**Response (200 OK) - Full Tree (no node_id):**

```json
{
  "success": true,
  "data": [
    {
      "id": "01JDQKTOPIC00000000001",
      "name_en": "Demographics",
      "name_ar": "التركيبة السكانية",
      "description_en": "Demographic statistics and information",
      "description_ar": "إحصائيات ومعلومات التركيبة السكانية",
      "sections": [
        {
          "id": "01JDQKSECTION0000000001",
          "name_en": "Population Growth",
          "name_ar": "نمو السكان",
          "description_en": "Population growth statistics",
          "description_ar": "إحصائيات نمو السكان",
          "metadata": {
            "id": "01JDQKSECMETA00000001",
            "icon": "trending-up",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z"
          },
          "folders": [
            {
              "id": "01JDQKFOLDER0000000001",
              "name_en": "Annual Reports",
              "name_ar": "التقارير السنوية",
              "datasets": [
                {
                  "id": "01JDQKDATASET00000001",
                  "name_en": "Population Data",
                  "name_ar": "بيانات السكان",
                  "superset_dataset_id": "123",
                  "is_published": true
                }
              ],
              "dashboards": []
            }
          ],
          "dashboards": []
        }
      ],
      "metadata": {
        "id": "01JDQKMETA00000000001",
        "icon": "users",
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      },
      "dashboards": []
    }
  ]
}
```

**Response (200 OK) - Sub-tree (with node_id):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKTOPIC00000000001",
    "name_en": "Demographics",
    "name_ar": "التركيبة السكانية",
    "description_en": "Demographic statistics and information",
    "description_ar": "إحصائيات ومعلومات التركيبة السكانية",
    "sections": [
      {
        "id": "01JDQKSECTION0000000001",
        "name_en": "Population Growth",
        "name_ar": "نمو السكان",
        "description_en": "Population growth statistics",
        "description_ar": "إحصائيات نمو السكان",
        "metadata": {
          "id": "01JDQKSECMETA00000001",
          "icon": "trending-up",
          "created_at": "2024-01-01T00:00:00Z",
          "updated_at": "2024-01-01T00:00:00Z"
        },
        "folders": [],
        "dashboards": []
      }
    ],
    "metadata": {
      "id": "01JDQKMETA00000000001",
      "icon": "users",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    "dashboards": []
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) - Node identifier
- `name_en`: String - Node name in English
- `name_ar`: String - Node name in Arabic
- `description_en`: String (nullable) - Node description in English
- `description_ar`: String (nullable) - Node description in Arabic
- `sections`: Array - List of sections (only for topics)
  - Each section includes `folders`, `datasets`, `dashboards`, and `metadata`
- `metadata`: Object (nullable) - Metadata object (topic or section metadata)
- `dashboards`: Array - List of published dashboards associated with the node
  - `id`: String (ULID) - Dashboard identifier
  - `name_en`: String - Dashboard name in English
  - `name_ar`: String - Dashboard name in Arabic
  - `superset_dashboard_id_en`: String - Superset dashboard ID
  - `superset_dashboard_id_ar`: String - Superset dashboard ID
  - `is_published`: Boolean - Always `true` (only published dashboards are returned)

**Error Responses:**

#### 404 Not Found - Node does not exist or is not published:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "not_found",
        "detail": "Node with id '<id>' not found."
      }
    ]
  }
}
```

---

### 8. Get Content Tree with Level Range

**GET** `/tree-range/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Get the content tree filtered by level range (from/to). Returns only published content. Supports filtering by content hierarchy levels and includes KPIs.

**Query Parameters:**

- `from` (Integer, optional)
  - Start level (1-4). Default: `1`
  - Valid values:
    - `1`: Topic
    - `2`: Section
    - `3`: Folder
    - `4`: Dataset
  - Must be between 1 and 4
  - Must be less than or equal to `to`
  - Error codes:
    - `invalid`: "From level must be between 1 and 4." or "From level must be less than or equal to to level."

- `to` (Integer, optional)
  - End level (1-4). Default: `4`
  - Valid values:
    - `1`: Topic
    - `2`: Section
    - `3`: Folder
    - `4`: Dataset
  - Must be between 1 and 4
  - Must be greater than or equal to `from`
  - If only `from` is provided, `to` defaults to 4
  - If only `to` is provided, `from` defaults to 1
  - Error codes:
    - `invalid`: "To level must be between 1 and 4." or "From level must be less than or equal to to level."

- `node_id` (String, optional)
  - ID of a specific node to get sub-tree for
  - If provided, returns sub-tree starting from that node (as single object)
  - If not provided, returns full tree filtered by level range (as array)
  - Must be a valid published node ID
  - Error codes:
    - `not_found`: "Node with id '<id>' not found." (404)

**Level Hierarchy:**

- **Level 1**: Topics (top-level nodes)
- **Level 2**: Sections (children of topics)
- **Level 3**: Folders (children of sections)
- **Level 4**: Datasets (associated with folders)

**Response (200 OK) - Full Tree with Range (no node_id):**

```json
{
  "success": true,
  "data": [
    {
      "id": "01JDQKTOPIC00000000001",
      "name_en": "Demographics",
      "name_ar": "التركيبة السكانية",
      "description_en": "Demographic statistics and information",
      "description_ar": "إحصائيات ومعلومات التركيبة السكانية",
      "sections": [
        {
          "id": "01JDQKSECTION0000000001",
          "name_en": "Population Growth",
          "name_ar": "نمو السكان",
          "description_en": "Population growth statistics",
          "description_ar": "إحصائيات نمو السكان",
          "metadata": {
            "id": "01JDQKSECMETA00000001",
            "icon": "trending-up",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z"
          },
          "folders": [
            {
              "id": "01JDQKFOLDER0000000001",
              "name_en": "Annual Reports",
              "name_ar": "التقارير السنوية",
              "datasets": [
                {
                  "id": "01JDQKDATASET00000001",
                  "name_en": "Population Data",
                  "name_ar": "بيانات السكان",
                  "superset_dataset_id": "123",
                  "is_published": true,
                  "selected_columns": ["year", "population"]
                }
              ],
              "dashboards": []
            }
          ],
          "dashboards": []
        }
      ],
      "metadata": {
        "id": "01JDQKMETA00000000001",
        "icon": "users",
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      },
      "dashboards": [],
      "kpis": [
        {
          "id": "01JDQKKPI000000000001",
          "name_en": "Total Population",
          "name_ar": "إجمالي السكان",
          "description_en": "Total population count",
          "description_ar": "عدد السكان الإجمالي",
          "superset_chart_id": "123",
          "refresh_period": "year",
          "positive_change_color": "#10b981",
          "negative_change_color": "#ef4444",
          "current_value": "1000000.00",
          "previous_value": "950000.00",
          "icon": "users",
          "unit_en": "people",
          "unit_ar": "أشخاص"
        }
      ]
    }
  ]
}
```

**Response (200 OK) - Sub-tree with Range (with node_id):**

Same structure as full tree, but returns a single object instead of an array.

**Field Descriptions:**

- `id`: String (ULID) - Node identifier
- `name_en`: String - Node name in English
- `name_ar`: String - Node name in Arabic
- `description_en`: String (nullable) - Node description in English
- `description_ar`: String (nullable) - Node description in Arabic
- `sections`: Array - List of sections (only for topics, when `to >= 2`)
  - Each section includes `folders`, `datasets`, `dashboards`, `metadata`, and `kpis`
- `folders`: Array - List of folders (only for sections, when `to >= 3`)
- `datasets`: Array - List of datasets (only for folders, when `to >= 4`)
- `metadata`: Object (nullable) - Metadata object (topic or section metadata)
- `dashboards`: Array - List of published dashboards associated with the node
- `kpis`: Array - List of published KPIs associated with the node (topics and sections only)
  - Only published KPIs are included
  - Same structure as KPI public list response

**Filtering Examples:**

1. **Topics only** (`from=1&to=1`): Returns only topics, no sections/folders/datasets
2. **Topics and sections** (`from=1&to=2`): Returns topics with their sections
3. **Sections and folders** (`from=2&to=3`): Returns sections with their folders
4. **Full hierarchy** (`from=1&to=4` or no parameters): Returns complete tree with all levels

**Error Responses:**

#### 400 Bad Request - Invalid level parameters:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "detail",
        "code": "invalid",
        "detail": "From level must be between 1 and 4."
      }
    ]
  }
}
```

#### 400 Bad Request - Invalid range:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "detail",
        "code": "invalid",
        "detail": "From level must be less than or equal to to level."
      }
    ]
  }
}
```

#### 404 Not Found - Node does not exist or is not published:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "not_found",
        "detail": "Node with id '<id>' not found."
      }
    ]
  }
}
```

---

## Example Use Cases

### 1. List All Topics

```javascript
fetch("/api/v1/content/topics/", {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("All topics:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Retrieve a Specific Topic

```javascript
const topicId = "01JDQKTOPIC00000000001";
fetch(`/api/v1/content/topics/${topicId}/`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Topic:", data.data);
      console.log("Sections:", data.data.children_hierarchy);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Get Sections for a Topic

```javascript
const topicId = "01JDQKTOPIC00000000001";
fetch(`/api/v1/content/topics/${topicId}/sections/`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Sections:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Get Full Content Tree

```javascript
fetch("/api/v1/content/tree/", {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Full tree:", data.data);
      // data.data is an array of topics with nested sections, folders, datasets, dashboards
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Get Sub-tree from Specific Node

```javascript
const nodeId = "01JDQKTOPIC00000000001";
fetch(`/api/v1/content/tree/?node_id=${nodeId}`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Sub-tree:", data.data);
      // data.data is a single object (topic) with nested structure
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 6. Get Content Tree with Level Range (Topics Only)

```javascript
fetch("/api/v1/content/tree-range/?from=1&to=1", {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Topics only:", data.data);
      // Returns only topics, no sections/folders/datasets
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 7. Get Content Tree with Level Range (Topics and Sections)

```javascript
fetch("/api/v1/content/tree-range/?from=1&to=2", {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Topics with sections:", data.data);
      // Returns topics with their sections, but no folders/datasets
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 8. Get Content Tree with Level Range and Node ID

```javascript
const nodeId = "01JDQKTOPIC00000000001";
fetch(`/api/v1/content/tree-range/?node_id=${nodeId}&from=1&to=3`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Sub-tree with range:", data.data);
      // Returns sub-tree starting from node_id, filtered by level range
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 9. Get Topic Metadata

```javascript
const topicId = "01JDQKTOPIC00000000001";
fetch(`/api/v1/content/topics/${topicId}/metadata/`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Topic metadata:", data.data);
      // Returns array with metadata object, or empty array if no metadata
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Notes

1. **Public Access**: All endpoints do not require authentication. They're designed for public consumption.
2. **Published Content Only**: All endpoints return only the latest published versions of content. Draft, submitted, or in-review content is not returned.
3. **Read-Only**: All endpoints are read-only. No create, update, or delete operations are available.
4. **Content Filtering**:
   - Only published ContentNodes (topics, sections, folders) are returned
   - Only published Datasets are included
   - Only published Dashboards are included
   - Only published KPIs are included
5. **Versioning**: The system uses versioning for content. Only the latest published version is returned, excluding older archived versions.
6. **Tree Endpoints**:
   - `/tree/`: Returns full hierarchy without level filtering
   - `/tree-range/`: Returns hierarchy filtered by level range (from/to parameters)
   - Both support `node_id` parameter for sub-tree retrieval
7. **Level Range Filtering**:
   - `from` and `to` parameters allow filtering by hierarchy level
   - Useful for optimizing responses when only certain levels are needed
   - Defaults: `from=1`, `to=4` (full hierarchy)
8. **KPIs in Tree Range**:
   - KPIs are only included in `/tree-range/` endpoint
   - Only published KPIs are returned
   - KPIs appear on topics and sections (levels 1 and 2)
9. **Nested Structure**:
   - Topics contain sections
   - Sections contain folders
   - Folders contain datasets
   - Dashboards can be associated with topics, sections, or folders
10. **Metadata**:
    - Topic metadata is returned when available
    - Section metadata is returned when available
    - Metadata is optional (may be null)
11. All datetime fields are in ISO 8601 format (UTC)
12. Topic IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
13. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
14. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
15. **No Pagination**: List endpoints do not support pagination. All matching results are returned in a single response.
16. **Ordering**: Results are ordered by `created_at` in ascending order (oldest first)
