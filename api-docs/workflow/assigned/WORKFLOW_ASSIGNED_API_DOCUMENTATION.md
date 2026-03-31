# Workflow Assigned Applications API Documentation

This document describes the Workflow Assigned Applications API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/workflow/assigned/` (exact base path may vary based on your Django URL configuration).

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
- **Access Control**: Users can only access workflow instances assigned to them

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

### Security Model

- **User-specific access**: Users can only see and interact with workflow instances assigned to them
- **Automatic filtering**: The queryset is automatically filtered to show only instances where `assigned_to` matches the current user
- **Assignment status**: Only instances with `assignment_status="assigned"` and status `"submitted"` or `"active"` are included

---

## Workflow Assigned Applications Endpoints

### 1. List Assigned Applications

**GET** `/assigned/`

**Authentication:** Required (JWT token)

**Access Context:** `EMPLOYEE` required

Retrieve all workflow instances assigned to the current user. Returns a paginated list of workflow instances that the current user has claimed for review, ordered by priority and last activity.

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
  - **For ContentNode types** (topic, section, folder): The filter checks both the ContentType model and the ContentNode's `type` field, allowing you to differentiate between topics, sections, and folders
  - **For other types** (kpi, dataset, dashboard): The filter checks the ContentType model name
  - **For researcher_application**: Filters workflow instances for Researcher Application (citizen requests for researcher capability)
  - Returns only workflow instances for the specified content type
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

- `GET /assigned/` - Get first page (default limit)
- `GET /assigned/?limit=10&offset=0` - Get first 10 assigned workflow instances
- `GET /assigned/?content_type=kpi` - Get only KPI workflow instances
- `GET /assigned/?content_type=topic` - Get only Topic workflow instances
- `GET /assigned/?content_type=section` - Get only Section workflow instances
- `GET /assigned/?content_type=folder` - Get only Folder workflow instances
- `GET /assigned/?content_type=researcher_application` - Get only Researcher Application workflow instances
- `GET /assigned/?search=population` - Search for content with "population" in name
- `GET /assigned/?submitted_by=01JDQKUSR0000000001` - Get instances submitted by specific user
- `GET /assigned/?content_type=kpi&search=population&limit=10` - Combine filters with pagination
- `GET /assigned/?content_type=topic&search=economic&limit=20` - Filter topics by search term

**Response (200 OK) - With records:**

```json
{
  "success": true,
  "data": {
    "count": 15,
    "next": "http://example.com/api/v1/workflow/assigned/?limit=10&offset=10",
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
        "status": "active",
        "assignment_status": "assigned",
        "submitted_at": "2024-01-01T00:00:00Z",
        "submitted_by": "01JDQKUSR0000000001",
        "last_activity": "2024-01-15T10:30:00Z"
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
        "last_activity": "2024-01-15T09:00:00Z"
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
        "status": "active",
        "assignment_status": "assigned",
        "submitted_at": "2024-01-03T00:00:00Z",
        "submitted_by": "01JDQKUSR0000000001",
        "last_activity": "2024-01-15T08:00:00Z"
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

- `count`: Integer - Total number of assigned workflow instances available (before pagination)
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
- `status`: String - Workflow status: `"submitted"` or `"active"` (only these statuses are shown)
- `assignment_status`: String - Always `"assigned"` for this endpoint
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

### 2. Retrieve Assigned Application Detail

**GET** `/assigned/<pk>/`

**Authentication:** Required (JWT token)

**Access Context:** `EMPLOYEE` required

**Path Parameters:**

- `pk` (String, ULID) - The unique identifier of the workflow instance

Retrieve full details of a workflow instance assigned to the current user. Shows complete content object details, workflow information, all notes, and available actions that can be taken on this instance.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKWI0000000001",
    "workflow": "01JDQKWF0000000001",
    "workflow_version": 1,
    "current_step": "01JDQKSE0000000001",
    "status": "active",
    "assigned_to": "01JDQKUSR0000000002",
    "assignment_status": "assigned",
    "assigned_at": "2024-01-15T10:30:00Z",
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
    "available_actions": [
      {
        "id": "01JDQKAE0000000001",
        "action_name_en": "Approve",
        "action_name_ar": "الموافقة",
        "action_type": "step",
        "action_status": "approved",
        "next_step_id": "01JDQKSE0000000002",
        "payload_capabilities": [],
        "payload_required_fields": [],
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      },
      {
        "id": "01JDQKAE0000000002",
        "action_name_en": "Return to Submitter",
        "action_name_ar": "إرجاع إلى المقدم",
        "action_type": "return_to_submitter",
        "action_status": "approved",
        "next_step_id": null,
        "payload_capabilities": [],
        "payload_required_fields": [],
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      }
    ],
    "last_activity": "2024-01-15T10:30:00Z"
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the workflow instance
- `workflow`: String (ULID) - The workflow this instance belongs to
- `workflow_version`: Integer - Version of the workflow at submission time
- `current_step`: String (ULID) - The current step execution ID
- `status`: String - Workflow status (`"submitted"` or `"active"`)
- `assigned_to`: String (ULID) - User currently assigned to review this instance (should match current user)
- `assignment_status`: String - Always `"assigned"` for this endpoint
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
- `notes`: Array - List of all notes/feedback for this workflow instance (same structure as review pool)
- `available_actions`: Array - List of available actions that can be taken on this instance
  - `id`: String (ULID) - ActionExecution ID (frozen snapshot, use this in action endpoint)
  - `action_name_en`: String - Action name in English
  - `action_name_ar`: String - Action name in Arabic
  - `action_type`: String - Type of action: `"step"`, `"complete_application"`, or `"return_to_submitter"`
  - `action_status`: String - Status of the action: `"approved"`, `"cancelled"`, or `"rejected"`
  - `next_step_id`: String (ULID) or null - The next step execution ID to transition to (null for terminal actions)
  - `payload_capabilities`: Array of Strings - Capability hints for extra payload supported/expected for this action (see below)
  - `payload_required_fields`: Array of Strings - Names of payload fields the frontend should provide for this action (may be empty)
  - `created_at`: String - ISO 8601 datetime when action execution was created
  - `updated_at`: String - ISO 8601 datetime when action execution was last updated

#### Payload capabilities (Request Data workflow)

For most workflows and actions, `payload_capabilities` and `payload_required_fields` are empty arrays (`[]`).

For the **Request Data** workflow (`content_type_display: "requestdataapplication"`), some actions expose capabilities to help the frontend know which extra fields to show and send:

- `payload_capabilities` is a list of zero or more of:
  - `"can_change_directorate"` – Technical Assistant can optionally change the application directorate on approve.
  - `"can_submit_department"` – Directorate Manager must choose and submit a department on approve.
  - `"can_submit_output"` – Department Manager can/should submit output text and/or attachments on approve.

- `payload_required_fields` tells you which fields should be provided for this action. Examples:
  - For `"can_change_directorate"` actions (Technical Assistant approve):
    - `payload_required_fields`: `[]` (field optional, but allowed).
  - For `"can_submit_department"` actions (Directorate Manager approve to Department Manager step):
    - `payload_required_fields`: `["department_id"]`.
  - For `"can_submit_output"` actions (Department Manager approve to final Directorate Manager step):
    - `payload_required_fields`: `["output_text", "output_attachments"]`.

> Back-end validation will still enforce the precise rules (e.g. department must belong to the directorate; at least one of output_text or attachments is required). These fields are hints to drive the UI.

#### Payload capabilities (External Entity Excel workflow)

For **`content_type_display: "externalentityexcelapplication"`**, the liaison-officer step may expose:

- `payload_capabilities`: `["can_submit_filled_excel"]` when approving from **External Entity Excel Liaison Officer Review** to **External Entity Excel Data Auditor Review**.
- `payload_required_fields`: `["filled_excel_files"]` for that action — send multipart field `filled_excel_files` (repeatable file inputs). Types: XLS, XLSX, CSV; **combined** size must not exceed 100 MB.

See also: [External Entity Excel API](../../applications/EXTERNAL_ENTITY_EXCEL_API_DOCUMENTATION.md).

- `last_activity`: String or null - ISO 8601 datetime of last activity

**Error Responses:**

#### 404 Not Found - Workflow instance does not exist or not assigned to current user:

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

### 3. Unclaim Workflow Instance

**POST** `/assigned/<pk>/unclaim/`

**Authentication:** Required (JWT token)

**Access Context:** `EMPLOYEE` required

**Path Parameters:**

- `pk` (String, ULID) - The unique identifier of the workflow instance

Unclaim a workflow instance that is currently assigned to the current user. This releases the assignment and makes the instance available in the review pool again. The instance can then be claimed by another reviewer.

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
    "assigned_to": null,
    "assigned_at": null,
    "assignment_status": "unassigned",
    "metadata": {},
    "priority": null,
    "last_activity": "2024-01-15T11:00:00Z"
  }
}
```

**Field Descriptions:**

Same as WorkflowInstanceSerializer - see workflow instance fields above.

**Important Notes:**

- The workflow instance is unassigned (`assigned_to` is set to `null`)
- The `assigned_at` timestamp is set to `null`
- The `assignment_status` is set to `"unassigned"`
- The `last_activity` timestamp is updated
- The instance becomes available in the review pool again
- **Note**: Once an action has been taken on an instance, it is automatically unassigned, so unclaiming is typically only needed if the reviewer wants to release the assignment before taking an action

**Error Responses:**

#### 400 Bad Request - Instance not assigned to current user:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": null,
        "code": "invalid",
        "detail": "This workflow instance is not assigned to you."
      }
    ]
  }
}
```

