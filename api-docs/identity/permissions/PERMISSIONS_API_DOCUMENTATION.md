# Permissions API Documentation

This document describes the Permissions API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/auth/permissions/` (exact base path may vary based on your Django URL configuration).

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

All permission endpoints require authentication with JWT token and `EMPLOYEE` access context.

**Permission Required:**
- All endpoints require `identity.permission.read_permission` permission with `EMPLOYEE` access context

---

## Permission Management Endpoints

### 1. List Permissions

**GET** `/permissions/`

**Authentication:** Required (JWT token)

**Permission:** `identity.permission.read_permission` with `EMPLOYEE` access context

Retrieve a paginated list of permissions with filtering, searching, and ordering capabilities.

**Query Parameters:**

- `app` (string, optional) - Filter by app name (e.g., "kpi", "content", "cms")
  - Example: `?app=kpi`
  - Filters permissions where code starts with `{app}.`
- `model` (string, optional) - Filter by model name (requires `app` to be set)
  - Example: `?app=kpi&model=kpi`
  - Filters permissions where code starts with `{app}.{model}.`
- `action` (string, optional) - Filter by action type (e.g., "read", "write", "create")
  - Example: `?action=write`
  - Filters permissions where code contains `.{action}_`
- `search` (string, optional) - Search in permission code, description_en, and description_ar (case-insensitive)
  - Example: `?search=kpi`
  - Uses `icontains` for matching
- `ordering` (string, optional) - Order results by field
  - Allowed values: `code`, `created_at`
  - Prefix with `-` for descending order
  - Example: `?ordering=-created_at` or `?ordering=code`
  - Default: `code` (ascending)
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
    "count": 150,
    "next": "http://example.com/api/v1/auth/permissions/?limit=20&offset=20",
    "previous": null,
    "results": [
      {
        "id": "01JDQKPERM0000000001",
        "code": "kpi.kpi.read_kpi",
        "description_en": "Read and list KPIs",
        "description_ar": "قراءة وعرض مؤشرات الأداء",
        "app": "kpi",
        "model": "kpi",
        "action": "read",
        "role_count": 5,
        "implies_permission_code": null,
        "created_at": "2024-01-01T00:00:00Z"
      },
      {
        "id": "01JDQKPERM0000000002",
        "code": "kpi.kpi.write_kpi",
        "description_en": "Create, update, and delete KPIs",
        "description_ar": "إنشاء وتحديث وحذف مؤشرات الأداء",
        "app": "kpi",
        "model": "kpi",
        "action": "write",
        "role_count": 3,
        "implies_permission_code": "kpi.kpi.read_kpi",
        "created_at": "2024-01-01T00:00:00Z"
      },
      {
        "id": "01JDQKPERM0000000003",
        "code": "content.topic.read_topic",
        "description_en": "Read and list topics",
        "description_ar": "قراءة وعرض المواضيع",
        "app": "content",
        "model": "topic",
        "action": "read",
        "role_count": 8,
        "implies_permission_code": null,
        "created_at": "2024-01-01T00:00:00Z"
      }
    ]
  }
}
```

**Pagination Fields:**

- `count`: Integer - Total number of permissions matching the query
- `next`: String or null - URL to the next page of results (null if no next page)
- `previous`: String or null - URL to the previous page of results (null if no previous page)
- `results`: Array - Array of permission objects for the current page

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the permission
- `code`: String - Permission code in format `<app>.<model>.<action>_<model>` (unique, read-only)
- `description_en`: String - English description of the permission
- `description_ar`: String - Arabic description of the permission
- `app`: String - Extracted app name from permission code (read-only, computed)
- `model`: String - Extracted model name from permission code (read-only, computed)
- `action`: String - Extracted action from permission code (read-only, computed)
- `role_count`: Integer - Number of roles that have this permission assigned (read-only)
- `implies_permission_code`: String or null - If this is a write permission, the implied read permission code (read-only, computed)
  - Example: `kpi.kpi.write_kpi` implies `kpi.kpi.read_kpi`
- `created_at`: String - ISO 8601 datetime (read-only)

**Example Use Cases:**

1. **List all KPI permissions:**
   ```
   GET /api/v1/auth/permissions/?app=kpi
   ```

2. **Search for permissions containing "topic":**
   ```
   GET /api/v1/auth/permissions/?search=topic
   ```

3. **Get all write permissions:**
   ```
   GET /api/v1/auth/permissions/?action=write
   ```

4. **Get permissions for a specific app and model:**
   ```
   GET /api/v1/auth/permissions/?app=content&model=topic
   ```

5. **Paginated list with custom limit:**
   ```
   GET /api/v1/auth/permissions/?limit=50&offset=0
   ```

---

### 2. Retrieve Permission

**GET** `/permissions/<permission_id>/`

**Authentication:** Required (JWT token)

**Permission:** `identity.permission.read_permission` with `EMPLOYEE` access context

Retrieve detailed information about a specific permission.

**Path Parameters:**

