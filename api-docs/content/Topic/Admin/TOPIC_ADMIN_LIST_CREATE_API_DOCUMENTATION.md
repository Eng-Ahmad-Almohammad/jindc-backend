# Topic Admin List & Create API Documentation

This document describes the admin Topic list and create endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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
- **Access Context**: Must be `EMPLOYEE` context
- **Permissions**:
  - `content.contentnode.read_contentnode` for GET requests
  - `content.contentnode.write_contentnode` for POST requests

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Topic Admin Endpoints

### 1. List Topics

**GET** `/admin/topics/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.read_contentnode` with `EMPLOYEE` access context

List all topics with pagination, filtering, and search capabilities.

**Query Parameters:**

#### Pagination Parameters:

- `limit` (Integer)

  - Maximum number of results to return
  - Default: `20`
  - Must be positive integer (> 0)
  - If invalid or missing, defaults to 20

- `offset` (Integer)
  - Number of results to skip before starting to return results
  - Default: `0`
  - Must be non-negative integer (>= 0)
  - If invalid or missing, defaults to 0

#### Filter Parameters:

- `search` (String)

  - Search term to filter topics
  - Optional, can be empty
  - Performs case-insensitive partial match on:
    - `name_en`
    - `name_ar`
    - `description_en`
    - `description_ar`
  - No error codes (optional field)

- `workflow_status` (String)

  - Filter by workflow status from Topic perspective
  - Optional
  - Valid values:
    - `"published"`: completed workflow
    - `"draft"`: no workflow instance yet OR returned to submitter
    - `"submitted"`: submitted and waiting to be claimed
    - `"under_review"`: active or paused workflow
    - `"rejected"`: cancelled workflow
  - Example: `?workflow_status=draft`

- `parent_id` (String)

  - Filter by parent ContentNode ID
  - Optional
  - Exact match filter on parent ID
  - Must be a valid ContentNode ID (ULID format)
  - For topics, this will typically return empty results as topics have no parent
  - Example: `?parent_id=01JDQKTOPIC00000000001`
  - No error codes (optional field)

**Validation Rules:**

#### Query Parameter Validation:

1. **Pagination Validation**:

   - `limit`: Must be positive integer. Invalid values default to 20
   - `offset`: Must be non-negative integer. Invalid values default to 0

2. **Search Validation**:

   - Optional parameter
   - Empty strings are treated as no search
   - Whitespace is trimmed

3. **Filter Validation**:
   - `workflow_status`: Must be one of: `"published"`, `"draft"`, `"submitted"`, `"under_review"`, `"rejected"` (if provided)
   - `parent_id`: Must be a valid ContentNode ID (ULID format) if provided

#### Business Rules:

1. **Workflow Status Filtering**:

   - `published`: includes latest published Topic versions only
   - `draft`: includes Topics with no workflow instance and returned-to-submitter Topics (workflow status=`draft`)
   - `submitted`: includes Topics with workflow status=`submitted`
   - `under_review`: includes Topics with workflow status in `active`, `paused`
   - `rejected`: includes Topics with workflow status=`cancelled`

2. **Search**:

   - Searches across multiple fields using OR logic
   - Case-insensitive partial matching

3. **Pagination**:
   - Uses limit/offset pagination
   - Response includes `count`, `next`, `previous`, and `results`

