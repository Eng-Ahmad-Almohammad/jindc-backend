# Roles API Documentation

This document describes the Roles API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/auth/roles/` (exact base path may vary based on your Django URL configuration).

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

All role management endpoints require authentication with JWT token and `EMPLOYEE` access context.

**Permission Required:**
- List/Retrieve endpoints require `identity.role.read_role` permission with `EMPLOYEE` access context
- Create/Update/Delete/Clone endpoints require `identity.role.write_role` permission with `EMPLOYEE` access context

---

## Role Management Endpoints

### 1. List and Create Roles

**GET/POST** `/roles/`

**Authentication:** Required (JWT token)

**Permission:** 
- GET: `identity.role.read_role` with `EMPLOYEE` access context
- POST: `identity.role.write_role` with `EMPLOYEE` access context

#### List Roles (GET)

Retrieve a paginated list of roles with filtering, searching, and ordering capabilities.

**Query Parameters:**

- `is_active` (boolean, optional) - Filter by active status
  - Example: `?is_active=true`
- `is_protected` (boolean, optional) - Filter by protected status
  - Example: `?is_protected=false`
- `search` (string, optional) - Search in role English or Arabic name (case-insensitive)
  - Example: `?search=admin`
- `ordering` (string, optional) - Order results by field
  - Allowed values: `name`, `name_ar`, `created_at`, `updated_at`
  - Prefix with `-` for descending order
  - Example: `?ordering=-created_at` or `?ordering=name`
  - Default: `name` (ascending)
- `limit` (integer, optional) - Number of results to return per page
  - Example: `?limit=10`
  - Default: 20 (DRF default)
- `offset` (integer, optional) - Number of results to skip
  - Example: `?offset=20`
  - Default: 0

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 50,
    "next": "http://example.com/api/v1/auth/roles/?limit=10&offset=10",
    "previous": null,
    "results": [
      {
        "id": "01JDQKROLE0000000001",
        "name": "Administrator",
        "name_ar": "مدير النظام",
        "description": "Full system access",
        "is_protected": true,
        "is_active": true,
        "one_user_only": false,
        "permission_count": 25,
        "user_count": 5,
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      },
      {
        "id": "01JDQKROLE0000000002",
        "name": "Content Manager",
        "name_ar": "مدير المحتوى",
        "description": "Manage content and topics",
        "is_protected": false,
        "is_active": true,
        "permission_count": 12,
        "user_count": 8,
        "created_at": "2024-01-02T00:00:00Z",
        "updated_at": "2024-01-02T00:00:00Z"
      }
    ]
  }
}
```

**Pagination Fields:**

- `count`: Integer - Total number of roles matching the query
- `next`: String or null - URL to the next page of results (null if no next page)
- `previous`: String or null - URL to the previous page of results (null if no previous page)
- `results`: Array - Array of role objects for the current page

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the role
- `name`: String - Role English name (unique, max 500 characters)
- `name_ar`: String - Role Arabic display name (unique, max 500 characters)
- `description`: String - Role description (optional)
- `is_protected`: Boolean - Whether the role is protected from deletion (default: false)
- `is_active`: Boolean - Whether the role is active (default: true)
- `one_user_only`: Boolean - Whether the role can only be assigned to one user at a time (default: false)
- `permission_count`: Integer - Number of permissions assigned to this role (read-only)
- `user_count`: Integer - Number of users with this role (read-only)
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

#### Create Role (POST)

Create a new role.

**Request Body:**

```json
{
  "name": "Content Editor",
  "name_ar": "محرر المحتوى",
  "description": "Edit and manage content",
  "is_protected": false,
  "is_active": true,
  "one_user_only": false
}
```

**Validation Rules:**

#### Required Fields:

- `name` (String)
  - Required
  - Maximum length: 500 characters
  - Must be unique among English role names
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 500 characters."
    - `unique`: "role with this name already exists."

- `name_ar` (String)
  - Required
  - Maximum length: 500 characters
  - Must be unique among Arabic role names
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 500 characters."
    - `unique`: "role with this name ar already exists."

#### Optional Fields:

- `description` (String)
  - Optional
  - Can be blank
  - Error codes:
    - `invalid`: "This field may be blank."

- `is_protected` (Boolean)
  - Optional
  - Default: `false`
  - If `true`, the role cannot be deleted
  - Error codes:
    - `invalid`: "Must be a valid boolean."

- `is_active` (Boolean)
  - Optional
  - Default: `true`
  - Error codes:
    - `invalid`: "Must be a valid boolean."

