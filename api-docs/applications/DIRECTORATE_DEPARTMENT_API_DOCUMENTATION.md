# Directorates and Departments API Documentation

This document describes the Directorates and Departments API endpoints (public list endpoints and admin CRUD). Use this as a reference for frontend implementation and validation.

## Base URL

All endpoints are under `/api/v1/applications/`.

- **Public:** `/api/v1/applications/directorates/`, `/api/v1/applications/departments/`
- **Admin:** `/api/v1/applications/admin/directorates/`, `/api/v1/applications/admin/directorates/<pk>/`, `/api/v1/applications/admin/departments/`, `/api/v1/applications/admin/departments/<pk>/`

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

The error format follows the DRF Standardized Errors handler structure.

---

## Authentication Overview

**Public endpoints (no authentication):**

- **GET** `/api/v1/applications/directorates/` – No authentication required. Returns only **active** directorates.
- **GET** `/api/v1/applications/departments/` – No authentication required. Returns only **active** departments whose directorate is also active. Optional filter: `?directorate=<ulid>`.

**Admin endpoints (authentication and permissions required):**

- **GET** `/api/v1/applications/admin/directorates/` – JWT + **EMPLOYEE** access context + permission `applications.directorate.read_directorate`
- **POST** `/api/v1/applications/admin/directorates/` – JWT + **EMPLOYEE** + `applications.directorate.write_directorate`
- **GET** `/api/v1/applications/admin/directorates/<pk>/` – JWT + **EMPLOYEE** + `read_directorate`
- **PUT** / **PATCH** `/api/v1/applications/admin/directorates/<pk>/` – JWT + **EMPLOYEE** + `write_directorate`
- **GET** `/api/v1/applications/admin/departments/` – JWT + **EMPLOYEE** + `applications.department.read_department`
- **POST** `/api/v1/applications/admin/departments/` – JWT + **EMPLOYEE** + `applications.department.write_department`
- **GET** `/api/v1/applications/admin/departments/<pk>/` – JWT + **EMPLOYEE** + `read_department`
- **PUT** / **PATCH** `/api/v1/applications/admin/departments/<pk>/` – JWT + **EMPLOYEE** + `write_department`

**Note:** DELETE is not supported. Deactivation is done by setting `is_active=false` via PATCH.

---

## Public Endpoints

### 1. List Directorates (Public)

**GET** `/api/v1/applications/directorates/`

**Authentication:** Not required (AllowAny)

Returns only **active** directorates (`is_active=true`). No pagination. No query parameters. Ordered by `name_en`.

**Response (200 OK) – With records:**

```json
{
  "success": true,
  "data": [
    {
      "id": "01JDQKDIR0000000001",
      "name_ar": "الإدارة المالية",
      "name_en": "Finance Directorate"
    }
  ]
}
```

**Response (200 OK) – No records:**

```json
{
  "success": true,
  "data": []
}
```

**Field Descriptions:**

- `id`: String (ULID) – Unique identifier for the directorate
- `name_ar`: String – Arabic name
- `name_en`: String – English name

---

### 2. List Departments (Public)

**GET** `/api/v1/applications/departments/`

**Authentication:** Not required (AllowAny)

Returns only **active** departments (`is_active=true`) whose **directorate is also active** (`directorate.is_active=true`). Ordered by `name_en`. Optional filter by directorate.

**Query Parameters:**

- `directorate` (String, optional) – ULID of a directorate. When provided, only departments under that directorate are returned. Only active departments under an active directorate are included; if the directorate is inactive, the list is empty for this filter.

**Example Requests:**

- `GET /api/v1/applications/departments/` – All active departments under active directorates
- `GET /api/v1/applications/departments/?directorate=01JDQKDIR0000000001` – Only departments for that directorate

**Response (200 OK) – With records:**

