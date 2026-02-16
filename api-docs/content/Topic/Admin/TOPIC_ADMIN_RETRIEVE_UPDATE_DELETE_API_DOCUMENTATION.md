# Topic Admin Retrieve, Update & Delete API Documentation

This document describes the admin Topic retrieve, update, and delete endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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
  - `content.contentnode.write_contentnode` for PUT/PATCH requests
  - `content.contentnode.write_contentnode` for DELETE requests

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Topic Admin Endpoints

### 1. Retrieve Topic

**GET** `/admin/topics/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.read_contentnode` with `EMPLOYEE` access context

Retrieve a specific topic by its ID.

**Path Parameters:**

- `id` (String, required)
  - Topic ID (ULID format)
  - Must be a valid topic ID that exists in the system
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
            "datasets": [],
            "dashboards": []
          }
        ],
        "dashboards": []
      }
    ],
    "status": "draft",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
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
- `status`: String - Topic workflow status:
  - `"draft"` when Topic has no workflow instance or was returned to submitter
  - `"submitted"` when waiting for claim
  - `"active"` / `"paused"` during review
  - `"completed"` when published
  - `"cancelled"` when rejected
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

**Error Responses:**

#### 404 Not Found - Topic does not exist:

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

### 2. Update Topic

**PUT** `/admin/topics/<id>/` (Full Update)

**PATCH** `/admin/topics/<id>/` (Partial Update)

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.write_contentnode` with `EMPLOYEE` access context

Update a specific topic. PUT requires all fields, PATCH allows partial updates.

**Workflow rule:** Topic cannot be updated while workflow status is `submitted`, `active`, or `paused`. If the topic is published (status=`completed`), updating will create a new version.

**Path Parameters:**

- `id` (String, required)
  - Topic ID (ULID format)
  - Must be a valid topic ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Request Body:**

#### PUT (Full Update) - All fields required:

```json
{
  "name_en": "Updated Demographics",
  "name_ar": "التركيبة السكانية المحدثة",
  "description_en": "Updated demographic statistics and information",
  "description_ar": "إحصائيات ومعلومات التركيبة السكانية المحدثة",
  "metadata": {
    "custom_field": "value"
  }
}
```

#### PATCH (Partial Update) - Only include fields to update:

```json
{
  "name_en": "Updated Demographics",
  "description_en": "Updated demographic statistics"
}
```

**Validation Rules:**

#### Required Fields (PUT only):

- `name_en` (String)
  - Required for PUT, optional for PATCH
  - Maximum length: 255 characters
  - Must be unique among all topics (case-sensitive)
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."
    - Custom validation: "A topic with this English name already exists."

- `name_ar` (String)
  - Required for PUT, optional for PATCH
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
  - Error codes: None (free-form JSON)

#### Read-Only Fields (Cannot be updated):

- `id` - Topic identifier
- `type` - Always `"topic"` (cannot be changed)
- `parent` - Always `null` for topics (cannot be changed)
- `created_at` - Creation timestamp
- `updated_at` - Last update timestamp (automatically updated)
- `status` - Workflow status (read-only)

#### Business Rules:

1. **Name Uniqueness** (if `name_en` or `name_ar` is provided):
   - English and Arabic names must be unique among all topics
   - Uniqueness is checked separately for each language
   - Current topic is excluded from uniqueness check

2. **Parent Constraint**:
   - Topics cannot have a parent
   - If `parent` is provided in request, it will be ignored

3. **Type Immutability**:
   - Type cannot be changed after creation
   - Always remains `"topic"`

4. **Partial Update (PATCH)**:
   - Only provided fields are updated
   - Omitted fields remain unchanged

5. **Full Update (PUT)**:
   - All fields must be provided
   - Missing fields will cause validation errors

6. **Workflow Status Restrictions**:
   - Cannot update if workflow status is `submitted`, `active`, or `paused`
   - Error code: `workflow_active`
   - Error message: "Cannot update content node while it is in workflow review. Withdraw or cancel the workflow first."

7. **Versioning for Published Topics**:
   - If topic is published (status=`completed`), updating creates a new version
   - Previous version is archived
   - New version starts workflow from beginning
   - Response returns the new version

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKTOPIC00000000001",
    "type": "topic",
    "name_en": "Updated Demographics",
    "name_ar": "التركيبة السكانية المحدثة",
    "description_en": "Updated demographic statistics and information",
    "description_ar": "إحصائيات ومعلومات التركيبة السكانية المحدثة",
    "parent": null,
    "metadata": {
      "custom_field": "value"
    },
    "children_count": 5,
    "folder_count": 0,
    "dataset_count": 0,
    "topic_metadata": {
      "id": "01JDQKMETA00000000001",
      "icon": "users",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    "children_hierarchy": [],
    "status": "draft",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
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

#### 400 Bad Request - Workflow Active:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "detail",
        "code": "workflow_active",
        "detail": "Cannot update content node while it is in workflow review. Withdraw or cancel the workflow first."
      }
    ]
  }
}
```