- `one_user_only` (Boolean)
  - Optional
  - Default: `false`
  - If `true`, the role can only be assigned to one user at a time
  - Can be set during creation
  - Can be updated, but cannot be set to `true` if the role already has more than one user assigned
  - Error codes:
    - `invalid`: "Must be a valid boolean." (when setting to true with multiple users)

#### Read-Only Fields (Cannot be set in request):

- `id` - Role identifier (automatically generated)
- `permission_count` - Count of permissions (automatically calculated)
- `user_count` - Count of users (automatically calculated)
- `created_at` - Creation timestamp (automatically set)
- `updated_at` - Last update timestamp (automatically updated)

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKROLE0000000003",
    "name": "Content Editor",
    "name_ar": "محرر المحتوى",
    "description": "Edit and manage content",
    "is_protected": false,
    "is_active": true,
    "one_user_only": false,
    "permission_count": 0,
    "user_count": 0,
    "created_at": "2024-01-15T10:30:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

**Error Responses:**

#### 400 Bad Request - Validation Error:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "name",
        "code": "unique",
        "detail": "role with this name already exists."
      }
    ]
  }
}
```

#### 400 Bad Request - Missing required field:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "name",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

---

### 2. Retrieve, Update, and Delete Role

**GET/PUT/PATCH/DELETE** `/roles/<role_id>/`

**Authentication:** Required (JWT token)

**Permission:**
- GET: `identity.role.read_role` with `EMPLOYEE` access context
- PUT/PATCH/DELETE: `identity.role.write_role` with `EMPLOYEE` access context

#### Retrieve Role (GET)

Get detailed information about a specific role, including all assigned permissions and users.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKROLE0000000001",
    "name": "Administrator",
    "name_ar": "مدير النظام",
    "description": "Full system access",
    "is_protected": true,
    "is_active": true,
    "one_user_only": false,
    "permissions": [
      {
        "id": "01JDQKPERM0000000001",
        "code": "identity.user.read_user",
        "description_en": "Read user information",
        "description_ar": "قراءة معلومات المستخدم",
        "app": "identity",
        "model": "user",
        "action": "read",
        "role_count": 3,
        "implies_permission_code": null
      }
    ],
    "users": [
      {
        "id": "01JDQKUSER0000000001",
        "email": "admin@example.com",
        "full_name": "Admin User"
      }
    ],
    "permission_count": 25,
    "user_count": 5,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Field Descriptions:**

- `permissions`: Array of objects - All permissions assigned to this role
  - Each permission object includes:
    - `id`: String (ULID) - Permission identifier
    - `code`: String - Permission code (format: `<app>.<model>.<action>_<model>`)
    - `description_en`: String - English description
    - `description_ar`: String - Arabic description
    - `app`: String - Application name (extracted from code)
    - `model`: String - Model name (extracted from code)
    - `action`: String - Action type (extracted from code)
    - `role_count`: Integer - Number of roles with this permission
    - `implies_permission_code`: String or null - Permission code that this implies (if any)
- `users`: Array of objects - All users with this role
  - Each user object includes:
    - `id`: String (ULID) - User identifier
    - `email`: String - User email address
    - `full_name`: String - User full name

#### Update Role (PUT/PATCH)

Update a role. Use PUT for full update or PATCH for partial update.

**Request Body (PUT - Full Update):**

```json
{
  "name": "Administrator",
  "name_ar": "مدير النظام",
  "description": "Full system access with additional privileges",
  "is_protected": true,
  "is_active": true,
  "one_user_only": false
}
```

**Request Body (PATCH - Partial Update):**

```json
{
  "description": "Updated description"
}
```

**Validation Rules:**

Same as Create Role endpoint, with the following additional validation for `one_user_only`:

- `one_user_only` (Boolean)
  - Can be updated
  - Cannot be set to `true` if the role already has more than one user assigned
  - Error code: `invalid`
  - Error message: "Cannot set 'one_user_only' to True. This role is currently assigned to {count} users. Please remove users until only one remains."

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKROLE0000000001",
    "name": "Administrator",
    "name_ar": "مدير النظام",
    "description": "Full system access with additional privileges",
    "is_protected": true,
    "is_active": true,
    "one_user_only": false,
    "permission_count": 25,
    "user_count": 5,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

**Error Responses:**

#### 404 Not Found - Role does not exist:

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

#### 400 Bad Request - Validation Error:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "name",
        "code": "unique",
        "detail": "role with this name already exists."
      }
    ]
  }
}
```

