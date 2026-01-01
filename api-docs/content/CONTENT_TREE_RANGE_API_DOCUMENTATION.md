# Content Tree Range API Documentation

This document describes the `/tree-range/` endpoint that returns the hierarchical content structure (topics → sections → folders → datasets) with level-based filtering. Use this as a reference for frontend validation implementation.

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

This API uses **JWT (JSON Web Tokens)** for authentication. All endpoints require:

- **Access Token**: Short-lived token (1 hour) used for API requests
- **Access Context**: Must be `EMPLOYEE` or `PUBLIC` context
- **Permissions**:
  - `content.contentnode.view_contentnode` for GET requests

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Content Tree Range Endpoint

### Retrieve Content Tree with Level Filtering

**GET** `/tree-range/`

**Authentication:** Required (EMPLOYEE or PUBLIC context)

**Permission:** `content.contentnode.view_contentnode`

Retrieve the content tree hierarchy filtered by level range. The endpoint supports both full tree retrieval and sub-tree retrieval starting from a specific node.

**Query Parameters:**

| Parameter | Type    | Required | Default | Description                                                           |
| --------- | ------- | -------- | ------- | --------------------------------------------------------------------- |
| `from`    | integer | No       | `1`     | Start level (1-4). 1=Topic, 2=Section, 3=Folder, 4=Dataset            |
| `to`      | integer | No       | `4`     | End level (1-4). If only `from` is provided, `to` defaults to 4       |
| `node_id` | string  | No       | `null`  | ULID of a specific node. If provided, returns sub-tree from that node |

**Level Definitions:**

- **Level 1**: Topics (root level)
- **Level 2**: Sections (children of topics)
- **Level 3**: Folders (children of sections)
- **Level 4**: Datasets (children of folders)

**Validation Rules:**

#### `from` Parameter:

- Type: Integer
- Range: 1-4
- Default: 1 (if not provided)
- Error codes:
  - `invalid`: "From level must be between 1 and 4"
  - `invalid`: "Level parameters must be valid integers"

#### `to` Parameter:

- Type: Integer
- Range: 1-4
- Default: 4 (if not provided, or if only `from` is provided)
- If only `to` is provided, `from` defaults to 1
- Error codes:
  - `invalid`: "To level must be between 1 and 4"
  - `invalid`: "Level parameters must be valid integers"

#### `node_id` Parameter:

- Type: String (ULID format)
- Optional: If not provided, returns full tree starting from topics
- If provided, must be a valid ContentNode ID
- Error codes:
  - `invalid`: "Node with id '{node_id}' not found." (400)

#### Level Range Validation:

- `from` must be less than or equal to `to`
- Error code: `invalid`: "From level must be less than or equal to to level"

**Behavior:**

1. **Full Tree (no `node_id`)**:

   - Returns array of nodes starting from the `from` level
   - If `from=1`, returns all topics with nested children up to `to` level
   - If `from=2`, returns all sections directly (not nested in topics)
   - If `from=3`, returns all folders directly
   - If `from=4`, returns all datasets directly as a flat list

2. **Sub-tree (with `node_id`)**:
   - Returns single object representing the node and its descendants
   - Structure is filtered based on `from` and `to` level range
   - Only includes children within the specified level range

**Response Structure:**

The response structure varies based on the node type and level range:

#### Topic Object (Level 1):

```json
{
  "id": "01KDWN24ES262ZAKER5ATD945W",
  "name_en": "Economy",
  "name_ar": "الاقتصاد",
  "description_en": "Economic indicators and statistics",
  "description_ar": "مؤشرات وإحصائيات اقتصادية",
  "sections": [...],  // Only if to_level >= 2
  "folders": [],      // Always empty for topics
  "datasets": [],     // Always empty for topics
  "metadata": {...},  // Only if from_level <= 1 and to_level >= 1
  "dashboards": [...], // Only if from_level <= 1 and to_level >= 1
  "kpis": [...]       // Only if from_level <= 1 and to_level >= 1
}
```

#### Section Object (Level 2):

