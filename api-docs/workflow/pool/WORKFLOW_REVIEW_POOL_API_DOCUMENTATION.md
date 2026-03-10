# Workflow Review Pool API Documentation

This document describes the Workflow Review Pool API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/workflow/review-pool/` (exact base path may vary based on your Django URL configuration).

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
- **Access Control**: Role-based filtering ensures users only see applications they can review

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

### Security Model

- **No explicit permission checks**: Security is enforced by role-based filtering
- **Role-based access**: Users only see workflow instances where:
  - The current step's role matches one of the user's roles
  - Status is `"submitted"` or `"active"`
  - Either unassigned or assigned to the current user
- **Automatic filtering**: The queryset is automatically filtered based on the user's roles

---

## Workflow Review Pool Endpoints

### 1. List Review Pool

**GET** `/review-pool/`

**Authentication:** Required (JWT token)

**Access Context:** `EMPLOYEE` required

Retrieve all workflow instances available for review. Returns a paginated list of workflow instances that the current user can review, ordered by creation date (newest first).

**Query Parameters:**

#### Pagination Parameters:

- `limit` (Integer)
  - Maximum number of results to return
  - Default: Determined by pagination class settings
  - Must be positive integer (> 0)
  - If invalid or missing, uses default limit

- `offset` (Integer)
  - Number of results to skip before starting to return results
  - Default: `0`
  - Must be non-negative integer (>= 0)
  - If invalid or missing, defaults to 0

#### Filter Parameters:

- `content_type` (String)
  - Filter by content type
  - Optional
  - Must be one of: `kpi`, `kpiwithtrends`, `dataset`, `dashboard`, `topic`, `section`, `folder`, `researcher_application`
  - Returns only workflow instances for the specified content type
  - **For ContentNode types** (topic, section, folder): The filter checks both the ContentType model and the ContentNode's `type` field, allowing you to differentiate between topics, sections, and folders
  - **For other types** (kpi, dataset, dashboard): The filter checks the ContentType model name
  - **For researcher_application**: Filters workflow instances for Researcher Application (citizen requests for researcher capability)
  - Example: `?content_type=kpi` - Get only KPI workflow instances
  - Example: `?content_type=dataset` - Get only Dataset workflow instances
  - Example: `?content_type=topic` - Get only Topic workflow instances (ContentNode with type='topic')
  - Example: `?content_type=section` - Get only Section workflow instances (ContentNode with type='section')
  - Example: `?content_type=folder` - Get only Folder workflow instances (ContentNode with type='folder')
  - Example: `?content_type=researcher_application` - Get only Researcher Application workflow instances

- `search` (String)
  - Search in content names (name_en, name_ar) or, for researcher applications, in application_number and reason
  - Optional
  - Searches across all content types dynamically
  - Case-insensitive partial match
  - Example: `?search=population` - Find content with "population" in name
  - Example: `?search=2026030001` - Find researcher applications by application number or reason text

- `submitted_by` (String, ULID)
  - Filter by submitter user ID
  - Optional
  - Must be a valid user ULID
  - Returns only workflow instances submitted by the specified user
  - Example: `?submitted_by=01JDQKUSR0000000001`

**Note:** Filter parameters can be combined with pagination parameters. Multiple filters can be used together.

**Example Requests:**

- `GET /review-pool/` - Get first page (default limit)
- `GET /review-pool/?limit=10&offset=0` - Get first 10 workflow instances
- `GET /review-pool/?content_type=kpi` - Get only KPI workflow instances
- `GET /review-pool/?content_type=topic` - Get only Topic workflow instances
- `GET /review-pool/?content_type=section` - Get only Section workflow instances
- `GET /review-pool/?content_type=folder` - Get only Folder workflow instances
- `GET /review-pool/?content_type=researcher_application` - Get only Researcher Application workflow instances
- `GET /review-pool/?search=population` - Search for content with "population" in name
- `GET /review-pool/?submitted_by=01JDQKUSR0000000001` - Get instances submitted by specific user
- `GET /review-pool/?content_type=kpi&search=population&limit=10` - Combine filters with pagination
- `GET /review-pool/?content_type=topic&search=economic&limit=20` - Filter topics by search term

**Response (200 OK) - With records:**

```json
{
  "success": true,
  "data": {
    "count": 25,
    "next": "http://example.com/api/v1/workflow/review-pool/?limit=10&offset=10",
    "previous": null,
    "results": [
      {
        "id": "01JDQKWI0000000001",
        "content_type": 1,
        "content_type_display": "kpi",
        "object_id": "01JDQKKPI0000000001",
        "content_name_en": "Total Population",
        "content_name_ar": "إجمالي السكان",
        "workflow": "01JDQKWF0000000001",
        "current_step": "01JDQKSE0000000001",
        "status": "submitted",
        "assignment_status": "unassigned",
        "submitted_at": "2024-01-01T00:00:00Z",
        "submitted_by": "01JDQKUSR0000000001",
        "last_activity": "2024-01-01T00:00:00Z"
      },
      {
        "id": "01JDQKWI0000000002",
        "content_type": 2,
        "content_type_display": "dataset",
        "object_id": "01JDQKDS0000000001",
        "content_name_en": "Employment Data",
        "content_name_ar": "بيانات التوظيف",
        "workflow": "01JDQKWF0000000002",
        "current_step": "01JDQKSE0000000002",
        "status": "active",
        "assignment_status": "assigned",
        "submitted_at": "2024-01-02T00:00:00Z",
        "submitted_by": "01JDQKUSR0000000002",
        "last_activity": "2024-01-02T10:30:00Z"
      },
      {
        "id": "01JDQKWI0000000003",
        "content_type": 3,
        "content_type_display": "topic",
        "object_id": "01JDQKTOPIC0000000001",
        "content_name_en": "Economic Indicators",
        "content_name_ar": "المؤشرات الاقتصادية",
        "workflow": "01JDQKWF0000000003",
        "current_step": "01JDQKSE0000000003",
        "status": "submitted",
        "assignment_status": "unassigned",
        "submitted_at": "2024-01-03T00:00:00Z",
        "submitted_by": "01JDQKUSR0000000001",
        "last_activity": "2024-01-03T00:00:00Z"
      }
    ]
  }
}
```

**Response (200 OK) - No records:**

```json
{
  "success": true,
  "data": {
    "count": 0,
    "next": null,
    "previous": null,
    "results": []
  }
}
```

**Pagination Response Fields:**

- `count`: Integer - Total number of workflow instances available (before pagination)
- `next`: String or null - URL to the next page of results (null if no next page)
- `previous`: String or null - URL to the previous page of results (null if no previous page)
- `results`: Array - Paginated list of workflow instance objects

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the workflow instance
- `content_type`: Integer - Content type ID (Django ContentType table ID, e.g., 1, 2, 3) - read-only
- `content_type_display`: String - Content type display name. For ContentNode (where `content_type` is "contentnode"), returns the actual type ("topic", "section", or "folder"). For other content types, returns the model name (e.g., "kpi", "dataset", "dashboard") - read-only
- `object_id`: String (ULID) - ID of the content object being reviewed
- `content_name_en`: String or null - English name of the content object - read-only
- `content_name_ar`: String or null - Arabic name of the content object - read-only
- `workflow`: String (ULID) - The workflow this instance belongs to
- `current_step`: String (ULID) - The current step execution ID
- `status`: String - Workflow status: `"draft"`, `"submitted"`, `"active"`, `"paused"`, `"completed"`, `"cancelled"`, `"rejected"`, `"failed"`, `"archived"`
- `assignment_status`: String - Assignment status: `"unassigned"` or `"assigned"`
- `submitted_at`: String or null - ISO 8601 datetime when content was submitted - read-only
- `submitted_by`: String (ULID) or null - User who submitted the content - read-only
- `last_activity`: String or null - ISO 8601 datetime of last activity - read-only

**Error Responses:**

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

#### 403 Forbidden - Wrong access context:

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

### 2. Retrieve Review Detail

**GET** `/review-pool/<pk>/`

**Authentication:** Required (JWT token)

**Access Context:** `EMPLOYEE` required

**Path Parameters:**

- `pk` (String, ULID) - The unique identifier of the workflow instance

Retrieve full details of a workflow instance for review. Shows complete content object details, workflow information, and all notes. Reviewer can view this before claiming the application.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKWI0000000001",
    "workflow": "01JDQKWF0000000001",
    "workflow_version": 1,
    "current_step": "01JDQKSE0000000001",
    "status": "submitted",
    "assigned_to": null,
    "assignment_status": "unassigned",
    "assigned_at": null,
    "submitted_by": "01JDQKUSR0000000001",
    "submitted_at": "2024-01-01T00:00:00Z",
    "started_at": "2024-01-01T00:00:00Z",
    "completed_at": null,
    "published_at": null,
    "content_type": 1,
    "content_type_display": "kpi",
    "object_id": "01JDQKKPI0000000001",
    "content_object_detail": {
      "id": "01JDQKKPI0000000001",
      "name_en": "Total Population",
      "name_ar": "إجمالي السكان",
      "description_en": "Total population count",
      "description_ar": "عدد السكان الإجمالي",
      "superset_chart_id": "123",
      "current_value": "1000000.00",
      "previous_value": "950000.00",
      "refresh_period": "year",
      "icon": "users",
      "icon_color": "#10b981",
      "unit_en": "people",
      "unit_ar": "أشخاص",
      "placements": [],
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    "notes": [
      {
        "id": "01JDQKWA0000000001",
        "action_type": "return_to_submitter",
        "action_type_display": "Return to Submitter",
        "notes": "Please update the population data for 2024",
        "actor_name": "John Doe",
        "timestamp": "2024-01-01T10:00:00Z"
      }
    ],
    "last_activity": "2024-01-01T10:00:00Z"
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the workflow instance
- `workflow`: String (ULID) - The workflow this instance belongs to
- `workflow_version`: Integer - Version of the workflow at submission time
- `current_step`: String (ULID) - The current step execution ID
- `status`: String - Workflow status (see status choices above)
- `assigned_to`: String (ULID) or null - User currently assigned to review this instance
- `assignment_status`: String - Assignment status: `"unassigned"` or `"assigned"`
- `assigned_at`: String or null - ISO 8601 datetime when instance was assigned
- `submitted_by`: String (ULID) or null - User who submitted the content
- `submitted_at`: String or null - ISO 8601 datetime when content was submitted
- `started_at`: String or null - ISO 8601 datetime when workflow started
- `completed_at`: String or null - ISO 8601 datetime when workflow completed
- `published_at`: String or null - ISO 8601 datetime when content was published
- `content_type`: Integer - Content type ID (Django ContentType table ID, e.g., 1, 2, 3)
- `content_type_display`: String - Content type display name. For ContentNode (where `content_type` is "contentnode"), returns the actual type ("topic", "section", or "folder"). For other content types, returns the model name (e.g., "kpi", "dataset", "dashboard")
- `object_id`: String (ULID) - ID of the content object being reviewed
- `content_object_detail`: Object or null - Full serialized content object (structure varies by content type)
  - For KPI: Full KPI detail with all fields
  - For Dataset: Full Dataset detail with all fields
  - For Dashboard: Full Dashboard detail with all fields
  - For ContentNode (topic/section/folder): Full ContentNode detail with all fields
  - For Researcher Application: Full ResearcherApplication detail (id, application_number, reason, terms_accepted, proof_document, service_instruction, etc.)
- `notes`: Array - List of all notes/feedback for this workflow instance
  - `id`: String (ULID) - Note identifier
  - `action_type`: String - Type of action that generated the note
  - `action_type_display`: String - Human-readable action type
  - `notes`: String - The note/feedback text
  - `actor_name`: String - Name of the user who added the note
  - `timestamp`: String - ISO 8601 datetime when note was added
- `last_activity`: String or null - ISO 8601 datetime of last activity

**Error Responses:**

#### 404 Not Found - Workflow instance does not exist or user cannot access it:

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

#### 403 Forbidden - Wrong access context:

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

### 3. Claim Workflow Instance

**POST** `/review-pool/<pk>/claim/`

**Authentication:** Required (JWT token)

**Access Context:** `EMPLOYEE` required

**Path Parameters:**

- `pk` (String, ULID) - The unique identifier of the workflow instance

Claim a workflow instance for review. This assigns the workflow instance to the current user and transitions the status from `"submitted"` to `"active"` if applicable. Only allows claiming instances the user can review (filtered by role-based step assignment).

**Request Body:**

No request body required. The endpoint uses the authenticated user from the JWT token.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKWI0000000001",
    "content_type": 1,
    "object_id": "01JDQKKPI0000000001",
    "workflow": "01JDQKWF0000000001",
    "workflow_version": 1,
    "current_step": "01JDQKSE0000000001",
    "status": "active",
    "started_at": "2024-01-01T00:00:00Z",
    "completed_at": null,
    "published_at": null,
    "submitted_by": "01JDQKUSR0000000001",
    "submitted_at": "2024-01-01T00:00:00Z",
    "assigned_to": "01JDQKUSR0000000002",
    "assigned_at": "2024-01-15T10:30:00Z",
    "assignment_status": "assigned",
    "metadata": {},
    "priority": null,
    "last_activity": "2024-01-15T10:30:00Z"
  }
}
```

