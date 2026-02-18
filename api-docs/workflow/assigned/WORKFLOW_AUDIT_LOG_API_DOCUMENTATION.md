# Workflow Audit Log API Documentation

This document describes the Workflow Audit Log API endpoint and its validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/workflow/audit-log/` (exact base path may vary based on your Django URL configuration).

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

This API uses **JWT (JSON Web Tokens)** for authentication. The endpoint requires:

- **Access Token**: Short-lived token (1 hour) used for API requests
- **Access Context**: Must be `EMPLOYEE` context
- **Access Control**: Users can only view audit logs for content objects where they are:
  - The submitter (user who submitted the content)
  - The assigned reviewer (user currently assigned to review)
  - A superuser or admin

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

### Security Model

- **User-specific access**: Users can only view audit logs for content objects they have access to
- **Permission checks**: The endpoint verifies if the user is the submitter, assigned reviewer, or has admin privileges
- **Content-based access**: Access is determined by the content object (KPI, Dataset, etc.) rather than the workflow instance ID

---

## Allowed Content Types

The endpoint supports the following content types (case-insensitive):

- `kpi` - KPI content type
- `kpiwithtrends` - KPI With Trends content type
- `dataset` - Dataset content type
- `dashboard` - Dashboard content type
- `topic` - ContentNode with type='topic'
- `section` - ContentNode with type='section'
- `folder` - ContentNode with type='folder'

**Note:** The content type parameter is case-insensitive and will be converted to lowercase before lookup.

---

## Action Audit Types

The audit log tracks various types of actions and state changes in the workflow. Each audit log entry has an `action_type` field that indicates what happened. The following action types are used:

### 1. `workflow_started` - Workflow Started

- **Meaning**: The workflow was initiated when content was submitted
- **When it occurs**: When a user submits content to the workflow for the first time
- **Actor**: Usually the submitter (user who submitted the content)
- **Context**: This is the first entry in the audit log for a workflow instance

### 2. `step_started` - Step Started

- **Meaning**: A workflow step has begun execution
- **When it occurs**: When a workflow moves to a new step
- **Actor**: System or the user who triggered the step transition
- **Context**: Indicates that a step is now active and awaiting action

### 3. `step_completed` - Step Completed

- **Meaning**: A workflow step has been completed
- **When it occurs**: When a reviewer takes an action that completes the current step
- **Actor**: The reviewer who took the action
- **Context**: This is the most common action type and indicates that a step was finished, which may include:
  - Moving to the next step
  - Approving/rejecting the application
  - Returning to submitter
- **Additional Info**: Check `action_execution_type` and `action_execution_status` for more details about what action was taken

### 4. `step_failed` - Step Failed

- **Meaning**: A workflow step failed to execute
- **When it occurs**: When an error occurs during step execution
- **Actor**: System or the user who triggered the action
- **Context**: Indicates a failure in the workflow process

### 5. `assigned` - Assigned

- **Meaning**: A workflow instance was assigned to a reviewer
- **When it occurs**: When a reviewer claims a workflow instance from the review pool
- **Actor**: The reviewer who claimed the instance
- **Context**: Indicates that a reviewer has taken ownership of reviewing the content

### 6. `released` - Released

- **Meaning**: A workflow instance was unassigned/released
- **When it occurs**: When a reviewer unclaims a workflow instance or after taking an action
- **Actor**: The reviewer who released the instance
- **Context**: Indicates that the instance is no longer assigned and is available in the review pool again

### 7. `note_added` - Note Added

- **Meaning**: A note or comment was added to the workflow
- **When it occurs**: When a reviewer adds notes while taking an action
- **Actor**: The reviewer who added the note
- **Context**: Notes provide feedback or context about actions taken

### 8. `return_to_submitter` - Return to Submitter

- **Meaning**: The application was returned to the submitter for corrections
- **When it occurs**: When a reviewer takes a "Return to Submitter" action
- **Actor**: The reviewer who returned the application
- **Context**: Indicates that the submitter needs to make corrections and resubmit

**Note:** The `action_type` field provides the high-level category of what happened. For more detailed information about specific actions (like approve, reject, move to next step), check the `action_execution_type` and `action_execution_status` fields in the audit log entry.

---

## Workflow Audit Log Endpoint

### Retrieve Audit Log for Content Object

**GET** `/audit-log/<content_type>/<object_id>/`

**Authentication:** Required (JWT token)

**Access Context:** `EMPLOYEE` required

**Path Parameters:**

- `content_type` (String, required)
  - Content type model name (case-insensitive)
  - Must be one of the allowed content types: `kpi`, `kpiwithtrends`, `dataset`, `dashboard`, `topic`, `section`, `folder`
  - Will be converted to lowercase before lookup
  - Error codes:
    - `client_error`: "Invalid content type: {content_type}" (400 Bad Request)

- `object_id` (String, ULID, required)
  - Content object ID (ULID format)
  - Must be a valid ULID
  - Must correspond to an existing content object of the specified type
  - Error codes:
    - `not_found`: "No workflow instance found for this content object." (404 Not Found)

Retrieve all audit log entries for a specific content object. Returns a complete history of all workflow actions, state changes, and notes for the content object, ordered by timestamp (most recent first).

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "workflow_instance_id": "01JDQKWI0000000001",
    "content_type": "kpi",
    "object_id": "01JDQKKPI0000000001",
    "status": "active",
    "audit_logs": [
      {
        "id": "01JDQKWA0000000001",
        "action_type": "workflow_started",
        "action_type_display": "Workflow Started",
        "actor": "01JDQKUSR0000000001",
        "actor_name": "John Doe",
        "actor_email": "john.doe@example.com",
        "action_execution": null,
        "action_name_en": null,
        "action_name_ar": null,
        "action_execution_type": null,
        "action_execution_type_display": null,
        "action_execution_status": null,
        "action_execution_status_display": null,
        "target_step": "01JDQKSE0000000001",
        "step_name_en": "Initial Review",
        "step_name_ar": "المراجعة الأولية",
        "next_step_name_en": null,
        "next_step_name_ar": null,
        "notes": "",
        "timestamp": "2024-01-01T00:00:00Z",
        "additional_data": {},
        "is_actor_submitter": true
      },
      {
        "id": "01JDQKWA0000000002",
        "action_type": "assigned",
        "action_type_display": "Assigned",
        "actor": "01JDQKUSR0000000002",
        "actor_name": "Jane Smith",
        "actor_email": "jane.smith@example.com",
        "action_execution": null,
        "action_name_en": null,
        "action_name_ar": null,
        "action_execution_type": null,
        "action_execution_type_display": null,
        "action_execution_status": null,
        "action_execution_status_display": null,
        "target_step": "01JDQKSE0000000001",
        "step_name_en": "Initial Review",
        "step_name_ar": "المراجعة الأولية",
        "next_step_name_en": null,
        "next_step_name_ar": null,
        "notes": "",
        "timestamp": "2024-01-01T10:00:00Z",
        "additional_data": {
          "assigned_to": "01JDQKUSR0000000002"
        },
        "is_actor_submitter": false
      },
      {
        "id": "01JDQKWA0000000003",
        "action_type": "step_completed",
        "action_type_display": "Step Completed",
        "actor": "01JDQKUSR0000000002",
        "actor_name": "Jane Smith",
        "actor_email": "jane.smith@example.com",
        "action_execution": "01JDQKAE0000000001",
        "action_name_en": "Approve",
        "action_name_ar": "الموافقة",
        "action_execution_type": "step",
        "action_execution_type_display": "Step",
        "action_execution_status": "approved",
        "action_execution_status_display": "Approved",
        "target_step": "01JDQKSE0000000001",
        "step_name_en": "Initial Review",
        "step_name_ar": "المراجعة الأولية",
        "next_step_name_en": "Final Review",
        "next_step_name_ar": "المراجعة النهائية",
        "notes": "All requirements met. Moving to final review.",
        "timestamp": "2024-01-01T11:00:00Z",
        "additional_data": {
          "action_id": "01JDQKAE0000000001"
        },
        "is_actor_submitter": false
      },
      {
        "id": "01JDQKWA0000000004",
        "action_type": "step_completed",
        "action_type_display": "Step Completed",
        "actor": "01JDQKUSR0000000003",
        "actor_name": "Bob Johnson",
        "actor_email": "bob.johnson@example.com",
        "action_execution": "01JDQKAE0000000002",
        "action_name_en": "Complete Application",
        "action_name_ar": "إكمال الطلب",
        "action_execution_type": "complete_application",
        "action_execution_type_display": "Complete Application",
        "action_execution_status": "approved",
        "action_execution_status_display": "Approved",
        "target_step": "01JDQKSE0000000002",
        "step_name_en": "Final Review",
        "step_name_ar": "المراجعة النهائية",
        "next_step_name_en": null,
        "next_step_name_ar": null,
        "notes": "Application approved and published.",
        "timestamp": "2024-01-01T12:00:00Z",
        "additional_data": {
          "action_id": "01JDQKAE0000000002"
        },
        "is_actor_submitter": false
      }
    ]
  }
}
```