```json
{
  "id": "01KDWN24ES262ZAKER5ATD945X",
  "name_en": "GDP Statistics",
  "name_ar": "إحصائيات الناتج المحلي",
  "description_en": "Gross Domestic Product statistics",
  "description_ar": "إحصائيات الناتج المحلي الإجمالي",
  "sections": [],     // Always empty for sections
  "folders": [...],  // Only if to_level >= 3
  "datasets": [],    // Always empty for sections
  "metadata": {...}, // Only if from_level <= 2 and to_level >= 2
  "dashboards": [...], // Only if from_level <= 2 and to_level >= 2
  "kpis": [...]      // Only if from_level <= 2 and to_level >= 2
}
```

#### Folder Object (Level 3):

```json
{
  "id": "01KDWN24ES262ZAKER5ATD945Y",
  "name_en": "Annual Reports",
  "name_ar": "التقارير السنوية",
  "description_en": "Annual economic reports",
  "description_ar": "التقارير الاقتصادية السنوية",
  "sections": [],    // Always empty for folders
  "folders": [],     // Always empty for folders
  "datasets": [...], // Only if to_level >= 4
  "metadata": null,  // Folders don't have metadata
  "dashboards": [...], // Only if from_level <= 3 and to_level >= 3
  "kpis": []        // Folders don't have KPIs
}
```

#### Dataset Object (Level 4):