**Field Descriptions:**

Same as WorkflowInstanceSerializer - see workflow instance fields above.

**Important Notes:**

- The workflow instance is assigned to the current user (`assigned_to` is set to the authenticated user)
- The `assigned_at` timestamp is set to the current time
- The `assignment_status` is set to `"assigned"`
- If the status was `"submitted"`, it transitions to `"active"` upon claiming
- The `last_activity` timestamp is updated

**Error Responses:**

#### 400 Bad Request - Instance already assigned to another user:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": null,
        "code": "invalid",
        "detail": "This workflow instance is already assigned to another user."
      }
    ]
  }
}
```

#### 400 Bad Request - User does not have required role:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": null,
        "code": "invalid",
        "detail": "You do not have the required role to review this workflow instance."
      }
    ]
  }
}
```

#### 404 Not Found - Workflow instance does not exist or user cannot access it:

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

#### 403 Forbidden - Wrong access context:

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

### 1. Retrieve Review Pool with Pagination

```javascript
// Get first page
fetch("/api/v1/workflow/review-pool/?limit=10&offset=0", {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Total workflow instances: ${data.data.count}`);
      console.log("Workflow instances:", data.data.results);
      data.data.results.forEach((instance) => {
        console.log(
          `${instance.content_name_en} (${instance.content_type_display}) - ${instance.status}`,
        );
      });
      // Check if there's a next page
      if (data.data.next) {
        console.log("Next page available:", data.data.next);
      }
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Filter Review Pool by Content Type

