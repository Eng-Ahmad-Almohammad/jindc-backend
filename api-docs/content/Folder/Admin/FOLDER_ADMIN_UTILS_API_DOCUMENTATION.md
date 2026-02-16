# Folder Admin Utils API Documentation

This document describes the admin Folder submit-to-workflow endpoint and its validation rules. Use this as a reference for frontend validation implementation.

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

## Folder Admin Endpoints

### 1. Submit Folder to Workflow

**POST** `/admin/folders/<id>/submit-to-workflow/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `content.contentnode.write_contentnode` with `EMPLOYEE` access context

Submit a folder to workflow. This endpoint handles both:

- Initial submission of a draft folder
- Resubmission when the folder was returned to the submitter

**Path Parameters:**

- `id` (String, required)
  - Folder ID (ULID format)
  - Must be a valid folder ID that exists in the system
  - Must not be archived (`is_archived=False`)
  - Error codes:
    - `not_found`: "Content node not found." (400)

**Request Body:**

No request body is required.

**Validation Rules:**

#### Business Rules:

1. **Ownership Requirement**:
   - User must be the owner (creator) of the folder
   - Ownership is checked via `IsOwnerOrReadOnly` permission
   - Error code: `permission_denied` if user is not the owner

2. **Folder State**:
   - Folder must exist and not be archived
   - Folder can be in `draft` state (no workflow instance) or returned to submitter (workflow status=`draft`)

3. **Workflow Status Transitions**:
   - **Initial submission**: Creates new workflow instance with status=`submitted`
   - **Resubmission**: Updates existing workflow instance from `draft` to `submitted`
   - Folder cannot be submitted if already in `submitted`, `active`, `paused`, or `completed` status

4. **Workflow Instance Creation**:
   - Creates `WorkflowInstance` linked to the folder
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

#### 400 Bad Request - Folder not found:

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
- Folder ID does not exist
- Folder is archived (`is_archived=True`)
- Folder type does not match (not a folder)

#### 400 Bad Request - Folder already in active workflow state:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": null,
        "code": "workflow_active",
        "detail": "Folder is already in workflow review."
      }
    ]
  }
}
```

This error occurs when the folder is already:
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
- User is not the owner (creator) of the folder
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

### 1. Submit Folder to Workflow (Initial Submission)

```javascript
const folderId = "01JDQKFOLDER0000000001";

fetch(`/api/v1/content/admin/folders/${folderId}/submit-to-workflow/`, {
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
      // Folder status changes from "draft" to "submitted"
      // Folder is now available in the review pool for reviewers
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Resubmit Folder After Return to Submitter

```javascript
const folderId = "01JDQKFOLDER0000000001";

// Folder was returned to submitter with notes
// User makes corrections and resubmits
fetch(`/api/v1/content/admin/folders/${folderId}/submit-to-workflow/`, {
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
      // Folder status changes from "draft" (returned) to "submitted"
      // Folder is available in review pool again
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Handle Submission Errors

```javascript
const folderId = "01JDQKFOLDER0000000001";

fetch(`/api/v1/content/admin/folders/${folderId}/submit-to-workflow/`, {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Folder submitted successfully");
    } else {
      const error = data.error;
      
      if (error.errors && error.errors.length > 0) {
        const firstError = error.errors[0];
        
        switch (firstError.code) {
          case "not_found":
            console.error("Folder not found or archived");
            break;
          case "workflow_active":
            console.error("Folder is already in workflow review");
            break;
          case "permission_denied":
            console.error("You are not the owner of this folder");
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
2. Folder IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. The endpoint requires `EMPLOYEE` access context
4. **Ownership Requirement**:
   - Only the creator (owner) of the folder can submit it to workflow
   - Ownership is determined by the `created_by` field
   - Permission check uses `IsOwnerOrReadOnly`
5. **Workflow Status Transitions**:
   - Initial submission: `draft` → `submitted`
   - Resubmission: `draft` (returned) → `submitted`
   - Cannot submit if status is `submitted`, `active`, `paused`, or `completed`
6. **Workflow Instance Creation**:
   - Creates frozen snapshots of workflow steps (`StepExecution`)
   - Creates frozen snapshots of actions (`ActionExecution`)
   - Ensures workflow versioning (workflow changes don't affect submitted folders)
7. **Review Pool**:
   - After submission, folder appears in the review pool
   - Reviewers with appropriate roles can claim and review the folder
   - Folder status changes to `active` when claimed
8. **Return to Submitter**:
   - If folder is returned to submitter, status becomes `draft`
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
