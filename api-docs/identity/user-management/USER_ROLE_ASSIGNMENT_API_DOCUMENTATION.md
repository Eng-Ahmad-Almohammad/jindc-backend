# User-Role Assignment API Documentation

This document describes the User-Role Assignment API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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

All user-role assignment endpoints require authentication with JWT token and `EMPLOYEE` access context.

**Permission Required:**
- All endpoints require `identity.user_role.write_user_role` permission with `EMPLOYEE` access context

---

## User-Role Assignment Endpoints

### 1. Assign Roles to User

**POST** `/users/<user_id>/roles/`

**Authentication:** Required (JWT token)

**Permission:** `identity.user_role.write_user_role` with `EMPLOYEE` access context

Replace all role assignments for a specific user. This endpoint removes all existing role assignments and assigns only the specified roles. If an empty array is provided, it removes all roles from the user.

**Path Parameters:**

- `user_id` (string, required) - The ULID of the user
  - Example: `01JDQKUSER0000000001`

**Request Body:**

```json
{
  "role_ids": [
    "01JDQKROLE0000000001",
    "01JDQKROLE0000000002"
  ]
}
```

**Request Body Fields:**

- `role_ids` (array of strings, required) - Array of role ULIDs to assign to the user
  - If empty array `[]`, removes all roles from the user
  - If non-empty, replaces all existing role assignments with the specified roles
  - Minimum length: 0 (allows empty array)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "removed_count": 2,
    "assigned_count": 2,
    "total_roles": 2
  }
}
```

**Response Fields:**

- `removed_count`: Integer - Number of roles that were removed from the user
- `assigned_count`: Integer - Number of roles that were assigned to the user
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

**404 Not Found - User Not Found:**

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

1. **Assign multiple roles to a user:**
   ```
   POST /api/v1/auth/users/01JDQKUSER0000000001/roles/
   {
     "role_ids": ["01JDQKROLE0000000001", "01JDQKROLE0000000002"]
   }
   ```

2. **Remove all roles from a user:**
   ```
   POST /api/v1/auth/users/01JDQKUSER0000000001/roles/
   {
     "role_ids": []
   }
   ```

3. **Replace user's roles:**
   ```
   POST /api/v1/auth/users/01JDQKUSER0000000001/roles/
   {
     "role_ids": ["01JDQKROLE0000000003"]
   }
   ```
   This will remove all existing roles and assign only the specified role.

**Notes:**

- This operation is **atomic** - if assigning new roles fails, the removal is rolled back
- The user's permission cache is automatically invalidated after the operation
- Only active roles are assigned (inactive roles are ignored)
- The operation replaces all existing role assignments, not adds to them
- **One User Only Roles**: If any role in `role_ids` has `one_user_only: true` and is already assigned to a different user, that role assignment will be skipped (no error, but the role won't be assigned to the current user)

---

### 2. Assign Role to Multiple Users

**POST** `/roles/<role_id>/users/`

**Authentication:** Required (JWT token)

**Permission:** `identity.user_role.write_user_role` with `EMPLOYEE` access context

Assign a specific role to multiple users. This endpoint replaces all existing user assignments for the role with the specified users. If an empty array is provided, it removes the role from all users who have it.

**Path Parameters:**

- `role_id` (string, required) - The ULID of the role
  - Example: `01JDQKROLE0000000001`

**Request Body:**

```json
{
  "user_ids": [
    "01JDQKUSER0000000001",
    "01JDQKUSER0000000002",
    "01JDQKUSER0000000003"
  ]
}
```

**Request Body Fields:**

- `user_ids` (array of strings, required) - Array of user ULIDs to assign the role to
  - If empty array `[]`, removes the role from all users who have it
  - If non-empty, replaces all existing user assignments with the specified users
  - Minimum length: 0 (allows empty array)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "removed_count": 5,
    "assigned_count": 3,
    "total_users": 3
  }
}
```

**Response Fields:**

- `removed_count`: Integer - Number of users that had the role removed
- `assigned_count`: Integer - Number of users that were assigned the role
- `total_users`: Integer - Total number of user IDs provided in the request

**Error Responses:**

**400 Bad Request - Validation Error:**

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "user_ids",
        "code": "invalid",
        "detail": "This field is required."
      }
    ]
  }
}
```

**400 Bad Request - One User Only Constraint:**

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "user_ids",
        "code": "invalid",
        "detail": "Role 'CEO' can only be assigned to one user at a time. Please provide only one user ID."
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

1. **Assign role to multiple users:**
   ```
   POST /api/v1/auth/roles/01JDQKROLE0000000001/users/
   {
     "user_ids": [
       "01JDQKUSER0000000001",
       "01JDQKUSER0000000002",
       "01JDQKUSER0000000003"
     ]
   }
   ```

2. **Remove role from all users:**
   ```
   POST /api/v1/auth/roles/01JDQKROLE0000000001/users/
   {
     "user_ids": []
   }
   ```

3. **Replace all users with a role:**
   ```
   POST /api/v1/auth/roles/01JDQKROLE0000000001/users/
   {
     "user_ids": ["01JDQKUSER0000000004"]
   }
   ```
   This will remove the role from all existing users and assign it only to the specified user.

**Notes:**

- This operation is **atomic** - if assigning to new users fails, the removal is rolled back
- User permission caches are automatically invalidated for all affected users
- Only active roles can be assigned (inactive roles return 404)
- The operation replaces all existing user assignments for the role, not adds to them
- If a user already has the role, it will be removed and re-assigned (counted in both removed_count and assigned_count)
- **One User Only Roles**: If the role has `one_user_only: true`, only one user can be assigned. If multiple user IDs are provided, a validation error will be returned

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

2. **Cache Invalidation**: User permission caches are automatically invalidated after role assignments are modified, ensuring permission checks reflect the latest state.

3. **Replace Behavior**: Both endpoints use a "replace" pattern rather than "add":
   - Assigning roles to a user replaces all existing role assignments
   - Assigning users to a role replaces all existing user assignments

4. **Empty Arrays**: Both endpoints accept empty arrays:
   - Empty `role_ids` removes all roles from the user
   - Empty `user_ids` removes the role from all users

5. **Active Roles Only**: Only active roles are assigned. Inactive roles are ignored during assignment.

6. **Access Context**: All endpoints require `EMPLOYEE` access context. Users with `CITIZEN` context will be denied access even if they have the required permission.
