## User Relationships & Deletion Impact

This document summarizes how the core `identity.User` model is related to other models
across the project, and what happens when a `User` is **hard-deleted**.

It is intended as a backend reference when reasoning about:

- Account deletion behavior
- Data retention and audit requirements
- Cross-app impact of removing a user

---

## 1. Identity App

### 1.1 Models referencing `User`

| Model                     | Field   | Type | `on_delete` | Effect when `User` is deleted |
|---------------------------|---------|------|------------|--------------------------------|
| `IdentityProviderAccount` | `user`  | FK   | CASCADE    | All identity accounts for the user are deleted |
| `PublicCapability`        | `user`  | FK   | CASCADE    | All public capabilities for the user are deleted |
| `UserRole`                | `user`  | FK   | CASCADE    | All user–role assignments for the user are deleted |
| `OTPVerification`         | `user`  | FK   | CASCADE    | All OTP records for the user are deleted |
| `PasswordResetToken`      | `user`  | FK   | CASCADE    | All password reset tokens for the user are deleted |

### 1.2 Notes

- Identity-related data is tightly coupled to `User` and is removed together with the user.
- This matches the expectation that once a user deletes their account, their identity records
  (providers, OTPs, reset tokens, role links) should not be retained.

---

## 2. Notifications App

Relevant definitions:

- `notifications.models.Notification`
- `notifications.models.NotificationPreference`
- `notifications.models.DeviceToken`

### 2.1 Models & behavior

| Model                    | Field   | Type    | `on_delete` | Effect when `User` is deleted |
|--------------------------|---------|---------|------------|--------------------------------|
| `Notification`           | `user`  | FK      | CASCADE    | All notifications for the user are deleted |
| `NotificationPreference` | `user`  | OneToOne| CASCADE    | Notification preference row is deleted |
| `DeviceToken`            | `user`  | FK      | CASCADE    | All device tokens for the user are deleted |

### 2.2 Notes

- Notification-related data is fully removed with the user.
- This avoids leaving orphaned notifications or stale device tokens.

---

## 3. Content App

Relevant definition:

- `content.models.ContentNode.created_by`

### 3.1 Models & behavior

| Model        | Field       | Type | `on_delete` | Effect when `User` is deleted |
|--------------|-------------|------|------------|--------------------------------|
| `ContentNode`| `created_by`| FK   | SET_NULL   | Content nodes remain; `created_by` becomes `NULL` |

### 3.2 Notes

- Content lives independently of the user who created it.
- Audit information for “who created this” may need to be preserved elsewhere
  (e.g. in workflow/audit logs) if strict traceability is required.

---

## 4. KPI App

Relevant definitions:

- `kpi.models.KPI.created_by`
- `kpi.models.GovernorateKPI.created_by`
- `kpi.models.KPIWithTrends.created_by`

### 4.1 Models & behavior

| Model            | Field       | Type | `on_delete` | Effect when `User` is deleted |
|------------------|-------------|------|------------|--------------------------------|
| `KPI`            | `created_by`| FK   | SET_NULL   | KPI remains; `created_by` becomes `NULL` |
| `GovernorateKPI` | `created_by`| FK   | SET_NULL   | Governorate KPI remains; `created_by` becomes `NULL` |
| `KPIWithTrends`  | `created_by`| FK   | SET_NULL   | KPI With Trends remains; `created_by` becomes `NULL` |

### 4.2 Notes

- Analytical content is preserved when a user is deleted; only authorship linkage is lost.

---

## 5. Superset Integration App

Relevant definitions:

- `superset_integration.models.Dataset.created_by`
- `superset_integration.models.Dataset.shared_with_users`
- `superset_integration.models.Dashboard.created_by`
- `superset_integration.models.Dashboard.shared_with_users`

### 5.1 Models & behavior

| Model      | Field               | Type | `on_delete` / behavior  | Effect when `User` is deleted |
|------------|---------------------|------|-------------------------|--------------------------------|
| `Dataset`  | `created_by`        | FK   | SET_NULL                | Dataset remains; `created_by` becomes `NULL` |
| `Dataset`  | `shared_with_users` | M2M  | Auto delete through rows| Dataset remains; the user is removed from the sharing list |
| `Dashboard`| `created_by`        | FK   | SET_NULL                | Dashboard remains; `created_by` becomes `NULL` |
| `Dashboard`| `shared_with_users` | M2M  | Auto delete through rows| Dashboard remains; the user is removed from the sharing list |

