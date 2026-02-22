# Governorate KPI Admin Retrieve, Update & Delete API Documentation

This document describes the admin Governorate KPI retrieve, update, and delete endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/kpis/` (exact base path may vary based on your Django URL configuration).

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

This API uses **JWT (JSON Web Tokens)** for authentication. All endpoints require:

- **Access Token**: Short-lived token (1 hour) used for API requests
- **Access Context**: Must be `EMPLOYEE` context
- **Permissions**:
  - `kpi.kpi.read_kpi` for GET requests
  - `kpi.kpi.write_kpi` for PUT/PATCH requests
  - `kpi.kpi.write_kpi` for DELETE requests

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Governorate KPI Admin Endpoints

### 1. Retrieve Governorate KPI

**GET** `/governorate/admin/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpi.read_kpi` with `EMPLOYEE` access context

Retrieve a specific Governorate KPI by its ID. Uses cached DB values for fast response.

**Path Parameters:**

- `id` (String, required)
  - Governorate KPI ID (ULID format)
  - Must be a valid Governorate KPI ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKGKPI000000000001",
    "name_en": "Amman Population",
    "name_ar": "سكان عمان",
    "description_en": "Total population in Amman governorate",
    "description_ar": "إجمالي السكان في محافظة عمان",
    "superset_chart_id": "123",
    "cached_value": "4500000.00",
    "unit_en": "people",
    "unit_ar": "أشخاص",
    "governorate": {
      "id": "01JDQKGOV000000000001",
      "code": "JO-AM",
      "name_en": "Amman",
      "name_ar": "عمان"
    },
    "status": "draft",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z",
    "created_by": {
      "email": "user@example.com",
      "full_name": "John Doe"
    }
  }
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the Governorate KPI
- `name_en`: String - KPI name in English
- `name_ar`: String - KPI name in Arabic
- `description_en`: String - KPI description in English
- `description_ar`: String - KPI description in Arabic
- `superset_chart_id`: String - ID of the Superset chart
- `cached_value`: String (nullable) - Cached value as decimal string (read-only)
- `unit_en`: String - Unit of measurement in English
- `unit_ar`: String - Unit of measurement in Arabic
- `governorate`: Object - Governorate information
  - `id`: String (ULID) - Governorate identifier
  - `code`: String - Governorate code (e.g., `"JO-AM"`)
  - `name_en`: String - Governorate name in English
  - `name_ar`: String - Governorate name in Arabic
- `status`: String - KPI workflow status (read-only):
  - `"draft"` when KPI has no workflow instance or was returned to submitter
  - `"submitted"` when waiting for claim
  - `"active"` / `"paused"` during review
  - `"completed"` when published
  - `"cancelled"` when rejected
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)
- `created_by`: Object - User who created the KPI
  - `email`: String - User email
  - `full_name`: String - User full name

**Error Responses:**

#### 404 Not Found - Governorate KPI does not exist:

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

#### 401 Unauthorized - Missing or invalid authentication:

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

#### 403 Forbidden - Missing permission:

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

### 2. Update Governorate KPI

**PUT** `/governorate/admin/<id>/` (Full Update)

**PATCH** `/governorate/admin/<id>/` (Partial Update)

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpi.write_kpi` with `EMPLOYEE` access context

Update a specific Governorate KPI. PUT requires all fields, PATCH allows partial updates.

**Path Parameters:**

- `id` (String, required)
  - Governorate KPI ID (ULID format)
  - Must be a valid Governorate KPI ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Request Body:**

#### PUT (Full Update) - All fields required:

```json
{
  "name_en": "Updated Amman Population",
  "name_ar": "سكان عمان المحدث",
  "description_en": "Updated population count in Amman",
  "description_ar": "عدد السكان المحدث في محافظة عمان",
  "superset_chart_id": "123",
  "unit_en": "people",
  "unit_ar": "أشخاص",
  "governorate": "01JDQKGOV000000000001"
}
```

