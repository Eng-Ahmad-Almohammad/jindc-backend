# Role-Permission Assignment API Documentation

This document describes the Role-Permission Assignment API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/auth/` (exact base path may vary based on your Django URL configuration).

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

All role-permission assignment endpoints require authentication with JWT token and `EMPLOYEE` access context.

**Permission Required:**
- All endpoints require `identity.role_permission.write_role_permission` permission with `EMPLOYEE` access context

---

## Role-Permission Assignment Endpoints

### 1. Assign Permissions to Role

**POST** `/roles/<role_id>/permissions/`

**Authentication:** Required (JWT token)

**Permission:** `identity.role_permission.write_role_permission` with `EMPLOYEE` access context

Replace all permission assignments for a specific role. This endpoint removes all existing permission assignments and assigns only the specified permissions. If an empty array is provided, it removes all permissions from the role.

**Path Parameters:**

- `role_id` (string, required) - The ULID of the role
  - Example: `01JDQKROLE0000000001`

**Request Body:**

```json
{
  "permission_ids": [
    "01JDQKPERM0000000001",
    "01JDQKPERM0000000002"
  ]
}
```

**Request Body Fields:**

- `permission_ids` (array of strings, required) - Array of permission ULIDs to assign to the role
  - If empty array `[]`, removes all permissions from the role
  - If non-empty, replaces all existing permission assignments with the specified permissions
  - Minimum length: 0 (allows empty array)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "removed_count": 3,
    "assigned_count": 2,
    "total_permissions": 2
  }
}
```

**Response Fields:**

- `removed_count`: Integer - Number of permissions that were removed from the role
- `assigned_count`: Integer - Number of permissions that were assigned to the role
- `total_permissions`: Integer - Total number of permission IDs provided in the request

**Error Responses:**

**400 Bad Request - Validation Error:**

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "permission_ids",
        "code": "invalid",
        "detail": "This field is required."
      }
    ]
  }
}
```

**404 Not Found - Role Not Found:**

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "not_found",
        "detail": "Not found."
      }
    ]
  }
}
```

**Example Use Cases:**

1. **Assign multiple permissions to a role:**
   ```
   POST /api/v1/auth/roles/01JDQKROLE0000000001/permissions/
   {
     "permission_ids": [
       "01JDQKPERM0000000001",
       "01JDQKPERM0000000002"
     ]
   }
   ```

2. **Remove all permissions from a role:**
   ```
   POST /api/v1/auth/roles/01JDQKROLE0000000001/permissions/
   {
     "permission_ids": []
   }
   ```

3. **Replace role's permissions:**
   ```
   POST /api/v1/auth/roles/01JDQKROLE0000000001/permissions/
   {
     "permission_ids": ["01JDQKPERM0000000003"]
   }
   ```
   This will remove all existing permissions and assign only the specified permission.

**Notes:**

- This operation is **atomic** - if assigning new permissions fails, the removal is rolled back
- User permission caches are automatically invalidated for all users with this role after the operation
- The operation replaces all existing permission assignments, not adds to them
- Only explicitly assigned permissions are stored in the database (write permissions do not automatically create read permission records)

---

### 2. Assign Permission to Multiple Roles

**POST** `/permissions/<permission_id>/roles/`

**Authentication:** Required (JWT token)

**Permission:** `identity.role_permission.write_role_permission` with `EMPLOYEE` access context

Assign a specific permission to multiple roles. This endpoint replaces all existing role assignments for the permission with the specified roles. If an empty array is provided, it removes the permission from all roles that have it.

**Path Parameters:**

- `permission_id` (string, required) - The ULID of the permission
  - Example: `01JDQKPERM0000000001`

**Request Body:**

```json
{
  "role_ids": [
    "01JDQKROLE0000000001",
    "01JDQKROLE0000000002",
    "01JDQKROLE0000000003"
  ]
}
```

**Request Body Fields:**

- `role_ids` (array of strings, required) - Array of role ULIDs to assign the permission to
  - If empty array `[]`, removes the permission from all roles that have it
  - If non-empty, replaces all existing role assignments with the specified roles
  - Minimum length: 0 (allows empty array)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "removed_count": 5,
    "assigned_count": 3,
    "total_roles": 3
  }
}
```

**Response Fields:**

- `removed_count`: Integer - Number of roles that had the permission removed
- `assigned_count`: Integer - Number of roles that were assigned the permission
- `total_roles`: Integer - Total number of role IDs provided in the request

**Error Responses:**

**400 Bad Request - Validation Error:**

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "role_ids",
        "code": "invalid",
        "detail": "This field is required."
      }
    ]
  }
}
```

**404 Not Found - Permission Not Found:**

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "not_found",
        "detail": "Not found."
      }
    ]
  }
}
```

**Example Use Cases:**

1. **Assign permission to multiple roles:**
   ```
   POST /api/v1/auth/permissions/01JDQKPERM0000000001/roles/
   {
     "role_ids": [
       "01JDQKROLE0000000001",
       "01JDQKROLE0000000002",
       "01JDQKROLE0000000003"
     ]
   }
   ```

2. **Remove permission from all roles:**
   ```
   POST /api/v1/auth/permissions/01JDQKPERM0000000001/roles/
   {
     "role_ids": []
   }
   ```

3. **Replace all roles with a permission:**
   ```
   POST /api/v1/auth/permissions/01JDQKPERM0000000001/roles/
   {
     "role_ids": ["01JDQKROLE0000000004"]
   }
   ```
   This will remove the permission from all existing roles and assign it only to the specified role.

**Notes:**

- This operation is **atomic** - if assigning to new roles fails, the removal is rolled back
- User permission caches are automatically invalidated for all users with the affected roles
- Only active roles are assigned (inactive roles are ignored)
- The operation replaces all existing role assignments for the permission, not adds to them
- If a role already has the permission, it will be removed and re-assigned (counted in both removed_count and assigned_count)

---

## Error Responses

### 401 Unauthorized - Missing or Invalid Token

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

### 403 Forbidden - Insufficient Permissions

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

## Notes

1. **Atomic Operations**: Both endpoints use database transactions to ensure atomicity. If any part of the operation fails, all changes are rolled back.

2. **Cache Invalidation**: User permission caches are automatically invalidated after permission assignments are modified, ensuring permission checks reflect the latest state.

3. **Replace Behavior**: Both endpoints use a "replace" pattern rather than "add":
   - Assigning permissions to a role replaces all existing permission assignments
   - Assigning roles to a permission replaces all existing role assignments

4. **Empty Arrays**: Both endpoints accept empty arrays:
   - Empty `permission_ids` removes all permissions from the role
   - Empty `role_ids` removes the permission from all roles

5. **Active Roles Only**: Only active roles are assigned. Inactive roles are ignored during assignment.

6. **Access Context**: All endpoints require `EMPLOYEE` access context. Users with `CITIZEN` context will be denied access even if they have the required permission.

7. **Permission Implications**: The permission system handles write → read implications at runtime during permission checks. Only explicitly assigned permissions are stored in the database. If a role has write permission, the permission checking logic will grant read access without requiring a separate read permission record.
