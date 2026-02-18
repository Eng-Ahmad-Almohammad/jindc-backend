# Governorate API Documentation

This document describes all governorate-related endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/content/` (exact base path may vary based on your Django URL configuration).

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

This API uses **JWT (JSON Web Tokens)** for authentication. Endpoint requirements vary:

- **List and Retrieve**: Public access (no authentication required)
- **Update (PUT/PATCH)**: Requires authentication with `EMPLOYEE` access context
  - **Access Token**: Short-lived token (1 hour) used for API requests
  - **Access Context**: Must be `EMPLOYEE` context
  - **Permission**: `config.populationglobalvariables.write_populationglobalvariables` with `EMPLOYEE` access context

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Governorate Endpoints

---

### 1. List Governorates

**GET** `/governorate/`

**Authentication:** Not required (public endpoint)

**Query Parameters:**

- `code` (optional, string)
  - Filter by governorate code (exact match)
  - Example: `code=JO-AM` for Amman

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "id": "01JDQKGOV000000000001",
      "name_en": "Amman",
      "name_ar": "عمان",
      "description_en": "",
      "description_ar": "",
      "code": "JO-AM",
      "area": 7579.0,
      "number_of_population_in_end_of_year": 4500000,
      "growth_rate_of_population": 0.025,
      "region": {
        "id": "01JDQKREGION0000000002",
        "name_en": "Middle",
        "name_ar": "الوسط",
        "description_en": "Central region of the kingdom",
        "description_ar": "المنطقة الوسطى من المملكة",
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      },
      "districts": [],
      "nearest_governorates": [
        {
          "id": "01JDQKGOV000000000003",
          "name_en": "Zarqa",
          "name_ar": "الزرقاء",
          "code": "JO-AZ"
        }
      ],
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    }
  ]
}
```

**Field Descriptions:**

- `id`: String (ULID format, read-only, auto-generated) - Unique identifier for the governorate
- `name_en`: String (read-only) - English name
- `name_ar`: String (read-only) - Arabic name
- `description_en`: String (read-only, can be null/empty) - English description
- `description_ar`: String (read-only, can be null/empty) - Arabic description
- `code`: String (read-only) - Governorate code (e.g., "JO-AM", "JO-IR")
- `area`: Float (read-only) - Area in square kilometers
- `number_of_population_in_end_of_year`: Integer (read-only) - Number of population at the end of the year
- `growth_rate_of_population`: Float (read-only) - Growth rate of population as a decimal (e.g., 0.025 = 2.5%)
- `region`: Object (read-only) - Region information
  - `id`: String - Region ID
  - `name_en`: String - Region English name
  - `name_ar`: String - Region Arabic name
  - `description_en`: String - Region English description
  - `description_ar`: String - Region Arabic description
  - `created_at`: ISO 8601 datetime
  - `updated_at`: ISO 8601 datetime
- `districts`: Array (read-only) - List of all districts in this governorate
  - `id`: String - District ID (ULID)
  - `name_en`: String - District English name
  - `name_ar`: String - District Arabic name
  - `description_en`: String - District English description
  - `description_ar`: String - District Arabic description
  - `governorate`: String - Governorate ID (reference)
  - `created_at`: ISO 8601 datetime
  - `updated_at`: ISO 8601 datetime
- `nearest_governorates`: Array (read-only) - List of nearest governorates
  - `id`: String - Nearest governorate ID (ULID)
  - `name_en`: String - Nearest governorate English name
  - `name_ar`: String - Nearest governorate Arabic name
  - `code`: String - Nearest governorate code
- `created_at`: ISO 8601 datetime (read-only) - Record creation timestamp
- `updated_at`: ISO 8601 datetime (read-only) - Last update timestamp

**Error Responses:**

- **401 Unauthorized** – Not expected (endpoint uses `AllowAny` by default)

---

### 2. Retrieve Governorate

**GET** `/governorate/{id}/`

**Authentication:** Not required (public endpoint)

**Path Parameters:**

