# Section Admin List & Create API Documentation

This document describes the admin Section list and create endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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

## Section Admin Endpoints

### 1. List Sections

**GET** `/admin/sections/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.read_contentnode` with `EMPLOYEE` access context

List all sections with pagination, filtering, and search capabilities.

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

  - Search term to filter sections
  - Optional, can be empty
  - Performs case-insensitive partial match on:
    - `name_en`
    - `name_ar`
    - `description_en`
    - `description_ar`
  - No error codes (optional field)

- `workflow_status` (String)

  - Filter by workflow status from Section perspective
  - Optional
  - Valid values:
    - `"published"`: completed workflow
    - `"draft"`: no workflow instance yet OR returned to submitter
    - `"submitted"`: submitted and waiting to be claimed
    - `"under_review"`: active or paused workflow
    - `"rejected"`: cancelled workflow
  - Example: `?workflow_status=draft`

- `type` (String)

  - Filter by content node type
  - Optional
  - Valid values: `"section"`
  - Default: `"section"` (automatically set)
  - No error codes (optional field)

- `parent_id` (String)

  - Filter by parent ContentNode ID
  - Optional
  - Exact match filter on parent ID
  - Must be a valid ContentNode ID (ULID format)
  - Useful for filtering sections by their parent topic ID
  - Example: `?parent_id=01JDQKTOPIC00000000001`
  - No error codes (optional field)

- `section_role` (String)

  - Filter sections by linked **`SectionMetadata.section_role`**
  - Optional
  - Valid values: `standard`, `ministry_planning_indicators`
  - Example: `?section_role=ministry_planning_indicators` returns the MPI section row(s) in the admin list (typically one), without needing other filters
  - No error codes (optional field; invalid choice may return empty results depending on filter behavior)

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
  - `section_role`: Must be `standard` or `ministry_planning_indicators` if provided

#### Business Rules:

1. **Workflow Status Filtering**:

   - `published`: includes latest published Section versions only
   - `draft`: includes Sections with no workflow instance and returned-to-submitter Sections (workflow status=`draft`)
   - `submitted`: includes Sections with workflow status=`submitted`
   - `under_review`: includes Sections with workflow status in `active`, `paused`
   - `rejected`: includes Sections with workflow status=`cancelled`

2. **Search**:

   - Searches across multiple fields using OR logic
   - Case-insensitive partial matching

3. **Pagination**:
   - Uses limit/offset pagination
   - Response includes `count`, `next`, `previous`, and `results`

4. **Parent Filtering**:
   - `parent_id`: Filters sections by their parent ContentNode ID
   - Useful for getting all sections under a specific topic