**Response (200 OK) - No audit logs:**

```json
{
  "success": true,
  "data": {
    "workflow_instance_id": "01JDQKWI0000000001",
    "content_type": "kpi",
    "object_id": "01JDQKKPI0000000001",
    "status": "submitted",
    "audit_logs": []
  }
}
```

**Field Descriptions:**

#### Top-Level Response Fields:

- `workflow_instance_id`: String (ULID) - Unique identifier for the workflow instance
- `content_type`: String - Content type model name (e.g., "kpi", "dataset")
- `object_id`: String (ULID) - ID of the content object
- `status`: String - Current workflow status (`"draft"`, `"submitted"`, `"active"`, `"paused"`, `"completed"`, `"cancelled"`, `"rejected"`, `"failed"`, `"archived"`)
- `audit_logs`: Array - List of audit log entries, ordered by timestamp (most recent first)

#### Audit Log Entry Fields:

- `id`: String (ULID) - Unique identifier for the audit log entry
- `action_type`: String - Action audit type (see Action Audit Types section above)
- `action_type_display`: String - Human-readable action type display name
- `actor`: String (ULID) or null - User ID who performed this action
- `actor_name`: String or null - Full name of the actor
- `actor_email`: String or null - Email address of the actor
- `action_execution`: String (ULID) or null - ActionExecution ID (frozen snapshot) if this entry is related to an action
- `action_name_en`: String or null - Action name in English (from ActionExecution)
- `action_name_ar`: String or null - Action name in Arabic (from ActionExecution)
- `action_execution_type`: String or null - Action execution type (`"step"`, `"complete_application"`, `"return_to_submitter"`)
- `action_execution_type_display`: String or null - Human-readable action execution type display name
- `action_execution_status`: String or null - Action execution status (`"approved"`, `"rejected"`, `"cancelled"`)
- `action_execution_status_display`: String or null - Human-readable action execution status display name
- `target_step`: String (ULID) or null - StepExecution ID that this action relates to
- `step_name_en`: String or null - Step name in English (from StepExecution)
- `step_name_ar`: String or null - Step name in Arabic (from StepExecution)
- `next_step_name_en`: String or null - Next step name in English (if action moves to next step)
- `next_step_name_ar`: String or null - Next step name in Arabic (if action moves to next step)
- `notes`: String - Notes/feedback added with this action (can be empty)
- `timestamp`: String - ISO 8601 datetime when this action occurred
- `additional_data`: Object - Additional context data (varies by action type)
- `is_actor_submitter`: Boolean - Whether the actor is the submitter of the content

