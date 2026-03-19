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

None. This endpoint does not support filtering or pagination.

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

### 2. Retrieve Section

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
    "section_metadata": {
      "id": "01JDQKSECMETA00000001",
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
- `section_metadata`: Object (nullable) - Section metadata object if exists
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

### 2. Retrieve a Specific Section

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

### 3. Display Topic with All Sections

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

### 4. Get Section with Folders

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

4. **Nested Structure**: Sections are nested under topics in the URL structure. The topic must be published for its sections to be accessible.

5. **Parent Topic Requirement**: 
   - Sections are always accessed via their parent topic
   - The topic must exist and be published
   - If the topic is not published, sections are not accessible

6. **Content Filtering**:
   - Only published Sections are returned
   - Only published Folders are included in `children_hierarchy`
   - Only published Datasets are included
   - Only published Dashboards are included

7. **Versioning**: The system uses versioning for content. Only the latest published version is returned, excluding older archived versions.

8. **Metadata**: Section metadata is included when available. On the **list** endpoint, `section_metadata` contains `{ id, icon }` when metadata exists (use `icon` for Lucide or similar UI). On **retrieve**, the detail serializer returns a fuller `section_metadata` object. Metadata is optional and may be `null`.

9. **Hierarchy**: The `children_hierarchy` field contains nested folders, datasets, and dashboards for the section.

10. All datetime fields are in ISO 8601 format (UTC)

11. Section IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)

12. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`

13. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error

14. **No Pagination**: List endpoints do not support pagination. All matching results are returned in a single response.

15. **Ordering**: Results are ordered by `created_at` in ascending order (oldest first)

16. **Status Field**: The `status` field always returns `"completed"` for published sections, as only published content is returned through public endpoints.
