# Publishing Workflow Architecture Design

## Overview

This architecture integrates with an existing dynamic workflow system that uses Workflow, Steps, and Actions tables. The system supports:

- **Dynamic Workflows**: Workflows can be modified at any time (steps can be added/removed/reordered)
- **Workflow Versioning**: When a workflow changes, new submissions use the new version
- **Application Versioning**: Content submitted under workflow v1 continues with v1 even if workflow changes to v2
- **Pool-Based Review**: Reviewers see a pool of content for their current step, can claim items, and take actions
- **Step-Based Access**: Users who review step 1 cannot review step 2 (prevents same user reviewing multiple steps)
- **Save as Draft**: Content creators can save content multiple times before submitting

The architecture integrates the existing dynamic workflow system with content types (ContentNodes, KPIs, KPIWithTrends, Datasets, Dashboards) using GenericForeignKey pattern.

## Current State Analysis

**Existing Publishing Status:**

- `Dataset.is_published` (boolean) - simple on/off
- `Dashboard.is_published` (boolean) - simple on/off
- `KPI` and `KPIWithTrends` - no publishing status
- `ContentNode` - no publishing status

**Existing Permission System:**

- Role-based permissions via `identity` app
- Access contexts (EMPLOYEE, etc.)
- Permission checks via `HasPermissionWithContext`

## Architecture Components

### 1. Integration with Existing Dynamic Workflow System

**Existing Models (confirmed):**

- `Workflow` - Defines a workflow with code, name_ar, name_en, subservice_id, active
- `Step` - Defines steps in a workflow with name_ar, name_en, is_initial, position_id, form_id, link_form
- `Action` - Defines actions available at each step with action_type, status, step, next_step
- `WorkflowInstance` - Tracks application progress (for applications, not content)
- `StepExecution` - Tracks execution of individual steps
- `WorkflowTransition` - Defines valid transitions between steps
- `WorkflowAudit` - Complete audit trail of workflow actions

**Key Observations:**

- Steps use `position_id` (not eligible_roles) to determine who can review
- Steps have `is_initial` flag to mark the first step
- Steps have `link_form` to distinguish applicant vs position steps
- Actions determine `next_step` based on `action_type` and `status`
- System uses employee_number/position from JWT tokens (not Django User directly)
- WorkflowInstance is for applications (MongoDB), we need ContentWorkflowInstance for content

**Key Requirements:**

- Workflows can be modified dynamically (steps added/removed/reordered)
- When workflow changes, we need to add versioning (not currently in Workflow model)
- Content submitted under workflow v1 continues with v1 (version locking)
- Users who review step N cannot review step N+1 (step-based access control)
- Use position_id from Step to determine pool eligibility

### 2. Content-to-Workflow Integration Model

**New Model: `ContentWorkflowInstance`**

- Links content to a workflow instance (snapshot of workflow at submission time)
- Uses GenericForeignKey to support any content type
- Tracks: workflow_version, current_step, workflow_state
- Created when content is submitted for review
- Locks to workflow version at submission time

**New Model: `ContentStepInstance`**

- Snapshot of a workflow step at the time content was submitted
- Stores: step_id, step_name_ar, step_name_en, position_id, is_initial (frozen at submission)
- Links to ContentWorkflowInstance
- Ensures content follows the workflow version it was submitted under
- Similar to StepExecution but for content (not applications)

**New Model: `ContentStepAssignment`**

- Tracks when a reviewer claims content for a specific step
- Links to ContentWorkflowInstance, ContentStepInstance
- Tracks: employee_number, employee_name, employee_position (from JWT), claimed_at, status
- Prevents same employee from reviewing multiple steps
- One assignment per step per content instance
- Similar to WorkflowInstance assignment fields but for content

### 3. State Transition and Action Tracking

**Reuse Existing: `WorkflowAudit` (extend for content)**