**Error Responses:**

#### 400 Bad Request - Invalid content type:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "invalid",
        "detail": "Invalid content type: invalidtype"
      }
    ]
  }
}
```

#### 404 Not Found - No workflow instance found:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "not_found",
        "detail": "No workflow instance found for this content object."
      }
    ]
  }
}
```

#### 403 Forbidden - No permission to view audit log:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "permission_denied",
        "detail": "You do not have permission to view this audit log."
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

### 1. Retrieve Audit Log for a KPI

```javascript
const contentType = "kpi";
const objectId = "01JDQKKPI0000000001";

fetch(`/api/v1/workflow/audit-log/${contentType}/${objectId}/`, {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Workflow instance ID:", data.data.workflow_instance_id);
      console.log("Content type:", data.data.content_type);
      console.log("Status:", data.data.status);
      console.log("Total audit log entries:", data.data.audit_logs.length);

      // Display audit log entries
      data.data.audit_logs.forEach((entry) => {
        console.log(
          `${entry.timestamp} - ${entry.action_type_display} by ${entry.actor_name}`,
        );
        if (entry.notes) {
          console.log(`  Notes: ${entry.notes}`);
        }
      });
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Display Audit Log in a Timeline

```javascript
const contentType = "dataset";
const objectId = "01JDQKDS0000000001";

