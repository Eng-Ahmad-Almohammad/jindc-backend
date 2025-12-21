# Permission System Blueprint

This document describes the permission system architecture for the Django REST Framework API.

## Overview

The permission system is built on a **Role-Based Access Control (RBAC)** model with the following components:

- **User**: The authenticated user
- **Role**: A collection of permissions (e.g., "Editor", "Manager", "Approver")
- **Permission**: A specific capability (e.g., "content.create_topic", "content.delete_topic")
- **UserRole**: Links users to roles
- **RolePermission**: Links roles to permissions

## Permission Model Structure

### Permission Codes Format

Permissions follow a hierarchical naming convention:

```
<app>.<model>.<action>
```

Examples:

- `content.create_topic` - Create topics
- `content.view_topic` - View topics
- `content.update_topic` - Update topics
- `content.delete_topic` - Delete topics
- `content.publish_topic` - Publish topics
- `superset.view_dataset` - View datasets
- `superset.publish_dataset` - Publish datasets

### Permission Actions

Standard CRUD actions:

- `create` - Create new instances
- `view` / `list` - View/list instances
- `update` - Update existing instances
- `delete` - Delete instances
- `publish` - Publish content (if applicable)
- `unpublish` - Unpublish content (if applicable)

Custom actions can be added as needed (e.g., `approve`, `reject`, `export`).

## Permission Classes

### 1. BasePermission Classes

#### `HasPermission`

Base permission class that checks if a user has a specific permission code.

**Usage:**

```python
from identity.permissions import HasPermission

class MyView(APIView):
    permission_classes = [HasPermission("content.create_topic")]
```

#### `HasAnyPermission`

Checks if user has any of the specified permissions.

**Usage:**

```python
from identity.permissions import HasAnyPermission

class MyView(APIView):
    permission_classes = [
        HasAnyPermission("content.view_topic", "content.edit_topic")
    ]
```

#### `HasAllPermissions`

Checks if user has all of the specified permissions.

**Usage:**

```python
from identity.permissions import HasAllPermissions

class MyView(APIView):
    permission_classes = [
        HasAllPermissions("content.view_topic", "content.edit_topic")
    ]
```

### 2. Model-Based Permission Classes

#### `ModelPermission`

Automatically determines permission code based on view action and model.

**Usage:**

```python
from identity.permissions import ModelPermission

class TopicViewSet(ModelViewSet):
    permission_classes = [ModelPermission]
    queryset = Topic.objects.all()

    # Automatically checks:
    # - GET /topics/ → "content.list_topic"
    # - POST /topics/ → "content.create_topic"
    # - GET /topics/{id}/ → "content.view_topic"
    # - PUT /topics/{id}/ → "content.update_topic"
    # - DELETE /topics/{id}/ → "content.delete_topic"
```

**Custom Permission Mapping:**

```python
class TopicViewSet(ModelViewSet):
    permission_classes = [ModelPermission]
    permission_map = {
        "list": "content.view_topic",
        "create": "content.create_topic",
        "retrieve": "content.view_topic",
        "update": "content.update_topic",
        "partial_update": "content.update_topic",
        "destroy": "content.delete_topic",
        "publish": "content.publish_topic",  # Custom action
    }
```

#### `ReadOnlyModelPermission`

Allows read operations without permission, but requires permission for write operations.

**Usage:**

```python
from identity.permissions import ReadOnlyModelPermission

class TopicViewSet(ModelViewSet):
    permission_classes = [ReadOnlyModelPermission]
    # GET requests allowed for all authenticated users
    # POST/PUT/DELETE require "content.create_topic", etc.
```

### 3. Context-Based Permission Classes

#### `HasAccessContext`

Checks if user's access context matches required context.

**Usage:**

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

**Usage:**

```python
from identity.permissions import HasPermissionWithContext

class EmployeeContentEditor(APIView):
    permission_classes = [
        HasPermissionWithContext(
            "content.create_topic",
            access_context="EMPLOYEE"
        )
    ]
```

### 4. Object-Level Permission Classes

#### `ObjectPermission`

Checks permissions on a specific object instance.

**Usage:**

```python
from identity.permissions import ObjectPermission

class TopicViewSet(ModelViewSet):
    permission_classes = [ObjectPermission]

    def get_permission_object(self):
        """Return the object to check permissions against."""
        return self.get_object()

    def has_object_permission(self, request, view, obj):
        """Check if user can perform action on this object."""
        # Custom logic, e.g., only author can edit
        if view.action == "update":
            return obj.author == request.user
        return True
```

## View Type Support

### 1. APIView

```python
from rest_framework.views import APIView
from identity.permissions import HasPermission

class MyView(APIView):
    permission_classes = [HasPermission("content.view_topic")]

    def get(self, request):
        # View logic
        pass
```

