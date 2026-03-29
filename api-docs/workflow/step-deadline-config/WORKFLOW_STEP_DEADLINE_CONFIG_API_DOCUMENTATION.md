# Workflow Step Deadline Configuration API Documentation

This document describes the **step deadline configuration** API endpoints used to define how many **business days** (excluding Friday and Saturday) each workflow step may remain active before escalation. Escalation processing itself runs on a **background schedule** (Celery); these endpoints only manage configuration.

Use this as a reference for frontend validation and integration.

## Base URL

Primary CRUD endpoints are under `/api/v1/workflow/step-deadline-config/`. The CSV export lives at **`/api/v1/workflow/step-deadline-config/export/csv/`** (exact base path may vary based on your Django URL configuration).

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

- **Access Token**: Short-lived token used for API requests
- **Access Context**: Must be **`EMPLOYEE`**
- **Permissions**:
  - **List / create / retrieve / update / delete**: `workflow.workflowstepdeadlineconfig.write_workflowstepdeadlineconfig`
  - **CSV export**: `workflow.workflowstepdeadlineconfig.export_workflowstepdeadlineconfig` (separate from write, same pattern as `cms.feedback.export_feedback`)

### Authentication Header

All authenticated requests must include:

```text
Authorization: Bearer <access_token>
```

### Security Model

- Endpoints are **not** open to citizens; **employee context** is required.
- Users without the required permission for the route receive **403 Forbidden**.

---

## Background behavior (not HTTP)

The following is **not** exposed by these endpoints but is important for product understanding:

- **Business days**: Friday and Saturday are **not** counted when evaluating deadlines.
- **`required_days` meaning**: A step is treated as **at or past** its limit when elapsed business days **reach** `required_days` (no extra “grace” day beyond the configured allowance).
- **Escalation**: A periodic task notifies active users who hold the step’s role and persists dashboard-oriented records (`StepEscalationEvent`, `StepEscalationRecipient`). Notifications use type `workflow_step_deadline_exceeded`.

---

## Step Deadline Configuration Endpoints

### 1. List Step Deadline Configurations

**GET** `/step-deadline-config/`

**Authentication:** Required (JWT token)

**Access:** `EMPLOYEE` + permission `workflow.workflowstepdeadlineconfig.write_workflowstepdeadlineconfig`

Returns a **paginated** list of all deadline configurations, newest first (`-created_at`).

**Query Parameters:**

#### Pagination Parameters

- `limit` (Integer)
  - Maximum number of results to return
  - Default: Determined by `LimitOffsetPagination` settings
  - Must be positive integer (> 0)

- `offset` (Integer)
  - Number of results to skip
  - Default: `0`
  - Must be non-negative integer (>= 0)

#### Filter Parameters

- `workflow` (String, ULID)
  - Optional
  - Filter configs by workflow ID
  - Example: `?workflow=01JDQKWF000000000003`

- `step` (String, ULID)
  - Optional
  - Filter configs by step ID
  - Example: `?step=01JQSTEP00000000000001`

**Example Requests:**

```text
GET /api/v1/workflow/step-deadline-config/
GET /api/v1/workflow/step-deadline-config/?limit=20&offset=0
```

**Response (200 OK) - With records:**

```json
{
  "success": true,
  "data": {
    "count": 2,
    "next": null,
    "previous": null,
    "results": [
      {
        "id": "01JQABCDEF00000000000001",
        "workflow": "01JDQKWF000000000003",
        "workflow_name_en": "Request Data Application Workflow",
        "workflow_name_ar": "…",
        "step": "01JQSTEP00000000000001",
        "step_name_en": "Technical Assistant Review",
        "step_name_ar": "…",
        "required_days": 3,
        "created_at": "2026-03-18T10:00:00Z",
        "updated_at": "2026-03-18T10:00:00Z"
      }
    ]
  }
}
```

**Field descriptions (each result object):**

- `id`: String (ULID) - Configuration record ID
- `workflow`: String (ULID) - Workflow this config applies to
- `workflow_name_en` / `workflow_name_ar`: String - Read-only labels from workflow
- `step`: String (ULID) - Step this config applies to (**must belong to `workflow`**)
- `step_name_en` / `step_name_ar`: String - Read-only labels from step
- `required_days`: Integer - Allowed business days on the step (>= 1)
- `created_at` / `updated_at`: ISO 8601 datetimes (read-only)

---

### 2. Create Step Deadline Configuration

**POST** `/step-deadline-config/`

**Authentication:** Required (JWT token)

**Access:** `EMPLOYEE` + permission `workflow.workflowstepdeadlineconfig.write_workflowstepdeadlineconfig`

Creates a new configuration. There can be **at most one** config per `(workflow, step)` pair (database unique constraint).

**Request Body (JSON):**

```json
{
  "workflow": "01JDQKWF000000000003",
  "step": "01JQSTEP00000000000001",
  "required_days": 5
}
```

**Validation Rules:**

#### Required Fields

- `workflow` (String, ULID) - Existing workflow ID
- `step` (String, ULID) - Existing step ID that **belongs to** the selected `workflow`
- `required_days` (Integer) - Positive integer (`>= 1`)

#### Cross-field Validation