fetch(`/api/v1/workflow/audit-log/${contentType}/${objectId}/`, {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const auditLogs = data.data.audit_logs;

      // Generate timeline display
      auditLogs.forEach((entry) => {
        const message = generateMessage(entry);
        console.log(`[${entry.timestamp}] ${message}`);
      });
    }
  });

function generateMessage(entry) {
  const actor = entry.actor_name || "System";
  const actionType = entry.action_type;

  // Use action_type, action_execution_type, and action_execution_status
  // to generate human-readable messages
  if (actionType === "workflow_started") {
    return entry.is_actor_submitter
      ? "You submitted your application"
      : `${actor} submitted the application`;
  } else if (actionType === "assigned") {
    return entry.is_actor_submitter
      ? `${actor} claimed your application`
      : `${actor} claimed the application`;
  } else if (actionType === "step_completed") {
    if (entry.action_execution_type === "complete_application") {
      if (entry.action_execution_status === "approved") {
        return entry.is_actor_submitter
          ? `${actor} approved your application`
          : `${actor} approved the application`;
      } else if (entry.action_execution_status === "rejected") {
        return entry.is_actor_submitter
          ? `${actor} rejected your application`
          : `${actor} rejected the application`;
      }
    } else if (entry.action_execution_type === "return_to_submitter") {
      return entry.is_actor_submitter
        ? `${actor} returned your application to you`
        : `${actor} returned the application to the submitter`;
    } else if (entry.action_execution_type === "step") {
      return entry.is_actor_submitter
        ? `${actor} moved your application to ${entry.next_step_name_en}`
        : `${actor} moved the application to ${entry.next_step_name_en}`;
    }
  } else if (actionType === "released") {
    return entry.is_actor_submitter
      ? `${actor} unclaimed your application`
      : `${actor} unclaimed the application`;
  }

  // Fallback
  return `${actor} ${entry.action_type_display.toLowerCase()}`;
}
```

### 3. Filter Audit Log by Action Type

```javascript
const contentType = "dashboard";
const objectId = "01JDQKDB0000000001";

fetch(`/api/v1/workflow/audit-log/${contentType}/${objectId}/`, {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const auditLogs = data.data.audit_logs;

      // Filter for step_completed actions only
      const stepCompletedActions = auditLogs.filter(
        (entry) => entry.action_type === "step_completed",
      );

      console.log("Step completed actions:", stepCompletedActions);

      // Filter for actions with notes
      const actionsWithNotes = auditLogs.filter(
        (entry) => entry.notes && entry.notes.trim() !== "",
      );

      console.log("Actions with notes:", actionsWithNotes);
    }
  });
```

### 4. Display Audit Log Table

```javascript
const contentType = "topic";
const objectId = "01JDQKTOPIC0000000001";

fetch(`/api/v1/workflow/audit-log/${contentType}/${objectId}/`, {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const auditLogs = data.data.audit_logs;

      // Create table data
      const tableData = auditLogs.map((entry) => ({
        timestamp: entry.timestamp,
        action: entry.action_type_display,
        actor: entry.actor_name || "System",
        step: entry.step_name_en || "-",
        actionName: entry.action_name_en || "-",
        status: entry.action_execution_status_display || "-",
        notes: entry.notes || "-",
      }));

      console.table(tableData);
    }
  });
```

### 5. Check if Application Was Returned to Submitter

```javascript
const contentType = "kpi";
const objectId = "01JDQKKPI0000000001";

fetch(`/api/v1/workflow/audit-log/${contentType}/${objectId}/`, {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const auditLogs = data.data.audit_logs;

      // Check if application was returned to submitter
      const returnedToSubmitter = auditLogs.some(
        (entry) =>
          entry.action_type === "return_to_submitter" ||
          (entry.action_type === "step_completed" &&
            entry.action_execution_type === "return_to_submitter"),
      );

      if (returnedToSubmitter) {
        const returnEntry = auditLogs.find(
          (entry) =>
            entry.action_type === "return_to_submitter" ||
            (entry.action_type === "step_completed" &&
              entry.action_execution_type === "return_to_submitter"),
        );
        console.log("Application was returned to submitter");
        console.log("Returned by:", returnEntry.actor_name);
        console.log("Notes:", returnEntry.notes);
        console.log("Timestamp:", returnEntry.timestamp);
      } else {
        console.log("Application was not returned to submitter");
      }
    }
  });