```json
{
  "success": true,
  "data": [
    {
      "id": "01JDQKDEP0000000001",
      "directorate": {
        "id": "01JDQKDIR0000000001",
        "name_ar": "الإدارة المالية",
        "name_en": "Finance Directorate"
      },
      "name_ar": "قسم المحاسبة",
      "name_en": "Accounting Department"
    }
  ]
}
```

**Response (200 OK) – No records:**

```json
{
  "success": true,
  "data": []
}
```

**Field Descriptions:**

- `id`: String (ULID) – Unique identifier for the department
- `directorate`: Object – Parent directorate (id, name_ar, name_en)
- `name_ar`: String – Arabic name
- `name_en`: String – English name

---

## Admin Endpoints – Directorates

### 3. List Directorates (Admin)

**GET** `/api/v1/applications/admin/directorates/`

**Authentication:** Required (JWT token)

**Access Context:** EMPLOYEE required

**Permission:** `applications.directorate.read_directorate`

Returns **all** directorates (active and inactive). Pagination: limit/offset.

**Query Parameters:**

#### Pagination:

- `limit` (Integer, optional) – Maximum number of results
- `offset` (Integer, optional) – Number of results to skip (default: 0)

#### Filters:

- `is_active` (Boolean, optional) – Filter by active status. Values: `true`, `false`. Example: `?is_active=true`
- `search` (String, optional) – Search in `name_en` and `name_ar` (case-insensitive partial match). Example: `?search=finance`

**Example Requests:**

- `GET /api/v1/applications/admin/directorates/`
- `GET /api/v1/applications/admin/directorates/?is_active=true`
- `GET /api/v1/applications/admin/directorates/?search=finance&limit=10&offset=0`

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 2,
    "next": null,
    "previous": null,
    "results": [
      {
        "id": "01JDQKDIR0000000001",
        "name_ar": "الإدارة المالية",
        "name_en": "Finance Directorate",
        "is_active": true,
        "created_at": "2026-03-01T10:00:00Z",
        "updated_at": "2026-03-01T10:00:00Z"
      }
    ]
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) – Unique identifier
- `name_ar`: String – Arabic name
- `name_en`: String – English name (unique globally)
- `is_active`: Boolean – Whether the directorate is active (inactive are hidden from public list)
- `created_at`: String – ISO 8601 datetime (read-only)
- `updated_at`: String – ISO 8601 datetime (read-only)

**Error Responses:**

- **401 Unauthorized** – Missing or invalid JWT
- **403 Forbidden** – Not EMPLOYEE context or missing `read_directorate` permission

---

### 4. Create Directorate (Admin)

**POST** `/api/v1/applications/admin/directorates/`

**Authentication:** Required (JWT token)

**Access Context:** EMPLOYEE required

**Permission:** `applications.directorate.write_directorate`

Create a new directorate. On success, a manager role named `"Directorate Manager of {name_en}"` is created or reused and linked to the directorate.

**Request Body (application/json):**

```json
{
  "name_ar": "الإدارة المالية",
  "name_en": "Finance Directorate",
  "is_active": true
}
```

**Validation Rules:**

#### Required Fields:

- `name_ar` (String) – Arabic name. Required.
- `name_en` (String) – English name. Required. Must be **unique** across all directorates.

#### Optional Fields:

- `is_active` (Boolean) – Default: `true`. Set to `false` to create an inactive directorate (hidden from public list).

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKDIR0000000001",
    "name_ar": "الإدارة المالية",
    "name_en": "Finance Directorate",
    "is_active": true,
    "created_at": "2026-03-01T10:00:00Z",
    "updated_at": "2026-03-01T10:00:00Z"
  }
}
```

**Error Responses:**

#### 400 Bad Request – Duplicate `name_en`:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "name_en",
        "code": "unique",
        "detail": "A directorate with this English name already exists."
      }
    ]
  }
}
```

#### 401 / 403 – Same as list endpoint.

---

### 5. Retrieve Directorate (Admin)