```json
{
  "id": "01KDWN24ES262ZAKER5ATD945Z",
  "name_en": "GDP Dataset 2024",
  "name_ar": "مجموعة بيانات الناتج المحلي 2024",
  "description_en": null,
  "description_ar": null,
  "superset_dataset_id": "123",
  "is_published": true,
  "sections": [],
  "metadata": null,
  "dashboards": [],
  "kpis": []
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the node
- `name_en`: String - Node name in English
- `name_ar`: String - Node name in Arabic
- `description_en`: String (nullable) - Node description in English
- `description_ar`: String (nullable) - Node description in Arabic
- `sections`: Array - List of section objects (only for topics, only if `to_level >= 2`)
- `folders`: Array - List of folder objects (only for sections, only if `to_level >= 3`)
- `datasets`: Array - List of dataset objects (only for folders, only if `to_level >= 4`)
- `metadata`: Object (nullable) - Metadata object (only for topics and sections, only if level is in range)
- `dashboards`: Array - List of dashboard objects (only if level is in range)
- `kpis`: Array - List of KPI objects (only for topics and sections, only if level is in range)
- `superset_dataset_id`: String (datasets only) - Superset dataset ID
- `is_published`: Boolean (datasets only) - Whether the dataset is published

**Metadata Object (Topic):**

```json
{
  "id": 1,
  "icon": "economy"
}
```

**Metadata Object (Section):**

```json
{
  "id": 1,
  "icon": "chart-bar"
}
```

**Dashboard Object:**

```json
{
  "id": "01KDWN24ES262ZAKER5ATD945A",
  "name_en": "Economic Dashboard",
  "name_ar": "لوحة الاقتصاد",
  "superset_dashboard_id": "456",
  "is_published": true
}
```

**KPI Object:**

```json
{
  "id": "01KDWN24ES262ZAKER5ATD945B",
  "name_en": "GDP Growth",
  "name_ar": "نمو الناتج المحلي",
  "description_en": "GDP growth rate",
  "description_ar": "معدل نمو الناتج المحلي",
  "superset_chart_id": "789",
  "refresh_period": "year",
  "positive_change_color": "#10b981",
  "negative_change_color": "#ef4444",
  "current_value": "3.5",
  "previous_value": "3.2",
  "icon": "trending-up",
  "unit_en": "%",
  "unit_ar": "%"
}
```

**Response Examples:**

#### Example 1: Full Tree (from=1, to=4, no node_id)

**Request:**

```
GET /api/v1/content/tree-range/?from=1&to=4
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "id": "01KDWN24ES262ZAKER5ATD945W",
      "name_en": "Economy",
      "name_ar": "الاقتصاد",
      "description_en": "Economic indicators and statistics",
      "description_ar": "مؤشرات وإحصائيات اقتصادية",
      "sections": [
        {
          "id": "01KDWN24ES262ZAKER5ATD945X",
          "name_en": "GDP Statistics",
          "name_ar": "إحصائيات الناتج المحلي",
          "description_en": "Gross Domestic Product statistics",
          "description_ar": "إحصائيات الناتج المحلي الإجمالي",
          "folders": [
            {
              "id": "01KDWN24ES262ZAKER5ATD945Y",
              "name_en": "Annual Reports",
              "name_ar": "التقارير السنوية",
              "description_en": "Annual economic reports",
              "description_ar": "التقارير الاقتصادية السنوية",
              "datasets": [
                {
                  "id": "01KDWN24ES262ZAKER5ATD945Z",
                  "name_en": "GDP Dataset 2024",
                  "name_ar": "مجموعة بيانات الناتج المحلي 2024",
                  "description_en": null,
                  "description_ar": null,
                  "superset_dataset_id": "123",
                  "is_published": true,
                  "sections": [],
                  "metadata": null,
                  "dashboards": [],
                  "kpis": []
                }
              ],
              "dashboards": [],
              "metadata": null,
              "kpis": []
            }
          ],
          "metadata": {
            "id": 1,
            "icon": "chart-bar"
          },
          "dashboards": [],
          "kpis": []
        }
      ],
      "metadata": {
        "id": 1,
        "icon": "economy"
      },
      "dashboards": [
        {
          "id": "01KDWN24ES262ZAKER5ATD945A",
          "name_en": "Economic Dashboard",
          "name_ar": "لوحة الاقتصاد",
          "superset_dashboard_id": "456",
          "is_published": true
        }
      ],
      "kpis": [
        {
          "id": "01KDWN24ES262ZAKER5ATD945B",
          "name_en": "GDP Growth",
          "name_ar": "نمو الناتج المحلي",
          "description_en": "GDP growth rate",
          "description_ar": "معدل نمو الناتج المحلي",
          "superset_chart_id": "789",
          "refresh_period": "year",
          "positive_change_color": "#10b981",
          "negative_change_color": "#ef4444",
          "current_value": "3.5",
          "previous_value": "3.2",
          "icon": "trending-up",
          "unit_en": "%",
          "unit_ar": "%"
        }
      ],
      "folders": [],
      "datasets": []
    }
  ]
}
```

#### Example 2: Sections Only (from=2, to=2, no node_id)

**Request:**

```
GET /api/v1/content/tree-range/?from=2&to=2
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "id": "01KDWN24ES262ZAKER5ATD945X",
      "name_en": "GDP Statistics",
      "name_ar": "إحصائيات الناتج المحلي",
      "description_en": "Gross Domestic Product statistics",
      "description_ar": "إحصائيات الناتج المحلي الإجمالي",
      "sections": [],
      "folders": [],
      "datasets": [],
      "metadata": {
        "id": 1,
        "icon": "chart-bar"
      },
      "dashboards": [],
      "kpis": []
    }
  ]
}
```

#### Example 3: Sub-tree from Topic (node_id provided, from=1, to=2)

**Request:**

```
GET /api/v1/content/tree-range/?node_id=01KDWN24ES262ZAKER5ATD945W&from=1&to=2
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01KDWN24ES262ZAKER5ATD945W",
    "name_en": "Economy",
    "name_ar": "الاقتصاد",
    "description_en": "Economic indicators and statistics",
    "description_ar": "مؤشرات وإحصائيات اقتصادية",
    "sections": [
      {
        "id": "01KDWN24ES262ZAKER5ATD945X",
        "name_en": "GDP Statistics",
        "name_ar": "إحصائيات الناتج المحلي",
        "description_en": "Gross Domestic Product statistics",
        "description_ar": "إحصائيات الناتج المحلي الإجمالي",
        "folders": [],
        "datasets": [],
        "metadata": {
          "id": 1,
          "icon": "chart-bar"
        },
        "dashboards": [],
        "kpis": []
      }
    ],
    "metadata": {
      "id": 1,
      "icon": "economy"
    },
    "dashboards": [],
    "kpis": [],
    "folders": [],
    "datasets": []
  }
}
```

#### Example 4: Datasets Only (from=4, to=4, no node_id)

**Request:**

```
GET /api/v1/content/tree-range/?from=4&to=4
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "id": "01KDWN24ES262ZAKER5ATD945Z",
      "name_en": "GDP Dataset 2024",
      "name_ar": "مجموعة بيانات الناتج المحلي 2024",
      "description_en": null,
      "description_ar": null,
      "superset_dataset_id": "123",
      "is_published": true,
      "sections": [],
      "metadata": null,
      "dashboards": [],
      "kpis": []
    }
  ]
}
```

**Error Responses:**

#### 400 Bad Request - Invalid from level:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "from",
        "code": "invalid",
        "detail": "From level must be between 1 and 4"
      }
    ]
  }
}
```

