# Permission System Architecture

## Overview

This document describes the complete permission system architecture for the Django REST Framework API, including:

- **Basic RBAC**: Role-Based Access Control (User → Role → Permission)
- **Permission Types**: CRUD permissions, custom permissions, and auto-generated workflow permissions
- **Workflow Permissions**: Auto-generated permissions for workflow steps
- **Permission Classes**: DRF permission classes for different use cases

The system is designed to be **flexible and extensible** to accommodate frequent requirement changes from clients.

## Table of Contents

1. [Core RBAC System](#core-rbac-system)
2. [Permission Types](#permission-types)
3. [Workflow Permissions](#workflow-permissions)
4. [Permission Classes](#permission-classes)
5. [Usage Examples](#usage-examples)
6. [Implementation Details](#implementation-details)

---

## Core RBAC System

### Architecture

The permission system is built on a **Role-Based Access Control (RBAC)** model:

```
User → UserRole → Role → RolePermission → Permission
```

**Components:**

- **User**: The authenticated user
- **Role**: A collection of permissions (e.g., "Editor", "Manager", "Reviewer")
- **Permission**: A specific capability (e.g., "content.create_topic", "kpi.read_kpi")
- **UserRole**: Links users to roles
- **RolePermission**: Links roles to permissions

### Permission Code Format

Permissions follow a hierarchical naming convention:

```
<app>.<model>.<action>_<model>
```

**Examples:**

- `content.topic.create_topic` - Create topics
- `content.topic.view_topic` - View topics
- `kpi.kpi.read_kpi` - Read KPIs
- `kpi.kpi.create_kpi` - Create KPIs
- `kpi.kpiwithtrends.create_kpiwithtrends` - Create KPI With Trends
- `feedback.feedback.reply_feedback` - Reply to feedback (custom action)

### Permission Checking Logic

1. **Get User's Roles**: Query `UserRole` to get all active roles for the user
2. **Get Role Permissions**: Query `RolePermission` to get all permissions for those roles
3. **Check Permission Code**: Check if the required permission code exists in the user's permissions
4. **Check Access Context** (if required): Verify user's access context matches required context

### Permission Hierarchy

1. **Superuser**: Bypasses all permission checks (has all permissions)
2. **Admin Role**: Users with "admin" role have all permissions
3. **Staff with Permissions**: Checks RBAC permissions
4. **Regular Users**: Checks RBAC permissions
5. **Unauthenticated**: Denied (unless `AllowAny` is used)

### Caching

Permissions are cached per user (5 minutes) to avoid repeated database queries. Cache is invalidated when:

- User roles change
- Role permissions change
- User is updated

---

## Permission Types

### 1. Basic CRUD Permissions (Infrastructure)

Standard permissions for all resources following the pattern:

- `{app}.{model}.read_{model}` - Read/list resources
- `{app}.{model}.create_{model}` - Create resources
- `{app}.{model}.update_{model}` - Update resources
- `{app}.{model}.delete_{model}` - Delete resources

**Examples:**

- `kpi.kpi.read_kpi` - Read KPIs
- `kpi.kpi.create_kpi` - Create KPIs
- `kpi.kpi.update_kpi` - Update KPIs
- `kpi.kpi.delete_kpi` - Delete KPIs
- `kpi.kpiwithtrends.create_kpiwithtrends` - Create KPI With Trends
- `content.topic.create_topic` - Create topics
- `content.topic.view_topic` - View topics

**Usage:**

```python
class KPIViewSet(ModelViewSet):
    permission_classes = [ModelPermission]  # Auto-checks CRUD permissions
    queryset = KPI.objects.all()
```

### 2. Custom Permissions (Non-CRUD Actions)

Permissions for specific actions that don't fit CRUD pattern:

- `feedback.feedback.reply_feedback` - Send email reply
- `workflow.workflow.submit_for_review` - Submit content for review
- `content.content.publish_content` - Publish content

**Usage:**

```python
class FeedbackView(APIView):
    permission_classes = [HasPermission("feedback.feedback.reply_feedback")]

    def post(self, request):
        # Send email reply
        pass
```

### 3. Auto-Generated Workflow Permissions

Permissions automatically created when workflow steps are created:

**Naming Convention:**

```
workflow.{workflow_id}.step_{step_id}.{action}
```

**Auto-Generated Permissions:**

- `workflow.{workflow_id}.step_{step_id}.view` - View applications at step
- `workflow.{workflow_id}.step_{step_id}.approve` - Approve action
- `workflow.{workflow_id}.step_{step_id}.reject` - Reject action
- `workflow.{workflow_id}.step_{step_id}.return` - Return action

**Example:**

```
Workflow: "Content Publishing" (ID: 1)
Step 1: "Initial Review" (ID: 10, Role: "reviewer")

Generated Permissions:
- workflow.1.step_10.view
- workflow.1.step_10.approve
- workflow.1.step_10.reject
- workflow.1.step_10.return

Auto-assigned to Role: "reviewer"
```

**See [Workflow Permissions](#workflow-permissions) section for details.**

---

## Workflow Permissions

### Hybrid Approach

Workflow permissions use a **hybrid approach** that balances simplicity with flexibility:

1. **Auto-Generate**: Permissions are automatically created when steps are created
2. **Auto-Assign**: Permissions are automatically assigned to the role specified in the step
3. **Simple Check**: Role check first (fast), then permission check for granular control

### Implementation

#### Step 1: Add Role to Step Model

```python
class Step(models.Model):
    # ... existing fields ...

    # Add role field for permissions
    role = models.ForeignKey(
        Role,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='steps',
        help_text="Role that has access to this step"
    )
```

#### Step 2: Auto-Generate Permissions

```python
def create_step_permissions(step: Step):
    """Auto-generate permissions for a workflow step."""
    workflow_id = step.workflow.id
    step_id = step.id

    # Get available actions for this step
    actions = Action.objects.filter(step=step).values_list('action_type', flat=True)

    # Always create view permission
    permissions = [
        f"workflow.{workflow_id}.step_{step_id}.view"
    ]

    # Create permissions for each action
    for action_type in actions:
        permissions.append(f"workflow.{workflow_id}.step_{step_id}.{action_type}")

    # Create Permission records
    permission_objects = []
    for perm_code in permissions:
        perm, created = Permission.objects.get_or_create(
            code=perm_code,
            defaults={
                'description_en': f"Permission for {step.name_en} - {perm_code.split('.')[-1]}",
                'description_ar': f"صلاحية لـ {step.name_ar} - {perm_code.split('.')[-1]}"
            }
        )
        permission_objects.append(perm)

    # Assign all permissions to step's role
    if step.role:
        role = Role.objects.get(name=step.role.name)
        for perm in permission_objects:
            RolePermission.objects.get_or_create(role=role, permission=perm)

    return permission_objects
```

#### Step 3: Permission Check Functions

```python
def user_can_access_step(user: User, step: Step) -> bool:
    """Check if user can access a workflow step."""
    # Simple role check first (fast path)
    if step.role:
        user_has_role = user.user_roles.filter(role=step.role).exists()
        if user_has_role:
            return True

    # Fallback: Check specific permission (for granular control)
    workflow_id = step.workflow.id
    step_id = step.id
    view_permission = f"workflow.{workflow_id}.step_{step_id}.view"
    return user_has_permission(user, view_permission)

def user_can_perform_action(user: User, step: Step, action_type: str) -> bool:
    """Check if user can perform specific action on step."""
    # Simple role check first (fast path)
    if step.role:
        user_has_role = user.user_roles.filter(role=step.role).exists()
        if user_has_role:
            return True

    # Fallback: Check specific permission for granular control
    workflow_id = step.workflow.id
    step_id = step.id
    action_permission = f"workflow.{workflow_id}.step_{step_id}.{action_type}"
    return user_has_permission(user, action_permission)
```

#### Step 4: Signal Handlers

```python
# workflow/signals.py
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from workflow.models import Step, Action

@receiver(post_save, sender=Step)
def create_step_permissions_signal(sender, instance, created, **kwargs):
    """Auto-generate permissions when step is created/updated."""
    create_step_permissions(instance)

@receiver(post_save, sender=Action)
def update_step_permissions_signal(sender, instance, created, **kwargs):
    """Update permissions when actions are added/removed."""
    create_step_permissions(instance.step)

@receiver(post_delete, sender=Step)
def cleanup_step_permissions_signal(sender, instance, **kwargs):
    """Clean up permissions when step is deleted."""
    workflow_id = instance.workflow.id
    step_id = instance.id
    Permission.objects.filter(
        code__startswith=f"workflow.{workflow_id}.step_{step_id}."
    ).delete()
```

### Benefits

✅ **Simple by Default**: Role check is fast and easy  
✅ **Flexible When Needed**: Can restrict specific actions later if needed  
✅ **Consistent**: Uses existing permission infrastructure  
✅ **Future-Proof**: Easy to extend without breaking changes  
✅ **Auto-Managed**: Permissions created/deleted automatically

---

## Permission Classes

### 1. Base Permission Classes

#### `HasPermission`

Checks if user has a specific permission code.

```python
from identity.permissions import HasPermission

class MyView(APIView):
    permission_classes = [HasPermission("content.topic.create_topic")]
```

#### `HasAnyPermission`

Checks if user has any of the specified permissions.

```python
from identity.permissions import HasAnyPermission

class MyView(APIView):
    permission_classes = [
        HasAnyPermission("content.topic.view_topic", "content.topic.edit_topic")
    ]
```

#### `HasAllPermissions`

Checks if user has all of the specified permissions.

```python
from identity.permissions import HasAllPermissions

class MyView(APIView):
    permission_classes = [
        HasAllPermissions("content.topic.view_topic", "content.topic.publish_topic")
    ]
```

### 2. Model-Based Permission Classes

#### `ModelPermission`

Automatically determines permission code based on view action and model.

```python
from identity.permissions import ModelPermission

class TopicViewSet(ModelViewSet):
    permission_classes = [ModelPermission]
    queryset = Topic.objects.all()

    # Automatically checks:
    # - GET /topics/ → "content.topic.list_topic"
    # - POST /topics/ → "content.topic.create_topic"
    # - GET /topics/{id}/ → "content.topic.view_topic"
    # - PUT /topics/{id}/ → "content.topic.update_topic"
    # - DELETE /topics/{id}/ → "content.topic.delete_topic"
```

**Custom Permission Mapping:**

```python
class TopicViewSet(ModelViewSet):
    permission_classes = [ModelPermission]
    permission_map = {
        "list": "content.topic.view_topic",
        "create": "content.topic.create_topic",
        "retrieve": "content.topic.view_topic",
        "update": "content.topic.update_topic",
        "partial_update": "content.topic.update_topic",
        "destroy": "content.topic.delete_topic",
        "publish": "content.topic.publish_topic",  # Custom action
    }
```

#### `ReadOnlyModelPermission`

Allows read operations without permission, but requires permission for write operations.

```python
from identity.permissions import ReadOnlyModelPermission

class TopicViewSet(ModelViewSet):
    permission_classes = [ReadOnlyModelPermission]
    # GET requests allowed for all authenticated users
    # POST/PUT/DELETE require "content.topic.create_topic", etc.
```

### 3. Context-Based Permission Classes

#### `HasAccessContext`

Checks if user's access context matches required context.

```python
from identity.permissions import HasAccessContext

class EmployeeOnlyView(APIView):
    permission_classes = [
        IsAuthenticated,
        HasAccessContext("EMPLOYEE")
    ]
```

#### `HasPermissionWithContext`

Combines permission check with context check.

```python
from identity.permissions import HasPermissionWithContext

class EmployeeContentEditor(APIView):
    permission_classes = [
        HasPermissionWithContext(
            "content.topic.create_topic",
            access_context="EMPLOYEE"
        )
    ]
```

### 4. Workflow Permission Classes

#### `WorkflowStepPermission`

Permission class for workflow step access (simplified hybrid approach).

```python
from identity.permissions import WorkflowStepPermission

class ReviewPoolView(APIView):
    permission_classes = [WorkflowStepPermission()]  # Checks view access

    def get(self, request, step_id):
        step = Step.objects.get(id=step_id)
        # Permission already checked: role check first, then permission
        pool = get_pool_for_step(step)
        return Response(pool)

class TakeActionView(APIView):
    permission_classes = [WorkflowStepPermission(action='approve')]  # Checks approve permission

    def post(self, request, step_id, action_type):
        step = Step.objects.get(id=step_id)
        # Permission checked: role check first, then specific action permission
        perform_action(step, action_type)
        return Response({"status": "success"})
```

**Implementation:**

```python
class WorkflowStepPermission(permissions.BasePermission):
    """Permission class for workflow step access."""

    def __init__(self, action: str | None = None):
        """
        Args:
            action: Specific action to check (e.g., 'approve', 'reject').
                   If None, checks view access.
        """
        self.action = action

    def has_permission(self, request: Request, view: APIView) -> bool:
        """Check if user can access workflow step."""
        if not request.user or not request.user.is_authenticated:
            return False

        # Get step from view or request
        step = self._get_step(request, view)
        if not step:
            return False

        if self.action:
            return user_can_perform_action(request.user, step, self.action)
        else:
            return user_can_access_step(request.user, step)

    def _get_step(self, request: Request, view: APIView) -> Step | None:
        """Extract step from request or view."""
        if hasattr(view, 'get_step'):
            return view.get_step()
        if hasattr(request, 'workflow_step'):
            return request.workflow_step
        step_id = view.kwargs.get('step_id')
        if step_id:
            return Step.objects.get(id=step_id)
        return None
```

---

## Usage Examples

### Example 1: Basic CRUD ViewSet

```python
from rest_framework.viewsets import ModelViewSet
from identity.permissions import ModelPermission

class KPIViewSet(ModelViewSet):
    permission_classes = [ModelPermission]
    queryset = KPI.objects.all()
    serializer_class = KPISerializer
```

### Example 2: Custom Action Permission

```python
from rest_framework.viewsets import ModelViewSet
from rest_framework.decorators import action
from identity.permissions import ModelPermission, HasPermission

class TopicViewSet(ModelViewSet):
    permission_classes = [ModelPermission]
    queryset = Topic.objects.all()

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[HasPermission("content.topic.publish_topic")]
    )
    def publish(self, request, pk=None):
        topic = self.get_object()
        topic.is_published = True
        topic.save()
        return Response({"status": "published"})
```

### Example 3: Workflow Review Pool

```python
from identity.permissions import WorkflowStepPermission

class ReviewPoolView(APIView):
    permission_classes = [WorkflowStepPermission()]  # Checks view access

    def get(self, request, step_id):
        step = Step.objects.get(id=step_id)
        # Permission already checked by WorkflowStepPermission
        pool = get_pool_for_step(step)
        return Response(pool)
```

### Example 4: Workflow Action

```python
class TakeActionView(APIView):
    permission_classes = [WorkflowStepPermission()]  # Base view permission

    def post(self, request, step_id, action_type):
        step = Step.objects.get(id=step_id)

        # Check specific action permission
        if not user_can_perform_action(request.user, step, action_type):
            return Response(
                {"error": f"You don't have permission to {action_type}"},
                status=403
            )

        # Perform action
        perform_action(step, action_type)
        return Response({"status": "success"})
```

### Example 5: Custom Permission (Feedback Reply)

```python
from identity.permissions import HasPermission

class FeedbackReplyView(APIView):
    permission_classes = [HasPermission("feedback.feedback.reply_feedback")]

    def post(self, request, feedback_id):
        # Send email reply
        send_email_reply(feedback_id, request.data)
        return Response({"status": "sent"})
```

---

## Implementation Details

### Permission Helper Functions

```python
from identity.permissions import (
    get_user_permissions,
    user_has_permission,
    user_has_any_permission,
    user_has_all_permissions,
)

# Get all permissions for a user
permissions = get_user_permissions(user)

# Check single permission
if user_has_permission(user, "content.topic.create_topic"):
    # User can create topics
    pass

# Check multiple permissions (any)
if user_has_any_permission(user, "content.topic.create_topic", "content.topic.edit_topic"):
    # User can create or edit topics
    pass

# Check multiple permissions (all)
if user_has_all_permissions(user, "content.topic.create_topic", "content.topic.publish_topic"):
    # User can create and publish topics
    pass
```

### Error Responses

When permission is denied:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "permission_denied",
        "detail": "You do not have permission to perform this action.",
        "type": "client_error"
      }
    ]
  }
}
```

---

## Best Practices

1. **Use ModelPermission for ViewSets**: Automatically handles standard CRUD operations
2. **Use HasPermission for Custom Actions**: Explicit permission checks for custom endpoints
3. **Use Basic CRUD First**: Start with standard CRUD permissions, add custom only when needed
4. **Auto-Generate Workflow Permissions**: Let the system create workflow permissions automatically
5. **Role Check First**: Always check role first (fast), then permission for granular control
6. **Combine Permissions**: Use `HasAnyPermission` or `HasAllPermissions` for complex requirements
7. **Check Context When Needed**: Use `HasAccessContext` for employee-only or citizen-only endpoints
8. **Cache Permissions**: Always use helper functions that cache permissions
9. **Document Permissions**: Document required permissions in API documentation
10. **Clean Up Permissions**: Remove permissions when workflow steps are deleted

---

## Migration Strategy

### Phase 1: Basic RBAC (✅ Implemented)

- Permission models (User, Role, Permission, UserRole, RolePermission)
- Permission helper functions
- Basic permission classes (HasPermission, ModelPermission, etc.)

### Phase 2: Workflow Permissions

1. Add `role` field to Step model
2. Create signal handlers for auto-generating permissions
3. Implement permission check functions
4. Create WorkflowStepPermission class
5. Backfill existing steps with permissions

### Phase 3: Custom Permissions

- Add custom permissions as needed (e.g., `feedback.reply_feedback`)
- Document custom permissions in API docs

---

## Summary

The permission system provides:

1. **Basic RBAC**: Standard role-based access control for all resources
2. **CRUD Permissions**: Automatic permission checking for standard operations
3. **Custom Permissions**: Support for non-CRUD actions
4. **Workflow Permissions**: Auto-generated permissions for workflow steps with role-based access
5. **Flexible**: Easy to extend and modify without code changes
6. **Performant**: Cached permissions and fast role checks
7. **Consistent**: Single permission system across all features

**Key Principle**: Simple by default (role check), flexible when needed (permission check).