**GET** `/api/v1/applications/admin/directorates/<pk>/`

**Authentication:** Required (JWT token)

**Access Context:** EMPLOYEE required

**Permission:** `applications.directorate.read_directorate`

**Path Parameters:**

- `pk` (String, ULID) – Directorate identifier

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKDIR0000000001",
    "name_ar": "الإدارة المالية",
    "name_en": "Finance Directorate",
    "is_active": true,
    "created_at": "2026-03-01T10:00:00Z",
    "updated_at": "2026-03-01T10:00:00Z"
  }
}
```

**Error Responses:**

- **404 Not Found** – Directorate does not exist or invalid `pk`
- **401 / 403** – Same as list endpoint

---

### 6. Update Directorate (Admin)

**PUT** / **PATCH** `/api/v1/applications/admin/directorates/<pk>/`

**Authentication:** Required (JWT token)

**Access Context:** EMPLOYEE required

**Permission:** `applications.directorate.write_directorate`

**Path Parameters:**

- `pk` (String, ULID) – Directorate identifier

Update a directorate. Partial updates supported with PATCH. DELETE is not allowed; deactivate by setting `is_active=false`.

**Request Body (application/json, partial allowed for PATCH):**

```json
{
  "name_ar": "الإدارة المالية المحدثة",
  "name_en": "Finance Directorate Updated",
  "is_active": false
}
```

**Side effects:**

1. **If `name_en` is changed:** The directorate’s manager role name is updated to `"Directorate Manager of {new_name_en}"`. All departments under this directorate have their department manager role names updated to include the new directorate name.
2. **If `is_active` is changed from `true` to `false`:** All child departments are set to `is_active=false` (cascade deactivation).
3. **If `is_active` is changed from `false` to `true`:** All child departments are set to `is_active=true` (cascade reactivation).

**Validation:**

- `name_en` must remain unique. If the new value already exists on another directorate → 400.

**Response (200 OK):**

Same shape as Retrieve Directorate.

**Error Responses:**

- **400 Bad Request** – Validation error (e.g. duplicate `name_en`)
- **404 Not Found** – Invalid `pk`
- **401 / 403** – Same as list endpoint

---

## Admin Endpoints – Departments

### 7. List Departments (Admin)

**GET** `/api/v1/applications/admin/departments/`

**Authentication:** Required (JWT token)

**Access Context:** EMPLOYEE required

**Permission:** `applications.department.read_department`

Returns all departments (active and inactive). Pagination: limit/offset.

**Query Parameters:**

#### Pagination:

- `limit` (Integer, optional)
- `offset` (Integer, optional)

#### Filters:

- `directorate` (String, optional) – ULID of directorate. Example: `?directorate=01JDQKDIR0000000001`
- `is_active` (Boolean, optional) – Filter by active status. Example: `?is_active=false`
- `search` (String, optional) – Search in `name_en` and `name_ar`. Example: `?search=finance`

**Example Requests:**

- `GET /api/v1/applications/admin/departments/`
- `GET /api/v1/applications/admin/departments/?directorate=01JDQKDIR0000000001`
- `GET /api/v1/applications/admin/departments/?is_active=false&search=accounting`

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 2,
    "next": null,
    "previous": null,
    "results": [
      {
        "id": "01JDQKDEP0000000001",
        "directorate": "01JDQKDIR0000000001",
        "name_ar": "قسم المحاسبة",
        "name_en": "Accounting Department",
        "is_active": true,
        "created_at": "2026-03-01T10:00:00Z",
        "updated_at": "2026-03-01T10:00:00Z"
      }
    ]
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) – Unique identifier
- `directorate`: String (ULID) – Parent directorate ID
- `name_ar`: String – Arabic name
- `name_en`: String – English name (unique per directorate)
- `is_active`: Boolean – Whether the department is active
- `created_at`: String – ISO 8601 datetime (read-only)
- `updated_at`: String – ISO 8601 datetime (read-only)

**Error Responses:**

- **401 / 403** – Same as directorate list

---

### 8. Create Department (Admin)

**POST** `/api/v1/applications/admin/departments/`

**Authentication:** Required (JWT token)

**Access Context:** EMPLOYEE required

**Permission:** `applications.department.write_department`

Create a new department. The selected **directorate must be active**. On success, a manager role named `"Department Manager of {name_en} ({directorate.name_en})"` is created or reused and linked to the department.

**Request Body (application/json):**

```json
{
  "directorate": "01JDQKDIR0000000001",
  "name_ar": "قسم المحاسبة",
  "name_en": "Accounting Department",
  "is_active": true
}
```

**Validation Rules:**

#### Required Fields:

- `directorate` (String, ULID) – Parent directorate. **Must be active** (`is_active=true`). Error code `directorate_inactive` if inactive.
- `name_ar` (String) – Arabic name. Required.
- `name_en` (String) – English name. Required. Must be **unique per directorate** (same directorate cannot have two departments with the same `name_en` or `name_ar`).

#### Optional Fields:

- `is_active` (Boolean) – Default: `true`

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKDEP0000000001",
    "directorate": "01JDQKDIR0000000001",
    "name_ar": "قسم المحاسبة",
    "name_en": "Accounting Department",
    "is_active": true,
    "created_at": "2026-03-01T10:00:00Z",
    "updated_at": "2026-03-01T10:00:00Z"
  }
}
```

