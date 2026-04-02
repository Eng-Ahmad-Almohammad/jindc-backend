# Workflow Instances (Applications) API Documentation

This document describes the **Workflow Instances** API endpoints used to list and retrieve **Researcher Application** and **Request Data Application** workflow instances, including the **audit trail**.

---

## Base URL

All endpoints are under `/api/v1/workflow/instances/` (exact base path may vary based on your Django URL configuration).

---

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

---

## Authentication & Authorization

This API uses **JWT (JSON Web Tokens)** for authentication.

### Authentication Header

```text
Authorization: Bearer <access_token>
```

### Access Context

- Required access context: **`EMPLOYEE`**

### Permission (read-only)

- Required permission code: **`workflow.workflowinstance.read_workflowinstance`**
- This permission is **read-only** and gates:
  - list endpoint: `GET /instances/`
  - detail endpoint: `GET /instances/<pk>/`

### Scope of Data

These endpoints return **only** workflow instances whose content object is one of:

- `applications.models.ResearcherApplication`
- `applications.models.RequestDataApplication`

Any other workflow instance content type (e.g. KPI, Dataset, ContentNode) is **not included** in the list endpoint and will return **404** on the detail endpoint.

---

## Endpoints

### 1) List Workflow Instances (Applications)

**GET** `/instances/`

Returns a paginated list of workflow instances for **Researcher Applications** and **Request Data Applications**, ordered by `-last_activity`.

#### Query Parameters

##### Pagination

- `limit` (Integer): positive integer (>0)
- `offset` (Integer): non-negative integer (>=0)

##### Filters

- `submitted_by` (String, ULID)
  - Filters by submitter user ID (`submitted_by_id`)
  - Example: `?submitted_by=01JDQKUSR0000000001`

- `search` (String)
  - Case-insensitive partial match against the underlying application (Researcher or Request Data):
    - `application_number`
    - `user.email`
    - `user.full_name`
    - Request Data only: `details`
    - Researcher only: `reason`
  - Example: `?search=2026030001`
  - Example: `?search=user@example.com`
  - Example: `?search=Ahmed`

- `service_name` (String, optional)
  - Filters workflow instances by the underlying application's `service_instruction.service` choice:
    - `transfer_to_researcher`
    - `statistical_data_request`
  - Example: `?service_name=transfer_to_researcher`
  - Example: `?service_name=statistical_data_request`

- `application_state` (String, optional)
  - **`open`** — workflow still in progress: `draft`, `submitted`, `active`, or `paused`
  - **`closed`** — terminal: `completed`, `rejected`, `cancelled`, `failed`, or `archived`
  - Example: `?application_state=open`
  - Example: `?application_state=closed`

#### Response (200 OK)

```json
{
  "success": true,
  "data": {
    "count": 2,
    "next": null,
    "previous": null,
    "results": [
      {
        "id": "01JDQKWI0000000001",
        "content_type": 123,
        "content_type_display": "requestdataapplication",
        "object_id": "01JDQKRDA0000000001",
        "application_number": "2026030001",
        "content_name_en": null,
        "content_name_ar": null,
        "workflow": "01JDQKWF0000000001",
        "current_step": "01JDQKSE0000000001",
        "status": "active",
        "assignment_status": "unassigned",
        "submitted_at": "2026-03-01T10:00:00Z",
        "submitted_by": "01JDQKUSR0000000001",
        "last_activity": "2026-03-05T12:00:00Z"
      }
    ]
  }
}
```

#### Field Notes

- `content_type_display`: either `"researcherapplication"` or `"requestdataapplication"`
- `application_number`: comes from the application model's `application_number` field
- `content_name_en` / `content_name_ar`: typically `null` for applications (neither model has `name_en/name_ar`)

#### Error Responses

- **401 Unauthorized**: missing/invalid JWT
- **403 Forbidden**: user lacks permission `workflow.workflowinstance.read_workflowinstance` or is not in EMPLOYEE access context

