# Section Metadata Public API Documentation

This document describes the public Section Metadata endpoint and its validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/content/` (exact base path may vary based on your Django URL configuration).

## Response Format

All API responses are wrapped by middleware in the following format:

**Success Response (2xx status codes):**

```json
{
  "success": true,
  "data": [ ... ]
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

The endpoint uses `AllowAny` permission, meaning it can be accessed without authentication tokens. Only metadata for published sections is returned.

---

## Section Metadata Public Endpoints

### Get Section Metadata

**GET** `/topics/<topic_id>/sections/<section_id>/metadata/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Get metadata for a specific published section. Returns an array (typically one item since metadata is OneToOne with section). Only returns metadata if the section is published and belongs to a published topic.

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

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "id": "01JDQKSECMETA00000001",
      "node": "01JDQKSECTION0000000001",
      "section_role": "standard",
      "icon": "trending-up",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    }
  ]
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the metadata
- `node`: String (ULID) - Section ID this metadata belongs to
- `section_role`: String - `standard` or `ministry_planning_indicators` (only one section in the entire system may use `ministry_planning_indicators`; the content node remains `type: "section"`)
- `icon`: String - Lucide icon name (e.g., "trending-up", "home", "settings")
- `created_at`: String - ISO 8601 datetime
- `updated_at`: String - ISO 8601 datetime

**Empty Response (200 OK):**

If the section has no metadata or the section/topic is not published, an empty array is returned:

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

## Example Use Cases

### 1. Get Section Metadata

```javascript
const topicId = "01JDQKTOPIC00000000001";
const sectionId = "01JDQKSECTION0000000001";
fetch(
  `/api/v1/content/topics/${topicId}/sections/${sectionId}/metadata/`,
  {
    method: "GET",
  },
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Section metadata:", data.data);
      // Returns array (typically one item or empty)
      if (data.data.length > 0) {
        console.log("Icon:", data.data[0].icon);
      }
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Check if Section Has Metadata

```javascript
const topicId = "01JDQKTOPIC00000000001";
const sectionId = "01JDQKSECTION0000000001";
fetch(
  `/api/v1/content/topics/${topicId}/sections/${sectionId}/metadata/`,
  {
    method: "GET",
  },
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const hasMetadata = data.data.length > 0;
      if (hasMetadata) {
        console.log("Section has metadata:", data.data[0]);
      } else {
        console.log("Section has no metadata");
      }
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Display Section with Metadata

```javascript
async function getSectionWithMetadata(topicId, sectionId) {
  try {
    // Fetch section
    const sectionResponse = await fetch(
      `/api/v1/content/topics/${topicId}/sections/${sectionId}/`,
    );
    const sectionData = await sectionResponse.json();

    // Fetch metadata
    const metadataResponse = await fetch(
      `/api/v1/content/topics/${topicId}/sections/${sectionId}/metadata/`,
    );
    const metadataData = await metadataResponse.json();

    if (sectionData.success && metadataData.success) {
      const section = sectionData.data;
      const metadata = metadataData.data[0] || null;

      return {
        ...section,
        metadata: metadata,
      };
    } else {
      throw new Error("Failed to fetch section or metadata");
    }
  } catch (error) {
    console.error("Error:", error);
    throw error;
  }
}

// Usage
const topicId = "01JDQKTOPIC00000000001";
const sectionId = "01JDQKSECTION0000000001";
getSectionWithMetadata(topicId, sectionId)
  .then((sectionWithMetadata) => {
    console.log("Section:", sectionWithMetadata);
    if (sectionWithMetadata.metadata) {
      console.log("Icon:", sectionWithMetadata.metadata.icon);
    }
  })
  .catch((error) => {
    console.error("Error:", error);
  });
```

### 4. Get All Sections with Metadata for a Topic

```javascript
async function getTopicSectionsWithMetadata(topicId) {
  try {
    // Fetch sections
    const sectionsResponse = await fetch(
      `/api/v1/content/topics/${topicId}/sections/`,
    );
    const sectionsData = await sectionsResponse.json();

    if (!sectionsData.success) {
      throw new Error("Failed to fetch sections");
    }

    // Fetch metadata for each section
    const sectionsWithMetadata = await Promise.all(
      sectionsData.data.map(async (section) => {
        const metadataResponse = await fetch(
          `/api/v1/content/topics/${topicId}/sections/${section.id}/metadata/`,
        );
        const metadataData = await metadataResponse.json();

        return {
          ...section,
          metadata: metadataData.success && metadataData.data.length > 0
            ? metadataData.data[0]
            : null,
        };
      }),
    );

    return sectionsWithMetadata;
  } catch (error) {
    console.error("Error:", error);
    throw error;
  }
}

// Usage
const topicId = "01JDQKTOPIC00000000001";
getTopicSectionsWithMetadata(topicId)
  .then((sections) => {
    sections.forEach((section) => {
      console.log(`Section: ${section.name_en}`);
      if (section.metadata) {
        console.log(`  Icon: ${section.metadata.icon}`);
      }
    });
  })
  .catch((error) => {
    console.error("Error:", error);
  });
```

---

## Notes

1. **Public Access**: This endpoint does not require authentication. It's designed for public consumption.

2. **Published Sections Only**: Only metadata for published sections is returned. If a section is not published (draft, submitted, or in-review), or if the parent topic is not published, the endpoint returns an empty array.

3. **Read-Only**: This is a read-only endpoint. No create, update, or delete operations are available.

4. **Nested Structure**: Section metadata is accessed via the nested URL structure under topics and sections. Both the topic and section must be published for metadata to be accessible.

5. **OneToOne Relationship**: Each section can have only one metadata record. The list endpoint returns an array, but it typically contains zero or one item.

6. **Empty Array Behavior**: 
   - Returns empty array if section has no metadata
   - Returns empty array if section exists but is not published
   - Returns empty array if topic exists but is not published
   - Returns empty array if section does not belong to the specified topic
   - Returns empty array if section or topic does not exist (no 404 error)

7. **Versioning**: The system uses versioning for sections. Only metadata for the latest published version of a section is returned.

8. **Section role**: The Ministry Planning Indicators (MPI) section is identified by `section_role=ministry_planning_indicators`. Public clients can resolve it without a topic id via **GET** `/api/v1/content/sections/ministry-planning-indicators/` (see Section Public API documentation).

9. **Icon Field**: The `icon` field contains a Lucide icon name that can be used to display icons in the frontend.

10. **Parent Topic Requirement**: 
   - Sections are always accessed via their parent topic
   - The topic must exist and be published
   - If the topic is not published, section metadata is not accessible

11. All datetime fields are in ISO 8601 format (UTC)

12. Metadata IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)

13. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: [...]}`
    - Error responses: `{success: false, error: ...}`

14. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error

15. **No Pagination**: This endpoint does not support pagination. Since metadata is OneToOne with sections, the response typically contains zero or one item.

16. **404 vs Empty Array**: 
    - If the topic or section does not exist or is not published, the endpoint returns an empty array (not a 404 error)
    - This allows frontend to gracefully handle cases where metadata doesn't exist

17. **Nested URL Structure**: The endpoint follows the nested structure `/topics/<topic_id>/sections/<section_id>/metadata/` to maintain consistency with the content hierarchy.