```

---

## Validation Details

### Content Type Validation

- **Required**: Yes
- **Type**: String
- **Case**: Case-insensitive (converted to lowercase)
- **Allowed values**: `kpi`, `kpiwithtrends`, `dataset`, `dashboard`, `topic`, `section`, `folder`
- **Error codes**:
  - `invalid`: "Invalid content type: {content_type}" (400 Bad Request)

### Object ID Validation

- **Required**: Yes
- **Type**: String (ULID)
- **Must exist**: Must correspond to an existing content object of the specified type
- **Must have workflow**: The content object must have an associated workflow instance
- **Error codes**:
  - `not_found`: "No workflow instance found for this content object." (404 Not Found)

### Permission Validation

Users can only view audit logs if they are:

1. **The submitter**: User who submitted the content (`submitted_by` matches current user)
2. **The assigned reviewer**: User currently assigned to review (`assigned_to` matches current user)
3. **Superuser or admin**: User has superuser privileges or belongs to admin group

**Error codes**:
- `permission_denied`: "You do not have permission to view this audit log." (403 Forbidden)

---

## Notes

1. **Content-Based Access**: The endpoint uses `content_type` and `object_id` instead of `workflow_instance_id`, making it easier for applicants to access audit logs using their content object ID (e.g., KPI ID).

2. **Ordering**: Audit log entries are ordered by timestamp in descending order (most recent first).

3. **Action Execution Details**: For `step_completed` actions, check `action_execution_type` and `action_execution_status` to understand what specific action was taken (approve, reject, move to next step, return to submitter).

4. **Actor Information**: The `is_actor_submitter` field helps determine if the actor is the submitter, which is useful for generating context-aware messages (e.g., "your application" vs "the application").

5. **Notes**: Notes are stored with actions and provide feedback or context. They are visible to all users who have access to the audit log.

6. **Action Execution**: The `action_execution` field references a frozen ActionExecution snapshot, ensuring versioning is maintained even if workflow definitions change.

7. **Step Information**: Both current step (`step_name_en`, `step_name_ar`) and next step (`next_step_name_en`, `next_step_name_ar`) information is provided when available.

8. **Additional Data**: The `additional_data` field contains extra context that varies by action type (e.g., `assigned_to` user ID for assignment actions).

9. **Authentication**:
   - All requests require authentication with JWT token
   - All requests require `EMPLOYEE` access context
   - Users can only access audit logs for content objects they have permission to view

10. **Response Format**: All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`

11. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, and `detail` for each error.

12. **Datetime Format**: All datetime fields are in ISO 8601 format (UTC).

13. **ID Format**: All IDs (workflow instance, audit log entry, actor, action execution, step execution) are ULIDs (Universally Unique Lexicographically Sortable Identifiers).

14. **Content Type Support**: The API supports all content types that can have workflow instances:
    - KPI (`kpi`)
    - KPI With Trends (`kpiwithtrends`)
    - Dataset (`dataset`)
    - Dashboard (`dashboard`)
    - Topic (`topic`) - ContentNode with type='topic'
    - Section (`section`) - ContentNode with type='section'
    - Folder (`folder`) - ContentNode with type='folder'

15. **Action Audit Types**: The audit log tracks various action types (see Action Audit Types section above). The most common types are:
    - `workflow_started`: When content is first submitted
    - `assigned`: When a reviewer claims an instance
    - `step_completed`: When a reviewer takes an action
    - `released`: When an instance is unclaimed
    - `return_to_submitter`: When an application is returned for corrections

16. **Frontend Message Generation**: The endpoint provides all necessary data fields for the frontend to generate human-readable messages. Use `action_type`, `action_execution_type`, `action_execution_status`, `is_actor_submitter`, and other fields to build context-aware messages.

17. **Empty Audit Logs**: If a workflow instance exists but has no audit log entries, the `audit_logs` array will be empty.

18. **Null Values**: Many fields can be `null` if they don't apply to a specific audit log entry. For example, `action_execution` fields are `null` for assignment/release actions that don't involve taking a workflow action.

19. **Workflow Status**: The response includes the current workflow status, which can help determine the current state of the workflow.

20. **Versioning**: Action executions reference frozen snapshots (ActionExecution), ensuring that audit logs remain accurate even if workflow definitions are modified or deleted.