#### 400 Bad Request - Invalid to level:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "to",
        "code": "invalid",
        "detail": "To level must be between 1 and 4"
      }
    ]
  }
}
```

#### 400 Bad Request - from > to:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "from",
        "code": "invalid",
        "detail": "From level must be less than or equal to to level"
      }
    ]
  }
}
```

#### 400 Bad Request - Invalid node_id:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "node_id",
        "code": "invalid",
        "detail": "Node with id 'invalid-id' not found."
      }
    ]
  }
}
```

#### 400 Bad Request - Non-integer level parameter:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "from",
        "code": "invalid",
        "detail": "Level parameters must be valid integers"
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

## Example Use Cases

### 1. Get Full Tree (All Topics with Complete Hierarchy)

```javascript
fetch("/api/v1/content/tree-range/", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Full tree:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Get Only Topics (Level 1)

```javascript
fetch("/api/v1/content/tree-range/?from=1&to=1", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Topics only:", data.data);
    }
  });
```

### 3. Get Topics with Sections (Levels 1-2)

```javascript
fetch("/api/v1/content/tree-range/?from=1&to=2", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Topics with sections:", data.data);
    }
  });
```

### 4. Get All Sections Directly (Level 2)

```javascript
fetch("/api/v1/content/tree-range/?from=2&to=2", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("All sections:", data.data);
    }
  });
```

### 5. Get Sub-tree from Specific Topic

```javascript
const topicId = "01KDWN24ES262ZAKER5ATD945W";
fetch(`/api/v1/content/tree-range/?node_id=${topicId}&from=1&to=4`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Topic sub-tree:", data.data);
    }
  });
```

### 6. Get Sub-tree from Specific Section

```javascript
const sectionId = "01KDWN24ES262ZAKER5ATD945X";
fetch(`/api/v1/content/tree-range/?node_id=${sectionId}&from=2&to=3`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Section sub-tree:", data.data);
      console.log("Folders:", data.data.folders);
    }
  });
```

### 7. Get All Datasets (Level 4)

```javascript
fetch("/api/v1/content/tree-range/?from=4&to=4", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("All datasets:", data.data);
    }
  });
```

---

## Notes

1. **Level Filtering**: The `from` and `to` parameters control which levels of the hierarchy are included in the response. Only nodes within the specified level range are returned.

2. **Default Behavior**:

   - If no parameters are provided, defaults to `from=1&to=4` (full tree)
   - If only `from` is provided, `to` defaults to 4
   - If only `to` is provided, `from` defaults to 1

3. **Full Tree vs Sub-tree**:

   - Without `node_id`: Returns array of nodes starting from `from` level
   - With `node_id`: Returns single object representing the node and its descendants

4. **Empty Arrays**: Fields like `sections`, `folders`, `datasets` are always present but may be empty arrays if:

   - The level is out of range
   - The node type doesn't have that type of children
   - There are no children of that type

5. **Metadata**: Only topics and sections have metadata. Folders and datasets don't have metadata.

6. **Dashboards**: Only published dashboards are returned. Dashboards can be associated with topics, sections, or folders.

7. **KPIs**: Only topics and sections can have KPIs. Folders and datasets don't have KPIs.

8. **Datasets**: When `from=4`, datasets are returned as a flat list directly, not nested in folders.

9. **Optimization**: The endpoint uses database-level filtering and optimized queries based on the level range to minimize data transfer and improve performance.

10. **Node IDs**: All node IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers).

11. **Response Wrapping**: All responses are wrapped by middleware:

    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`

12. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error.

13. **Authentication**: Requires valid JWT token with appropriate permissions.

14. **Performance**: The endpoint is optimized to fetch only the necessary data based on the level range, reducing database queries and response size.