#### 404 Not Found - Workflow instance does not exist or not assigned to current user:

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

### 4. Take Workflow Action

**POST** `/assigned/<pk>/action/`

**Authentication:** Required (JWT token)

**Access Context:** `EMPLOYEE` required

**Path Parameters:**

- `pk` (String, ULID) - The unique identifier of the workflow instance

Take an action on a workflow instance assigned to the current user. This executes the action and moves the workflow to the next step, completes the workflow, or returns it to the submitter, depending on the action type.

**Request Body:**

```json
{
  "action_id": "01JDQKAE0000000001",
  "notes": "Approved after reviewing the data. All requirements met."
}
```

**Request Body Fields:**

- `action_id` (String, ULID, required)
  - The ActionExecution ID (frozen snapshot of the action)
  - Must be a valid ActionExecution ID from the `available_actions` list
  - **Important**: This is the ActionExecution ID, not the live Action ID
  - Error codes:
    - `required`: "This field is required."
    - `does_not_exist`: "Invalid action ID - action does not exist."
    - `invalid`: "This action is not available for the current step."

- `notes` (String, optional)
  - Optional notes/feedback to include with the action
  - Can be empty string or omitted
  - Stored in WorkflowAudit record
  - Maximum length: Determined by TextField limits
  - Example: "Approved after reviewing the data. All requirements met."