- Can reuse WorkflowAudit model but need to link to ContentWorkflowInstance
- Or create `ContentWorkflowAudit` similar structure
- Tracks all state changes and step transitions with audit trail
- Fields: content_workflow_instance, action_type, actor_employee_number, target_step, data_before, data_after
- Records which action was taken (from Action table)

**Workflow States (derived from current step):**

- `DRAFT` - Not yet submitted (no workflow instance)
- `ACTIVE` - Submitted and in workflow (has workflow instance, current_step)
- `COMPLETED` - Completed workflow (reached final step and approved = PUBLISHED)
- `CANCELLED` - Cancelled/Rejected at any step (returns to DRAFT)
- `ARCHIVED` - Published content that was archived

**Reviewer Actions (from Action table):**

- Actions are defined dynamically in Action table
- `action_type`: 'external_entity', 'complete_application', 'step'
- `status`: 'completed', 'cancelled', 'rejected'
- Each step can have different available actions
- Actions determine next step via `next_step` ForeignKey
- Actions with `action_type='complete_application'` and `status='completed'` publish content

### 4. Database Schema

**Existing Models (confirmed):**

```python
# Existing workflow app

class Workflow(models.Model):
    """Dynamic workflow definition."""
    code = models.PositiveIntegerField(null=True, blank=True)
    name_ar = models.CharField(max_length=255, blank=True, null=True)
    name_en = models.CharField(max_length=255, blank=True, null=True)
    subservice_id = models.CharField(max_length=255)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # NOTE: Versioning needs to be added for content workflow support

class Step(models.Model):
    """Steps within a workflow."""
    workflow = models.ForeignKey(Workflow, related_name='steps', on_delete=models.CASCADE)
    name_ar = models.CharField(max_length=255)
    name_en = models.CharField(max_length=255)
    is_initial = models.BooleanField(default=False)  # Marks first step
    position_id = models.CharField(max_length=255, blank=True, null=True)  # Who can review
    form_id = models.CharField(max_length=255, blank=True, null=True)
    link_form = models.CharField(max_length=20, choices=[('applicant', 'Applicant'), ('position', 'Position')])

class Action(models.Model):
    """Actions available at each step."""
    name_en = models.CharField(max_length=255)
    name_ar = models.CharField(max_length=255)
    action_type = models.CharField(max_length=20, choices=[
        ('external_entity', 'External Entity'),
        ('complete_application', 'Complete Application'),
        ('step', 'Step'),
    ])
    status = models.CharField(max_length=20, choices=[
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
        ('rejected', 'Rejected'),
    ])
    step = models.ForeignKey(Step, on_delete=models.CASCADE, related_name='actions_from')
    next_step = models.ForeignKey(Step, on_delete=models.CASCADE, related_name='actions_to', null=True, blank=True)
```

**New Integration Models:**

