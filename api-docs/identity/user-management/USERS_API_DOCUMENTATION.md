# Users API Documentation

This document describes the Users API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/auth/users/` (exact base path may vary based on your Django URL configuration).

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

All user endpoints require authentication with JWT token and `EMPLOYEE` access context.

**Permission Required:**
- All endpoints require `identity.user.read_user` permission with `EMPLOYEE` access context

---

## User Management Endpoints

### 1. List Users

**GET** `/users/`

**Authentication:** Required (JWT token)

**Permission:** `identity.user.read_user` with `EMPLOYEE` access context

Retrieve a paginated list of users with filtering, searching, and ordering capabilities.

**Query Parameters:**

- `is_active` (boolean, optional) - Filter by active status
  - Example: `?is_active=true`
- `role` (string, ULID, optional) - Filter by role ID (exact match)
  - Example: `?role=01JDQKROLE0000000001`
  - Filters users who have the specified role
- `permission` (string, ULID, optional) - Filter by permission ID (exact match)
  - Example: `?permission=01JDQKPERM0000000001`
  - Filters users who have a role with the specified permission
- `search` (string, optional) - Search in email, full_name, and phone_number (case-insensitive)
  - Example: `?search=john`
  - Uses `icontains` for matching
- `ordering` (string, optional) - Order results by field
  - Allowed values: `full_name`, `email`, `created_at`
  - Prefix with `-` for descending order
  - Example: `?ordering=-created_at` or `?ordering=full_name`
  - Default: `created_at` (descending)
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
    "count": 100,
    "next": "http://example.com/api/v1/auth/users/?limit=20&offset=20",
    "previous": null,
    "results": [
      {
        "id": "01JDQKUSER0000000001",
        "email": "john.doe@example.com",
        "full_name": "John Doe",
        "phone_number": "+1234567890",
        "identity_number": "123456789",
        "is_active": true,
        "roles": [
          {
            "id": "01JDQKROLE0000000001",
            "name": "Administrator",
            "name_ar": "مدير النظام",
            "is_active": true,
            "permission_count": 25
          },
          {
            "id": "01JDQKROLE0000000002",
            "name": "Content Manager",
            "name_ar": "مدير المحتوى",
            "is_active": true,
            "permission_count": 12
          }
        ],
        "role_count": 2,
        "effective_permission_count": 37,
        "created_at": "2024-01-01T00:00:00Z"
      },
      {
        "id": "01JDQKUSER0000000002",
        "email": "jane.smith@example.com",
        "full_name": "Jane Smith",
        "phone_number": "+0987654321",
        "identity_number": "987654321",
        "is_active": true,
        "roles": [
          {
            "id": "01JDQKROLE0000000003",
            "name": "Editor",
            "name_ar": "محرر",
            "is_active": true,
            "permission_count": 8
          }
        ],
        "role_count": 1,
        "effective_permission_count": 8,
        "created_at": "2024-01-02T00:00:00Z"
      }
    ]
  }
}
```

**Pagination Fields:**

- `count`: Integer - Total number of users matching the query
- `next`: String or null - URL to the next page of results (null if no next page)
- `previous`: String or null - URL to the previous page of results (null if no previous page)
- `results`: Array - Array of user objects for the current page

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the user
- `email`: String - User email address (unique, nullable)
- `full_name`: String - User's full name
- `phone_number`: String - User's phone number (nullable)
- `identity_number`: String - User's identity number (nullable)
- `is_active`: Boolean - Whether the user is active
- `roles`: Array - List of roles assigned to the user
  - `id`: String (ULID) - Role ID
  - `name`: String - Role English name
  - `name_ar`: String - Role Arabic display name
  - `is_active`: Boolean - Whether the role is active
  - `permission_count`: Integer - Number of permissions in this role
- `role_count`: Integer - Total number of roles assigned to the user (read-only)
- `effective_permission_count`: Integer - Total number of unique permissions the user has across all roles (read-only)
- `created_at`: String - ISO 8601 datetime (read-only)

**Example Use Cases:**

1. **List all active users:**
   ```
   GET /api/v1/auth/users/?is_active=true
   ```

2. **Search for users by name:**
   ```
   GET /api/v1/auth/users/?search=john
   ```

3. **Filter users by role:**
   ```
   GET /api/v1/auth/users/?role=01JDQKROLE0000000001
   ```

4. **Filter users by permission:**
   ```
   GET /api/v1/auth/users/?permission=01JDQKPERM0000000001
   ```

5. **Get users sorted by name:**
   ```
   GET /api/v1/auth/users/?ordering=full_name
   ```

6. **Combined filters:**
   ```
   GET /api/v1/auth/users/?is_active=true&role=01JDQKROLE0000000001&search=john
   ```

