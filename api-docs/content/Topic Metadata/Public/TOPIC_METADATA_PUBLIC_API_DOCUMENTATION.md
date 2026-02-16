# Topic Metadata Public API Documentation

This document describes the public Topic Metadata endpoint and its validation rules. Use this as a reference for frontend validation implementation.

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

The endpoint uses `AllowAny` permission, meaning it can be accessed without authentication tokens. Only metadata for published topics is returned.

---

## Topic Metadata Public Endpoints

### Get Topic Metadata

**GET** `/topics/<topic_id>/metadata/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Get metadata for a specific published topic. Returns an array (typically one item since metadata is OneToOne with topic). Only returns metadata if the topic is published.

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

- `id`: String (ULID) - Unique identifier for the metadata
- `node`: String (ULID) - Topic ID this metadata belongs to
- `icon`: String - Lucide icon name (e.g., "users", "home", "settings")
- `created_at`: String - ISO 8601 datetime
- `updated_at`: String - ISO 8601 datetime

**Empty Response (200 OK):**

If the topic has no metadata or the topic is not published, an empty array is returned:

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

## Example Use Cases

### 1. Get Topic Metadata

```javascript
const topicId = "01JDQKTOPIC00000000001";
fetch(`/api/v1/content/topics/${topicId}/metadata/`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Topic metadata:", data.data);
      // Returns array (typically one item or empty)
      if (data.data.length > 0) {
        console.log("Icon:", data.data[0].icon);
      }
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Check if Topic Has Metadata

```javascript
const topicId = "01JDQKTOPIC00000000001";
fetch(`/api/v1/content/topics/${topicId}/metadata/`, {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const hasMetadata = data.data.length > 0;
      if (hasMetadata) {
        console.log("Topic has metadata:", data.data[0]);
      } else {
        console.log("Topic has no metadata");
      }
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Display Topic with Metadata

```javascript
async function getTopicWithMetadata(topicId) {
  try {
    // Fetch topic
    const topicResponse = await fetch(
      `/api/v1/content/topics/${topicId}/`,
    );
    const topicData = await topicResponse.json();

    // Fetch metadata
    const metadataResponse = await fetch(
      `/api/v1/content/topics/${topicId}/metadata/`,
    );
    const metadataData = await metadataResponse.json();

    if (topicData.success && metadataData.success) {
      const topic = topicData.data;
      const metadata = metadataData.data[0] || null;

      return {
        ...topic,
        metadata: metadata,
      };
    } else {
      throw new Error("Failed to fetch topic or metadata");
    }
  } catch (error) {
    console.error("Error:", error);
    throw error;
  }
}

// Usage
const topicId = "01JDQKTOPIC00000000001";
getTopicWithMetadata(topicId)
  .then((topicWithMetadata) => {
    console.log("Topic:", topicWithMetadata);
    if (topicWithMetadata.metadata) {
      console.log("Icon:", topicWithMetadata.metadata.icon);
    }
  })
  .catch((error) => {
    console.error("Error:", error);
  });
```

---

## Notes

1. **Public Access**: This endpoint does not require authentication. It's designed for public consumption.

2. **Published Topics Only**: Only metadata for published topics is returned. If a topic is not published (draft, submitted, or in-review), the endpoint returns an empty array.

3. **Read-Only**: This is a read-only endpoint. No create, update, or delete operations are available.

4. **OneToOne Relationship**: Each topic can have only one metadata record. The list endpoint returns an array, but it typically contains zero or one item.

5. **Empty Array Behavior**: 
   - Returns empty array if topic has no metadata
   - Returns empty array if topic exists but is not published
   - Returns empty array if topic does not exist (no 404 error)

6. **Versioning**: The system uses versioning for topics. Only metadata for the latest published version of a topic is returned.

7. **Icon Field**: The `icon` field contains a Lucide icon name that can be used to display icons in the frontend.

8. All datetime fields are in ISO 8601 format (UTC)

9. Metadata IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)

10. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: [...]}`
    - Error responses: `{success: false, error: ...}`

11. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error

12. **No Pagination**: This endpoint does not support pagination. Since metadata is OneToOne with topics, the response typically contains zero or one item.

13. **404 vs Empty Array**: 
    - If the topic does not exist or is not published, the endpoint returns an empty array (not a 404 error)
    - This allows frontend to gracefully handle cases where metadata doesn't exist