#### PATCH (Partial Update) - Only include fields to update:

```json
{
  "name_en": "Updated Amman Population",
  "unit_en": "persons"
}
```

**Validation Rules:**

#### Required Fields (PUT only):

- `name_en` (String)
  - Required for PUT, optional for PATCH
  - Maximum length: 255 characters
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."

- `name_ar` (String)
  - Required for PUT, optional for PATCH
  - Maximum length: 255 characters
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."

- `superset_chart_id` (String)
  - Required for PUT, optional for PATCH
  - Must be a valid integer (Superset chart ID)
  - Chart must exist in Superset
  - Chart must have type `"big_number_total"` (big number chart)
  - Error codes:
    - `required`: "This field is required."
    - `invalid_chart_id`: "Chart ID must be a valid integer." or "Chart not found in Superset" or "Chart must have type 'big', but found '{viz_type}'"

- `governorate` (String)
  - Required for PUT, optional for PATCH
  - Must be a valid governorate ID that exists in the system
  - Maximum 5 Governorate KPIs per governorate (excluding current instance when updating)
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Governorate not found."
    - `limit_reached`: "Maximum number of KPIs for this governorate has been reached (5 KPIs per governorate)."

#### Optional Fields:

- `description_en` (String)
  - Optional
  - Maximum length: 1000 characters
  - Error codes:
    - `max_length`: "Ensure this field has no more than 1000 characters."

- `description_ar` (String)
  - Optional
  - Maximum length: 1000 characters
  - Error codes:
    - `max_length`: "Ensure this field has no more than 1000 characters."

- `unit_en` (String)
  - Optional
  - Maximum length: 50 characters
  - Error codes:
    - `max_length`: "Ensure this field has no more than 50 characters."

- `unit_ar` (String)
  - Optional
  - Maximum length: 50 characters
  - Error codes:
    - `max_length`: "Ensure this field has no more than 50 characters."

#### Read-Only Fields (Cannot be updated):

- `id` - Governorate KPI identifier
- `created_at` - Creation timestamp
- `updated_at` - Last update timestamp (automatically updated)
- `cached_value` - Cached value (automatically updated when `superset_chart_id` changes)
- `status` - Workflow status

#### Business Rules:

1. **Chart Validation** (if `superset_chart_id` is provided):
   - Chart must exist in Superset
   - Chart must be of type `"big_number_total"` (big number chart)
   - If `superset_chart_id` changes, the system automatically re-fetches the value from Superset and updates `cached_value`

2. **Governorate Validation** (if `governorate` is provided):
   - Governorate must exist
   - Maximum 5 Governorate KPIs per governorate
   - When updating, the current instance is excluded from the count

3. **Partial Update (PATCH)**:
   - Only provided fields are updated
   - Omitted fields remain unchanged
   - If `superset_chart_id` is changed, `cached_value` is automatically refreshed

4. **Full Update (PUT)**:
   - All fields must be provided
   - Missing fields will cause validation errors

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKGKPI000000000001",
    "name_en": "Updated Amman Population",
    "name_ar": "سكان عمان المحدث",
    "description_en": "Updated population count in Amman",
    "description_ar": "عدد السكان المحدث في محافظة عمان",
    "superset_chart_id": "123",
    "cached_value": "4500000.00",
    "unit_en": "people",
    "unit_ar": "أشخاص",
    "governorate": {
      "id": "01JDQKGOV000000000001",
      "code": "JO-AM",
      "name_en": "Amman",
      "name_ar": "عمان"
    },
    "status": "draft",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z",
    "created_by": {
      "email": "user@example.com",
      "full_name": "John Doe"
    }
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
        "attr": "name_en",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

