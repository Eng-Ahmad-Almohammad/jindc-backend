# Folder Admin List & Create API Documentation

This document describes the admin Folder list and create endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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

## Folder Admin Endpoints

### 1. List Folders

**GET** `/admin/folders/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.read_contentnode` with `EMPLOYEE` access context

List all folders with pagination, filtering, and search capabilities.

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

  - Search term to filter folders
  - Optional, can be empty
  - Performs case-insensitive partial match on:
    - `name_en`
    - `name_ar`
    - `description_en`
    - `description_ar`
  - No error codes (optional field)

- `workflow_status` (String)

  - Filter by workflow status from Folder perspective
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
  - Valid values: `"folder"`
  - Default: `"folder"` (automatically set)
  - No error codes (optional field)

- `parent_id` (String)

  - Filter by parent ContentNode ID
  - Optional
  - Exact match filter on parent ID
  - Must be a valid ContentNode ID (ULID format)
  - Useful for filtering folders by their parent section ID
  - Example: `?parent_id=01JDQKSECTION0000000001`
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

   - `published`: includes latest published Folder versions only
   - `draft`: includes Folders with no workflow instance and returned-to-submitter Folders (workflow status=`draft`)
   - `submitted`: includes Folders with workflow status=`submitted`
   - `under_review`: includes Folders with workflow status in `active`, `paused`
   - `rejected`: includes Folders with workflow status=`cancelled`

2. **Search**:

   - Searches across multiple fields using OR logic
   - Case-insensitive partial matching

3. **Pagination**:
   - Uses limit/offset pagination
   - Response includes `count`, `next`, `previous`, and `results`

4. **Parent Filtering**:
   - `parent_id`: Filters folders by their parent ContentNode ID
   - Useful for getting all folders under a specific section

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 25,
    "next": "http://example.com/api/v1/content/admin/folders/?limit=20&offset=20",
    "previous": null,
    "results": [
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
        "status": "draft",
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      }
    ]
  }
}
```

**Field Descriptions:**

- `count`: Integer - Total number of folders matching the filters
- `next`: String (nullable) - URL to the next page of results, or `null` if no next page
- `previous`: String (nullable) - URL to the previous page of results, or `null` if no previous page
- `results`: Array - List of folder objects
  - `id`: String (ULID) - Unique identifier for the folder
  - `type`: String - Content node type, always `"folder"` for folders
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
  - `status`: String - Folder workflow status:
    - `"draft"` when Folder has no workflow instance or was returned to submitter
    - `"submitted"` when waiting for claim
    - `"active"` / `"paused"` during review
    - `"completed"` when published
    - `"cancelled"` when rejected
  - `created_at`: String - ISO 8601 datetime
  - `updated_at`: String - ISO 8601 datetime

---

### 2. Create Folder

**POST** `/admin/folders/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.write_contentnode` with `EMPLOYEE` access context

Create a new folder. Folders must have a section as their parent.

**Request Body:**

```json
{
  "name_en": "Annual Reports",
  "name_ar": "التقارير السنوية",
  "description_en": "Annual statistical reports",
  "description_ar": "التقارير الإحصائية السنوية",
  "parent": "01JDQKSECTION0000000001",
  "metadata": {}
}
```

**Validation Rules:**

#### Required Fields:

- `name_en` (String)

  - Must be provided
  - Maximum length: 255 characters
  - Must be unique among all folders (case-sensitive)
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."
    - Custom validation: "A folder with this English name already exists."

- `name_ar` (String)

  - Must be provided
  - Maximum length: 255 characters
  - Must be unique among all folders (case-sensitive)
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."
    - Custom validation: "A folder with this Arabic name already exists."

- `parent` (String, required)

  - Must be provided
  - Must be a valid section ID (ULID format)
  - The parent must exist and have `type="section"`
  - Error codes:
    - `required`: "This field is required."
    - `does_not_exist`: "Invalid pk \"<id>\" - object does not exist."
    - `invalid_parent`: "Folders must have a section parent."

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

- `type` - Always set to `"folder"` automatically
- `id` - Auto-generated ULID
- `created_at` - Auto-generated timestamp
- `updated_at` - Auto-generated timestamp

#### Business Rules:

1. **Name Uniqueness**:
   - English and Arabic names must be unique among all folders
   - Uniqueness is checked separately for each language

2. **Parent Constraint**:
   - Folders must have a section parent
   - The parent must exist and have `type="section"`
   - If parent is not a section, validation error is raised

3. **Type Immutability**:
   - Type is automatically set to `"folder"` and cannot be changed

4. **Creator Tracking**:
   - `created_by` is automatically set to the authenticated user

**Response (201 Created):**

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
        "detail": "Folders must have a section parent."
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

### 1. List All Folders with Pagination

```javascript
fetch("/api/v1/content/admin/folders/?limit=10&offset=0", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Folders:", data.data.results);
    console.log("Total:", data.data.count);
  });
```

### 2. Search Folders by Name

```javascript
const searchTerm = "reports";
fetch(`/api/v1/content/admin/folders/?search=${searchTerm}`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Matching folders:", data.data.results);
  });
```

### 3. Filter by Workflow Status

```javascript
fetch("/api/v1/content/admin/folders/?workflow_status=draft", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Draft folders:", data.data.results);
  });
```

### 4. Filter by Parent Section

```javascript
const sectionId = "01JDQKSECTION0000000001";
fetch(`/api/v1/content/admin/folders/?parent_id=${sectionId}`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Folders for section:", data.data.results);
  });
```

### 5. Combined Filters and Search

```javascript
fetch(
  "/api/v1/content/admin/folders/?search=reports&workflow_status=published&parent_id=01JDQKSECTION0000000001&limit=20&offset=0",
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  }
)
  .then((response) => response.json())
  .then((data) => {
    console.log("Filtered folders:", data.data.results);
  });
```

### 6. Create a Folder

```javascript
const folderData = {
  name_en: "Annual Reports",
  name_ar: "التقارير السنوية",
  description_en: "Annual statistical reports",
  description_ar: "التقارير الإحصائية السنوية",
  parent: "01JDQKSECTION0000000001", // Section ID
  metadata: {},
};

fetch("/api/v1/content/admin/folders/", {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(folderData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Folder created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Folder IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. The endpoint requires `EMPLOYEE` access context
4. Permissions required:
   - `content.contentnode.read_contentnode` for GET requests
   - `content.contentnode.write_contentnode` for POST requests
5. Response format uses limit/offset pagination
6. Search is case-insensitive and performs partial matching across multiple fields
7. Folders must have a section parent (required field)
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
13. Folders are child nodes of sections and cannot exist without a parent section
14. Folders don't have metadata (unlike topics and sections)
15. Datasets are associated with folders but are not children in the ContentNode hierarchy