### 2. GenericAPIView

```python
from rest_framework.generics import ListAPIView
from identity.permissions import ModelPermission

class TopicListView(ListAPIView):
    permission_classes = [ModelPermission]
    queryset = Topic.objects.all()
```

### 3. ViewSet

```python
from rest_framework.viewsets import ModelViewSet
from identity.permissions import ModelPermission

class TopicViewSet(ModelViewSet):
    permission_classes = [ModelPermission]
    queryset = Topic.objects.all()
```

### 4. Custom Actions in ViewSets

```python
from rest_framework.decorators import action
from identity.permissions import HasPermission

class TopicViewSet(ModelViewSet):
    permission_classes = [ModelPermission]

    @action(detail=True, methods=["post"], permission_classes=[HasPermission("content.publish_topic")])
    def publish(self, request, pk=None):
        # Publish logic
        pass
```

### 5. Function-Based Views

```python
from rest_framework.decorators import api_view, permission_classes
from identity.permissions import HasPermission

@api_view(["GET"])
@permission_classes([HasPermission("content.view_topic")])
def topic_detail(request, pk):
    # View logic
    pass
```

## Permission Checking Logic

### How Permissions Are Checked

1. **Get User's Roles**: Query `UserRole` to get all active roles for the user
2. **Get Role Permissions**: Query `RolePermission` to get all permissions for those roles
3. **Check Permission Code**: Check if the required permission code exists in the user's permissions
4. **Check Access Context** (if required): Verify user's access context matches required context

### Permission Hierarchy

1. **Superuser**: Bypasses all permission checks (has all permissions)
2. **Staff with Permissions**: Checks RBAC permissions
3. **Regular Users**: Checks RBAC permissions
4. **Unauthenticated**: Denied (unless `AllowAny` is used)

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
if user_has_permission(user, "content.create_topic"):
    # User can create topics
    pass

# Check multiple permissions (any)
if user_has_any_permission(user, "content.create_topic", "content.edit_topic"):
    # User can create or edit topics
    pass

# Check multiple permissions (all)
if user_has_all_permissions(user, "content.create_topic", "content.publish_topic"):
    # User can create and publish topics
    pass
```

### Caching

Permissions are cached per user to avoid repeated database queries:

```python
from identity.permissions import get_user_permissions

# First call - queries database
permissions = get_user_permissions(user)

# Subsequent calls - uses cache
permissions = get_user_permissions(user)  # From cache
```

Cache is invalidated when:

- User roles change
- Role permissions change
- User is updated

## Error Responses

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

## Best Practices

1. **Use ModelPermission for ViewSets**: Automatically handles standard CRUD operations
2. **Use HasPermission for Custom Actions**: Explicit permission checks for custom endpoints
3. **Combine Permissions**: Use `HasAnyPermission` or `HasAllPermissions` for complex requirements
4. **Check Context When Needed**: Use `HasAccessContext` for employee-only or citizen-only endpoints
5. **Cache Permissions**: Always use helper functions that cache permissions
6. **Document Permissions**: Document required permissions in API documentation

## Migration Strategy

1. **Phase 1**: Implement base permission classes
2. **Phase 2**: Add permission checks to existing views
3. **Phase 3**: Create initial roles and permissions
4. **Phase 4**: Assign roles to users
5. **Phase 5**: Test and refine

## Examples

### Example 1: Simple ViewSet with Model Permissions

```python
from rest_framework.viewsets import ModelViewSet
from identity.permissions import ModelPermission

class TopicViewSet(ModelViewSet):
    permission_classes = [ModelPermission]
    queryset = Topic.objects.all()
    serializer_class = TopicSerializer
```

### Example 2: ViewSet with Custom Action Permissions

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
        permission_classes=[HasPermission("content.publish_topic")]
    )
    def publish(self, request, pk=None):
        topic = self.get_object()
        topic.is_published = True
        topic.save()
        return Response({"status": "published"})
```

### Example 3: APIView with Multiple Permissions

```python
from rest_framework.views import APIView
from identity.permissions import HasAnyPermission

class ContentEditorView(APIView):
    permission_classes = [
        HasAnyPermission(
            "content.create_topic",
            "content.update_topic",
            "content.delete_topic"
        )
    ]

    def post(self, request):
        # User can create, update, or delete topics
        pass
```

### Example 4: Context-Based Permissions

```python
from rest_framework.views import APIView
from identity.permissions import HasPermissionWithContext

class EmployeeDashboardView(APIView):
    permission_classes = [
        HasPermissionWithContext(
            "dashboard.view_employee_dashboard",
            access_context="EMPLOYEE"
        )
    ]

    def get(self, request):
        # Only employees can access
        pass
```
