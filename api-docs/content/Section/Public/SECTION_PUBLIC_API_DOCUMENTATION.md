# Section Public API Documentation

This document describes the public Section endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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

## Section Public Endpoints

### 1. List Sections for Topic

**GET** `/topics/<topic_id>/sections/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

List all published sections for a specific published topic. Returns only the latest published versions of sections.

**Path Parameters:**

- `topic_id` (String, required)
  - Topic ID (ULID format)
  - Must be a valid published topic ID
  - Error codes:
    - `not_found`: "Not found." (404)

**Query Parameters:**

- `section_role` (String, optional)
  - Exact match on the section’s metadata role (`SectionMetadata.section_role`)
  - Valid values:
    - `standard` — default role for normal sections
    - `ministry_planning_indicators` — the single Ministry Planning Indicators section (system-wide)
  - Example: `?section_role=ministry_planning_indicators` returns only that section when it exists under this topic and is published
  - Invalid values are rejected by the filter (validation error)

**Note:** Listing still requires a `topic_id` in the path. To fetch the MPI section **without** knowing the topic id, use **GET** `/sections/ministry-planning-indicators/` (see below).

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
      "section_metadata": {
        "id": "01JDQKSECMETA00000001",
        "section_role": "standard",
        "icon": "trending-up"
      },
      "status": "completed",
      "created_by": null,
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    }
  ]
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the section
- `type`: String - Content node type, always `"section"`
- `name_en`: String - Section name in English
- `name_ar`: String - Section name in Arabic
- `description_en`: String (nullable) - Section description in English
- `description_ar`: String (nullable) - Section description in Arabic
- `parent`: Object - Parent topic information
  - `id`: String (ULID) - Topic ID
  - `type`: String - Always `"topic"`
  - `name_en`: String - Topic name in English
  - `name_ar`: String - Topic name in Arabic
- `children_count`: Integer - Number of direct child folders
- `has_metadata`: Boolean - Whether the section has associated metadata
- `topic_metadata`: Always `null` for sections (topic metadata is only returned for topic nodes)
- `section_metadata`: Object or `null` - Lightweight section metadata when present
  - `id`: String (ULID) - Section metadata record ID
  - `section_role`: String - `standard` or `ministry_planning_indicators` (only one section in the system may use the latter)
  - `icon`: String - Lucide icon name (e.g. `"trending-up"`, `"home"`) for UI display
  - If the section has no metadata row, this is `null` (and `has_metadata` is `false`)
- `status`: String - Section workflow status (always `"completed"` for published sections)
- `created_by`: Object or `null` - User who created the node (when available)
- `created_at`: String - ISO 8601 datetime
- `updated_at`: String - ISO 8601 datetime

**Empty Response (200 OK):**

If the topic has no published sections, an empty array is returned:

```json
{
  "success": true,
  "data": []
}
```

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

### 2. Ministry Planning Indicators Section (global)

**GET** `/sections/ministry-planning-indicators/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Returns the **published** section whose metadata has `section_role=ministry_planning_indicators`. Same response shape as **Retrieve Section** (`ContentNode` detail with folder hierarchy). No `topic_id` or `section_id` required.

**Path Parameters:** None.

**Query Parameters:** None.

**Response (200 OK):**

Same structure as **Retrieve Section** (single object in `data`). The section’s `parent` is the topic; `section_metadata` includes `section_role`, `icon`, and timestamps as in the detail serializer.

**Error Responses:**

#### 404 Not Found — No published MPI section configured:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "not_found",
        "detail": "Ministry Planning Indicators section is not available."
      }
    ]
  }
}
```

---

### 3. Retrieve Section

**GET** `/topics/<topic_id>/sections/<section_id>/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Retrieve a specific published section for a topic. Returns the section with its full hierarchy (folders, datasets, dashboards).

**Path Parameters:**

