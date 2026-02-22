# Governorate KPI Admin List & Create API Documentation

This document describes the admin Governorate KPI list and create endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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
  - `kpi.kpi.write_kpi` for POST requests

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Governorate KPI Admin Endpoints

### 1. List Governorate KPIs

**GET** `/governorate/admin/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpi.read_kpi` with `EMPLOYEE` access context

List all Governorate KPIs with pagination and filtering capabilities. Uses cached DB values for fast response.

**Query Parameters:**

#### Pagination Parameters:

- `limit` (Integer)

  - Maximum number of results to return
  - Default: `20`
  - Must be positive integer (> 0)
  - If invalid or missing, defaults to 20

- `offset` (Integer)
  - Number of results to skip before starting to return results
  - Default: `0`
  - Must be non-negative integer (>= 0)
  - If invalid or missing, defaults to 0

#### Filter Parameters:

- `governorate_id` (String)

  - Filter by governorate ID
  - Optional
  - Exact match filter
  - No error codes (optional field)

- `code` (String)

  - Filter by governorate code (e.g., `"JO-AM"`, `"JO-IR"`)
  - Optional
  - Exact match filter on governorate code
  - No error codes (optional field)

**Validation Rules:**

#### Query Parameter Validation:

1. **Pagination Validation**:

   - `limit`: Must be positive integer. Invalid values default to 20
   - `offset`: Must be non-negative integer. Invalid values default to 0

2. **Filter Validation**:
   - `governorate_id`: Must be a valid governorate ID if provided
   - `code`: Must be a valid governorate code if provided

#### Business Rules:

1. **Filtering**:
   - `governorate_id`: Returns Governorate KPIs for a specific governorate
   - `code`: Returns Governorate KPIs for governorates matching the code

2. **Pagination**:
   - Uses limit/offset pagination
   - Response includes `count`, `next`, `previous`, and `results`

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 15,
    "next": "http://example.com/api/v1/kpis/governorate/admin/?limit=20&offset=20",
  "previous": null,
    "results": [
      {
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
    ]
  }
}
```

**Field Descriptions:**

- `count`: Integer - Total number of Governorate KPIs matching the filters
- `next`: String (nullable) - URL to the next page of results, or `null` if no next page
- `previous`: String (nullable) - URL to the previous page of results, or `null` if no previous page
- `results`: Array - List of Governorate KPI objects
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
  - `status`: String - KPI workflow status:
    - `"draft"` when KPI has no workflow instance or was returned to submitter
    - `"submitted"` when waiting for claim
    - `"active"` / `"paused"` during review
    - `"completed"` when published
    - `"cancelled"` when rejected
  - `created_at`: String - ISO 8601 datetime
  - `updated_at`: String - ISO 8601 datetime
  - `created_by`: Object - User who created the KPI
    - `email`: String - User email
    - `full_name`: String - User full name

---

### 2. Create Governorate KPI

**POST** `/governorate/admin/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `kpi.kpi.write_kpi` with `EMPLOYEE` access context

Create a new Governorate KPI. The system will automatically fetch the initial value from Superset upon creation.

**Request Body:**

```json
{
  "name_en": "Amman Population",
  "name_ar": "سكان عمان",
  "description_en": "Total population in Amman governorate",
  "description_ar": "إجمالي السكان في محافظة عمان",
  "superset_chart_id": "123",
  "unit_en": "people",
  "unit_ar": "أشخاص",
  "governorate": "01JDQKGOV000000000001"
}
```

**Validation Rules:**

#### Required Fields:

- `name_en` (String)

  - Must be provided
  - Maximum length: 255 characters
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."

- `name_ar` (String)

  - Must be provided
  - Maximum length: 255 characters
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."

- `superset_chart_id` (String)

  - Must be provided
  - Must be a valid integer (Superset chart ID)
  - Chart must exist in Superset
  - Chart must have type `"big_number_total"` (big number chart)
  - Error codes:
    - `required`: "This field is required."
    - `invalid_chart_id`: "Chart ID must be a valid integer." or "Chart not found in Superset" or "Chart must have type 'big', but found '{viz_type}'"

- `governorate` (String)
  - Must be provided
  - Must be a valid governorate ID that exists in the system
  - Maximum 5 Governorate KPIs per governorate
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
  - Unit of measurement in English (e.g., `"people"`, `"USD"`, `"kg"`)
  - Error codes:
    - `max_length`: "Ensure this field has no more than 50 characters."

- `unit_ar` (String)
  - Optional
  - Maximum length: 50 characters
  - Unit of measurement in Arabic (e.g., `"أشخاص"`, `"دولار"`, `"كجم"`)
  - Error codes:
    - `max_length`: "Ensure this field has no more than 50 characters."

#### Business Rules:

1. **Chart Validation**:

   - Chart must exist in Superset
   - Chart must be of type `"big_number_total"` (big number chart)

2. **Governorate Validation**:
   - Governorate must exist
   - Maximum 5 Governorate KPIs per governorate
   - If a governorate already has 5 KPIs, creation will fail with `limit_reached` error

3. **Initial Value Fetching**:

   - Upon creation, the system automatically fetches the current value from Superset
   - The fetched value is stored in `cached_value`
   - If fetching fails, creation will fail with validation error

**Response (201 Created):**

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

#### 400 Bad Request - Invalid Chart:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "superset_chart_id",
        "code": "invalid_chart_id",
        "detail": "Chart must have type 'big', but found 'line'"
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

### 1. List All Governorate KPIs with Pagination

```javascript
fetch("/api/v1/kpis/governorate/admin/?limit=10&offset=0", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Governorate KPIs:", data.data.results);
    console.log("Total:", data.data.count);
  });
```

### 2. Filter by Governorate Code

```javascript
fetch("/api/v1/kpis/governorate/admin/?code=JO-AM", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Amman Governorate KPIs:", data.data.results);
  });
```

### 3. Filter by Governorate ID

```javascript
const governorateId = "01JDQKGOV000000000001";
fetch(`/api/v1/kpis/governorate/admin/?governorate_id=${governorateId}`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Governorate KPIs:", data.data.results);
  });
```

### 4. Create a Governorate KPI

```javascript
const governorateKpiData = {
  name_en: "Amman Population",
  name_ar: "سكان عمان",
  description_en: "Total population in Amman governorate",
  description_ar: "إجمالي السكان في محافظة عمان",
  superset_chart_id: "123",
  unit_en: "people",
  unit_ar: "أشخاص",
  governorate: "01JDQKGOV000000000001",
};

fetch("/api/v1/kpis/governorate/admin/", {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(governorateKpiData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Governorate KPI created:", data.data);
    } else {
      console.error("Error:", data.error);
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
   - `kpi.kpi.write_kpi` for POST requests
5. Response format uses limit/offset pagination
6. Chart validation ensures the chart exists in Superset and is of type `"big_number_total"`
7. Maximum 5 Governorate KPIs allowed per governorate
8. Initial value is automatically fetched from Superset upon Governorate KPI creation
9. Governorate KPIs are not required to go through workflow (workflow infrastructure exists but is not enforced)
10. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
11. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