**Validation Rules:**

- `action_id` must be from the `available_actions` list for the current step
- The workflow instance must be assigned to the current user
- The workflow instance must be in `"submitted"` or `"active"` status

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
    "current_step": "01JDQKSE0000000002",
    "status": "active",
    "started_at": "2024-01-01T00:00:00Z",
    "completed_at": null,
    "published_at": null,
    "submitted_by": "01JDQKUSR0000000001",
    "submitted_at": "2024-01-01T00:00:00Z",
    "assigned_to": null,
    "assigned_at": null,
    "assignment_status": "unassigned",
    "metadata": {},
    "priority": null,
    "last_activity": "2024-01-15T11:30:00Z"
  }
}
```

**Field Descriptions:**

Same as WorkflowInstanceSerializer - see workflow instance fields above.

**Important Notes:**

- After taking an action, the workflow instance is automatically unassigned (`assigned_to` is set to `null`)
- The `current_step` is updated to the next step (if action type is `"step"`)
- The `status` may change based on the action:
  - `"step"` action: Moves to next step, status remains `"active"`
  - `"complete_application"` action: Status changes to `"completed"`
  - `"return_to_submitter"` action: Status changes to `"draft"` and instance is unassigned
- The `last_activity` timestamp is updated
- Notes are stored in WorkflowAudit and linked to the ActionExecution
- A WorkflowAudit record is created for the action

**Action Types:**

1. **`"step"`**: Transitions to the next step in the workflow
   - `next_step_id` must be provided
   - Workflow continues to next step
   - Status remains `"active"`

2. **`"complete_application"`**: Completes the workflow
   - `next_step_id` is typically `null`
   - Status changes to `"completed"`
   - Workflow is finished

3. **`"return_to_submitter"`**: Returns the application to the submitter
   - `next_step_id` is `null`
   - Status changes to `"draft"`
   - Instance is unassigned
   - Submitter can make corrections and resubmit

**Error Responses:**

#### 400 Bad Request - Validation Error:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "action_id",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

#### 400 Bad Request - Invalid action ID:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "action_id",
        "code": "invalid",
        "detail": "This action is not available for the current step."
      }
    ]
  }
}
```

#### 400 Bad Request - Instance not assigned to current user:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": null,
        "code": "invalid",
        "detail": "This workflow instance is not assigned to you."
      }
    ]
  }
}
```

#### 400 Bad Request - Invalid workflow state:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": null,
        "code": "invalid",
        "detail": "Cannot take action on workflow instance in current state."
      }
    ]
  }
}
```