- `id` (String, required)
  - Governorate ID (ULID format)
  - Must be a valid governorate ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKGOV000000000001",
    "name_en": "Amman",
    "name_ar": "عمان",
    "description_en": "",
    "description_ar": "",
    "code": "JO-AM",
    "area": 7579.0,
    "number_of_population_in_end_of_year": 4500000,
    "growth_rate_of_population": 0.025,
    "region": {
      "id": "01JDQKREGION0000000002",
      "name_en": "Middle",
      "name_ar": "الوسط",
      "description_en": "Central region of the kingdom",
      "description_ar": "المنطقة الوسطى من المملكة",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    "districts": [
      {
        "id": "01JDQKDIST000003",
        "name_en": "Jizeh",
        "name_ar": "الجيزة",
        "description_en": "",
        "description_ar": "",
        "governorate": "01JDQKGOV000000000001",
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      }
    ],
    "nearest_governorates": [
      {
        "id": "01JDQKGOV000000000003",
        "name_en": "Zarqa",
        "name_ar": "الزرقاء",
        "code": "JO-AZ"
      }
    ],
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Responses:**

#### 404 Not Found - Governorate does not exist:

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

### 3. Create Governorate

**POST** `/governorate/`

**Note:** Create operation is **NOT ALLOWED**. This endpoint will return a 405 Method Not Allowed error.

**Error Responses:**

#### 405 Method Not Allowed:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "method_not_allowed",
        "detail": "Create operation is not allowed for governorates."
      }
    ]
  }
}
```

---

### 4. Update Governorate (Full)

**PUT** `/governorate/{id}/` (Full Update)

**Authentication:** Required (EMPLOYEE context)

**Permission:** `config.populationglobalvariables.write_populationglobalvariables` with `EMPLOYEE` access context

Update a specific governorate. PUT requires all fields.

**Path Parameters:**

- `id` (String, required)
  - Governorate ID (ULID format)
  - Must be a valid governorate ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Request Body:**

#### PUT (Full Update) - All fields required:

```json
{
  "number_of_population_in_end_of_year": 4600000,
  "growth_rate_of_population": 0.027
}
```

**Validation Rules:**

#### Required Fields:

- `number_of_population_in_end_of_year` (Integer)
  - Required for PUT
  - Must be a valid integer
  - Cannot be null
  - Must be a non-negative number (0 or greater)
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Invalid value."
    - `invalid`: "Population count must be a non-negative number."

- `growth_rate_of_population` (Float)
  - Required for PUT
  - Must be a valid floating-point number
  - Cannot be null
  - Must be between -1 and 1 (inclusive)
  - Represents a decimal rate (e.g., 0.025 = 2.5%, -0.01 = -1%)
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Invalid value."
    - `invalid_percentage`: "Growth rate must be between -1 and 1."

#### Optional Fields:

None - all fields in the update serializer are required for PUT.

#### Read-Only Fields (Cannot be updated):

- `id` - Governorate identifier
- `name_en` - English name (read-only)
- `name_ar` - Arabic name (read-only)
- `description_en` - English description (read-only)
- `description_ar` - Arabic description (read-only)
- `code` - Governorate code (read-only)
- `area` - Area in square kilometers (read-only)
- `region` - Region information (read-only)
- `districts` - List of districts (read-only)
- `nearest_governorates` - List of nearest governorates (read-only)
- `created_at` - Creation timestamp (read-only)
- `updated_at` - Last update timestamp (automatically updated, read-only)

#### Business Rules:

1. **Full Update (PUT)**:
   - All fields must be provided
   - Missing fields will cause validation errors

2. **Population Data Only**:
   - Only `number_of_population_in_end_of_year` and `growth_rate_of_population` can be updated
   - All other fields are read-only and cannot be modified

3. **Growth Rate Validation**:
   - Growth rate must be between -1 and 1 (inclusive)
   - Represents a decimal rate (e.g., 0.025 = 2.5%, -0.01 = -1%)

4. **Population Count Validation**:
   - Population count must be a non-negative integer (0 or greater)

**Response (200 OK):** Same format as Retrieve

**Error Responses:**

#### 400 Bad Request - Validation Error:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "number_of_population_in_end_of_year",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "growth_rate_of_population",
        "code": "invalid_percentage",
        "detail": "Growth rate must be between -1 and 1."
      }
    ]
  }
}
```

#### 404 Not Found - Governorate does not exist:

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

### 5. Partial Update Governorate

**PATCH** `/governorate/{id}/` (Partial Update)

**Authentication:** Required (EMPLOYEE context)

**Permission:** `config.populationglobalvariables.write_populationglobalvariables` with `EMPLOYEE` access context

Update a specific governorate. PATCH allows partial updates.

**Path Parameters:**

- `id` (String, required)
  - Governorate ID (ULID format)
  - Must be a valid governorate ID that exists in the system
  - Error codes:
    - `not_found`: "Not found." (404)

**Request Body:** Only include fields to update

#### PATCH (Partial Update) - Only include fields to update:

