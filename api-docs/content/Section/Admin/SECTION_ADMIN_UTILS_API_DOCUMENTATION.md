# Section Admin Utils API Documentation

This document describes the admin Section submit-to-workflow endpoint and its validation rules. Use this as a reference for frontend validation implementation.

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
  - `content.contentnode.write_contentnode` for submit-to-workflow endpoint

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Section Admin Endpoints

### 1. Submit Section to Workflow

**POST** `/admin/sections/<id>/submit-to-workflow/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.write_contentnode` with `EMPLOYEE` access context

Submit a section to workflow. This endpoint handles both:

- Initial submission of a draft section
- Resubmission when the section was returned to the submitter

**Path Parameters:**

- `id` (String, required)
  - Section ID (ULID format)
  - Must be a valid section ID that exists in the system
  - Must not be archived (`is_archived=False`)
  - Error codes:
    - `not_found`: "Content node not found." (400)

**Request Body:**

No request body is required.

**Validation Rules:**

#### Business Rules:

1. **Ownership Requirement**:
   - User must be the owner (creator) of the section
   - Ownership is checked via `IsOwnerOrReadOnly` permission
   - Error code: `permission_denied` if user is not the owner

2. **Section State**:
   - Section must exist and not be archived
   - Section can be in `draft` state (no workflow instance) or returned to submitter (workflow status=`draft`)

3. **Workflow Status Transitions**:
   - **Initial submission**: Creates new workflow instance with status=`submitted`
   - **Resubmission**: Updates existing workflow instance from `draft` to `submitted`
   - Section cannot be submitted if already in `submitted`, `active`, `paused`, or `completed` status

4. **Workflow Instance Creation**:
   - Creates `WorkflowInstance` linked to the section
   - Creates `StepExecution` records for all workflow steps
   - Creates `ActionExecution` records for all actions
   - Sets workflow status to `submitted` (awaiting claim by reviewer)

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "detail": "Content node submitted to workflow successfully."
  }
}
```

**Error Responses:**

#### 400 Bad Request - Section not found:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "id",
        "code": "not_found",
        "detail": "Content node not found."
      }
    ]
  }
}
```

This error occurs when:
- Section ID does not exist
- Section is archived (`is_archived=True`)
- Section type does not match (not a section)

#### 400 Bad Request - Section already in active workflow state:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": null,
        "code": "workflow_active",
        "detail": "Section is already in workflow review."
      }
    ]
  }
}
```

This error occurs when the section is already:
- Submitted (`submitted` status)
- Under review (`active` or `paused` status)
- Published (`completed` status)

#### 403 Forbidden - Not owner or missing permission:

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

This error occurs when:
- User is not the owner (creator) of the section
- User does not have `content.contentnode.write_contentnode` permission
- Access context is not `EMPLOYEE`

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

---

## Example Use Cases

### 1. Submit Section to Workflow (Initial Submission)

```javascript
const sectionId = "01JDQKSECTION0000000001";

fetch(`/api/v1/content/admin/sections/${sectionId}/submit-to-workflow/`, {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(data.data.detail);
      // Section status changes from "draft" to "submitted"
      // Section is now available in the review pool for reviewers
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Resubmit Section After Return to Submitter

```javascript
const sectionId = "01JDQKSECTION0000000001";

// Section was returned to submitter with notes
// User makes corrections and resubmits
fetch(`/api/v1/content/admin/sections/${sectionId}/submit-to-workflow/`, {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(data.data.detail);
      // Section status changes from "draft" (returned) to "submitted"
      // Section is available in review pool again
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Handle Submission Errors

```javascript
const sectionId = "01JDQKSECTION0000000001";

fetch(`/api/v1/content/admin/sections/${sectionId}/submit-to-workflow/`, {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Section submitted successfully");
    } else {
      const error = data.error;
      
      if (error.errors && error.errors.length > 0) {
        const firstError = error.errors[0];
        
        switch (firstError.code) {
          case "not_found":
            console.error("Section not found or archived");
            break;
          case "workflow_active":
            console.error("Section is already in workflow review");
            break;
          case "permission_denied":
            console.error("You are not the owner of this section");
            break;
          default:
            console.error("Error:", firstError.detail);
        }
      }
    }
  });
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Section IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. The endpoint requires `EMPLOYEE` access context
4. **Ownership Requirement**:
   - Only the creator (owner) of the section can submit it to workflow
   - Ownership is determined by the `created_by` field
   - Permission check uses `IsOwnerOrReadOnly`
5. **Workflow Status Transitions**:
   - Initial submission: `draft` → `submitted`
   - Resubmission: `draft` (returned) → `submitted`
   - Cannot submit if status is `submitted`, `active`, `paused`, or `completed`
6. **Workflow Instance Creation**:
   - Creates frozen snapshots of workflow steps (`StepExecution`)
   - Creates frozen snapshots of actions (`ActionExecution`)
   - Ensures workflow versioning (workflow changes don't affect submitted sections)
7. **Review Pool**:
   - After submission, section appears in the review pool
   - Reviewers with appropriate roles can claim and review the section
   - Section status changes to `active` when claimed
8. **Return to Submitter**:
   - If section is returned to submitter, status becomes `draft`
   - Submitter can make corrections and resubmit using the same endpoint
   - Resubmission creates new workflow instance or updates existing one
9. **Error Handling**:
   - 400 errors for validation issues (not found, already in workflow)
   - 403 errors for permission issues (not owner, missing permission)
   - 401 errors for authentication issues
10. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
11. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
12. The endpoint returns 201 Created status code on successful submission