**Error Responses:**

#### 400 Bad Request – Inactive directorate:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "directorate",
        "code": "directorate_inactive",
        "detail": "The selected directorate must be active to create or assign a department to it."
      }
    ]
  }
}
```

#### 400 Bad Request – Duplicate name in same directorate:

Validation or integrity error when `(directorate, name_en)` or `(directorate, name_ar)` already exists.

- **401 / 403** – Same as list endpoint

---

### 9. Retrieve Department (Admin)

**GET** `/api/v1/applications/admin/departments/<pk>/`

**Authentication:** Required (JWT token)

**Access Context:** EMPLOYEE required

**Permission:** `applications.department.read_department`

**Path Parameters:**

- `pk` (String, ULID) – Department identifier

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKDEP0000000001",
    "directorate": "01JDQKDIR0000000001",
    "name_ar": "قسم المحاسبة",
    "name_en": "Accounting Department",
    "is_active": true,
    "created_at": "2026-03-01T10:00:00Z",
    "updated_at": "2026-03-01T10:00:00Z"
  }
}
```

**Error Responses:**

- **404 Not Found** – Department does not exist or invalid `pk`
- **401 / 403** – Same as list endpoint

---

### 10. Update Department (Admin)

**PUT** / **PATCH** `/api/v1/applications/admin/departments/<pk>/`

**Authentication:** Required (JWT token)

**Access Context:** EMPLOYEE required

**Permission:** `applications.department.write_department`

**Path Parameters:**

- `pk` (String, ULID) – Department identifier

Update a department. Partial updates supported with PATCH. DELETE is not allowed; deactivate by setting `is_active=false`.

**Request Body (application/json, partial allowed for PATCH):**

```json
{
  "directorate": "01JDQKDIR0000000001",
  "name_ar": "قسم المحاسبة المحدث",
  "name_en": "Accounting Department Updated",
  "is_active": false
}
```

**Side effects:**

- If `name_en` is changed, the department’s manager role name is updated to `"Department Manager of {new_name_en} ({directorate.name_en})"`.

**Validation:**

- **Directorate must be active:** If the department’s directorate (current or the one being assigned) is inactive, the request is rejected with `directorate_inactive` on field `directorate`.
- **Cannot activate department when directorate is inactive:** If setting `is_active=true` and the department’s directorate is inactive → 400 with `attr`: `is_active`, detail: "A department cannot be activated while its directorate is inactive."
- **Uniqueness:** `(directorate, name_en)` and `(directorate, name_ar)` must remain unique per directorate.