```python
# New models to integrate content with dynamic workflow
# NOTE: Need to add version field to Workflow model first

class ContentWorkflowInstance(BaseModel):
    """Instance of content going through a workflow (version-locked)."""
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.CharField(max_length=26)
    content_object = GenericForeignKey('content_type', 'object_id')

    workflow = models.ForeignKey(Workflow, on_delete=models.PROTECT, related_name='content_instances')
    workflow_version = models.IntegerField(default=1)  # Lock to version at submission
    current_step = models.ForeignKey(Step, null=True, on_delete=models.SET_NULL, related_name='active_content_instances')

    # Status (reuse WorkflowInstance.STATUS_CHOICES pattern)
    status = models.CharField(
        max_length=20,
        choices=[
            ('draft', 'Draft'),
            ('active', 'Active'),
            ('paused', 'Paused'),
            ('completed', 'Completed'),  # Published
            ('cancelled', 'Cancelled'),   # Rejected
            ('archived', 'Archived'),
        ],
        default='draft'
    )

    # Creator/submitter (from JWT token)
    submitted_by_employee_number = models.CharField(max_length=255, blank=True, null=True)
    submitted_by_employee_name = models.CharField(max_length=255, blank=True, null=True)
    submitted_at = models.DateTimeField(null=True)
    published_at = models.DateTimeField(null=True)

    # Metadata
    metadata = models.JSONField(default=dict, blank=True)
    priority = models.IntegerField(default=1)

    class Meta:
        unique_together = ['content_type', 'object_id']
        indexes = [
            models.Index(fields=['status', 'current_step']),
            models.Index(fields=['workflow', 'status']),
        ]

class ContentStepInstance(BaseModel):
    """Snapshot of workflow step at submission time (frozen)."""
    content_workflow_instance = models.ForeignKey(
        ContentWorkflowInstance,
        related_name='step_instances',
        on_delete=models.CASCADE
    )
    step = models.ForeignKey(Step, on_delete=models.PROTECT)  # Reference to step
    step_name_ar = models.CharField(max_length=255)  # Frozen at submission
    step_name_en = models.CharField(max_length=255)  # Frozen at submission
    position_id = models.CharField(max_length=255, blank=True, null=True)  # Frozen at submission
    is_initial = models.BooleanField(default=False)  # Frozen at submission

    # Track completion
    status = models.CharField(
        max_length=20,
        choices=[
            ('pending', 'Pending'),
            ('in_progress', 'In Progress'),
            ('completed', 'Completed'),
            ('failed', 'Failed'),
            ('skipped', 'Skipped'),
        ],
        default='pending'
    )
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by_employee_number = models.CharField(max_length=255, blank=True, null=True)
    completed_by_employee_name = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        unique_together = ['content_workflow_instance', 'step']
        ordering = ['started_at']

class ContentStepAssignment(BaseModel):
    """Tracks when reviewer claims content for a specific step."""
    content_workflow_instance = models.ForeignKey(
        ContentWorkflowInstance,
        related_name='step_assignments',
        on_delete=models.CASCADE
    )
    step_instance = models.ForeignKey(
        ContentStepInstance,
        related_name='assignments',
        on_delete=models.CASCADE
    )
    # Employee info from JWT token
    assigned_to_employee_number = models.CharField(max_length=255, blank=True, null=True)
    assigned_to_employee_name = models.CharField(max_length=255, blank=True, null=True)
    assigned_to_position = models.CharField(max_length=255, blank=True, null=True)
    assigned_at = models.DateTimeField(auto_now_add=True)
    assignment_status = models.CharField(
        max_length=20,
        choices=[
            ('unassigned', 'Unassigned'),
            ('assigned', 'Assigned'),
            ('completed', 'Completed')
        ],
        default='unassigned'
    )
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ['content_workflow_instance', 'step_instance', 'assigned_to_employee_number']
        # Prevent same employee from reviewing multiple steps
        constraints = [
            models.UniqueConstraint(
                fields=['content_workflow_instance', 'assigned_to_employee_number'],
                condition=models.Q(assignment_status='assigned'),
                name='one_active_assignment_per_employee'
            )
        ]

class ContentWorkflowAudit(BaseModel):
    """Audit trail for content workflow transitions and actions (similar to WorkflowAudit)."""
    content_workflow_instance = models.ForeignKey(
        ContentWorkflowInstance,
        related_name='audit_logs',
        on_delete=models.CASCADE
    )
    action_type = models.CharField(
        max_length=50,
        choices=[
            ('workflow_started', 'Workflow Started'),
            ('step_started', 'Step Started'),
            ('step_completed', 'Step Completed'),
            ('step_failed', 'Step Failed'),
            ('transition_executed', 'Transition Executed'),
            ('form_submitted', 'Form Submitted'),
            ('status_changed', 'Status Changed'),
            ('assigned', 'Assigned'),
            ('note_added', 'Note Added'),
        ]
    )

    # Actor from JWT token
    actor_employee_number = models.CharField(max_length=255, blank=True, null=True)
    actor_employee_name = models.CharField(max_length=255, blank=True, null=True)
    actor_employee_position = models.CharField(max_length=255, blank=True, null=True)
    target_step = models.ForeignKey(Step, on_delete=models.SET_NULL, null=True, blank=True)

    # Data and context
    data_before = models.JSONField(default=dict, blank=True)
    data_after = models.JSONField(default=dict, blank=True)
    additional_data = models.JSONField(default=dict, blank=True)

    # Metadata
    timestamp = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)

    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['content_workflow_instance', 'action_type']),
            models.Index(fields=['actor_employee_number', 'timestamp']),
        ]
```