#### 400 Bad Request - Governorate Limit Exceeded:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "governorate",
        "code": "limit_reached",
        "detail": "Maximum number of KPIs for this governorate has been reached (5 KPIs per governorate)."
      }
    ]
  }
}
```

#### 404 Not Found - Governorate KPI does not exist:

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

#### 401 Unauthorized - Missing or invalid authentication:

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

#### 403 Forbidden - Missing permission:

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

### 3. Delete Governorate KPI

**DELETE** `/governorate/admin/<id>/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpi.write_kpi` with `EMPLOYEE` access context

Delete a specific Governorate KPI.

**Path Parameters:**

- `id` (String, required)
  - Governorate KPI ID (ULID format)
  - Must be a valid Governorate KPI ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (204 No Content):**

Empty response body on successful deletion.

**Error Responses:**

#### 404 Not Found - Governorate KPI does not exist:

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

#### 401 Unauthorized - Missing or invalid authentication:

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

#### 403 Forbidden - Missing permission:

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

## Example Use Cases

### 1. Retrieve a Governorate KPI

```javascript
const governorateKpiId = "01JDQKGKPI000000000001";
fetch(`/api/v1/kpis/governorate/admin/${governorateKpiId}/`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Governorate KPI:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Update a Governorate KPI (Full Update - PUT)

```javascript
const governorateKpiId = "01JDQKGKPI000000000001";
const updateData = {
  name_en: "Updated Amman Population",
  name_ar: "سكان عمان المحدث",
  description_en: "Updated population count in Amman",
  description_ar: "عدد السكان المحدث في محافظة عمان",
  superset_chart_id: "123",
  unit_en: "people",
  unit_ar: "أشخاص",
  governorate: "01JDQKGOV000000000001",
};

fetch(`/api/v1/kpis/governorate/admin/${governorateKpiId}/`, {
  method: "PUT",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(updateData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Governorate KPI updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Partial Update a Governorate KPI (PATCH)

```javascript
const governorateKpiId = "01JDQKGKPI000000000001";
const partialUpdate = {
  name_en: "New Name",
  unit_en: "persons",
};

fetch(`/api/v1/kpis/governorate/admin/${governorateKpiId}/`, {
  method: "PATCH",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(partialUpdate),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Governorate KPI partially updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Update Governorate Only

```javascript
const governorateKpiId = "01JDQKGKPI000000000001";
const governorateUpdate = {
  governorate: "01JDQKGOV000000000002",
};

fetch(`/api/v1/kpis/governorate/admin/${governorateKpiId}/`, {
  method: "PATCH",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(governorateUpdate),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Governorate updated:", data.data.governorate);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Delete a Governorate KPI

```javascript
const governorateKpiId = "01JDQKGKPI000000000001";
fetch(`/api/v1/kpis/governorate/admin/${governorateKpiId}/`, {
  method: "DELETE",
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => {
    if (response.status === 204) {
      console.log("Governorate KPI deleted successfully");
    } else {
      return response.json().then((data) => {
        console.error("Error:", data.error);
      });
    }
  });
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Governorate KPI IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. The endpoint requires `EMPLOYEE` access context
4. Permissions required:
   - `kpi.kpi.read_kpi` for GET requests
   - `kpi.kpi.write_kpi` for PUT/PATCH requests
   - `kpi.kpi.write_kpi` for DELETE requests
5. **PUT vs PATCH**:
   - PUT requires all fields (full update)
   - PATCH allows partial updates (only provided fields are updated)
6. **Read-only fields**: `id`, `created_at`, `updated_at`, `cached_value`, `status` cannot be updated via this endpoint
   - `cached_value` is automatically updated when `superset_chart_id` changes
7. Chart validation ensures the chart exists in Superset and is of type `"big_number_total"` (if `superset_chart_id` is provided)
8. Maximum 5 Governorate KPIs allowed per governorate
9. When updating the `governorate` field, the current instance is excluded from the 5-KPI limit check
10. When updating `superset_chart_id`, the system automatically re-fetches the value from Superset and updates `cached_value`
11. Governorate KPIs are not required to go through workflow (workflow infrastructure exists but is not enforced)
12. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
13. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