### 5.2 Notes

- Datasets and dashboards remain usable after a user is deleted.
- Any direct “sharing” relationships to that user are automatically cleaned up.

---

## 6. Workflow App

Relevant definitions:

- `workflow.models.WorkflowInstance.submitted_by`
- `workflow.models.WorkflowInstance.assigned_to`
- `workflow.models.StepExecution.assigned_to`
- `workflow.models.WorkflowAudit.actor`

### 6.1 Models & behavior

| Model             | Field         | Type | `on_delete` | Effect when `User` is deleted |
|-------------------|---------------|------|------------|--------------------------------|
| `WorkflowInstance`| `submitted_by`| FK   | SET_NULL   | Workflow instance remains; `submitted_by` becomes `NULL` |
| `WorkflowInstance`| `assigned_to` | FK   | PROTECT    | **Prevents** deleting the user while assigned instances exist |
| `StepExecution`   | `assigned_to` | FK   | PROTECT    | **Prevents** deleting the user while step executions reference them |
| `WorkflowAudit`   | `actor`       | FK   | SET_NULL   | Audit log remains; `actor` becomes `NULL` |

### 6.2 Notes

- `SET_NULL` on `submitted_by` allows users (especially citizens) to delete their accounts
  while preserving workflow instances for audit purposes. The workflow instance and all
  application data remain intact, but the user reference is set to NULL.
- `PROTECT` on `assigned_to` enforces strong governance for employees currently assigned
  to review items: deleting a user who is actively assigned to workflow items is not
  allowed until those items are reassigned or otherwise cleaned up.
- `WorkflowAudit` keeps the log entry but can drop the direct user reference,
  which is acceptable from a data integrity standpoint.

---

## 7. CMS Feedback App

Relevant definition:

- `cms.feedback.models.Feedback.employee`

### 7.1 Models & behavior

| Model     | Field     | Type | `on_delete` | Effect when `User` is deleted |
|-----------|-----------|------|------------|--------------------------------|
| `Feedback`| `employee`| FK   | SET_NULL   | Feedback remains; `employee` becomes `NULL` |

### 7.2 Notes

- Feedback tickets are preserved; the “responding employee” link becomes `NULL`
  if that employee user is removed.

---

## 8. Summary by `on_delete` Category

### 8.1 CASCADE (deleted with `User`)

Deleted together with the user:

- `IdentityProviderAccount` rows for that user
- `PublicCapability` rows for that user
- `UserRole` rows where `user` is that user
- `OTPVerification` rows for that user
- `PasswordResetToken` rows for that user
- `Notification` rows for that user
- `NotificationPreference` for that user
- `DeviceToken` rows for that user

### 8.2 SET_NULL (kept, but user link removed)

Kept but detached from the user:

- `ContentNode.created_by`
- `KPI.created_by`, `GovernorateKPI.created_by`, `KPIWithTrends.created_by`
- `Dataset.created_by`, `Dashboard.created_by`
- `WorkflowInstance.submitted_by`
- `WorkflowAudit.actor`
- `Feedback.employee`

### 8.3 PROTECT (block user deletion)

These relations **prevent deleting a `User`** while rows still reference them:

- `WorkflowInstance.assigned_to`
- `StepExecution.assigned_to`

### 8.4 Many-to-Many cleanup

The following many-to-many relations automatically remove join rows
when a `User` is deleted (the related objects remain):

- `Dataset.shared_with_users`
- `Dashboard.shared_with_users`

---

## 9. Implications for Account Deletion

Given the current design (hard delete in `delete_user_account`):

- Identity and notification data tied directly to the user is removed.
- Content, KPIs, datasets, dashboards, workflows, and feedback generally remain,
  but some may block deletion via `PROTECT` until cleaned up.
- Backend or admin tooling should handle/provide:
  - Re-assignment or archival of workflow instances before deleting key employees.
  - Clear UX to inform users that deletion is permanent and what data remains
    only in aggregated or audit form.