---

### 2) Retrieve Workflow Instance Detail + Audit Trail

**GET** `/instances/<pk>/`

Returns workflow instance details in the same general structure as review detail/assigned detail:

- workflow fields
- content object detail (`content_object_detail`)
- notes (`notes`)
- audit trail entries (`audit_logs`)

**Important:** This response **does not include** `available_actions`.

#### Path Parameters

- `pk` (String, ULID): workflow instance ID

#### Response (200 OK) (example)

```json
{
  "success": true,
  "data": {
    "id": "01JDQKWI0000000001",
    "workflow": "01JDQKWF0000000001",
    "workflow_version": 1,
    "current_step": "01JDQKSE0000000001",
    "status": "active",
    "assigned_to": null,
    "assignment_status": "unassigned",
    "assigned_at": null,
    "submitted_by": "01JDQKUSR0000000001",
    "submitted_at": "2026-03-01T10:00:00Z",
    "started_at": "2026-03-01T10:00:00Z",
    "completed_at": null,
    "published_at": null,
    "content_type": 123,
    "content_type_display": "requestdataapplication",
    "object_id": "01JDQKRDA0000000001",
    "content_object_detail": {
      "id": "01JDQKRDA0000000001",
      "application_number": "2026030001",
      "status": "active",
      "details": "I need statistical data about ...",
      "reason": "Studies and research",
      "directorate": "01JDQKDIR0000000001",
      "directorate_name_en": "Directorate Name",
      "directorate_name_ar": "اسم المديرية",
      "department": null,
      "department_name_en": null,
      "department_name_ar": null,
      "terms_accepted": true,
      "service_instruction": "01JDQKSI0000000001",
      "service_instruction_text_en": "....",
      "service_instruction_text_ar": "....",
      "output": null,
      "application_type": "request_data",
      "created_by": {
        "email": "user@example.com",
        "full_name": "User Name",
        "phone_number": "+964..."
      },
      "created_at": "2026-03-01T10:00:00Z",
      "updated_at": "2026-03-01T10:00:00Z"
    },
    "notes": [],
    "audit_logs": [
      {
        "id": "01JDQKAUD0000000001",
        "action_type": "status_changed",
        "action_type_display": "Status Changed",
        "actor": "01JDQKUSR0000000002",
        "actor_name": "Reviewer Name",
        "actor_email": "reviewer@example.com",
        "action_execution": "01JDQKAX0000000001",
        "action_name_en": "Approve",
        "action_name_ar": "موافقة",
        "action_execution_type": "step",
        "action_execution_type_display": "Step",
        "action_execution_status": "approved",
        "action_execution_status_display": "Approved",
        "target_step": "01JDQKSE0000000001",
        "step_name_en": "Directorate Manager Review",
        "step_name_ar": "مراجعة مدير المديرية",
        "next_step_name_en": "Department Manager Review",
        "next_step_name_ar": "مراجعة مدير القسم",
        "notes": "",
        "timestamp": "2026-03-05T12:00:00Z",
        "additional_data": {},
        "is_actor_submitter": false
      }
    ],
    "last_activity": "2026-03-05T12:00:00Z"
  }
}
```

#### Audit Log Schema

Each entry in `audit_logs` follows the `WorkflowAuditLogSerializer` shape (see `workflow/serializers.py`):

- actor fields (`actor_name`, `actor_email`, `is_actor_submitter`)
- action execution fields (names/type/status + next step)
- step fields (`step_name_*`, `next_step_name_*`)
- `notes`, `timestamp`, `additional_data`

#### Error Responses (Detail)

- **401 Unauthorized**: missing/invalid JWT
- **403 Forbidden**: user lacks permission `workflow.workflowinstance.read_workflowinstance` or not in EMPLOYEE access context
- **404 Not Found**:
  - workflow instance does not exist, or
  - workflow instance exists but is not a Researcher or Request Data Application instance (filtered out by endpoint scope)