---

### 2. Retrieve User

**GET** `/users/<user_id>/`

**Authentication:** Required (JWT token)

**Permission:** `identity.user.read_user` with `EMPLOYEE` access context

Retrieve detailed information about a specific user, including all roles and effective permissions.

**Path Parameters:**

- `user_id` (string, required) - The ULID of the user to retrieve
  - Example: `01JDQKUSER0000000001`

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKUSER0000000001",
    "email": "john.doe@example.com",
    "full_name": "John Doe",
    "roles": [
      {
        "id": "01JDQKROLE0000000001",
        "name": "Administrator",
        "name_ar": "مدير النظام",
        "is_active": true,
        "permission_count": 25
      },
      {
        "id": "01JDQKROLE0000000002",
        "name": "Content Manager",
        "name_ar": "مدير المحتوى",
        "is_active": true,
        "permission_count": 12
      }
    ],
    "effective_permissions": [
      {
        "code": "kpi.kpi.read_kpi",
        "description_en": "Read and list KPIs",
        "description_ar": "قراءة وعرض مؤشرات الأداء",
        "source": ["Administrator", "Content Manager"]
      },
      {
        "code": "kpi.kpi.write_kpi",
        "description_en": "Create, update, and delete KPIs",
        "description_ar": "إنشاء وتحديث وحذف مؤشرات الأداء",
        "source": ["Administrator"]
      },
      {
        "code": "content.topic.read_topic",
        "description_en": "Read and list topics",
        "description_ar": "قراءة وعرض المواضيع",
        "source": ["Content Manager"]
      }
    ],
    "permissions_by_app": {
      "kpi": [
        "kpi.kpi.read_kpi",
        "kpi.kpi.write_kpi",
        "kpi.kpiwithtrends.read_kpiwithtrends"
      ],
      "content": [
        "content.topic.read_topic",
        "content.topic.write_topic",
        "content.section.read_section"
      ],
      "cms": [
        "cms.feedback.reply_feedback"
      ]
    },
    "created_at": "2024-01-01T00:00:00Z"
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the user
- `email`: String - User email address
- `full_name`: String - User's full name
- `roles`: Array - List of active roles assigned to the user
  - `id`: String (ULID) - Role ID
  - `name`: String - Role English name
  - `name_ar`: String - Role Arabic display name
  - `is_active`: Boolean - Whether the role is active
  - `permission_count`: Integer - Number of permissions in this role
- `effective_permissions`: Array - All effective permissions for the user
  - `code`: String - Permission code
  - `description_en`: String - English description
  - `description_ar`: String - Arabic description
  - `source`: Array - List of role names that grant this permission
- `permissions_by_app`: Object - Permissions grouped by app name
  - Keys are app names (e.g., "kpi", "content", "cms")
  - Values are arrays of permission codes
- `created_at`: String - ISO 8601 datetime (read-only)

**Error Responses:**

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

1. **Get user details:**
   ```
   GET /api/v1/auth/users/01JDQKUSER0000000001/
   ```

2. **Check user permissions:**
   ```
   GET /api/v1/auth/users/01JDQKUSER0000000001/
   ```
   The response includes `effective_permissions` and `permissions_by_app` fields.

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

### 400 Bad Request - Invalid Query Parameters

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "ordering",
        "code": "invalid_choice",
        "detail": "Invalid ordering field. Allowed values: full_name, email, created_at"
      }
    ]
  }
}
```

---

## Notes

1. **Pagination**: The List Users endpoint uses limit/offset pagination. The default limit is 20 items per page.

2. **Filtering**: 
   - The `role` and `permission` filters use exact ULID matching
   - Filters can be combined (e.g., `?is_active=true&role=01JDQKROLE0000000001&search=john`)

3. **Search**: The search parameter searches across email, full_name, and phone_number fields using case-insensitive matching.

4. **Effective Permissions**: The retrieve endpoint shows all effective permissions for a user, which includes:
   - Permissions from all active roles assigned to the user
   - Automatic permission hierarchy (write permissions imply read permissions)
   - Permission source tracking (which roles grant each permission)

5. **Permissions by App**: The retrieve endpoint groups permissions by app name, making it easier to understand what capabilities a user has in each application module.

6. **Read-Only Fields**: The `id`, `role_count`, `effective_permission_count`, `created_at`, and all nested role/permission fields are read-only and computed automatically.

7. **Access Context**: All endpoints require `EMPLOYEE` access context. Users with `CITIZEN` context will be denied access even if they have the required permission.

8. **Role Information**: The list endpoint includes basic role information, while the retrieve endpoint provides detailed permission breakdowns. Use the list endpoint for browsing and the retrieve endpoint for detailed permission analysis.