4. **Parent Filtering**:
   - `parent_id`: Filters topics by their parent ContentNode ID
   - For topics, this will typically return empty results as topics are top-level nodes with no parent

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 25,
    "next": "http://example.com/api/v1/content/admin/topics/?limit=20&offset=20",
    "previous": null,
    "results": [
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
        "status": "draft",
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      }
    ]
  }
}
```

**Field Descriptions:**

- `count`: Integer - Total number of topics matching the filters
- `next`: String (nullable) - URL to the next page of results, or `null` if no next page
- `previous`: String (nullable) - URL to the previous page of results, or `null` if no previous page
- `results`: Array - List of topic objects
  - `id`: String (ULID) - Unique identifier for the topic
  - `type`: String - Content node type, always `"topic"` for topics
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
  - `status`: String - Topic workflow status:
    - `"draft"` when Topic has no workflow instance or was returned to submitter
    - `"submitted"` when waiting for claim
    - `"active"` / `"paused"` during review
    - `"completed"` when published
    - `"cancelled"` when rejected
  - `created_at`: String - ISO 8601 datetime
  - `updated_at`: String - ISO 8601 datetime

---

### 2. Create Topic

**POST** `/admin/topics/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.write_contentnode` with `EMPLOYEE` access context

Create a new topic. Topics are top-level content nodes and cannot have a parent.

**Request Body:**

```json
{
  "name_en": "Demographics",
  "name_ar": "التركيبة السكانية",
  "description_en": "Demographic statistics and information",
  "description_ar": "إحصائيات ومعلومات التركيبة السكانية",
  "metadata": {}
}
```

**Validation Rules:**

#### Required Fields:

- `name_en` (String)

  - Must be provided
  - Maximum length: 255 characters
  - Must be unique among all topics (case-sensitive)
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."
    - Custom validation: "A topic with this English name already exists."

- `name_ar` (String)

  - Must be provided
  - Maximum length: 255 characters
  - Must be unique among all topics (case-sensitive)
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."
    - Custom validation: "A topic with this Arabic name already exists."

#### Optional Fields:

- `description_en` (String)

  - Optional
  - Maximum length: 1000 characters
  - Error codes:
    - `max_length`: "Ensure this field has no more than 1000 characters."

- `description_ar` (String)

  - Optional
  - Maximum length: 1000 characters
  - Error codes:
    - `max_length`: "Ensure this field has no more than 1000 characters."

- `metadata` (Object)

  - Optional
  - JSON object for additional metadata
  - Default: `{}`
  - No validation errors (free-form JSON)

#### Read-Only Fields (Cannot be set):

- `type` - Always set to `"topic"` automatically
- `parent` - Always set to `null` for topics (cannot be provided)
- `id` - Auto-generated ULID
- `created_at` - Auto-generated timestamp
- `updated_at` - Auto-generated timestamp

#### Business Rules:

1. **Name Uniqueness**:
   - English and Arabic names must be unique among all topics
   - Uniqueness is checked separately for each language

2. **Parent Constraint**:
   - Topics cannot have a parent (top-level nodes)
   - If `parent` is provided in request, it will be ignored and set to `null`

3. **Type Immutability**:
   - Type is automatically set to `"topic"` and cannot be changed

4. **Creator Tracking**:
   - `created_by` is automatically set to the authenticated user

**Response (201 Created):**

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
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Responses:**

#### 400 Bad Request - Validation Error:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "name_en",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

#### 400 Bad Request - Duplicate Name:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "name_en",
        "code": "invalid",
        "detail": "A topic with this English name already exists."
      }
    ]
  }
}
```

#### 400 Bad Request - Invalid Parent:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "parent",
        "code": "invalid",
        "detail": "Topics cannot have a parent."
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

### 1. List All Topics with Pagination

```javascript
fetch("/api/v1/content/admin/topics/?limit=10&offset=0", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Topics:", data.data.results);
    console.log("Total:", data.data.count);
  });
```

### 2. Search Topics by Name

```javascript
const searchTerm = "demographics";
fetch(`/api/v1/content/admin/topics/?search=${searchTerm}`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Matching topics:", data.data.results);
  });
```

### 3. Filter by Workflow Status

```javascript
fetch("/api/v1/content/admin/topics/?workflow_status=draft", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Draft topics:", data.data.results);
  });
```

### 4. Filter by Parent ID

```javascript
const parentId = "01JDQKTOPIC00000000001";
fetch(`/api/v1/content/admin/topics/?parent_id=${parentId}`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Topics with parent:", data.data.results);
    // Note: Topics typically have no parent, so this will usually return empty results
  });
```

### 5. Combined Filters and Search

```javascript
fetch(
  "/api/v1/content/admin/topics/?search=demographics&workflow_status=published&limit=20&offset=0",
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  }
)
  .then((response) => response.json())
  .then((data) => {
    console.log("Filtered topics:", data.data.results);
  });
```

### 6. Create a Topic

```javascript
const topicData = {
  name_en: "Demographics",
  name_ar: "التركيبة السكانية",
  description_en: "Demographic statistics and information",
  description_ar: "إحصائيات ومعلومات التركيبة السكانية",
  metadata: {},
};

fetch("/api/v1/content/admin/topics/", {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(topicData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Topic created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Topic IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. The endpoint requires `EMPLOYEE` access context
4. Permissions required:
   - `content.contentnode.read_contentnode` for GET requests
   - `content.contentnode.write_contentnode` for POST requests
5. Response format uses limit/offset pagination
6. Search is case-insensitive and performs partial matching across multiple fields
7. Topics are top-level nodes and cannot have a parent
8. Name uniqueness is enforced separately for English and Arabic names
9. `workflow_status` filter values:
   - `published`: completed workflow
   - `draft`: no workflow instance OR returned to submitter
   - `submitted`: submitted and waiting to be claimed
   - `under_review`: active or paused workflow
   - `rejected`: cancelled workflow
10. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
11. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
12. The `created_by` field is automatically set to the authenticated user but is not returned in the response
