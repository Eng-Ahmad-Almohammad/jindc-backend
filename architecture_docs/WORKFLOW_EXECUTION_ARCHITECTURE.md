# Workflow Execution Architecture

## Overview

This document provides a comprehensive explanation of how the workflow system works at every step, from content submission through review, approval, and publication. The system implements a dynamic, version-locked workflow engine that supports content management workflows with role-based access control, frozen snapshots for versioning, and complete audit trails.

## Table of Contents

1. [Workflow Definition (Static Structure)](#workflow-definition-static-structure)
2. [Submission Phase](#submission-phase)
3. [Review Pool Phase](#review-pool-phase)
4. [Claim Phase](#claim-phase)
5. [Action Execution Phase](#action-execution-phase)
6. [Resubmission Phase](#resubmission-phase)
7. [Unclaim Phase](#unclaim-phase)
8. [Key Features](#key-features)
9. [Data Flow Summary](#data-flow-summary)
10. [Status Flow Diagram](#status-flow-diagram)

---

## Workflow Definition (Static Structure)

The workflow system is built on three core models that define the workflow structure:

### 1. Workflow Model
- **Purpose**: Container for workflow definition
- **Key Fields**:
  - `name_en`, `name_ar`: Workflow names
  - `active`: Whether workflow is active
  - `version`: Version number (increments when structure changes)
- **Behavior**: When workflow structure changes (steps added/removed/reordered), version increments. New submissions use latest version; existing instances stay locked to their submission version.

### 2. Step Model
- **Purpose**: Defines review steps in the workflow
- **Key Fields**:
  - `workflow`: ForeignKey to Workflow
  - `name_en`, `name_ar`: Step names
  - `is_initial`: Whether this is the starting step (only one per workflow)
  - `role`: ForeignKey to Role (determines who can review this step)
  - `x_position`, `y_position`: UI positioning for frontend visualization
- **Behavior**: Each step represents a review stage (e.g., "Directorate Manager Review", "Quality Officer Review")

### 3. Action Model
- **Purpose**: Defines available actions at each step
- **Key Fields**:
  - `step`: ForeignKey to Step (where this action is available)
  - `name_en`, `name_ar`: Action names
  - `action_type`: Type of action:
    - `STEP`: Move to next step
    - `COMPLETE_APPLICATION`: Finish workflow (approve/reject)
    - `RETURN_TO_SUBMITTER`: Return to submitter with notes
  - `status`: Action status (`APPROVED`, `REJECTED`, `CANCELLED`)
  - `next_step`: ForeignKey to Step (for `STEP` actions, defines where to go next)
- **Behavior**: Actions determine workflow progression and available transitions

---

## Submission Phase

When content is submitted to the workflow via `submit_content_to_workflow()`:

### Process Flow

1. **Workflow Resolution**
   - Finds workflow via `ContentWorkflowMapping` based on content type
   - Validates workflow is active
   - Checks if content already has a workflow instance

2. **Resubmission Check**
   - If existing instance is in submitter step and user is submitter → calls `resubmit_from_submitter()`
   - Otherwise, raises error if instance exists

3. **WorkflowInstance Creation**
   - Creates `WorkflowInstance` with:
     - `status = SUBMITTED` (blocks edit/delete)
     - `workflow_version = workflow.version` (locks to current version)
     - `submitted_by = user`
     - `submitted_at = now()`

4. **Frozen Step Snapshots (StepExecution)**
   - Creates `StepExecution` records for ALL steps in workflow
   - Stores frozen snapshots:
     - `step_name_en`, `step_name_ar` (frozen names)
     - `role` (frozen role reference)
     - `is_initial`, `step_order`
     - `status = IN_PROGRESS` for initial step, `PENDING` for others
   - **Purpose**: Ensures workflow versioning - even if step definition changes, execution uses original snapshot

5. **Frozen Action Snapshots (ActionExecution)**
   - Creates `ActionExecution` records for ALL actions in workflow
   - Stores frozen snapshots:
     - `action_name_en`, `action_name_ar` (frozen names)
     - `action_type`, `action_status` (frozen values)
     - `next_step` (frozen reference to `StepExecution`, not live `Step`)
   - **Purpose**: Ensures actions remain available even if workflow definition changes

6. **Initial State Setup**
   - Sets `current_step` to initial `StepExecution`
   - Creates audit log: `WORKFLOW_STARTED`

### Key Points

- **Version Locking**: All snapshots are frozen at submission time
- **Status**: Content moves to `SUBMITTED` status (cannot be edited/deleted)
- **Audit Trail**: Every action is logged in `WorkflowAudit`

---

## Review Pool Phase

The review pool shows applications available for review via `get_review_pool(user)`:

### Filtering Logic

1. **Role-Based Filtering**
   - Gets user's roles from `user.user_roles`
   - Filters `StepExecution` where:
     - `role_id IN user_role_ids`
     - `status = IN_PROGRESS` (current step)
     - `is_submitter_step = False` (exclude submitter steps)

2. **Status Filtering**
   - Only shows `WorkflowInstance` with status:
     - `SUBMITTED` (submitted but not yet claimed)
     - `ACTIVE` (claimed and in review)

3. **Assignment Filtering**
   - Only shows unassigned items: `assigned_to__isnull=True`
   - Excludes items already claimed by others

4. **Ordering**
   - Orders by `priority` (ascending), then `last_activity` (descending)

### Key Points

- **Version-Aware**: Uses frozen `StepExecution` snapshots, not live `Step` definitions
- **Role-Based Access**: Users only see applications for steps matching their roles
- **Pool-Based**: Multiple reviewers can see same pool, first to claim gets it

---

## Claim Phase

When a reviewer claims an application via `claim_workflow_item(workflow_instance, user)`:

### Process Flow

1. **Validation**
   - Checks `assignment_status != "assigned"` (not already claimed)
   - For submitter steps: Validates user is the submitter
   - For regular steps: Validates user has required role (from frozen `StepExecution.role`)

2. **Assignment**
   - Sets `assigned_to = user`
   - Sets `assigned_at = now()`
   - Sets `assignment_status = "assigned"`
   - Updates `StepExecution.assigned_to = user`

3. **Status Transition**
   - If status is `SUBMITTED` → changes to `ACTIVE`
   - If already `ACTIVE`, stays `ACTIVE`

4. **Audit Log**
   - Creates `WorkflowAudit` record:
     - `action_type = ASSIGNED`
     - `actor = user`
     - `target_step = current_step`

### Key Points

- **Exclusive Assignment**: Only one reviewer can claim an item at a time
- **Role Validation**: Must have matching role from frozen snapshot
- **Status Update**: `SUBMITTED` → `ACTIVE` when claimed

---

## Action Execution Phase

When a reviewer takes an action via `take_workflow_action(workflow_instance, action_id, user, notes)`:

### Process Flow

1. **Validation**
   - Validates `assigned_to_id == user.id` (only assigned reviewer can act)
   - Gets `ActionExecution` (frozen snapshot) by ID
   - Validates action belongs to current step

2. **Action Type Handling**

   **A. `STEP` Action (Move to Next Step)**
   - Marks current `StepExecution` as `COMPLETED`
   - Sets `completed_at = now()`
   - Sets next `StepExecution` to `IN_PROGRESS`
   - Sets `started_at = now()`
   - Updates `workflow_instance.current_step = next_step_execution`
   - Resets assignment (`assigned_to = None`, `assignment_status = "unassigned"`)
   - Status stays `ACTIVE`
   - **Result**: Application returns to pool for next step

   **B. `RETURN_TO_SUBMITTER` Action**
   - Marks current `StepExecution` as `COMPLETED`
   - Creates/updates submitter `StepExecution`:
     - `is_submitter_step = True`
     - `step = None` (no live step reference)
     - `status = COMPLETED` (not IN_PROGRESS)
     - `assigned_to = None`
   - Sets `workflow_instance.current_step = submitter_execution`
   - Sets `workflow_instance.status = DRAFT` (submitter can see in content list)
   - Resets assignment (unassigns)
   - Creates audit log: `RETURN_TO_SUBMITTER` with notes
   - **Result**: Application returns to submitter for correction

   **C. `COMPLETE_APPLICATION` Action**
   - Marks current `StepExecution` as `COMPLETED`
   - Based on `action_execution.action_status`:
     - **`APPROVED`**:
       - `workflow_instance.status = COMPLETED`
       - `published_at = now()`
       - Calls `publish_content_version()` to publish content
     - **`REJECTED`**:
       - `workflow_instance.status = REJECTED`
     - **Other**:
       - `workflow_instance.status = CANCELLED`
   - Sets `completed_at = now()`
   - Resets assignment
   - **Result**: Workflow ends, content published or rejected

3. **Audit Log Creation**
   - Creates `WorkflowAudit` record:
     - `action_type = STEP_COMPLETED`
     - `actor = user`
     - `action_execution = action_execution` (frozen snapshot)
     - `target_step = current_step`
     - `notes = notes` (if provided)

### Key Points

- **Frozen Actions**: Uses `ActionExecution` snapshots, not live `Action` objects
- **Frozen Steps**: Uses `StepExecution` snapshots for transitions
- **Notes Storage**: Notes stored in `WorkflowAudit`, not `StepExecution`
- **Multiple Notes**: Each action can have its own note (chronological history)

---

## Resubmission Phase

When submitter resubmits after correction via `resubmit_from_submitter(workflow_instance, user)`:

### Process Flow

1. **Validation**
   - Validates `current_step.is_submitter_step = True`
   - Validates `submitted_by_id == user.id` (only original submitter)

2. **Submitter Step Completion**
   - Marks submitter `StepExecution` as `COMPLETED`
   - Sets `completed_at = now()`

3. **Reset to Initial Step**
   - Finds initial `StepExecution` (where `is_initial = True`)
   - Resets initial step:
     - `status = IN_PROGRESS`
     - `started_at = now()`
     - `completed_at = None`
     - `assigned_to = None`

4. **Workflow Instance Reset**
   - Sets `current_step = initial_step_execution`
   - Sets `status = SUBMITTED` (back to pool)
   - Resets assignment

5. **Audit Log**
   - Creates `WorkflowAudit` record:
     - `action_type = STEP_COMPLETED`
     - `actor = user`
     - `target_step = initial_step_execution`
     - `additional_data = {"action": "resubmitted", ...}`

### Key Points

- **Status Flow**: `DRAFT` → `SUBMITTED` (back to review pool)
- **Restart**: Workflow restarts from initial step
- **Same Version**: Uses same frozen snapshots (no new version created)

---

## Unclaim Phase

When a reviewer unclaims an application via `unclaim_workflow_item(workflow_instance, user)`:

### Process Flow

1. **Validation**
   - Validates `assignment_status = "assigned"`
   - Validates `assigned_to_id == user.id` (only assigned reviewer)
   - Validates status is `SUBMITTED` or `ACTIVE` (cannot unclaim completed)

2. **Reset Assignment**
   - Sets `assigned_to = None`
   - Sets `assignment_status = "unassigned"`
   - Updates `StepExecution.assigned_to = None`

3. **Audit Log**
   - Creates `WorkflowAudit` record:
     - `action_type = RELEASED`
     - `actor = user`
     - `target_step = current_step`

### Key Points

- **Returns to Pool**: Item becomes available for other reviewers
- **Status Unchanged**: Status remains `SUBMITTED` or `ACTIVE`
- **Reversible**: Reviewer can claim again later

---

## Key Features

### 1. Version Locking

**Problem**: Workflow definitions can change (steps added/removed/reordered), but in-progress applications should continue with original workflow structure.

**Solution**:
- `WorkflowInstance.workflow_version` locks to submission version
- `StepExecution` stores frozen step snapshots at submission time
- `ActionExecution` stores frozen action snapshots at submission time
- All queries use frozen snapshots, not live definitions

**Example**:
- Application submitted under Workflow v1 with 3 steps
- Workflow updated to v2 with 4 steps
- Application continues with v1 structure (3 steps) using frozen snapshots

### 2. Status Flow

| Status | Description | Can Edit? | Can Delete? | Visible To |
|--------|-------------|-----------|-------------|------------|
| `DRAFT` | No workflow instance OR returned to submitter | ✅ Yes | ✅ Yes* | Submitter (in content list) |
| `SUBMITTED` | Submitted, waiting to be claimed | ❌ No | ❌ No | Reviewers (in pool) |
| `ACTIVE` | Claimed and in review | ❌ No | ❌ No | Assigned reviewer |
| `COMPLETED` | Published | ❌ No | ❌ No | Public |
| `REJECTED` | Rejected | ❌ No | ❌ No | Submitter |

*Can delete if no workflow instance exists

### 3. Notes System

**Storage**: Notes stored in `WorkflowAudit`, not `StepExecution`

**Features**:
- **Multiple Notes**: Each action can have its own note
- **Chronological History**: Notes ordered by `timestamp`
- **Action Association**: Notes linked to specific actions via `action_execution`
- **Visibility**: 
  - Reviewers see all notes for workflow instance
  - Submitters see notes when application is returned

**Query Example**:
```python
# Get all notes for a workflow instance
notes = WorkflowAudit.objects.filter(
    workflow_instance=workflow_instance,
    notes__isnull=False,
).exclude(notes="").order_by("timestamp")
```

### 4. Security Model

**Role-Based Access**:
- Users only see applications for steps matching their roles
- Role matching uses frozen `StepExecution.role`, not live `Step.role`
- Prevents unauthorized access even if role assignments change

**Assignment-Based Actions**:
- Only assigned reviewer can take actions
- Prevents multiple reviewers from acting simultaneously
- Assignment required before action execution

**Submitter Validation**:
- Only original submitter can resubmit
- Validated via `submitted_by_id == user.id`

### 5. Audit Trail

**Complete History**: Every action is logged in `WorkflowAudit`:
- `WORKFLOW_STARTED`: When content is submitted
- `ASSIGNED`: When reviewer claims application
- `RELEASED`: When reviewer unclaims application
- `STEP_COMPLETED`: When reviewer takes action
- `RETURN_TO_SUBMITTER`: When application is returned

**Audit Fields**:
- `actor`: User who performed action (ForeignKey to User)
- `action_execution`: Action that was taken (ForeignKey to ActionExecution)
- `target_step`: Step execution affected
- `notes`: Notes added by reviewer
- `timestamp`: When action occurred
- `additional_data`: Extra context (JSON)

---

## Data Flow Summary

```
Content Created (DRAFT)
    ↓
Submit to Workflow
    ↓
WorkflowInstance Created (SUBMITTED)
    ↓ (frozen snapshots created: StepExecution, ActionExecution)
Review Pool (visible to role-matched users)
    ↓
Claim (ASSIGNED, status → ACTIVE)
    ↓
Take Action:
    ├─ STEP → Next Step (back to pool, status stays ACTIVE)
    ├─ RETURN_TO_SUBMITTER → DRAFT (submitter can fix)
    └─ COMPLETE_APPLICATION → COMPLETED/REJECTED (workflow ends)
    ↓
[If STEP] → Back to Review Pool for next step
[If RETURN] → Submitter fixes → Resubmit → Back to Review Pool
[If COMPLETE] → Published or Rejected
```

---

## Status Flow Diagram

```
┌─────────┐
│  DRAFT  │ (No workflow instance OR returned to submitter)
└────┬────┘
     │ submit_content_to_workflow()
     ↓
┌─────────────┐
│  SUBMITTED  │ (Waiting to be claimed, blocks edit/delete)
└──────┬──────┘
       │ claim_workflow_item()
       ↓
┌──────────┐
│  ACTIVE  │ (Claimed and in review, blocks edit/delete)
└────┬─────┘
     │ take_workflow_action()
     ├─ STEP → Next Step (back to SUBMITTED/ACTIVE)
     ├─ RETURN_TO_SUBMITTER → DRAFT
     └─ COMPLETE_APPLICATION → COMPLETED/REJECTED
     │
     ↓
┌─────────────┐
│  COMPLETED  │ (Published)
└─────────────┘

┌───────────┐
│  REJECTED │ (Rejected)
└───────────┘
```

---

## Model Relationships

### WorkflowInstance
- **Belongs to**: `Workflow` (with version lock)
- **Has many**: `StepExecution` (frozen step snapshots)
- **Has many**: `ActionExecution` (frozen action snapshots)
- **Has many**: `WorkflowAudit` (audit trail)
- **Current step**: `current_step` (ForeignKey to `StepExecution`)

### StepExecution
- **Belongs to**: `WorkflowInstance`
- **References**: `Step` (original step definition, for audit)
- **Has many**: `ActionExecution` (actions available at this step)
- **Frozen fields**: `step_name_en`, `step_name_ar`, `role`, `is_initial`, `step_order`

### ActionExecution
- **Belongs to**: `WorkflowInstance` and `StepExecution`
- **References**: `Action` (original action definition, for audit)
- **Frozen fields**: `action_name_en`, `action_name_ar`, `action_type`, `action_status`
- **Frozen reference**: `next_step` (ForeignKey to `StepExecution`, not live `Step`)

### WorkflowAudit
- **Belongs to**: `WorkflowInstance`
- **References**: `User` (actor), `StepExecution` (target_step), `ActionExecution` (action_execution)
- **Stores**: `notes`, `action_type`, `timestamp`, `additional_data`

---

## API Endpoints

### Content Submission
- `POST /api/v1/kpi/admin/{id}/submit-to-workflow/` - Submit KPI to workflow

### Review Pool
- `GET /api/v1/workflow/review-pool/` - List applications in review pool
- `GET /api/v1/workflow/review-pool/{id}/` - Get application details
- `POST /api/v1/workflow/review-pool/{id}/claim/` - Claim application

### Assigned Applications
- `GET /api/v1/workflow/assigned/` - List assigned applications
- `GET /api/v1/workflow/assigned/{id}/` - Get assigned application details
- `POST /api/v1/workflow/assigned/{id}/action/` - Take action on assigned application
- `POST /api/v1/workflow/assigned/{id}/unclaim/` - Unclaim application

---

## Best Practices

1. **Always use frozen snapshots**: Query `StepExecution` and `ActionExecution`, not live `Step` and `Action`
2. **Check assignment**: Always validate `assigned_to_id == user.id` before taking actions
3. **Validate roles**: Use frozen `StepExecution.role` for role checks, not live `Step.role`
4. **Store notes in audit**: Use `WorkflowAudit.notes`, not `StepExecution.notes`
5. **Respect version locking**: Never modify frozen snapshots after creation
6. **Complete audit trail**: Always create `WorkflowAudit` records for state changes

---

## Conclusion

The workflow execution system provides a robust, version-aware, role-based content approval workflow with complete audit trails. The frozen snapshot approach ensures workflow changes don't affect in-progress applications, while the pool-based review system enables efficient parallel review processes.