#### 404 Not Found - Topic does not exist:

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

### 3. Delete Topic

**DELETE** `/admin/topics/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.write_contentnode` with `EMPLOYEE` access context

Delete a specific topic. This will also delete all associated sections, folders, and metadata (cascade delete).

**Workflow rule:** Topic cannot be deleted while workflow status is `submitted`, `active`, or `paused`.

**Path Parameters:**

- `id` (String, required)
  - Topic ID (ULID format)
  - Must be a valid topic ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (204 No Content):**

Empty response body on successful deletion.

**Error Responses:**

#### 400 Bad Request - Workflow Active:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "detail",
        "code": "workflow_active",
        "detail": "Cannot delete content node while it is in workflow review. Cancel or withdraw the workflow first."
      }
    ]
  }
}
```

#### 404 Not Found - Topic does not exist:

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

### 1. Retrieve a Topic

```javascript
const topicId = "01JDQKTOPIC00000000001";
fetch(`/api/v1/content/admin/topics/${topicId}/`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Topic:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Update a Topic (Full Update - PUT)

```javascript
const topicId = "01JDQKTOPIC00000000001";
const updateData = {
  name_en: "Updated Demographics",
  name_ar: "التركيبة السكانية المحدثة",
  description_en: "Updated demographic statistics and information",
  description_ar: "إحصائيات ومعلومات التركيبة السكانية المحدثة",
  metadata: {
    custom_field: "value",
  },
};

fetch(`/api/v1/content/admin/topics/${topicId}/`, {
  method: "PUT",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(updateData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Topic updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Partial Update a Topic (PATCH)

```javascript
const topicId = "01JDQKTOPIC00000000001";
const partialUpdate = {
  name_en: "New Name",
  description_en: "New description",
};

fetch(`/api/v1/content/admin/topics/${topicId}/`, {
  method: "PATCH",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(partialUpdate),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Topic partially updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Delete a Topic

```javascript
const topicId = "01JDQKTOPIC00000000001";
fetch(`/api/v1/content/admin/topics/${topicId}/`, {
  method: "DELETE",
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => {
    if (response.status === 204) {
      console.log("Topic deleted successfully");
    } else {
      return response.json().then((data) => {
        console.error("Error:", data.error);
      });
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
   - `content.contentnode.write_contentnode` for PUT/PATCH requests
   - `content.contentnode.write_contentnode` for DELETE requests
5. **PUT vs PATCH**:
   - PUT requires all fields (full update)
   - PATCH allows partial updates (only provided fields are updated)
6. **Read-only fields**: `id`, `type`, `parent`, `created_at`, `updated_at`, `status` cannot be updated via this endpoint
7. **Name uniqueness**: English and Arabic names must be unique among all topics (checked separately)
8. **Topics cannot have a parent**: Parent is always `null` for topics
9. **Cascade delete**: Deleting a topic also deletes all associated sections, folders, and metadata
10. **Workflow restrictions**: Topics cannot be updated/deleted while they are in active workflow review (`submitted`, `active`, or `paused`)
11. **Versioning**: Updating a published topic creates a new version and archives the previous version
12. **Ownership**: Update/delete operations require ownership (creator) or appropriate permissions
13. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
14. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