### 5. Dynamic Workflow Logic - Pool-Based Review per Step

**Workflow Versioning (to be added):**

- Need to add `version` field to Workflow model (currently missing)
- When Workflow is modified (steps added/removed/reordered), `version` increments
- New submissions use latest workflow version
- Existing ContentWorkflowInstance remains locked to its submission version
- ContentStepInstance stores frozen snapshot of steps at submission time

**Pool-Based Review Flow per Step:**

1. **Save as Draft (DRAFT state)**

   - Creator can save content multiple times
   - No ContentWorkflowInstance created yet
   - Content remains editable

2. **Submit for Review (DRAFT → ACTIVE)**

   - Creator submits content
   - ContentWorkflowInstance created with current Workflow version
   - ContentStepInstance created for each step in workflow (frozen snapshot)
   - Content moves to initial step (Step with is_initial=True)
   - Content becomes available in pool for initial step's position_id

3. **View Pool (per Step)**

   - Reviewers see pool of content at their current step
   - Pool filtered by: employee's position (from JWT) matches step's position_id
   - Shows: available (not claimed), claimed_by_me, claimed_by_others

4. **Claim from Pool (ACTIVE state)**

   - Reviewer with matching position_id for current step claims content
   - ContentStepAssignment created with employee_number/name/position from JWT
   - Prevents others from claiming same step
   - Prevents same employee from claiming other steps (constraint)

5. **Take Action (after claiming):**

   - Reviewer takes action defined in Action table for current step
   - Actions determine next step via `next_step` ForeignKey:
     - **Action with action_type='step'**: Move to next_step
     - **Action with action_type='complete_application' and status='completed'**: Publish (COMPLETED)
     - **Action with status='rejected' or 'cancelled'**: Reject (CANCELLED)
   - ContentStepAssignment marked as completed
   - ContentWorkflowAudit created with action details

6. **Step Progression:**

   - When step is approved, move to next step (from Action.next_step)
   - Content becomes available in pool for next step's position_id
   - Previous step's ContentStepAssignment is completed
   - Current step updated in ContentWorkflowInstance

7. **Publishing (ACTIVE → COMPLETED)**

   - Occurs when action with action_type='complete_application' and status='completed' is taken
   - Content becomes visible to public
   - ContentWorkflowInstance.status = 'completed'
   - ContentWorkflowInstance.published_at = now()

8. **Rejection (ACTIVE → CANCELLED → DRAFT)**
   - Any step can reject (action with status='rejected' or 'cancelled')
   - Content returns to creator
   - ContentWorkflowInstance.status = 'cancelled'
   - ContentWorkflowInstance can be kept for audit or deleted

**Allowed Transitions:**

- `DRAFT → ACTIVE` (submit, creates workflow instance with version lock)
- `ACTIVE → ACTIVE` (step progression: current_step changes via Action.next_step)
- `ACTIVE → COMPLETED` (action with action_type='complete_application' and status='completed')
- `ACTIVE → CANCELLED → DRAFT` (action with status='rejected' or 'cancelled')
- `COMPLETED → ARCHIVED` (by Admin)
- `ARCHIVED → DRAFT` (by Admin for restoration)

**Validation Rules:**