#### 404 Not Found - Workflow instance does not exist:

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

### 1. Retrieve Assigned Applications with Pagination

```javascript
// Get first page
fetch("/api/v1/workflow/assigned/?limit=10&offset=0", {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Total assigned instances: ${data.data.count}`);
      console.log("Assigned instances:", data.data.results);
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

### 2. Filter Assigned Applications by Content Type

```javascript
// Get only KPI workflow instances
fetch("/api/v1/workflow/assigned/?content_type=kpi", {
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
fetch("/api/v1/workflow/assigned/?content_type=topic", {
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
fetch("/api/v1/workflow/assigned/?content_type=section", {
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
```

### 3. Retrieve Assigned Application Detail with Available Actions

```javascript
const workflowInstanceId = "01JDQKWI0000000001";
fetch(`/api/v1/workflow/assigned/${workflowInstanceId}/`, {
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
      console.log("Available actions:", detail.available_actions);
      console.log("Notes:", detail.notes);

      // Display available actions to user
      detail.available_actions.forEach((action) => {
        console.log(
          `${action.action_name_en} (${action.action_type}) - ID: ${action.id}`,
        );
      });
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Take Action: Approve and Move to Next Step

```javascript
const workflowInstanceId = "01JDQKWI0000000001";
const actionId = "01JDQKAE0000000001"; // From available_actions

fetch(`/api/v1/workflow/assigned/${workflowInstanceId}/action/`, {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    action_id: actionId,
    notes: "Approved after reviewing the data. All requirements met.",
  }),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Action taken:", data.data);
      console.log("New current step:", data.data.current_step);
      console.log("Status:", data.data.status);
      console.log("Instance unassigned:", data.data.assigned_to === null);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Take Action: Return to Submitter

```javascript
const workflowInstanceId = "01JDQKWI0000000001";
const actionId = "01JDQKAE0000000002"; // Return to Submitter action

fetch(`/api/v1/workflow/assigned/${workflowInstanceId}/action/`, {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    action_id: actionId,
    notes: "Please update the population data for 2024. The current data is outdated.",
  }),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Application returned to submitter:", data.data);
      console.log("Status changed to:", data.data.status); // Should be "draft"
      console.log("Instance unassigned:", data.data.assigned_to === null);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 6. Take Action: Complete Application

```javascript
const workflowInstanceId = "01JDQKWI0000000001";
const actionId = "01JDQKAE0000000003"; // Complete Application action

fetch(`/api/v1/workflow/assigned/${workflowInstanceId}/action/`, {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    action_id: actionId,
    notes: "All review steps completed. Application approved for publication.",
  }),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Application completed:", data.data);
      console.log("Status:", data.data.status); // Should be "completed"
      console.log("Completed at:", data.data.completed_at);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 7. Unclaim Workflow Instance

```javascript
const workflowInstanceId = "01JDQKWI0000000001";

fetch(`/api/v1/workflow/assigned/${workflowInstanceId}/unclaim/`, {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Workflow instance unclaimed:", data.data);
      console.log("Assigned to:", data.data.assigned_to); // Should be null
      console.log("Assignment status:", data.data.assignment_status); // Should be "unassigned"
      console.log("Instance is now available in review pool");
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Validation Details

### Workflow Action Request Fields

- **action_id** (ActionExecution ID):
  - **Required**: Yes
  - **Type**: String (ULID)
  - **Must be valid**: Must be from the `available_actions` list for the current step
  - **Important**: This is the ActionExecution ID (frozen snapshot), not the live Action ID
  - **Error codes**:
    - `required`: "This field is required."
    - `does_not_exist`: "Invalid action ID - action does not exist."
    - `invalid`: "This action is not available for the current step."

- **notes** (Optional notes):
  - **Required**: No
  - **Type**: String
  - **Can be empty**: Yes
  - **Maximum length**: Determined by TextField limits
  - **Stored in**: WorkflowAudit record linked to the ActionExecution

### Workflow Instance Status

- **Allowed statuses for assigned applications**: Only `"submitted"` and `"active"` statuses are shown
- **After taking action**: Status may change based on action type:
  - `"step"` action: Status remains `"active"`
  - `"complete_application"` action: Status changes to `"completed"`
  - `"return_to_submitter"` action: Status changes to `"draft"`

### Action Types

- **`"step"`**: Transitions to next step in workflow
- **`"complete_application"`**: Completes the workflow
- **`"return_to_submitter"`**: Returns application to submitter for corrections

---

## Notes

1. **User-Specific Access**: Users can only see and interact with workflow instances assigned to them (`assigned_to` matches current user).

2. **Automatic Unassignment**: After taking an action, the workflow instance is automatically unassigned. The reviewer no longer has access to it unless they claim it again from the review pool.

3. **Available Actions**: The detail endpoint includes `available_actions` which are frozen ActionExecution snapshots. Use the `id` from these actions in the action endpoint.

4. **ActionExecution vs Action**: The `action_id` in the action endpoint refers to ActionExecution ID (frozen snapshot), not the live Action ID. This ensures workflow versioning is maintained.

5. **Notes/Feedback**: Notes can be included with actions and are stored in WorkflowAudit records. They are visible to all reviewers and the submitter.

6. **Status Transitions**:
   - Taking a `"step"` action: Moves to next step, status remains `"active"`
   - Taking a `"complete_application"` action: Status changes to `"completed"`
   - Taking a `"return_to_submitter"` action: Status changes to `"draft"`, instance is unassigned

7. **Unclaiming**: Unclaiming releases the assignment and makes the instance available in the review pool again. This is useful if the reviewer wants to release the assignment before taking an action.

8. **Authentication**:
   - All endpoints require authentication with JWT token
   - All endpoints require `EMPLOYEE` access context
   - Users can only access instances assigned to them

9. **Response Format**: All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`

10. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, and `detail` for each error.

11. **Pagination**: The list endpoint uses limit/offset pagination:
    - Default limit is determined by the pagination class settings
    - Use `limit` and `offset` query parameters to control pagination
    - Response includes pagination metadata: `count`, `next`, `previous`, and `results`
    - `count` represents the total number of assigned workflow instances available
    - `next` and `previous` contain URLs to navigate between pages (null if no page exists)
    - `results` contains the paginated list of workflow instance objects
    - Workflow instances are ordered by priority and last activity (highest priority first, then most recent activity)

12. **Filtering**: The list endpoint supports filtering by:
    - `content_type` (String): Filter by content type (kpi, dataset, topic, section, folder, researcher_application, etc.)
      - **For ContentNode types** (topic, section, folder): The filter checks both the ContentType model and the ContentNode's `type` field, allowing proper differentiation between these three types
      - **For other types** (kpi, dataset, dashboard): The filter checks the ContentType model name directly
      - **For researcher_application**: Filters by Researcher Application workflow instances (use value `researcher_application`)
    - `search` (String): Search in content names (name_en, name_ar); for researcher applications, search is in application_number and reason
    - `submitted_by` (String, ULID): Filter by submitter user ID
    - Filters can be combined with each other and with pagination parameters
    - Example: `?content_type=kpi&search=population&submitted_by=01JDQKUSR0000000001&limit=10`
    - Example: `?content_type=topic&search=economic&limit=20` - Filter topics by search term

13. **Datetime Format**: All datetime fields are in ISO 8601 format (UTC).

14. **ID Format**: Workflow instance IDs and ActionExecution IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers).

15. **Content Type Support**: The API supports all content types:
    - KPI (`kpi`)
    - KPI With Trends (`kpiwithtrends`)
    - Dataset (`dataset`)
    - Dashboard (`dashboard`)
    - Topic (`topic`) - ContentNode with type='topic' (filtered by both ContentType model and ContentNode type field)
    - Section (`section`) - ContentNode with type='section' (filtered by both ContentType model and ContentNode type field)
    - Folder (`folder`) - ContentNode with type='folder' (filtered by both ContentType model and ContentNode type field)
    - Researcher Application (`researcher_application`) - Citizen researcher capability applications (search uses application_number and reason)

16. **Workflow Versioning**: The `workflow_version` field stores the version of the workflow at submission time. Actions reference frozen ActionExecution snapshots to ensure versioning is maintained.

17. **Current Step**: The `current_step` field references a `StepExecution` (frozen snapshot) rather than a live `Step` definition. This ensures versioning and prevents issues if steps are modified or deleted.

18. **Assignment Status**: The `assignment_status` field is always `"assigned"` for instances in the assigned applications list. After unclaiming or taking an action, it changes to `"unassigned"`.

19. **Priority Ordering**: Assigned applications are ordered by priority (highest first) and then by last activity (most recent first).

20. **Action Execution**: When taking an action:
    - A WorkflowAudit record is created
    - Notes are stored and linked to the ActionExecution
    - The workflow moves to the next step or completes based on action type
    - The instance is automatically unassigned