- **`step` must belong to `workflow`**: If `step.workflow_id != workflow.id`, the API returns a validation error on `step` (e.g. “The step must belong to the selected workflow.”).

#### Uniqueness

- Duplicate `(workflow, step)` is rejected at the API layer:
  - If any other config already exists for the same `workflow` and `step`, the request fails with a validation error on `step`.
  - This applies to both **create** (POST) and **update** (PUT/PATCH) operations.

**Response (201 Created):**

Returns the created object (same shape as list item, including read-only name fields).

```json
{
  "success": true,
  "data": {
    "id": "01JQABCDEF00000000000001",
    "workflow": "01JDQKWF000000000003",
    "workflow_name_en": "Request Data Application Workflow",
    "workflow_name_ar": "…",
    "step": "01JQSTEP00000000000001",
    "step_name_en": "Technical Assistant Review",
    "step_name_ar": "…",
    "required_days": 5,
    "created_at": "2026-03-18T10:00:00Z",
    "updated_at": "2026-03-18T10:00:00Z"
  }
}
```

---

### 3. Retrieve Step Deadline Configuration

**GET** `/step-deadline-config/<pk>/`

**Authentication:** Required (JWT token)

**Access:** `EMPLOYEE` + permission `workflow.workflowstepdeadlineconfig.write_workflowstepdeadlineconfig`

**Path Parameters:**

- `pk` (String, ULID) - Configuration record ID

**Response (200 OK):** Same object shape as create response.

**Response (404 Not Found):** If `pk` does not exist.

---

### 4. Update Step Deadline Configuration (full)

**PUT** `/step-deadline-config/<pk>/`

**Authentication:** Required (JWT token)

**Access:** `EMPLOYEE` + permission `workflow.workflowstepdeadlineconfig.write_workflowstepdeadlineconfig`

**Request Body:** Send all writable fields (typical DRF `ModelSerializer` behavior):

```json
{
  "workflow": "01JDQKWF000000000003",
  "step": "01JQSTEP00000000000001",
  "required_days": 7
}
```

Same validation as create: `step` must belong to `workflow`.

**Response (200 OK):** Updated object.

---

### 5. Update Step Deadline Configuration (partial)

**PATCH** `/step-deadline-config/<pk>/`

**Authentication:** Required (JWT token)

**Access:** `EMPLOYEE` + permission `workflow.workflowstepdeadlineconfig.write_workflowstepdeadlineconfig`

**Request Body:** Any subset of writable fields, e.g.:

```json
{
  "required_days": 2
}
```

If `workflow` and/or `step` are included, the combination must still satisfy `step` ∈ `workflow`.

**Response (200 OK):** Updated object.

---

### 6. Delete Step Deadline Configuration

**DELETE** `/step-deadline-config/<pk>/`

**Authentication:** Required (JWT token)

**Access:** `EMPLOYEE` + permission `workflow.workflowstepdeadlineconfig.write_workflowstepdeadlineconfig`

**Response (204 No Content):** Typical DRF destroy success (exact status may follow project conventions).

**Response (404 Not Found):** If `pk` does not exist.

---

### 7. Export step deadline configuration (CSV)

**GET** `/step-deadline-config/export/csv/`

**Authentication:** Required (JWT token)

**Access:** `EMPLOYEE` + permission `workflow.workflowstepdeadlineconfig.export_workflowstepdeadlineconfig`

Returns a **CSV** file (UTF-8 with BOM) with one row per deadline configuration:

| Column | Source |
|--------|--------|
| `service_name_en` | Workflow `name_en` |
| `service_name_ar` | Workflow `name_ar` |
| `role_name_en` | Step role `name` (English) |
| `role_name_ar` | Step role `name_ar` |
| `required_days` | Configured business days |

**Response (200 OK):** `Content-Type: text/csv; charset=utf-8`, `Content-Disposition: attachment; filename="workflow_step_deadline_configs.csv"`. Body is **not** JSON-wrapped (raw file download).

**Response (403 Forbidden):** Missing export permission or not `EMPLOYEE`.

---

## Typical Workflows to Configure

Use **`GET /api/v1/workflow/steps/?workflow=<workflow_id>`** (superuser-only in default setup) or your admin tools to discover `step` IDs.

Example workflow IDs from backfill (reference only; confirm in your environment):

- Researcher capability workflow: `01JDQKWF000000000002`
- Request data application workflow: `01JDQKWF000000000003`

---

## Error Responses (summary)

| Status | Scenario |
|--------|----------|
| 401 | Missing or invalid JWT |
| 403 | Not `EMPLOYEE`, or missing `write_workflowstepdeadlineconfig` (CRUD), or missing `export_workflowstepdeadlineconfig` (export only) |
| 404 | Unknown `<pk>` on detail routes |
| 400 | Validation errors (e.g. step not in workflow, invalid `required_days`, duplicate `(workflow, step)`) |

---

## Related Documentation

- Workflow review pool: `api-docs/workflow/pool/WORKFLOW_REVIEW_POOL_API_DOCUMENTATION.md`
- Workflow instances (read-only audit): `api-docs/workflow/instances/WORKFLOW_INSTANCES_API_DOCUMENTATION.md`
- Core workflow CRUD (superuser): `api-docs/workflow/defention/WORKFLOW_API_DOCUMENTATION.md`
