# Folder Public API Documentation

This document describes the public Folder endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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

## Folder Public Endpoints

### 1. List Folders for Section

**GET** `/topics/<topic_id>/sections/<section_id>/folders/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

List all published folders for a specific published section. Returns only the latest published versions of folders.

**Path Parameters:**

- `topic_id` (String, required)
  - Topic ID (ULID format)
  - Must be a valid published topic ID
  - Error codes:
    - `not_found`: "Not found." (404)

- `section_id` (String, required)
  - Section ID (ULID format)
  - Must be a valid published section ID that belongs to the specified topic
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
      "id": "01JDQKFOLDER0000000001",
      "type": "folder",
      "name_en": "Annual Reports",
      "name_ar": "التقارير السنوية",
      "description_en": "Annual statistical reports",
      "description_ar": "التقارير الإحصائية السنوية",
      "parent": {
        "id": "01JDQKSECTION0000000001",
        "type": "section",
        "name_en": "Population Growth",
        "name_ar": "نمو السكان"
      },
      "children_count": 0,
      "has_metadata": false,
      "status": "completed",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    }
  ]
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the folder
- `type`: String - Content node type, always `"folder"`
- `name_en`: String - Folder name in English
- `name_ar`: String - Folder name in Arabic
- `description_en`: String (nullable) - Folder description in English
- `description_ar`: String (nullable) - Folder description in Arabic
- `parent`: Object - Parent section information
  - `id`: String (ULID) - Section ID
  - `type`: String - Always `"section"`
  - `name_en`: String - Section name in English
  - `name_ar`: String - Section name in Arabic
- `children_count`: Integer - Always 0 for folders (datasets are associated, not children)
- `has_metadata`: Boolean - Always false for folders (folders don't have metadata)
- `status`: String - Folder workflow status (always `"completed"` for published folders)
- `created_at`: String - ISO 8601 datetime
- `updated_at`: String - ISO 8601 datetime

**Empty Response (200 OK):**

If the section has no published folders, an empty array is returned:

```json
{
  "success": true,
  "data": []
}
```

**Error Responses:**

#### 404 Not Found - Topic or Section does not exist or is not published:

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

### 2. Retrieve Folder

**GET** `/topics/<topic_id>/sections/<section_id>/folders/<folder_id>/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Retrieve a specific published folder for a section. Returns the folder with its associated datasets and dashboards.

**Path Parameters:**

- `topic_id` (String, required) - Parent topic ID
- `section_id` (String, required) - Parent section ID
- `folder_id` (String, required)
  - Folder ID (ULID format)
  - Must be a valid published folder ID that belongs to the specified section
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKFOLDER0000000001",
    "type": "folder",
    "name_en": "Annual Reports",
    "name_ar": "التقارير السنوية",
    "description_en": "Annual statistical reports",
    "description_ar": "التقارير الإحصائية السنوية",
    "parent": {
      "id": "01JDQKSECTION0000000001",
      "type": "section",
      "name_en": "Population Growth",
      "name_ar": "نمو السكان"
    },
    "metadata": {},
    "children_count": 0,
    "folder_count": 0,
    "dataset_count": 5,
    "children_hierarchy": [],
    "status": "completed",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the folder
- `type`: String - Content node type, always `"folder"`
- `name_en`: String - Folder name in English
- `name_ar`: String - Folder name in Arabic
- `description_en`: String (nullable) - Folder description in English
- `description_ar`: String (nullable) - Folder description in Arabic
- `parent`: Object - Parent section information
- `metadata`: Object - JSON object for additional metadata
- `children_count`: Integer - Always 0 for folders
- `folder_count`: Integer - Always 0 for folders
- `dataset_count`: Integer - Number of datasets associated with this folder (only published datasets)
- `children_hierarchy`: Array (nullable) - Always empty for folders (datasets are not in hierarchy)
- `status`: String - Folder workflow status (always `"completed"` for published folders)
- `created_at`: String - ISO 8601 datetime
- `updated_at`: String - ISO 8601 datetime

**Error Responses:**

#### 404 Not Found - Folder does not exist or is not published:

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

### 1. List Folders for a Section