**Response (200 OK):**

Same shape as Retrieve Department.

**Error Responses:**

#### 400 Bad Request – Activate department while directorate inactive:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "is_active",
        "code": "directorate_inactive",
        "detail": "A department cannot be activated while its directorate is inactive."
      }
    ]
  }
}
```

#### 400 Bad Request – Assign inactive directorate:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "directorate",
        "code": "directorate_inactive",
        "detail": "The selected directorate must be active to create or assign a department to it."
      }
    ]
  }
}
```

- **404 Not Found** – Invalid `pk`
- **401 / 403** – Same as list endpoint

---

## Example Use Cases

### 1. Public: List directorates (e.g. for dropdown)

```javascript
fetch("/api/v1/applications/directorates/")
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      data.data.forEach((d) => {
        console.log(`${d.name_en} (${d.id})`);
      });
    }
  });
```

### 2. Public: List departments filtered by directorate

```javascript
const directorateId = "01JDQKDIR0000000001";
fetch(`/api/v1/applications/departments/?directorate=${directorateId}`)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Departments:", data.data);
    }
  });
```

### 3. Admin: Create directorate

```javascript
fetch("/api/v1/applications/admin/directorates/", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    Authorization: `Bearer ${token}`,
  },
  body: JSON.stringify({
    name_ar: "الإدارة المالية",
    name_en: "Finance Directorate",
    is_active: true,
  }),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Created:", data.data.id);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Admin: Deactivate directorate (cascade to departments)

```javascript
const directorateId = "01JDQKDIR0000000001";
fetch(`/api/v1/applications/admin/directorates/${directorateId}/`, {
  method: "PATCH",
  headers: {
    "Content-Type": "application/json",
    Authorization: `Bearer ${token}`,
  },
  body: JSON.stringify({ is_active: false }),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Directorate and all its departments deactivated");
    }
  });
```

### 5. Admin: Create department under active directorate

```javascript
fetch("/api/v1/applications/admin/departments/", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    Authorization: `Bearer ${token}`,
  },
  body: JSON.stringify({
    directorate: "01JDQKDIR0000000001",
    name_ar: "قسم المحاسبة",
    name_en: "Accounting Department",
    is_active: true,
  }),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Created department:", data.data.id);
    } else if (data.error?.errors?.some((e) => e.attr === "directorate" && e.code === "directorate_inactive")) {
      console.error("Directorate must be active");
    }
  });
```

---

## Notes

1. **Public vs Admin:** Public endpoints return only active directorates/departments and require no auth. Admin endpoints return all records (with filters), use limit/offset pagination, and require JWT + EMPLOYEE context + the appropriate read/write permission.

2. **No DELETE:** Directorates and departments are not deleted via the API. Use PATCH to set `is_active=false` (deactivation). Deactivating a directorate cascades to all its departments; reactivating a directorate cascades reactivation to all its departments.

3. **Directorate uniqueness:** `name_en` is unique globally for directorates. Duplicate `name_en` on create or update returns 400.

4. **Department uniqueness:** For departments, `(directorate, name_en)` and `(directorate, name_ar)` are unique. The same name can exist in different directorates.

5. **Active directorate rule:** A department can only be created or assigned to an **active** directorate. A department cannot be set to `is_active=true` if its directorate is inactive.

6. **Manager roles:** Creating a directorate or department automatically creates/links a manager role (names as described above). These roles are used for permissions; the API does not expose the `roles` list in the serializer response.

7. **Response wrapper:** All responses use the same success/error envelope as the rest of the applications API (`success`, `data` / `error`).

8. **IDs:** All IDs are ULIDs (26-character strings).

9. **Pagination (admin only):** Admin list endpoints use limit/offset pagination with `count`, `next`, `previous`, and `results` in the response body.
