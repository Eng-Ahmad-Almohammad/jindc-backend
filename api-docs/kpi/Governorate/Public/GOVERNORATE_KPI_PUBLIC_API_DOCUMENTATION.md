# Governorate KPI Public API Documentation

This document describes the public Governorate KPI endpoints and their validation rules. These endpoints are designed for public users to access Governorate KPI data without authentication.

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

**No authentication required** - All public endpoints are accessible without authentication tokens.

These endpoints are designed for public users and do not require any authentication or permissions.

---

## Governorate KPI Public Endpoints

### 1. List Governorate KPIs

**GET** `/governorate/`

**Authentication:** Not required (public endpoint)

Returns a list of all non-archived Governorate KPIs with pagination and filtering capabilities. Uses cached DB values for fast response.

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
  - Exact match filter on governorate ID
  - Must be a valid governorate ID (ULID format)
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
   - `governorate_id`: Must be a valid governorate ID (ULID format) if provided
   - `code`: Must be a valid governorate code if provided

#### Business Rules:

1. **Filtering**:
   - `governorate_id`: Returns Governorate KPIs for a specific governorate
   - `code`: Returns Governorate KPIs for governorates matching the code
   - If no filters are provided, returns all non-archived Governorate KPIs

2. **Pagination**:
   - Uses limit/offset pagination
   - Response includes `count`, `next`, `previous`, and `results`

3. **Ordering**:
   - Results are ordered by `created_at` in descending order (newest first)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 25,
    "next": "http://example.com/api/v1/kpis/governorate/?limit=20&offset=20",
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
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      },
      {
        "id": "01JDQKGKPI000000000002",
        "name_en": "Amman Healthcare Facilities",
        "name_ar": "المرافق الصحية في عمان",
        "description_en": "Number of healthcare facilities in Amman",
        "description_ar": "عدد المرافق الصحية في محافظة عمان",
        "superset_chart_id": "124",
        "cached_value": "450.00",
        "unit_en": "facilities",
        "unit_ar": "مرافق",
        "governorate": {
          "id": "01JDQKGOV000000000001",
          "code": "JO-AM",
          "name_en": "Amman",
          "name_ar": "عمان"
        },
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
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
  - `description_en`: String (nullable) - KPI description in English
  - `description_ar`: String (nullable) - KPI description in Arabic
  - `superset_chart_id`: String - ID of the Superset chart
  - `cached_value`: String (nullable) - Cached value as decimal string
  - `unit_en`: String (nullable) - Unit of measurement in English
  - `unit_ar`: String (nullable) - Unit of measurement in Arabic
  - `governorate`: Object - Governorate information
    - `id`: String (ULID) - Governorate identifier
    - `code`: String - Governorate code (e.g., `"JO-AM"`)
    - `name_en`: String - Governorate name in English
    - `name_ar`: String - Governorate name in Arabic
  - `created_at`: String - ISO 8601 datetime
  - `updated_at`: String - ISO 8601 datetime

**Error Responses:**

#### 400 Bad Request - Invalid Pagination Parameters:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "limit",
        "code": "invalid",
        "detail": "Invalid limit value. Must be a positive integer."
      }
    ]
  }
}
```

**Note:** Invalid pagination parameters typically default to their default values rather than returning errors, but the exact behavior may vary.

---

## Example Use Cases

### 1. List All Governorate KPIs with Pagination

```javascript
fetch("/api/v1/kpis/governorate/?limit=10&offset=0")
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Governorate KPIs:", data.data.results);
      console.log("Total:", data.data.count);
      // Display KPIs to user
    }
  });
```

### 2. Filter by Governorate Code

```javascript
const governorateCode = "JO-AM"; // e.g., "JO-AM" for Amman
fetch(`/api/v1/kpis/governorate/?code=${governorateCode}`)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Amman Governorate KPIs:", data.data.results);
      // Display KPIs for Amman governorate
    }
  });
```

### 3. Filter by Governorate ID

```javascript
const governorateId = "01JDQKGOV000000000001";
fetch(`/api/v1/kpis/governorate/?governorate_id=${governorateId}`)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Governorate KPIs:", data.data.results);
      // Display KPIs for specific governorate
    }
  });
```

### 4. Combined Pagination and Filtering

```javascript
const governorateCode = "JO-AM";
fetch(
  `/api/v1/kpis/governorate/?code=${governorateCode}&limit=20&offset=0`
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Filtered KPIs:", data.data.results);
      console.log("Total matching:", data.data.count);
      // Display paginated and filtered results
    }
  });
```

### 5. Get All KPIs for Multiple Governorates

```javascript
// Get KPIs for Amman
const ammanKPIs = fetch("/api/v1/kpis/governorate/?code=JO-AM")
  .then((response) => response.json())
  .then((data) => data.data.results);

// Get KPIs for Irbid
const irbidKPIs = fetch("/api/v1/kpis/governorate/?code=JO-IR")
  .then((response) => response.json())
  .then((data) => data.data.results);

Promise.all([ammanKPIs, irbidKPIs]).then(([amman, irbid]) => {
  console.log("Amman KPIs:", amman);
  console.log("Irbid KPIs:", irbid);
  // Display KPIs for both governorates
});
```

### 6. Display KPIs by Governorate

```javascript
// Get all governorates first (from another API endpoint)
const governorates = ["JO-AM", "JO-IR", "JO-ZQ"]; // Amman, Irbid, Zarqa

// Fetch KPIs for each governorate
const kpiPromises = governorates.map((code) =>
  fetch(`/api/v1/kpis/governorate/?code=${code}`)
    .then((response) => response.json())
    .then((data) => ({
      code,
      kpis: data.data.results,
    }))
);

Promise.all(kpiPromises).then((results) => {
  results.forEach(({ code, kpis }) => {
    console.log(`KPIs for ${code}:`, kpis);
    // Display KPIs grouped by governorate
  });
});
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Governorate KPI IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. **No authentication required** - All endpoints are public and accessible without tokens
4. **Cached Values**: The endpoint uses cached DB values (`cached_value`) for fast response. Values are automatically fetched from Superset when KPIs are created or updated.
5. **Filtering**:
   - Filter by governorate using either `governorate_id` (ULID) or `code` (string code like "JO-AM")
   - Both filters use exact match
   - If no filters are provided, returns all non-archived Governorate KPIs
6. **Pagination**:
   - Uses limit/offset pagination
   - Default limit is 20
   - Default offset is 0
   - Invalid values default to their defaults rather than causing errors
7. **Ordering**: Results are ordered by `created_at` in descending order (newest first)
8. **Archived KPIs**: Only non-archived Governorate KPIs are returned
9. **Workflow**: Governorate KPIs are not required to go through workflow, so all non-archived KPIs are available publicly
10. **Maximum KPIs per Governorate**: Each governorate can have a maximum of 5 Governorate KPIs (enforced during creation/update, not visible in public API)
11. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
12. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
13. **Security**: Public endpoints do not expose sensitive information like admin-only fields or workflow status