```javascript
const topicId = "01JDQKTOPIC00000000001";
const sectionId = "01JDQKSECTION0000000001";
fetch(
  `/api/v1/content/topics/${topicId}/sections/${sectionId}/folders/`,
  {
    method: "GET",
  },
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Folders:", data.data);
      data.data.forEach((folder) => {
        console.log(`Folder: ${folder.name_en}`);
      });
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Retrieve a Specific Folder

```javascript
const topicId = "01JDQKTOPIC00000000001";
const sectionId = "01JDQKSECTION0000000001";
const folderId = "01JDQKFOLDER0000000001";
fetch(
  `/api/v1/content/topics/${topicId}/sections/${sectionId}/folders/${folderId}/`,
  {
    method: "GET",
  },
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Folder:", data.data);
      console.log("Parent section:", data.data.parent);
      console.log("Datasets:", data.data.dataset_count);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Display Section with All Folders

```javascript
async function getSectionWithFolders(topicId, sectionId) {
  try {
    // Fetch section
    const sectionResponse = await fetch(
      `/api/v1/content/topics/${topicId}/sections/${sectionId}/`,
    );
    const sectionData = await sectionResponse.json();

    // Fetch folders
    const foldersResponse = await fetch(
      `/api/v1/content/topics/${topicId}/sections/${sectionId}/folders/`,
    );
    const foldersData = await foldersResponse.json();

    if (sectionData.success && foldersData.success) {
      const section = sectionData.data;
      const folders = foldersData.data;

      return {
        ...section,
        folders: folders,
      };
    } else {
      throw new Error("Failed to fetch section or folders");
    }
  } catch (error) {
    console.error("Error:", error);
    throw error;
  }
}

// Usage
const topicId = "01JDQKTOPIC00000000001";
const sectionId = "01JDQKSECTION0000000001";
getSectionWithFolders(topicId, sectionId)
  .then((sectionWithFolders) => {
    console.log("Section:", sectionWithFolders);
    console.log("Folders:", sectionWithFolders.folders);
  })
  .catch((error) => {
    console.error("Error:", error);
  });
```

### 4. Get Folder with Datasets

```javascript
const topicId = "01JDQKTOPIC00000000001";
const sectionId = "01JDQKSECTION0000000001";
const folderId = "01JDQKFOLDER0000000001";
fetch(
  `/api/v1/content/topics/${topicId}/sections/${sectionId}/folders/${folderId}/`,
  {
    method: "GET",
  },
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const folder = data.data;
      console.log(`Folder: ${folder.name_en}`);
      console.log(`Datasets: ${folder.dataset_count}`);
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Notes

1. **Public Access**: All endpoints do not require authentication. They're designed for public consumption.

2. **Published Content Only**: All endpoints return only the latest published versions of folders. Draft, submitted, or in-review folders are not returned.

3. **Read-Only**: All endpoints are read-only. No create, update, or delete operations are available.

4. **Nested Structure**: Folders are nested under topics and sections in the URL structure. Both the topic and section must be published for folders to be accessible.

5. **Parent Section Requirement**: 
   - Folders are always accessed via their parent topic and section
   - The topic and section must exist and be published
   - If the topic or section is not published, folders are not accessible

6. **Content Filtering**:
   - Only published Folders are returned
   - Only published Datasets are counted in `dataset_count`
   - Only published Dashboards are included

7. **Versioning**: The system uses versioning for content. Only the latest published version is returned, excluding older archived versions.

8. **No Metadata**: Folders don't have metadata (unlike topics and sections). The `has_metadata` field is always `false`.

9. **Datasets**: Datasets are associated with folders but are not children in the ContentNode hierarchy. They are accessed separately.

10. All datetime fields are in ISO 8601 format (UTC)

11. Folder IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)

12. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`

13. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error

14. **No Pagination**: List endpoints do not support pagination. All matching results are returned in a single response.

15. **Ordering**: Results are ordered by `created_at` in ascending order (oldest first)

16. **Status Field**: The `status` field always returns `"completed"` for published folders, as only published content is returned through public endpoints.

17. **Nested URL Structure**: The endpoint follows the nested structure `/topics/<topic_id>/sections/<section_id>/folders/` to maintain consistency with the content hierarchy.
