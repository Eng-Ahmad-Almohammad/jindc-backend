# Population Global Variables API Documentation

This document describes the Population Global Variables API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/config/` (exact base path may vary based on your Django URL configuration).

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

**Mixed Access:**
- **GET** `/population-global-variables/` - Public access (no authentication required)
- **POST** `/population-global-variables/admin/` - Requires authentication with JWT token and `EMPLOYEE` access context

**Permission Required:**
- Admin create/update endpoint requires `config.populationglobalvariables.write_populationglobalvariables` permission with `EMPLOYEE` access context

---

## Population Global Variables Endpoints (Singleton)

This is a **singleton** resource: only one record exists (or none).

### 1. List Population Global Variables

**GET** `/population-global-variables/`

**Authentication:** Not required (public endpoint)

Retrieve the Population Global Variables information. Since this is a singleton model, it returns either the single record or an empty list if no record exists.

**Response (200 OK) - Record exists:**

```json
{
  "success": true,
  "data": [
    {
      "id": "01KATFPEBC7YC1WYJK2RN07W24",
      "growth_rate_of_jordanian_population": 0.025,
      "number_of_jordanian_population_in_end_of_year": 11000000,
      "male_population_percentage": 0.512,
      "female_population_percentage": 0.488,
      "growth_rate_of_non_jordanian_population": 0.032,
      "number_of_non_jordanian_population_in_end_of_year": 1500000,
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    }
  ]
}
```

**Response (200 OK) - No record exists:**

```json
{
  "success": true,
  "data": []
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the record
- `growth_rate_of_jordanian_population`: Float - Growth rate value (number)
- `number_of_jordanian_population_in_end_of_year`: Integer - Population number (integer)
- `male_population_percentage`: Float - Decimal percentage (0.0 to 1.0)
- `female_population_percentage`: Float - Decimal percentage (0.0 to 1.0)
- `growth_rate_of_non_jordanian_population`: Float - Growth rate value (number)
- `number_of_non_jordanian_population_in_end_of_year`: Integer - Population number (integer)
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

---

### 2. Create or Update Population Global Variables (Upsert)

**POST** `/population-global-variables/admin/`

**Authentication:** Required (JWT token)

**Permission:** `config.populationglobalvariables.write_populationglobalvariables` with `EMPLOYEE` access context

Create or update the Population Global Variables singleton record:
- If no record exists, a new one will be created (returns 201 Created)
- If a record already exists, it will be updated (returns 200 OK)

**Request Body (Create):**

When creating the singleton for the first time, all fields are required:

```json
{
  "growth_rate_of_jordanian_population": 0.025,
  "number_of_jordanian_population_in_end_of_year": 11000000,
  "male_population_percentage": 0.512,
  "female_population_percentage": 0.488,
  "growth_rate_of_non_jordanian_population": 0.032,
  "number_of_non_jordanian_population_in_end_of_year": 1500000
}
```

**Request Body (Update / Partial Update):**

If a record already exists, the endpoint supports partial updates (you can send only the fields you want to change):

```json
{
  "male_population_percentage": 0.51,
  "female_population_percentage": 0.49
}
```

#### Validation Rules

**Required Fields (create only):**
- All fields in the schema are required when no record exists yet.

**Type validation:**
- Float fields must be valid numbers.
- Integer fields must be valid integers.

**Percentage validation:**
- `male_population_percentage` must be between 0 and 1 (inclusive)
- `female_population_percentage` must be between 0 and 1 (inclusive)
- `male_population_percentage + female_population_percentage` must sum to `1.0` (tolerance applied)

#### Read-Only Fields (Cannot be set in request)
- `id`
- `created_at`
- `updated_at`

**Response (201 Created) - New record created:**

```json
{
  "success": true,
  "data": {
    "id": "01KATFPEBC7YC1WYJK2RN07W24",
    "growth_rate_of_jordanian_population": 0.025,
    "number_of_jordanian_population_in_end_of_year": 11000000,
    "male_population_percentage": 0.512,
    "female_population_percentage": 0.488,
    "growth_rate_of_non_jordanian_population": 0.032,
    "number_of_non_jordanian_population_in_end_of_year": 1500000,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Response (200 OK) - Existing record updated:**

```json
{
  "success": true,
  "data": {
    "id": "01KATFPEBC7YC1WYJK2RN07W24",
    "growth_rate_of_jordanian_population": 0.025,
    "number_of_jordanian_population_in_end_of_year": 11000000,
    "male_population_percentage": 0.51,
    "female_population_percentage": 0.49,
    "growth_rate_of_non_jordanian_population": 0.032,
    "number_of_non_jordanian_population_in_end_of_year": 1500000,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

**Error Responses:**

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

#### 403 Forbidden - Missing permission / wrong access context:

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

#### 400 Bad Request - Validation Error (example):

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "male_population_percentage",
        "code": "invalid_percentage",
        "detail": "Male population percentage must be between 0 and 1."
      }
    ]
  }
}
```

---

## Example Use Cases

### 1. Retrieve Population Global Variables

```javascript
fetch("/api/v1/config/population-global-variables/")
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      if (data.data.length > 0) {
        console.log("Population Global Variables:", data.data[0]);
      } else {
        console.log("No population global variables configured");
      }
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Create Population Global Variables (First Time)

```javascript
const payload = {
  growth_rate_of_jordanian_population: 0.025,
  number_of_jordanian_population_in_end_of_year: 11000000,
  male_population_percentage: 0.512,
  female_population_percentage: 0.488,
  growth_rate_of_non_jordanian_population: 0.032,
  number_of_non_jordanian_population_in_end_of_year: 1500000,
};

const token = "your-jwt-token";

fetch("/api/v1/config/population-global-variables/admin/", {
  method: "POST",
  headers: {
    "Authorization": `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(payload),
});
```

### 3. Update Population Global Variables (Partial)

```javascript
const updatePayload = {
  male_population_percentage: 0.51,
  female_population_percentage: 0.49,
};

const token = "your-jwt-token";

fetch("/api/v1/config/population-global-variables/admin/", {
  method: "POST",
  headers: {
    "Authorization": `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(updatePayload),
});
```

---

## Notes

1. **Singleton Model**: This is a singleton model; the POST admin endpoint automatically handles both create and update operations (upsert).
2. **Authentication**:
   - GET endpoint is public and does not require authentication
   - POST endpoint requires authentication with JWT token and `EMPLOYEE` access context
   - POST endpoint requires `config.populationglobalvariables.write_populationglobalvariables` permission
3. **List Endpoint**: The GET endpoint returns an array. If a record exists, it contains one element; otherwise it returns an empty array.