```json
{
  "growth_rate_of_population": 0.027
}
```

**Validation Rules:**

- Same as Update (PUT) for any provided fields
- Only provided fields are validated
- Missing required fields are allowed (uses existing values)

#### Business Rules:

1. **Partial Update (PATCH)**:
   - Only provided fields are updated
   - Omitted fields remain unchanged

2. **Field Validation**:
   - Same validation rules apply as PUT for any provided fields

**Response (200 OK):** Same format as Retrieve

**Error Responses:**

#### 400 Bad Request - Validation Error (same as Update)

#### 404 Not Found - Governorate does not exist (same as Update)

#### 401 Unauthorized - Missing or invalid authentication (same as Update)

#### 403 Forbidden - Missing permission (same as Update)

---

### 6. Delete Governorate

**DELETE** `/governorate/{id}/`

**Note:** Delete operation is **NOT ALLOWED**. This endpoint will return a 405 Method Not Allowed error.

**Path Parameters:**

- `id` (String, required)
  - Governorate ID (ULID format, ignored)

**Error Responses:**

#### 405 Method Not Allowed:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "method_not_allowed",
        "detail": "Delete operation is not allowed for governorates."
      }
    ]
  }
}
```

---

## Filtering

### Filter by Code

Filter governorates by their code using the `code` query parameter.

**Query Parameter:**

- `code` (string, exact match): Filter by governorate code

**Examples:**

1. Get Amman governorate:

   ```
   GET /api/v1/content/governorate/?code=JO-AM
   ```

2. Get Irbid governorate:

   ```
   GET /api/v1/content/governorate/?code=JO-IR
   ```

**Supported Governorate Codes:**

- `JO-AM` - Amman
- `JO-IR` - Irbid
- `JO-AZ` - Zarqa
- `JO-MA` - Mafraq
- `JO-AJ` - Ajloun
- `JO-JA` - Jerash
- `JO-MD` - Madaba
- `JO-BA` - Balqa
- `JO-KA` - Karak
- `JO-AT` - Tafilah
- `JO-MN` - Ma'an
- `JO-AQ` - Aqaba

**Response Format:**

When filtering by code, the response follows the same format as the list endpoint, wrapped in the standard response format. If a governorate with the specified code is found, it will be returned in the array. If not found, an empty array is returned.

---

## Permissions

### Permission Requirements

The following permission is defined for Governorate operations:

1. **Update Permission**: `config.populationglobalvariables.write_populationglobalvariables`

   - Required for: Updating existing Governorate records (both PUT and PATCH)
   - Access Context: `EMPLOYEE` only
   - Description: Permission to update governorate population data (shared with population global variables)

### Permission Status

- **List and Retrieve**: Public access (no authentication required) - uses `AllowAny` permission
- **Update (PUT/PATCH)**: Requires `config.populationglobalvariables.write_populationglobalvariables` permission with `EMPLOYEE` access context
- **Create**: Not allowed (endpoint disabled)
- **Delete**: Not allowed (endpoint disabled)

### System Admin Role

Users with the "admin" role automatically bypass all permission checks and have access to all operations (similar to superuser behavior).

---

## Frontend Validation Implementation Guide

### Governorate Update Validation Checklist

Before sending a PUT/PATCH request to `/governorate/{id}/`:

- [ ] **Authentication:**

  - [ ] Access token is available
  - [ ] Token is not expired
  - [ ] Authorization header is set: `Authorization: Bearer <token>`
  - [ ] User has EMPLOYEE access context

- [ ] **number_of_population_in_end_of_year validation:**

  - [ ] Field is present and not null (for PUT requests)
  - [ ] Field is a valid integer
  - [ ] Field is a non-negative number (0 or greater)
  - [ ] Field is a number (not string)

- [ ] **growth_rate_of_population validation:**

  - [ ] Field is present and not null (for PUT requests)
  - [ ] Field is a valid floating-point number
  - [ ] Field is between -1 and 1 (inclusive)
  - [ ] Field is a number (not string)

- [ ] **Read-only fields validation:**
  - [ ] `id` MUST NOT be included in request
  - [ ] `name_en` MUST NOT be included in request
  - [ ] `name_ar` MUST NOT be included in request
  - [ ] `description_en` MUST NOT be included in request
  - [ ] `description_ar` MUST NOT be included in request
  - [ ] `code` MUST NOT be included in request
  - [ ] `area` MUST NOT be included in request
  - [ ] `region` MUST NOT be included in request
  - [ ] `districts` MUST NOT be included in request
  - [ ] `nearest_governorates` MUST NOT be included in request
  - [ ] `created_at` MUST NOT be included in request
  - [ ] `updated_at` MUST NOT be included in request

---

## Common Error Response Format

All validation errors follow the DRF Standardized Errors format wrapped by middleware:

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

For multiple field errors:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "number_of_population_in_end_of_year",
        "code": "required",
        "detail": "This field is required."
      },
      {
        "attr": "growth_rate_of_population",
        "code": "invalid_percentage",
        "detail": "Growth rate must be between -1 and 1."
      }
    ]
  }
}
```