- `topic_id` (String, required) - Parent topic ID
- `section_id` (String, required)
  - Section ID (ULID format)
  - Must be a valid published section ID that belongs to the specified topic
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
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
    "metadata": {},
    "children_count": 3,
    "folder_count": 3,
    "dataset_count": 0,
    "topic_metadata": null,
    "section_metadata": {
      "id": "01JDQKSECMETA00000001",
      "node": "01JDQKSECTION0000000001",
      "section_role": "standard",
      "icon": "trending-up",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    "children_hierarchy": [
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
    "status": "completed",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the section
- `type`: String - Content node type, always `"section"`
- `name_en`: String - Section name in English
- `name_ar`: String - Section name in Arabic
- `description_en`: String (nullable) - Section description in English
- `description_ar`: String (nullable) - Section description in Arabic
- `parent`: Object - Parent topic information
- `metadata`: Object - JSON object for additional metadata
- `children_count`: Integer - Number of direct child folders
- `folder_count`: Integer - Number of folders (same as `children_count`)
- `dataset_count`: Integer - Always 0 for sections (datasets are under folders)
- `topic_metadata`: Always `null` on section detail responses
- `section_metadata`: Object (nullable) - Full metadata row when present: `id`, `node` (section id), `section_role`, `icon`, `created_at`, `updated_at`
- `children_hierarchy`: Array (nullable) - Nested structure of folders, datasets, and dashboards
  - Only published content is included
- `status`: String - Section workflow status (always `"completed"` for published sections)
- `created_at`: String - ISO 8601 datetime
- `updated_at`: String - ISO 8601 datetime

**Error Responses:**

#### 404 Not Found - Section does not exist or is not published:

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

## Example Use Cases

### 1. List Sections for a Topic

```javascript
const topicId = "01JDQKTOPIC00000000001";
fetch(`/api/v1/content/topics/${topicId}/sections/`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Sections:", data.data);
      data.data.forEach((section) => {
        const icon = section.section_metadata?.icon ?? null;
        console.log(
          `Section: ${section.name_en} (${section.children_count} folders)`,
          icon ? `icon=${icon}` : "",
        );
      });
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Ministry Planning Indicators Section (no topic id)

```javascript
fetch("/api/v1/content/sections/ministry-planning-indicators/", {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("MPI section:", data.data);
      console.log("Topic id:", data.data.parent?.id);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. List sections filtered by role (under a known topic)

```javascript
const topicId = "01JDQKTOPIC00000000001";
fetch(
  `/api/v1/content/topics/${topicId}/sections/?section_role=ministry_planning_indicators`,
  { method: "GET" },
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Matching sections:", data.data);
    }
  });
```

### 4. Retrieve a Specific Section

```javascript
const topicId = "01JDQKTOPIC00000000001";
const sectionId = "01JDQKSECTION0000000001";
fetch(`/api/v1/content/topics/${topicId}/sections/${sectionId}/`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Section:", data.data);
      console.log("Parent topic:", data.data.parent);
      console.log("Folders:", data.data.children_hierarchy);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Display Topic with All Sections

```javascript
async function getTopicWithSections(topicId) {
  try {
    // Fetch topic
    const topicResponse = await fetch(`/api/v1/content/topics/${topicId}/`);
    const topicData = await topicResponse.json();

    // Fetch sections
    const sectionsResponse = await fetch(
      `/api/v1/content/topics/${topicId}/sections/`,
    );
    const sectionsData = await sectionsResponse.json();

    if (topicData.success && sectionsData.success) {
      const topic = topicData.data;
      const sections = sectionsData.data;

      return {
        ...topic,
        sections: sections,
      };
    } else {
      throw new Error("Failed to fetch topic or sections");
    }
  } catch (error) {
    console.error("Error:", error);
    throw error;
  }
}

// Usage
const topicId = "01JDQKTOPIC00000000001";
getTopicWithSections(topicId)
  .then((topicWithSections) => {
    console.log("Topic:", topicWithSections);
    console.log("Sections:", topicWithSections.sections);
  })
  .catch((error) => {
    console.error("Error:", error);
  });
```

### 6. Get Section with Folders

```javascript
const topicId = "01JDQKTOPIC00000000001";
const sectionId = "01JDQKSECTION0000000001";
fetch(`/api/v1/content/topics/${topicId}/sections/${sectionId}/`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const section = data.data;
      console.log(`Section: ${section.name_en}`);
      console.log(`Folders: ${section.folder_count}`);

      if (section.children_hierarchy && section.children_hierarchy.length > 0) {
        section.children_hierarchy.forEach((folder) => {
          console.log(`  Folder: ${folder.name_en}`);
          console.log(`    Datasets: ${folder.datasets.length}`);
          console.log(`    Dashboards: ${folder.dashboards.length}`);
        });
      }
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Notes

1. **Public Access**: All endpoints do not require authentication. They're designed for public consumption.

2. **Published Content Only**: All endpoints return only the latest published versions of sections. Draft, submitted, or in-review sections are not returned.

3. **Read-Only**: All endpoints are read-only. No create, update, or delete operations are available.

4. **Nested Structure**: Sections are usually nested under topics (`/topics/<topic_id>/sections/`). The topic must be published for those lists and retrieves to work. The **Ministry Planning Indicators** shortcut (`/sections/ministry-planning-indicators/`) does not require a topic id.

5. **Parent Topic Requirement**: 
   - Nested list/retrieve: the topic must exist and be published, and the section must belong to that topic
   - The MPI shortcut returns the section together with its `parent` topic object
   - If the topic is not published, nested routes do not expose its sections

6. **Content Filtering**:
   - Only published Sections are returned
   - Only published Folders are included in `children_hierarchy`
   - Only published Datasets are included
   - Only published Dashboards are included

7. **Versioning**: The system uses versioning for content. Only the latest published version is returned, excluding older archived versions.

8. **Metadata**: Section metadata is included when available. On the **list** endpoint, `section_metadata` contains `{ id, section_role, icon }` when metadata exists (use `icon` for Lucide or similar UI). On **retrieve** (and the MPI shortcut endpoint), the detail serializer returns a fuller `section_metadata` object including `section_role`. Metadata is optional and may be `null`.

9. **Hierarchy**: The `children_hierarchy` field contains nested folders, datasets, and dashboards for the section.

10. All datetime fields are in ISO 8601 format (UTC)

11. Section IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)

12. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`

13. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error

14. **List filtering**: The sections list supports optional `section_role`. There is no other pagination or search on the public sections list.

15. **No Pagination**: List endpoints do not support pagination. All matching results are returned in a single response.

16. **Ordering**: Results are ordered by `created_at` in ascending order (oldest first)

17. **Status Field**: The `status` field always returns `"completed"` for published sections, as only published content is returned through public endpoints.