```javascript
// Get only KPI workflow instances
fetch("/api/v1/workflow/review-pool/?content_type=kpi", {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("KPI workflow instances:", data.data.results);
    } else {
      console.error("Error:", data.error);
    }
  });

// Get only Topic workflow instances
fetch("/api/v1/workflow/review-pool/?content_type=topic", {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Topic workflow instances:", data.data.results);
    } else {
      console.error("Error:", data.error);
    }
  });

// Get only Section workflow instances
fetch("/api/v1/workflow/review-pool/?content_type=section", {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Section workflow instances:", data.data.results);
    } else {
      console.error("Error:", data.error);
    }
  });

// Get only Folder workflow instances
fetch("/api/v1/workflow/review-pool/?content_type=folder", {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Folder workflow instances:", data.data.results);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Search Review Pool by Content Name

```javascript
// Search for content with "population" in name
fetch("/api/v1/workflow/review-pool/?search=population", {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Search results:", data.data.results);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Filter Review Pool by Submitter

```javascript
// Get workflow instances submitted by a specific user
const submitterId = "01JDQKUSR0000000001";
fetch(`/api/v1/workflow/review-pool/?submitted_by=${submitterId}`, {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(
        `Workflow instances submitted by ${submitterId}:`,
        data.data.results,
      );
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Combine Filters with Pagination

```javascript
// Get KPI instances with search and pagination
fetch(
  "/api/v1/workflow/review-pool/?content_type=kpi&search=population&limit=10&offset=0",
  {
    headers: {
      Authorization: `Bearer ${token}`,
    },
  },
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Total results: ${data.data.count}`);
      console.log("Filtered results:", data.data.results);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 6. Retrieve Review Detail

```javascript
const workflowInstanceId = "01JDQKWI0000000001";
fetch(`/api/v1/workflow/review-pool/${workflowInstanceId}/`, {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const detail = data.data;
      console.log("Workflow instance:", detail);
      console.log("Content object:", detail.content_object_detail);
      console.log("Notes:", detail.notes);
      console.log("Status:", detail.status);
      console.log("Current step:", detail.current_step);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 7. Claim Workflow Instance

```javascript
const workflowInstanceId = "01JDQKWI0000000001";
fetch(`/api/v1/workflow/review-pool/${workflowInstanceId}/claim/`, {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Workflow instance claimed:", data.data);
      console.log("Assigned to:", data.data.assigned_to);
      console.log("Status:", data.data.status);
      console.log("Assigned at:", data.data.assigned_at);
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Validation Details

### Workflow Instance Fields

- **status** (Workflow status):
  - **Type**: String (CharField with choices)
  - **Choices**: `"draft"`, `"submitted"`, `"active"`, `"paused"`, `"completed"`, `"cancelled"`, `"rejected"`, `"failed"`, `"archived"`
  - **Read-only**: Cannot be set directly via API

- **assignment_status** (Assignment status):
  - **Type**: String
  - **Values**: `"unassigned"` or `"assigned"`
  - **Read-only**: Automatically set based on `assigned_to` field

- **content_type** (Content type):
  - **Type**: String
  - **Choices**: `"kpi"`, `"kpiwithtrends"`, `"dataset"`, `"dashboard"`, `"topic"`, `"section"`, `"folder"`
  - **Read-only**: Set when workflow instance is created

### Filter Parameters Validation

- **content_type** (Filter):
  - **Type**: String
  - **Choices**: `"kpi"`, `"kpiwithtrends"`, `"dataset"`, `"dashboard"`, `"topic"`, `"section"`, `"folder"`, `"researcher_application"`
  - **Case-sensitive**: Yes
  - **Special handling for ContentNode types**: For `topic`, `section`, and `folder`, the filter checks both the ContentType model (`contentnode`) and the ContentNode's `type` field, allowing proper differentiation between these three types
  - **For other types**: Filters by ContentType model name directly (e.g., `kpi`, `dataset`, `dashboard`)
  - **For researcher_application**: Filters by Researcher Application workflow instances (use value `researcher_application`)
  - **Error codes**:
    - `invalid_choice`: "Invalid choice: {value}. Expected one of: kpi, kpiwithtrends, dataset, dashboard, topic, section, folder, researcher_application."

- **search** (Search filter):
  - **Type**: String
  - **Case-insensitive**: Yes
  - **Partial match**: Yes
  - For most content types: searches in `name_en` and `name_ar` fields of content objects
  - For researcher applications: searches in `application_number` and `reason` fields

- **submitted_by** (Submitter filter):
  - **Type**: String (ULID)
  - **Must be valid user ID**: Yes
  - **Error codes**:
    - `invalid`: "Invalid user ID format."

---

## Notes

1. **Role-Based Access Control**: Users only see workflow instances where:
   - The current step's role matches one of the user's roles
   - Status is `"submitted"` or `"active"`
   - Either unassigned or assigned to the current user

2. **Automatic Filtering**: The queryset is automatically filtered based on the user's roles. No explicit permission checks are needed - security is enforced by role-based filtering.

3. **Content Object Details**: The detail endpoint (`GET /review-pool/<pk>/`) returns full serialized content objects. The structure varies by content type:
   - KPI: Returns full KPI detail with all fields
   - Dataset: Returns full Dataset detail with all fields
   - Dashboard: Returns full Dashboard detail with all fields
   - ContentNode (topic/section/folder): Returns full ContentNode detail with all fields

4. **Notes**: The detail endpoint includes all notes/feedback for the workflow instance. Notes are ordered by timestamp (oldest first).

5. **Claiming Workflow Instances**:
   - Only unassigned instances or instances assigned to the current user can be claimed
   - Claiming transitions status from `"submitted"` to `"active"` if applicable
   - The instance is assigned to the current user upon claiming
   - The `assigned_at` timestamp is set to the current time

6. **Status Transitions**:
   - `"submitted"` → `"active"`: When a reviewer claims the instance
   - `"active"` → `"completed"`: When workflow is completed
   - `"active"` → `"cancelled"`: When workflow is cancelled
   - `"active"` → `"rejected"`: When workflow is rejected

7. **Authentication**:
   - All endpoints require authentication with JWT token
   - All endpoints require `EMPLOYEE` access context
   - No explicit permission checks - security is enforced by role-based filtering

8. **Response Format**: All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`

9. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, and `detail` for each error.

10. **Pagination**: The list endpoint uses limit/offset pagination:
    - Default limit is determined by the pagination class settings
    - Use `limit` and `offset` query parameters to control pagination
    - Response includes pagination metadata: `count`, `next`, `previous`, and `results`
    - `count` represents the total number of workflow instances available
    - `next` and `previous` contain URLs to navigate between pages (null if no page exists)
    - `results` contains the paginated list of workflow instance objects
    - Workflow instances are ordered by creation date (newest first)

11. **Filtering**: The list endpoint supports filtering by:
    - `content_type` (String): Filter by content type (kpi, dataset, topic, section, folder, researcher_application, etc.)
      - **For ContentNode types** (topic, section, folder): The filter checks both the ContentType model and the ContentNode's `type` field, allowing proper differentiation between these three types
      - **For other types** (kpi, dataset, dashboard): The filter checks the ContentType model name directly
      - **For researcher_application**: Filters by Researcher Application workflow instances (use value `researcher_application`)
    - `search` (String): Search in content names (name_en, name_ar); for researcher applications, search is in application_number and reason
    - `submitted_by` (String, ULID): Filter by submitter user ID
    - Filters can be combined with each other and with pagination parameters
    - Example: `?content_type=kpi&search=population&submitted_by=01JDQKUSR0000000001&limit=10`
    - Example: `?content_type=topic&search=economic&limit=20` - Filter topics by search term

12. **Datetime Format**: All datetime fields are in ISO 8601 format (UTC).

13. **ID Format**: Workflow instance IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers).

14. **Content Type Support**: The API supports all content types:
    - KPI (`kpi`)
    - KPI With Trends (`kpiwithtrends`)
    - Dataset (`dataset`)
    - Dashboard (`dashboard`)
    - Topic (`topic`) - ContentNode with type='topic' (filtered by both ContentType model and ContentNode type field)
    - Section (`section`) - ContentNode with type='section' (filtered by both ContentType model and ContentNode type field)
    - Folder (`folder`) - ContentNode with type='folder' (filtered by both ContentType model and ContentNode type field)
    - Researcher Application (`researcher_application`) - Citizen researcher capability applications (search uses application_number and reason)

15. **Search Functionality**: The search filter dynamically searches across all content types. For most content types it searches in `name_en` and `name_ar`. For researcher applications it searches in `application_number` and `reason`.

16. **Assignment Status**: The `assignment_status` field indicates whether the workflow instance is assigned:
    - `"unassigned"`: No user is currently assigned to review this instance
    - `"assigned"`: A user is currently assigned to review this instance

17. **Notes/Feedback**: Notes are stored in `WorkflowAudit` records and linked to specific actions. Each note includes:
    - The action type that generated the note
    - The note text
    - The user who added the note
    - The timestamp when the note was added

18. **Workflow Versioning**: The `workflow_version` field stores the version of the workflow at submission time. This ensures that workflow instances remain valid even if the workflow definition changes.

19. **Current Step**: The `current_step` field references a `StepExecution` (frozen snapshot) rather than a live `Step` definition. This ensures versioning and prevents issues if steps are modified or deleted.

20. **Security Model**: The security model is based on role-based filtering rather than explicit permissions:
    - Users only see instances they can review based on their roles
    - The queryset is automatically filtered to ensure users cannot access instances they shouldn't see
    - No explicit permission checks are needed - security is enforced by the queryset filtering