5. **Section role filtering**:
   - `section_role`: Restricts results to sections whose metadata has the given role
   - Sections without metadata are excluded when this filter is used

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 25,
    "next": "http://example.com/api/v1/content/admin/sections/?limit=20&offset=20",
    "previous": null,
    "results": [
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
        "status": "draft",
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      }
    ]
  }
}
```

**Field Descriptions:**

- `count`: Integer - Total number of sections matching the filters
- `next`: String (nullable) - URL to the next page of results, or `null` if no next page
- `previous`: String (nullable) - URL to the previous page of results, or `null` if no previous page
- `results`: Array - List of section objects
  - `id`: String (ULID) - Unique identifier for the section
  - `type`: String - Content node type, always `"section"` for sections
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
  - `topic_metadata`: Always `null` for sections
  - `section_metadata`: Object or `null` — `{ id, section_role, icon }` when metadata exists
  - `status`: String - Section workflow status:
    - `"draft"` when Section has no workflow instance or was returned to submitter
    - `"submitted"` when waiting for claim
    - `"active"` / `"paused"` during review
    - `"completed"` when published
    - `"cancelled"` when rejected
  - `created_at`: String - ISO 8601 datetime
  - `updated_at`: String - ISO 8601 datetime

---

### 2. Create Section

**POST** `/admin/sections/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.write_contentnode` with `EMPLOYEE` access context

Create a new section. Sections must have a topic as their parent.

**Request Body:**

```json
{
  "name_en": "Population Growth",
  "name_ar": "نمو السكان",
  "description_en": "Population growth statistics",
  "description_ar": "إحصائيات نمو السكان",
  "parent": "01JDQKTOPIC00000000001",
  "metadata": {}
}
```

**Validation Rules:**

#### Required Fields:

- `name_en` (String)

  - Must be provided
  - Maximum length: 255 characters
  - Must be unique among all sections (case-sensitive)
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."
    - Custom validation: "A section with this English name already exists."

- `name_ar` (String)

  - Must be provided
  - Maximum length: 255 characters
  - Must be unique among all sections (case-sensitive)
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."
    - Custom validation: "A section with this Arabic name already exists."

- `parent` (String, required)

  - Must be provided
  - Must be a valid topic ID (ULID format)
  - The parent must exist and have `type="topic"`
  - Error codes:
    - `required`: "This field is required."
    - `does_not_exist`: "Invalid pk \"<id>\" - object does not exist."
    - `invalid_parent`: "Sections must have a topic parent."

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

- `type` - Always set to `"section"` automatically
- `id` - Auto-generated ULID
- `created_at` - Auto-generated timestamp
- `updated_at` - Auto-generated timestamp

#### Business Rules:

1. **Name Uniqueness**:
   - English and Arabic names must be unique among all sections
   - Uniqueness is checked separately for each language

2. **Parent Constraint**:
   - Sections must have a topic parent
   - The parent must exist and have `type="topic"`
   - If parent is not a topic, validation error is raised

3. **Type Immutability**:
   - Type is automatically set to `"section"` and cannot be changed

4. **Creator Tracking**:
   - `created_by` is automatically set to the authenticated user

**Response (201 Created):**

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

#### 400 Bad Request - Invalid Parent:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "parent",
        "code": "invalid_parent",
        "detail": "Sections must have a topic parent."
      }
    ]
  }
}
```

#### 400 Bad Request - Parent Does Not Exist:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "parent",
        "code": "does_not_exist",
        "detail": "Invalid pk \"<id>\" - object does not exist."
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

### 1. List All Sections with Pagination

```javascript
fetch("/api/v1/content/admin/sections/?limit=10&offset=0", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Sections:", data.data.results);
    console.log("Total:", data.data.count);
  });
```

### 2. Search Sections by Name

```javascript
const searchTerm = "population";
fetch(`/api/v1/content/admin/sections/?search=${searchTerm}`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Matching sections:", data.data.results);
  });
```

### 3. Filter by Workflow Status

```javascript
fetch("/api/v1/content/admin/sections/?workflow_status=draft", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Draft sections:", data.data.results);
  });
```

### 4. Filter by Section Role (e.g. MPI)

```javascript
fetch("/api/v1/content/admin/sections/?section_role=ministry_planning_indicators", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("MPI section(s):", data.data.results);
  });
```

### 5. Filter by Parent Topic

```javascript
const topicId = "01JDQKTOPIC00000000001";
fetch(`/api/v1/content/admin/sections/?parent_id=${topicId}`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Sections for topic:", data.data.results);
  });
```

### 6. Combined Filters and Search

```javascript
fetch(
  "/api/v1/content/admin/sections/?search=population&workflow_status=published&parent_id=01JDQKTOPIC00000000001&limit=20&offset=0",
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  }
)
  .then((response) => response.json())
  .then((data) => {
    console.log("Filtered sections:", data.data.results);
  });
```

### 7. Create a Section

```javascript
const sectionData = {
  name_en: "Population Growth",
  name_ar: "نمو السكان",
  description_en: "Population growth statistics",
  description_ar: "إحصائيات نمو السكان",
  parent: "01JDQKTOPIC00000000001", // Topic ID
  metadata: {},
};

fetch("/api/v1/content/admin/sections/", {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(sectionData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Section created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Section IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. The endpoint requires `EMPLOYEE` access context
4. Permissions required:
   - `content.contentnode.read_contentnode` for GET requests
   - `content.contentnode.write_contentnode` for POST requests
5. Response format uses limit/offset pagination
6. Search is case-insensitive and performs partial matching across multiple fields
7. Sections must have a topic parent (required field)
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
13. Sections are child nodes of topics and cannot exist without a parent topic