### Common Error Codes

#### Validation Errors:

- `required`: "This field is required."
- `invalid`: "Invalid value."
- `invalid_percentage`: "Growth rate must be between -1 and 1."
- `invalid`: "Population count must be a non-negative number."

#### Authentication/Authorization Errors:

- `not_authenticated`: "Authentication credentials were not provided."
- `permission_denied`: "You do not have permission to perform this action."
- `not_found`: "Not found."
- `method_not_allowed`: "Create/Delete operation is not allowed for governorates."

---

## Security Considerations

1. **Authentication:**

   - Update operations require JWT authentication
   - Access tokens must be included in the `Authorization` header
   - Tokens expire after 1 hour - implement automatic refresh

2. **Permissions:**

   - Update operations require the `config.populationglobalvariables.write_populationglobalvariables` permission with EMPLOYEE access context
   - System admin role bypasses all permission checks

3. **Data Validation:**

   - All numeric fields are validated on the backend
   - Growth rate must be between -1 and 1
   - Population count must be non-negative
   - Only population-related fields can be updated (all other fields are read-only)

4. **Public Access:**
   - List and retrieve endpoints are publicly accessible
   - No authentication required for read operations

5. **Immutable Operations:**
   - Create and delete operations are disabled
   - Only update of population fields is allowed

---

## Example Use Cases

### 1. List Governorates

```javascript
fetch("/api/v1/content/governorate/", {
  headers: {
    "Content-Type": "application/json",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Governorates:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Retrieve a Governorate

```javascript
const governorateId = "01JDQKGOV000000000001";
fetch(`/api/v1/content/governorate/${governorateId}/`, {
  headers: {
    "Content-Type": "application/json",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Governorate:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Update a Governorate (Full Update - PUT)

```javascript
const governorateId = "01JDQKGOV000000000001";
const updateData = {
  number_of_population_in_end_of_year: 4600000,
  growth_rate_of_population: 0.027,
};

fetch(`/api/v1/content/governorate/${governorateId}/`, {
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
      console.log("Governorate updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Partial Update a Governorate (PATCH)

```javascript
const governorateId = "01JDQKGOV000000000001";
const partialUpdate = {
  growth_rate_of_population: 0.027,
};

fetch(`/api/v1/content/governorate/${governorateId}/`, {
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
      console.log("Governorate partially updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Filter Governorates by Code

```javascript
fetch("/api/v1/content/governorate/?code=JO-AM", {
  headers: {
    "Content-Type": "application/json",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Amman Governorate:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Governorate IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. The `code` field is case-sensitive
4. When filtering by `code`, the match is exact (not case-insensitive)
5. List endpoint returns all related data (districts, nearest governorates, region)
6. Detail endpoint returns the same data as list endpoint (same serializer)
7. **PUT vs PATCH**:
   - PUT requires all fields (full update)
   - PATCH allows partial updates (only provided fields are updated)
8. **Read-only fields**: `id`, `name_en`, `name_ar`, `description_en`, `description_ar`, `code`, `area`, `region`, `districts`, `nearest_governorates`, `created_at`, `updated_at` cannot be updated via this endpoint
9. **Update limitations**: Only `number_of_population_in_end_of_year` and `growth_rate_of_population` fields can be updated. All other fields are read-only.
10. `growth_rate_of_population` must be between -1 and 1 (inclusive) and represents a decimal rate (e.g., 0.025 = 2.5%, -0.01 = -1%)
11. All numeric fields must be numbers, not strings
12. All population count fields must be non-negative integers
13. **Public access**: List and retrieve endpoints are publicly accessible (no authentication required)
14. **Immutable operations**: Create and delete operations are not allowed - these endpoints return 405 Method Not Allowed
15. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
16. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
17. **Permissions**: Update operations require `config.populationglobalvariables.write_populationglobalvariables` permission with `EMPLOYEE` access context
18. **System admin role**: Users with the "admin" role automatically bypass all permission checks and have access to all operations
