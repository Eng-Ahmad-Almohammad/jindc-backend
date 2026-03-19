# Workflow Reopen for Correction API Documentation

This document describes the **Workflow Reopen** API endpoints used to reopen **completed or rejected** application workflows (Researcher / Request Data) to a chosen review step for correction.

---

## Base URL

All endpoints are under `/api/v1/workflow/instances/<id>/` (exact base path may vary based on your Django URL configuration).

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

### Permission

- **`workflow.workflowinstance.reopen_workflowinstance`** — required for both endpoints below.

---

## Endpoints

### 1. List Reopen Targets

Returns the eligible `StepExecution` records that an operator can reopen the workflow to. Submitter steps are excluded.

**URL:** `GET /api/v1/workflow/instances/<id>/reopen-targets/`

**Path Parameters:**

| Parameter | Type   | Description                           |
|-----------|--------|---------------------------------------|
| `id`      | string | Workflow instance ID (ULID)           |

**Constraints:**

- The workflow instance must be in a **terminal** status (`completed` or `rejected`). Returns `400` otherwise.

**Success Response (200):**

```json
[
  {
    "id": "01JEXAMPLE000000000001",
    "step_name_en": "Technical Assistant Review",
    "step_name_ar": "مراجعة المساعد الفني",
    "step_order": 1,
    "is_initial": true,
    "status": "completed"
  },
  {
    "id": "01JEXAMPLE000000000002",
    "step_name_en": "Directorate Manager Review",
    "step_name_ar": "مراجعة مدير الإدارة",
    "step_order": 2,
    "is_initial": false,
    "status": "completed"
  }
]
```

---

### 2. Reopen Workflow

Reopens a terminal workflow instance to a chosen review step. The instance is returned to the review pool (unassigned) and downstream steps are reset.

**URL:** `POST /api/v1/workflow/instances/<id>/reopen/`

**Path Parameters:**

| Parameter | Type   | Description                           |
|-----------|--------|---------------------------------------|
| `id`      | string | Workflow instance ID (ULID)           |

**Request Body:**

| Field                       | Type   | Required | Description                                       |
|-----------------------------|--------|----------|---------------------------------------------------|
| `target_step_execution_id`  | string | Yes      | The `StepExecution` ID to reopen the workflow to.  |
| `notes`                     | string | No       | Correction note (visible to reviewers/frontend).   |

**Example Request:**

```json
{
  "target_step_execution_id": "01JEXAMPLE000000000001",
  "notes": "Application data needs correction before re-approval."
}
```

**Constraints:**

- Workflow instance must be in **`completed`** or **`rejected`** status.
- Only **Researcher** and **Request Data** application workflows are supported.
- Target step must belong to the same workflow instance.
- Target step **cannot** be the submitter step (`is_submitter_step=true` is forbidden).

**Success Response (200):**

Returns the updated `WorkflowInstance` object (same shape as other workflow instance endpoints).

```json
{
  "id": "01JWORKFLOWINSTANCE001",
  "status": "active",
  "current_step": "01JEXAMPLE000000000001",
  "assigned_to": null,
  "assignment_status": "unassigned",
  "completed_at": null,
  "published_at": null
}
```

---

## Behavior Details

### Side Effects on Reopen from `completed`

When reopening a workflow that was previously **approved** (`completed`):

| Application Type     | Side Effect Reversed                                                |
|----------------------|---------------------------------------------------------------------|
| Researcher           | The `RESEARCHER` public capability is **deleted** for the applicant.|
| Request Data         | All `RequestDataApplicationOutput` rows are set `is_published=false`.|

When reopening from **`rejected`**, no side effects need to be reversed (nothing was published or granted).

### Step Reset Rules

| Steps             | New Status    | Fields Cleared                              |
|-------------------|---------------|---------------------------------------------|
| Target step       | `in_progress` | `completed_at`, `assigned_to`, `notes`, `error_message` |
| Downstream steps  | `pending`     | `started_at`, `completed_at`, `assigned_to`, `notes`, `error_message` |
| Upstream steps    | *(unchanged)* | Kept as `completed` for historical record   |

### Pool Behavior

After reopen the instance is:
- `status = active`
- `assigned_to = null`, `assignment_status = unassigned`
- Visible in `GET /api/v1/workflow/review-pool/` for users whose role matches the target step's role.
- A reviewer must **claim** the instance before taking further actions (same as normal flow).

### Audit Trail

Each reopen creates **two** audit records:

1. **`WorkflowAudit`** (workflow-specific) — `action_type = workflow_reopened`, with `notes`, `target_step`, `data_before`/`data_after` (status transition), and `additional_data` containing `target_step_execution_id` and `target_step_name_en`.
2. **`AuditLog`** (centralized) — `action = workflow_reopened`, with `data_before`/`data_after` for status, and `additional_data` containing `note`, `target_step_execution_id`, `target_step_name_en`, and `workflow_instance_id`.

### Notifications

- Reviewers with the target step's role receive a **`workflow_reopened`** notification.
- The original submitter receives a **`workflow_reopened`** notification.

### Correction Model

After reopen, the workflow sits at the chosen review step. The **reviewer** (staff) at that step is responsible for corrections — the applicant does not have a submitter step to edit through. This is a **staff-only correction** model.

---

## Error Codes

| Code                          | HTTP | Description                                             |
|-------------------------------|------|---------------------------------------------------------|
| `invalid_status_for_reopen`   | 400  | Workflow is not in `completed` or `rejected` status.     |
| `content_type_not_supported`  | 400  | Content is not a Researcher or Request Data application. |
| `target_step_not_found`       | 400  | Step execution ID not found for this workflow instance.  |
| `submitter_step_not_allowed`  | 400  | Cannot reopen to the submitter step.                    |