- `permission_id` (string, required) - The ULID of the permission to retrieve
  - Example: `01JDQKPERM0000000001`

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKPERM0000000001",
    "code": "kpi.kpi.write_kpi",
    "description_en": "Create, update, and delete KPIs",
    "description_ar": "إنشاء وتحديث وحذف مؤشرات الأداء",
    "app": "kpi",
    "model": "kpi",
    "action": "write",
    "role_count": 3,
    "implies_permission_code": "kpi.kpi.read_kpi",
    "created_at": "2024-01-01T00:00:00Z"
  }
}
```

**Field Descriptions:**

Same as List Permissions endpoint fields.

**Error Responses:**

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

1. **Get permission details:**
   ```
   GET /api/v1/auth/permissions/01JDQKPERM0000000001/
   ```

2. **Check if a permission exists and get its details:**
   ```
   GET /api/v1/auth/permissions/01JDQKPERM0000000001/
   ```

---

### 3. Permission Tree

**GET** `/permissions/tree/`

**Authentication:** Required (JWT token)

**Permission:** `identity.permission.read_permission` with `EMPLOYEE` access context

Get permissions organized in a hierarchical tree structure (app → model → permission code).

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "kpi": {
      "kpi": {
        "kpi.kpi.read_kpi": {
          "id": "01JDQKPERM0000000001",
          "code": "kpi.kpi.read_kpi",
          "description_en": "Read and list KPIs",
          "description_ar": "قراءة وعرض مؤشرات الأداء",
          "app": "kpi",
          "model": "kpi",
          "action": "read",
          "role_count": 5,
          "implies_permission_code": null,
          "created_at": "2024-01-01T00:00:00Z"
        },
        "kpi.kpi.write_kpi": {
          "id": "01JDQKPERM0000000002",
          "code": "kpi.kpi.write_kpi",
          "description_en": "Create, update, and delete KPIs",
          "description_ar": "إنشاء وتحديث وحذف مؤشرات الأداء",
          "app": "kpi",
          "model": "kpi",
          "action": "write",
          "role_count": 3,
          "implies_permission_code": "kpi.kpi.read_kpi",
          "created_at": "2024-01-01T00:00:00Z"
        }
      },
      "kpiwithtrends": {
        "kpi.kpiwithtrends.read_kpiwithtrends": {
          "id": "01JDQKPERM0000000003",
          "code": "kpi.kpiwithtrends.read_kpiwithtrends",
          "description_en": "Read and list KPI With Trends",
          "description_ar": "قراءة وعرض مؤشرات الأداء مع الاتجاهات",
          "app": "kpi",
          "model": "kpiwithtrends",
          "action": "read",
          "role_count": 4,
          "implies_permission_code": null,
          "created_at": "2024-01-01T00:00:00Z"
        }
      }
    },
    "content": {
      "topic": {
        "content.topic.read_topic": {
          "id": "01JDQKPERM0000000004",
          "code": "content.topic.read_topic",
          "description_en": "Read and list topics",
          "description_ar": "قراءة وعرض المواضيع",
          "app": "content",
          "model": "topic",
          "action": "read",
          "role_count": 8,
          "implies_permission_code": null,
          "created_at": "2024-01-01T00:00:00Z"
        },
        "content.topic.write_topic": {
          "id": "01JDQKPERM0000000005",
          "code": "content.topic.write_topic",
          "description_en": "Create, update, and delete topics",
          "description_ar": "إنشاء وتحديث وحذف المواضيع",
          "app": "content",
          "model": "topic",
          "action": "write",
          "role_count": 5,
          "implies_permission_code": "content.topic.read_topic",
          "created_at": "2024-01-01T00:00:00Z"
        }
      }
    }
  }
}
```

**Response Structure:**

The response is a nested object structure:
- **Level 1**: App name (e.g., "kpi", "content", "cms")
- **Level 2**: Model name (e.g., "kpi", "topic", "section")
- **Level 3**: Permission code as key, with full permission object as value

**Field Descriptions:**

Each permission object in the tree contains the same fields as the List Permissions endpoint.

**Example Use Cases:**

1. **Get all permissions organized by app and model:**
   ```
   GET /api/v1/auth/permissions/tree/
   ```

---

## Permission Code Format

Permissions follow a hierarchical naming convention:

```
<app>.<model>.<action>_<model>
```

**Examples:**

- `kpi.kpi.read_kpi` - Read/list KPIs
- `kpi.kpi.write_kpi` - Create, update, delete KPIs (includes read)
- `content.topic.read_topic` - Read/list topics
- `content.topic.write_topic` - Create, update, delete topics (includes read)
- `cms.feedback.reply_feedback` - Reply to feedback (custom action)

**Permission Hierarchy:**

- **Write permission implies read permission**: If a user has `write` permission, they automatically have `read` permission
- This is handled automatically by the permission checking logic
- The `implies_permission_code` field in the response shows this relationship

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
        "detail": "Invalid ordering field. Allowed values: code, created_at"
      }
    ]
  }
}
```

---

## Notes

1. **Pagination**: The List Permissions endpoint uses limit/offset pagination. The default limit is 20 items per page.

2. **Filtering**: 
   - The `model` filter requires `app` to be set
   - Filters can be combined (e.g., `?app=kpi&action=write&search=chart`)

3. **Search**: The search parameter searches across permission code, description_en, and description_ar fields using case-insensitive matching.

4. **Permission Hierarchy**: Write permissions automatically imply read permissions. This is reflected in the `implies_permission_code` field.

5. **Tree Structure**: The tree endpoint is useful for building hierarchical permission selection UIs, where permissions are organized by app and model.

6. **Read-Only Fields**: The `id`, `code`, `app`, `model`, `action`, `role_count`, `implies_permission_code`, and `created_at` fields are read-only and computed automatically.

7. **Access Context**: All endpoints require `EMPLOYEE` access context. Users with `CITIZEN` context will be denied access even if they have the required permission.