- Content must be complete before submission
- Workflow must be active (active=True) for new submissions
- Only employees with position matching current step's position_id can see pool
- Only reviewer who claimed current step can take action
- Same employee cannot review multiple steps (enforced by constraint)
- Workflow version is locked at submission (cannot change mid-workflow)
- Step instances are frozen at submission (workflow changes don't affect in-progress content)
- Actions must have valid next_step or be completion actions

### 6. API Design

**New Endpoints:**

```
POST /api/v1/workflow/save-draft/{content_type}/{object_id}/
 - Save content as draft (no workflow instance created)
 - Requires: user must be creator
 - Body: { ...content fields... }
 - No workflow tracking, just content save

POST /api/v1/workflow/submit/{content_type}/{object_id}/
 - Submit content for review (DRAFT → ACTIVE)
 - Requires: submit_for_review permission
 - Body: {
     workflow_id: 1  # Optional, uses default if not provided
   }
 - Creates ContentWorkflowInstance with current workflow version
 - Creates ContentStepInstance for each step (frozen snapshot)
 - Moves to initial step (is_initial=True), makes available in pool

GET /api/v1/workflow/pool/
 - Get review pool for current employee at their current step
 - Query params:
   - ?content_type=contentnode
   - ?step_id=1 (filter by specific step)
   - ?status=available|claimed_by_me|claimed_by_others
 - Returns content in ACTIVE where:
   - Current step's position_id matches employee's position (from JWT)
   - Shows: available, claimed_by_me, claimed_by_others

POST /api/v1/workflow/claim/{content_type}/{object_id}/
 - Claim content from pool for current step
 - Requires: employee's position (from JWT) must match current step's position_id
 - Requires: employee hasn't reviewed previous steps (constraint check)
 - Creates ContentStepAssignment with employee info from JWT
 - Prevents others from claiming same step

GET /api/v1/workflow/available-actions/{content_type}/{object_id}/
 - Get available actions for current step
 - Returns actions from Action table for current step
 - Shows: action_type, status, next_step

POST /api/v1/workflow/take-action/{content_type}/{object_id}/
 - Take action on claimed content
 - Requires: reviewer must have claimed current step
 - Body: {
     action_id: 1,  # From Action table
     comments: string (optional),
     additional_data: dict (optional)
   }
 - Executes action: moves to next_step or completes workflow
 - Creates ContentWorkflowAudit
 - Marks ContentStepAssignment as completed

POST /api/v1/workflow/release/{content_type}/{object_id}/
 - Release claimed content back to pool (without action)
 - Requires: reviewer must have claimed current step
 - Removes ContentStepAssignment, content available for others

POST /api/v1/workflow/withdraw/{content_type}/{object_id}/
 - Creator withdraws content from workflow (ACTIVE → DRAFT)
 - Requires: submit_for_review permission and must be creator
 - Ends workflow process, sets ContentWorkflowInstance.status = 'cancelled' (or deletes)

POST /api/v1/workflow/archive/{content_type}/{object_id}/
 - Archive published content (COMPLETED → ARCHIVED)
 - Requires: publish_content permission
 - Sets ContentWorkflowInstance.status = 'archived'

GET /api/v1/workflow/status/{content_type}/{object_id}/
 - Get current workflow state, step, and history
 - Returns: {
     status: "active",
     workflow: { id, name_en, name_ar, version },
     current_step: { id, name_en, name_ar, position_id },
     step_instances: [...],  # All steps in workflow
     current_assignment: { employee_number, employee_name, assigned_at } or null,
     audit_logs: [...],
     can_employee_review: boolean  # Based on position and step constraints
   }

GET /api/v1/workflow/my-submissions/
 - List all content submitted by current user
 - Shows: workflow, current step, who claimed it (if any), progress

GET /api/v1/workflow/workflows/
 - List available workflows (for selection on submit)
 - Returns active workflows with their step counts
```

**Modified Existing Endpoints:**

- All list endpoints: Filter by `workflow_status` (default: only COMPLETED for public, all for admin)
- All create endpoints: Create with `DRAFT` state (no workflow instance)
- All update endpoints: Only allow updates if status is `DRAFT` or `ACTIVE` (with permission)

### 7. Public vs Admin Views

**Public Endpoints:**

- Only return content with `COMPLETED` status (published)
- Filter automatically applied in queryset

**Admin Endpoints:**

- Show all statuses with filtering option
- `?workflow_status=draft` - filter by status
- `?workflow_status=active` - pending review items
- `?workflow_status=completed` - published items

### 8. Migration Strategy

**Phase 1: Add Workflow to New Content**

- Create integration models
- New content automatically gets DRAFT state

**Phase 2: Migrate Existing Published Content**

- Set `is_published=True` → `ContentWorkflowInstance.status=COMPLETED`
- Set `is_published=False` → `ContentWorkflowInstance.status=DRAFT`
- Create ContentWorkflowAudit records for migrated content

**Phase 3: Deprecate Old Fields**

- Keep `is_published` for backward compatibility (read-only)
- Gradually migrate to workflow status

### 9. Integration Points

**ContentNodes:**

- Add workflow state tracking
- Public API only shows PUBLISHED topics/sections
- Admin can see all states

**KPIs & KPIWithTrends:**

- Add workflow status
- Only COMPLETED KPIs appear in public endpoints
- Cache refresh only runs for COMPLETED KPIs

**Datasets & Dashboards:**

- Migrate from `is_published` boolean to workflow state
- Maintain backward compatibility during transition

### 10. Workflow Visualization

**Dynamic Workflow with Versioning Example:**

```mermaid
sequenceDiagram
    participant Creator
    participant Reviewer1 as Reviewer (Step 1)
    participant Reviewer2 as Reviewer (Step 2)
    participant System

    Note over System: Workflow v1: Step1 → Step2 → Step3
    Creator->>System: Save as Draft
    Creator->>System: Submit (Workflow v1)
    System->>System: Create WorkflowInstance (v1 locked)
    System->>System: Create StepInstances (frozen)
    System->>System: Add to Pool Step 1

    Reviewer1->>System: View Pool Step 1
    Reviewer1->>System: Claim Content
    Reviewer1->>System: Approve
    System->>System: Move to Step 2

    Note over System: Workflow changed to v2 (4 steps now)
    Note over System: But this content stays on v1

    Reviewer2->>System: View Pool Step 2
    Reviewer2->>System: Claim Content
    Reviewer2->>System: Approve
    System->>System: Move to Step 3 (final)
    System->>System: Publish (PUBLISHED)

    Note over Creator,System: New Submission
    Creator->>System: Submit New Content
    System->>System: Create WorkflowInstance (v2 locked)
    System->>System: Uses new 4-step workflow
```

### 11. Files to Create/Modify

**Existing Files (confirmed):**

- `workflow/models.py` - Workflow, Step, Action, WorkflowInstance, StepExecution, WorkflowTransition, WorkflowAudit (existing)
- `workflow/admin.py` - Admin interface for managing workflows (existing)

**New Integration Files:**

- `workflow/content_models.py` - ContentWorkflowInstance, ContentStepInstance, ContentStepAssignment, ContentWorkflowAudit
- `workflow/content_serializers.py` - Content workflow integration serializers (submit, claim, take_action, status)
- `workflow/content_views.py` - Content workflow integration API endpoints (pool, claim, take_action, status)
- `workflow/content_permissions.py` - Content workflow permission classes
- `workflow/content_utils.py` - Content workflow execution logic, step progression, version locking, pool filtering
- `workflow/migrations/` - Database migrations for content integration models and Workflow.version field

**Modified Files:**

- `workflow/models.py` - Add `version` field to Workflow model
- `kpi/views.py` - Add workflow status filtering to public endpoints
- `content/views.py` - Add workflow status filtering
- `superset_integration/views.py` - Migrate from is_published to workflow
- `kpi/filters.py` - Add workflow_status filter
- All admin list views - Add workflow status filtering

### 12. Business Rules

1. **Content Visibility:**

   - Public APIs: Only COMPLETED (published) content
   - Admin APIs: All statuses (filterable)

2. **Editing Rules:**

   - DRAFT: Creator can edit freely, can save multiple times before submitting
   - ACTIVE: Creator cannot edit (must withdraw first)
   - ACTIVE: Only reviewer who claimed current step can take action
   - COMPLETED: Can only archive, not edit directly (must create new version or go back to DRAFT)

3. **Dynamic Workflow Rules:**

   - Workflow version is locked when content is submitted
   - Step instances are frozen at submission (workflow changes don't affect in-progress content)
   - New submissions use latest workflow version
   - Workflow can be modified (steps added/removed/reordered) without affecting in-progress content

4. **Pool-Based Review Rules (per Step):**

   - Pool is filtered by current step's position_id matching employee's position (from JWT)
   - Multiple employees with same position can see same pool
   - Only one employee can claim content per step (prevents conflicts)
   - Same employee cannot review multiple steps (enforced by constraint)
   - Reviewer must claim before taking action
   - Reviewer can release claim back to pool without taking action
   - Creator can see current step, who claimed it, and workflow progress
   - Content moves through steps based on Action.next_step definitions

5. **Step Progression:**

   - Actions determine next step (from Action.next_step)
   - Action with action_type='complete_application' and status='completed' publishes content
   - Action with status='rejected' or 'cancelled' returns to DRAFT
   - Actions with action_type='step' move to next_step

6. **Deletion Rules:**

   - DRAFT: Can delete
   - ACTIVE: Cannot delete (must reject or withdraw first)
   - COMPLETED: Cannot delete (must archive first)

7. **Cache Refresh:**

   - Only COMPLETED KPIs trigger cache refresh jobs
   - DRAFT/ACTIVE KPIs are excluded from cache updates

8. **Search Indexing:**

   - Only COMPLETED content indexed in search
   - Admin search can include all statuses

## Implementation Phases

**Phase 1: Integration with Existing Workflow**

- Add `version` field to Workflow model
- Create content integration models (ContentWorkflowInstance, ContentStepInstance, etc.)
- Implement workflow execution logic with version locking
- Create step progression and pool filtering logic (using position_id)
- Extract employee info from JWT tokens for assignments

**Phase 2: Integration**

- Integrate with ContentNodes
- Integrate with KPIs and KPIWithTrends
- Add workflow status filtering to public endpoints

**Phase 3: Migration**

- Migrate Datasets and Dashboards from is_published
- Create migration scripts for existing data

**Phase 4: Advanced Features**

- Workflow notifications (email/UI when content submitted to pool)
- Review deadlines and reminders for claimed content
- Scheduled publishing
- Content versioning (optional)
- Bulk review actions
- Review statistics and analytics
- Auto-release claims after inactivity timeout

## Benefits

1. **Dynamic Workflows:** Workflows can be modified without breaking in-progress content
2. **Version Locking:** Content follows workflow version it was submitted under
3. **Step Isolation:** Users who review step N cannot review step N+1
4. **Pool-Based Review:** Flexible review assignment per step
5. **Audit Trail:** Complete history of all step transitions and actions
6. **Unified System:** Single workflow system for all content types
7. **Backward Compatible:** Can migrate existing is_published fields gradually

## Implementation Notes

1. **Workflow Versioning:**

   - Need to add `version = models.IntegerField(default=1)` to Workflow model
   - When workflow is modified, increment version manually or via signal
   - New submissions use latest version, existing instances stay locked

2. **Position-Based Access:**

   - Steps use `position_id` (string) to determine who can review
   - Extract employee position from JWT token in middleware
   - Match employee position with step's position_id for pool filtering

3. **JWT Token Extraction:**

   - Extract employee_number, employee_name, employee_position from JWT
   - Store in ContentStepAssignment and ContentWorkflowAudit
   - Use request.user or custom JWT claims (need to confirm structure)

4. **Action Execution:**

   - Actions with `action_type='step'` move to `next_step`
   - Actions with `action_type='complete_application'` and `status='completed'` publish
   - Actions with `status='rejected'` or `'cancelled'` reject content

5. **Initial Step:**
   - Use `Step.is_initial=True` to find first step
   - Only one step per workflow should have `is_initial=True`
   - Content starts at initial step when submitted