#### 400 Bad Request - Validation Error (one_user_only constraint):

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "one_user_only",
        "code": "invalid",
        "detail": "Cannot set 'one_user_only' to True. This role is currently assigned to 3 users. Please remove users until only one remains."
      }
    ]
  }
}
```

#### Delete Role (DELETE)

Delete a role. Protected roles cannot be deleted.

**Response (204 No Content):**

Empty response body on successful deletion.

**Error Responses:**

#### 403 Forbidden - Protected role cannot be deleted:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "error",
        "code": "protected_role_cannot_be_deleted",
        "detail": "Protected roles cannot be deleted"
      }
    ]
  }
}
```

#### 404 Not Found - Role does not exist:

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

---

### 3. Clone Role

**POST** `/roles/<role_id>/clone/`

**Authentication:** Required (JWT token)

**Permission:** `identity.role.write_role` with `EMPLOYEE` access context

Create a copy of an existing role with all its permissions. The cloned role will have a new English name (defaults to `"{original_name} (Copy)"`), a new Arabic name (defaults to `"{original_name_ar} (نسخة)"` with numeric suffix if needed), and can optionally have a new description.

**Request Body:**

```json
{
  "name": "Content Manager (Copy)",
  "name_ar": "مدير المحتوى (نسخة)",
  "description": "Cloned role for testing"
}
```

**Validation Rules:**

#### Optional Fields:

- `name` (String)
  - Optional
  - If not provided, automatically generates a unique name:
    - First clone: `"{original_role_name} (Copy)"`
    - Second clone: `"{original_role_name} (Copy 2)"`
    - Third clone: `"{original_role_name} (Copy 3)"`
    - And so on, incrementing until a unique name is found
  - If provided, must be unique (validation error if name already exists)
  - Maximum length: 500 characters
  - Cannot be blank
  - Error codes:
    - `max_length`: "Ensure this field has no more than 500 characters."
    - `unique`: "Role with name '{name}' already exists." (when name is provided and exists)
    - `blank`: "This field may not be blank."

- `name_ar` (String)
  - Optional
  - If not provided, automatically generates a unique Arabic name:
    - First clone: `"{original_name_ar} (نسخة)"`
    - Further collisions: `"{original_name_ar} (نسخة 2)"`, `"{original_name_ar} (نسخة 3)"`, etc.
  - If provided, must be unique (validation error if it already exists)
  - Maximum length: 500 characters
  - Cannot be blank
  - Error codes:
    - `max_length`: "Ensure this field has no more than 500 characters."
    - `unique`: "Role with Arabic name '{name_ar}' already exists." (when provided and exists)
    - `blank`: "This field may not be blank."

- `description` (String)
  - Optional
  - If not provided, uses the original role's description
  - Can be blank or null
  - Error codes:
    - `invalid`: "This field may be blank."

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKROLE0000000004",
    "name": "Content Manager (Copy)",
    "name_ar": "مدير المحتوى (نسخة)",
    "description": "Cloned role for testing",
    "is_protected": false,
    "is_active": true,
    "one_user_only": false,
    "permissions": [
      {
        "id": "01JDQKPERM0000000001",
        "code": "cms.topic.read_topic",
        "description_en": "Read topic information",
        "description_ar": "قراءة معلومات الموضوع",
        "app": "cms",
        "model": "topic",
        "action": "read",
        "role_count": 2,
        "implies_permission_code": null
      }
    ],
    "users": [],
    "permission_count": 12,
    "user_count": 0,
    "created_at": "2024-01-15T10:30:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

**Field Descriptions:**

- The cloned role will have:
  - `is_protected`: Always set to `false` (cloned roles are not protected)
  - `is_active`: Same as the original role
  - All permissions from the original role are copied to the new role
  - No users are assigned to the cloned role initially

**Error Responses:**

#### 404 Not Found - Original role does not exist:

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

#### 400 Bad Request - Validation Error (Duplicate Name):

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "name",
        "code": "unique",
        "detail": "Role with name 'Content Manager (Copy)' already exists."
      }
    ]
  }
}
```

#### 400 Bad Request - Missing Original Role Context:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "name",
        "code": "missing_original_role_context",
        "detail": "Original role context is required"
      }
    ]
  }
}
```

---

## Example Use Cases

### 1. List Active Roles

```javascript
const token = "your-jwt-token";

fetch("/api/v1/auth/roles/?is_active=true&ordering=name", {
  method: "GET",
  headers: {
    "Authorization": `Bearer ${token}`,
    "Content-Type": "application/json",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Active roles:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Search Roles by Name

```javascript
const token = "your-jwt-token";

fetch("/api/v1/auth/roles/?search=admin", {
  method: "GET",
  headers: {
    "Authorization": `Bearer ${token}`,
    "Content-Type": "application/json",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Matching roles:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Create a New Role

```javascript
const roleData = {
  name: "Content Editor",
  name_ar: "محرر المحتوى",
  description: "Edit and manage content",
  is_protected: false,
  is_active: true,
};

const token = "your-jwt-token";

fetch("/api/v1/auth/roles/", {
  method: "POST",
  headers: {
    "Authorization": `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(roleData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Role created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Get Role Details

```javascript
const roleId = "01JDQKROLE0000000001";
const token = "your-jwt-token";

fetch(`/api/v1/auth/roles/${roleId}/`, {
  method: "GET",
  headers: {
    "Authorization": `Bearer ${token}`,
    "Content-Type": "application/json",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Role details:", data.data);
      console.log("Permissions:", data.data.permissions);
      console.log("Users:", data.data.users);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Update Role

```javascript
const roleId = "01JDQKROLE0000000001";
const updatedRoleData = {
  name: "Content Editor",
  name_ar: "محرر المحتوى",
  description: "Updated description",
  is_protected: false,
  is_active: true,
};

const token = "your-jwt-token";

fetch(`/api/v1/auth/roles/${roleId}/`, {
  method: "PUT",
  headers: {
    "Authorization": `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(updatedRoleData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Role updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 6. Partial Update Role

```javascript
const roleId = "01JDQKROLE0000000001";
const partialUpdate = {
  description: "New description only",
};

const token = "your-jwt-token";

fetch(`/api/v1/auth/roles/${roleId}/`, {
  method: "PATCH",
  headers: {
    "Authorization": `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(partialUpdate),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Role partially updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 7. Delete Role

```javascript
const roleId = "01JDQKROLE0000000001";
const token = "your-jwt-token";

fetch(`/api/v1/auth/roles/${roleId}/`, {
  method: "DELETE",
  headers: {
    "Authorization": `Bearer ${token}`,
    "Content-Type": "application/json",
  },
})
  .then((response) => {
    if (response.status === 204) {
      console.log("Role deleted successfully");
    } else {
      return response.json();
    }
  })
  .then((data) => {
    if (data && !data.success) {
      console.error("Error:", data.error);
    }
  });
```

### 8. Clone Role

```javascript
const originalRoleId = "01JDQKROLE0000000001";
const cloneData = {
  name: "Content Manager (Copy)",
  name_ar: "مدير المحتوى (نسخة)",
  description: "Cloned role for testing",
};

const token = "your-jwt-token";

fetch(`/api/v1/auth/roles/${originalRoleId}/clone/`, {
  method: "POST",
  headers: {
    "Authorization": `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(cloneData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Role cloned:", data.data);
      console.log("Permissions copied:", data.data.permission_count);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 9. Clone Role with Auto-Generated Name

```javascript
const originalRoleId = "01JDQKROLE0000000001";
const token = "your-jwt-token";

// Clone without providing name/name_ar - will auto-generate unique English and Arabic names
// English: "Role Name (Copy)", "Role Name (Copy 2)", ...
// Arabic: "Arabic Name (نسخة)", "Arabic Name (نسخة 2)", ...
fetch(`/api/v1/auth/roles/${originalRoleId}/clone/`, {
  method: "POST",
  headers: {
    "Authorization": `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify({}),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Role cloned with auto-generated name:", data.data.name);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 10. Clone Role Multiple Times (Auto-Generated Unique Names)

```javascript
const originalRoleId = "01JDQKROLE0000000001";
const token = "your-jwt-token";

// Clone the same role multiple times - each will get a unique name
for (let i = 0; i < 3; i++) {
  fetch(`/api/v1/auth/roles/${originalRoleId}/clone/`, {
    method: "POST",
    headers: {
      "Authorization": `Bearer ${token}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({}),
  })
    .then((response) => response.json())
    .then((data) => {
      if (data.success) {
        console.log(`Clone ${i + 1} name:`, data.data.name);
        // Output:
        // Clone 1 name: "Role Name (Copy)"
        // Clone 2 name: "Role Name (Copy 2)"
        // Clone 3 name: "Role Name (Copy 3)"
      }
    });
}
```

---

## Validation Details

### Role name (`name`) validation

- **Format**: String, maximum 500 characters (English display name)
- **Uniqueness**: Must be unique across all roles (English name column)
- **Required**: Yes (for create and full PUT update)
- **Valid examples**:
  - `"Administrator"`
  - `"Content Manager"`
  - `"User"`
- **Invalid examples**:
  - `""` (empty string - not allowed)
  - Duplicate English names (must be unique)

### Role Arabic name (`name_ar`) validation

- **Format**: String, maximum 500 characters
- **Uniqueness**: Must be unique across all roles (separate from `name`)
- **Required**: Yes (for create and full PUT update)
- **Invalid examples**:
  - `""` (empty string - not allowed)
  - Duplicate Arabic names (must be unique)

### Protected Roles

- **Behavior**: Protected roles (`is_protected: true`) cannot be deleted
- **Use case**: System roles that should not be accidentally removed
- **Error**: Attempting to delete a protected role returns 403 Forbidden with code `protected_role_cannot_be_deleted`

### One User Only Roles

- **Behavior**: Roles with `one_user_only: true` can only be assigned to one user at a time
- **Use case**: Business roles that should be exclusive to a single user (e.g., "CEO", "Director")
- **Creation**: Can be set to `true` during role creation (no users assigned yet)
- **Update**: Can be set to `true` only if the role has 0 or 1 user assigned. Cannot be set to `true` if the role has more than one user
- **Assignment**: When assigning roles to users, if a role with `one_user_only: true` is already assigned to a different user, the assignment will be skipped (no error, but the role won't be assigned)
- **Bulk Assignment**: When assigning a role with `one_user_only: true` to multiple users, only one user can be assigned at a time

### Role Cloning

- **Auto-generated English names**: If `name` is not provided, the system automatically generates unique values:
  - First clone: `"{original_name} (Copy)"`
  - Second clone: `"{original_name} (Copy 2)"`
  - Third clone: `"{original_name} (Copy 3)"`
  - The system increments the number until a unique name is found
- **Auto-generated Arabic names**: If `name_ar` is not provided, the system automatically generates unique values:
  - First clone: `"{original_name_ar} (نسخة)"`
  - Further collisions: `"{original_name_ar} (نسخة 2)"`, etc.
- **Manual name validation**: If `name` or `name_ar` is provided, each must be unique. If it already exists, a validation error is returned with code `unique`.
- **Default description**: If description is not provided, uses the original role's description
- **Protection**: Cloned roles always have `is_protected: false`
- **Active status**: Cloned roles inherit the `is_active` status from the original role
- **Permissions**: All permissions from the original role are copied to the cloned role
- **Users**: No users are assigned to the cloned role initially
- **Multiple clones**: You can clone the same role multiple times without providing `name`/`name_ar` - each clone will get unique auto-generated English and Arabic names

---

## Notes

1. **Authentication**: All role management endpoints require JWT authentication with `EMPLOYEE` access context
2. **Permissions**: 
   - Read operations require `identity.role.read_role` permission
   - Write operations require `identity.role.write_role` permission
3. **Role IDs**: Role IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
4. **Protected Roles**: Protected roles cannot be deleted to prevent accidental removal of system-critical roles
5. **Cloning**: When cloning a role, all permissions are copied, but no users are assigned to the new role
6. **Filtering**: The list endpoint supports filtering by `is_active`, `is_protected`, and searching by English or Arabic name (`search`)
7. **Ordering**: Results can be ordered by `name`, `name_ar`, `created_at`, or `updated_at` (default: `name` ascending)
8. **Pagination**: List endpoint supports limit/offset pagination:
   - Use `limit` query parameter to specify number of results per page (default: 20)
   - Use `offset` query parameter to specify number of results to skip (default: 0)
   - Response includes `count`, `next`, `previous`, and `results` fields
9. **Cloning with auto-generated names**: When cloning without providing `name`/`name_ar`, the system generates unique English names with "(Copy)" suffixes and Arabic names with "(نسخة)" suffixes until both are unique
10. **Response Format**: All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`
10. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, and `detail` for each error
11. **Datetime Format**: All datetime fields are in ISO 8601 format (UTC)
12. **Read-only Fields**: `id`, `permission_count`, `user_count`, `created_at`, and `updated_at` are automatically managed and cannot be set in requests
13. **One User Only Constraint**: Roles with `one_user_only: true` can only be assigned to one user at a time. When assigning such roles:
    - If the role is already assigned to a different user, the assignment will be skipped
    - When assigning a role to multiple users, only one user can be assigned if the role has `one_user_only: true`
    - Cannot set `one_user_only: true` during update if the role has more than one user assigned