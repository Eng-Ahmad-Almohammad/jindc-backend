# Population Global Variables API Documentation

This document describes all PopulationGlobalVariables-related endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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

## Population Global Variables Endpoints

**Important Note:** This is a singleton resource. Only one PopulationGlobalVariables record can exist in the system. The `id` parameter in URLs is ignored for retrieve, update, and delete operations - they always operate on the single existing record.

---

### 1. List Population Global Variables

**GET** `/population-global-variables/`

**Authentication:** Not required (public endpoint)

**Query Parameters:** None

**Response (200 OK):**

If a record exists:

```json
{
  "success": true,
  "data": [
    {
      "id": "01KATFPEBC7YC1WYJK2RN07W24",
      "growth_rate_of_jordanian_population": 2.5,
      "number_of_jordanian_population_in_end_of_year": 11000000,
      "male_population_percentage": 0.512,
      "female_population_percentage": 0.488,
      "growth_rate_of_non_jordanian_population": 3.2,
      "number_of_non_jordanian_population_in_end_of_year": 1500000,
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    }
  ]
}
```

If no record exists:

```json
{
  "success": true,
  "data": []
}
```

**Field Descriptions:**

- `id`: String (ULID format, read-only, auto-generated) - Unique identifier for the record
- `growth_rate_of_jordanian_population`: Float (required) - Growth rate of Jordanian population as a percentage
- `number_of_jordanian_population_in_end_of_year`: Integer (required) - Total Jordanian population at end of year
- `male_population_percentage`: Float (required) - Male population percentage as a decimal (0.0 to 1.0)
- `female_population_percentage`: Float (required) - Female population percentage as a decimal (0.0 to 1.0)
- `growth_rate_of_non_jordanian_population`: Float (required) - Growth rate of non-Jordanian population as a percentage
- `number_of_non_jordanian_population_in_end_of_year`: Integer (required) - Total non-Jordanian population at end of year
- `created_at`: ISO 8601 datetime (read-only) - Record creation timestamp
- `updated_at`: ISO 8601 datetime (read-only) - Last update timestamp

**Error Responses:**

- **401 Unauthorized** – Not expected (endpoint uses `AllowAny` by default).

---

### 2. Retrieve Population Global Variables

**GET** `/population-global-variables/{id}/`

**Authentication:** Not required (public endpoint)

**Path Parameters:**

- `id`: String (ULID format) - **Note:** This parameter is ignored. The endpoint always returns the single existing record regardless of the ID provided.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01KATFPEBC7YC1WYJK2RN07W24",
    "growth_rate_of_jordanian_population": 2.5,
    "number_of_jordanian_population_in_end_of_year": 11000000,
    "male_population_percentage": 0.512,
    "female_population_percentage": 0.488,
    "growth_rate_of_non_jordanian_population": 3.2,
    "number_of_non_jordanian_population_in_end_of_year": 1500000,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Responses:**

- **404 Not Found** - Record does not exist:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": null,
          "code": "not_found",
          "detail": "PopulationGlobalVariables record not found."
        }
      ]
    }
  }
  ```

---

### 3. Create Population Global Variables

**POST** `/population-global-variables/`

**Authentication:** Required (JWT Token with EMPLOYEE context)

**Headers:**

```
Authorization: Bearer <access_token>
```

**Note:** Permission checks are currently commented out but will require:

- Permission: `config.populationglobalvariables.create_populationglobalvariables`
- Access Context: `EMPLOYEE`

**Request Body:**

```json
{
  "growth_rate_of_jordanian_population": 2.5,
  "number_of_jordanian_population_in_end_of_year": 11000000,
  "male_population_percentage": 0.512,
  "female_population_percentage": 0.488,
  "growth_rate_of_non_jordanian_population": 3.2,
  "number_of_non_jordanian_population_in_end_of_year": 1500000
}
```

**Validation Rules:**

#### Required Fields:

- `growth_rate_of_jordanian_population` (Float)

  - Must be provided
  - Must be a valid floating-point number
  - Cannot be null
  - Must be between 0 and 1 (inclusive)
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Invalid value."
    - `invalid_percentage`: "Growth rate of jordanian population must be between 0 and 1."

- `number_of_jordanian_population_in_end_of_year` (Integer)

  - Must be provided
  - Must be a valid integer
  - Cannot be null
  - Must be a non-negative number (0 or greater)
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Invalid value."

- `male_population_percentage` (Float)

  - Must be provided
  - Must be a valid floating-point number
  - Cannot be null
  - Must be between 0 and 1 (inclusive)
  - Represents a decimal percentage (e.g., 0.512 = 51.2%)
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Invalid value."
    - `invalid_percentage`: "Male population percentage must be between 0 and 1."

- `female_population_percentage` (Float)

  - Must be provided
  - Must be a valid floating-point number
  - Cannot be null
  - Must be between 0 and 1 (inclusive)
  - Represents a decimal percentage (e.g., 0.488 = 48.8%)
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Invalid value."
    - `invalid_percentage`: "Female population percentage must be between 0 and 1."

- `growth_rate_of_non_jordanian_population` (Float)

  - Must be provided
  - Must be a valid floating-point number
  - Cannot be null
  - Must be between 0 and 1 (inclusive)
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Invalid value."
    - `invalid_percentage`: "Growth rate of non-jordanian population must be between 0 and 1."

- `number_of_non_jordanian_population_in_end_of_year` (Integer)

  - Must be provided
  - Must be a valid integer
  - Cannot be null
  - Must be a non-negative number (0 or greater)
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Invalid value."

#### Optional Fields:

None - all fields are required.

#### Forbidden Fields:

- `id`: MUST NOT be provided (read-only, auto-generated)
- `created_at`: MUST NOT be provided (read-only)
- `updated_at`: MUST NOT be provided (read-only)

#### Business Rules:

1. **Singleton Rule**: Only one PopulationGlobalVariables record can exist in the system. If a record already exists, creation will fail with error code `only_one_record_allowed`.

2. **Percentage Validation**:
   - `male_population_percentage` + `female_population_percentage` **MUST** equal exactly 1.0
   - Both percentages must be between 0 and 1 (inclusive)
   - If the sum does not equal 1.0, validation will fail with error messages on both fields

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01KATFPEBC7YC1WYJK2RN07W24",
    "growth_rate_of_jordanian_population": 2.5,
    "number_of_jordanian_population_in_end_of_year": 11000000,
    "male_population_percentage": 0.512,
    "female_population_percentage": 0.488,
    "growth_rate_of_non_jordanian_population": 3.2,
    "number_of_non_jordanian_population_in_end_of_year": 1500000,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Responses:**

- **400 Bad Request** - Validation errors:

  ```json
  {
    "success": false,
    "error": {
      "type": "validation_error",
      "errors": [
        {
          "attr": "growth_rate_of_jordanian_population",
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
          "attr": "male_population_percentage",
          "code": "invalid_percentage",
          "detail": "Male population percentage must be between 0 and 1."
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
          "attr": "male_population_percentage",
          "code": "invalid",
          "detail": "Male and female population percentages must sum to 1.0. Current sum: 1.2"
        },
        {
          "attr": "female_population_percentage",
          "code": "invalid",
          "detail": "Male and female population percentages must sum to 1.0. Current sum: 1.2"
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
          "attr": null,
          "code": "only_one_record_allowed",
          "detail": "Only one PopulationGlobalVariables record is allowed. Please update the existing record instead of creating a new one."
        }
      ]
    }
  }
  ```

- **401 Unauthorized** - Not authenticated:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": null,
          "code": "not_authenticated",
          "detail": "Authentication credentials were not provided."
        }
      ]
    }
  }
  ```

- **403 Forbidden** - Permission denied (when permissions are activated):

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

### 4. Update Population Global Variables (Full)

**PUT** `/population-global-variables/{id}/`

**Authentication:** Required (JWT Token with EMPLOYEE context)

**Headers:**

```
Authorization: Bearer <access_token>
```

**Note:** Permission checks are currently commented out but will require:

- Permission: `config.populationglobalvariables.update_populationglobalvariables`
- Access Context: `EMPLOYEE`

**Path Parameters:**

- `id`: String (ULID format) - **Note:** This parameter is ignored. The endpoint always updates the single existing record regardless of the ID provided.

**Request Body:** Same as Create, all fields required

**Validation Rules:** Same as Create

**Response (200 OK):** Same format as Retrieve

**Error Responses:**

- **400 Bad Request** - Validation errors (same as Create)
- **401 Unauthorized** - Not authenticated (same as Create)
- **403 Forbidden** - Permission denied (same as Create)
- **404 Not Found** - Record does not exist:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": null,
          "code": "not_found",
          "detail": "PopulationGlobalVariables record not found."
        }
      ]
    }
  }
  ```

---

### 5. Partial Update Population Global Variables

**PATCH** `/population-global-variables/{id}/`

**Authentication:** Required (JWT Token with EMPLOYEE context)

**Headers:**

```
Authorization: Bearer <access_token>
```

**Note:** Permission checks are currently commented out but will require:

- Permission: `config.populationglobalvariables.update_populationglobalvariables`
- Access Context: `EMPLOYEE`

**Path Parameters:**

- `id`: String (ULID format) - **Note:** This parameter is ignored. The endpoint always updates the single existing record regardless of the ID provided.

**Request Body:** Only include fields to update

```json
{
  "growth_rate_of_jordanian_population": 2.7
}
```

**Validation Rules:**

- Same as Create for any provided fields
- Only provided fields are validated
- Missing required fields are allowed (uses existing values)

**Response (200 OK):** Same format as Retrieve

**Error Responses:**

- **400 Bad Request** - Validation errors (same as Create)
- **401 Unauthorized** - Not authenticated (same as Create)
- **403 Forbidden** - Permission denied (same as Create)
- **404 Not Found** - Record does not exist (same as Update)

---

### 6. Delete Population Global Variables

**DELETE** `/population-global-variables/{id}/`

**Note:** Delete operation is **NOT ALLOWED**. This endpoint will return a 405 Method Not Allowed or 403 Forbidden error.

**Path Parameters:**

- `id`: String (ULID format) - **Note:** This parameter is ignored.

**Error Responses:**

- **403 Forbidden** or **405 Method Not Allowed**:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": null,
          "code": "method_not_allowed",
          "detail": "Delete operation is not allowed for PopulationGlobalVariables."
        }
      ]
    }
  }
  ```

---

## Permissions

### Permission Requirements

The following permissions are defined for Population Global Variables operations:

1. **Create Permission**: `config.populationglobalvariables.create_populationglobalvariables`

   - Required for: Creating new PopulationGlobalVariables records
   - Access Context: `EMPLOYEE` only
   - Description: Permission to create population global variables for the population clock feature

2. **Update Permission**: `config.populationglobalvariables.update_populationglobalvariables`
   - Required for: Updating existing PopulationGlobalVariables records (both PUT and PATCH)
   - Access Context: `EMPLOYEE` only
   - Description: Permission to update population global variables for the population clock feature

### Permission Status

**Note:** Permission checks are currently commented out in the ViewSet implementation. Once activated:

- **List and Retrieve**: Public access (no authentication required) - uses `AllowAny` permission
- **Create**: Requires `config.populationglobalvariables.create_populationglobalvariables` permission with `EMPLOYEE` access context
- **Update (PUT/PATCH)**: Requires `config.populationglobalvariables.update_populationglobalvariables` permission with `EMPLOYEE` access context
- **Delete**: Not allowed (endpoint disabled)

### System Admin Role

Users with the "admin" role automatically bypass all permission checks and have access to all operations (similar to superuser behavior).

---

## Frontend Validation Implementation Guide

### Population Global Variables Creation/Update Validation Checklist

Before sending a POST/PUT/PATCH request to `/population-global-variables/`:

- [ ] **Authentication:**

  - [ ] Access token is available
  - [ ] Token is not expired
  - [ ] Authorization header is set: `Authorization: Bearer <token>`
  - [ ] User has EMPLOYEE access context (when permissions are activated)

- [ ] **growth_rate_of_jordanian_population validation:**

  - [ ] Field is present and not null
  - [ ] Field is a valid floating-point number
  - [ ] Field is a number (not string)
  - [ ] Field is between 0 and 1 (inclusive)

- [ ] **number_of_jordanian_population_in_end_of_year validation:**

  - [ ] Field is present and not null
  - [ ] Field is a valid integer
  - [ ] Field is a non-negative number (0 or greater)
  - [ ] Field is a number (not string)

- [ ] **male_population_percentage validation:**

  - [ ] Field is present and not null
  - [ ] Field is a valid floating-point number
  - [ ] Field is between 0 and 1 (inclusive)
  - [ ] Field is a number (not string)

- [ ] **female_population_percentage validation:**

  - [ ] Field is present and not null
  - [ ] Field is a valid floating-point number
  - [ ] Field is between 0 and 1 (inclusive)
  - [ ] Field is a number (not string)

- [ ] **growth_rate_of_non_jordanian_population validation:**

  - [ ] Field is present and not null
  - [ ] Field is a valid floating-point number
  - [ ] Field is a number (not string)
  - [ ] Field is between 0 and 1 (inclusive)

- [ ] **number_of_non_jordanian_population_in_end_of_year validation:**

  - [ ] Field is present and not null
  - [ ] Field is a valid integer
  - [ ] Field is a non-negative number (0 or greater)
  - [ ] Field is a number (not string)

- [ ] **Singleton validation:**

  - [ ] Before creating, check if a record exists by calling GET `/population-global-variables/`
  - [ ] If a record exists, use PUT/PATCH to update instead of POST
  - [ ] If no record exists, use POST to create

- [ ] **Percentage sum validation (required):**

  - [ ] Verify that `male_population_percentage` + `female_population_percentage` equals exactly 1.0
  - [ ] Show an error if the sum does not equal 1.0

- [ ] **Read-only fields validation:**
  - [ ] `id` MUST NOT be included in request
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
        "attr": "growth_rate_of_jordanian_population",
        "code": "required",
        "detail": "This field is required."
      },
      {
        "attr": "male_population_percentage",
        "code": "invalid_percentage",
        "detail": "Male population percentage must be between 0 and 1."
      }
    ]
  }
}
```

For singleton validation errors:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": null,
        "code": "only_one_record_allowed",
        "detail": "Only one PopulationGlobalVariables record is allowed. Please update the existing record instead of creating a new one."
      }
    ]
  }
}
```

### Common Error Codes

#### Validation Errors:

- `required`: "This field is required."
- `invalid`: "Invalid value."
- `invalid_percentage`: "Value must be between 0 and 1."
- `only_one_record_allowed`: "Only one PopulationGlobalVariables record is allowed. Please update the existing record instead of creating a new one."

#### Authentication/Authorization Errors:

- `not_authenticated`: "Authentication credentials were not provided."
- `permission_denied`: "You do not have permission to perform this action."
- `not_found`: "PopulationGlobalVariables record not found."
- `method_not_allowed`: "Delete operation is not allowed for PopulationGlobalVariables."

---

## Security Considerations

1. **Authentication:**

   - Create and update operations require JWT authentication
   - Access tokens must be included in the `Authorization` header
   - Tokens expire after 1 hour - implement automatic refresh

2. **Permissions:**

   - Permission checks are currently commented out but will be enforced
   - Users must have the appropriate permission and EMPLOYEE access context
   - System admin role bypasses all permission checks

3. **Data Validation:**

   - All numeric fields are validated on the backend
   - Percentage fields must sum to exactly 1.0
   - Singleton pattern prevents multiple records

4. **Public Access:**
   - List and retrieve endpoints are publicly accessible
   - No authentication required for read operations

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Record IDs use ULID format (26 characters, alphanumeric)
3. This is a singleton resource - only one record can exist
4. The `id` parameter in URLs is ignored for retrieve, update, and delete operations
5. List endpoint returns an array with one item (if record exists) or empty array (if not)
6. **Percentage fields validation**:
   - `male_population_percentage` and `female_population_percentage` must be between 0 and 1 (inclusive)
   - They represent decimal percentages (e.g., 0.512 = 51.2%)
   - **The sum of both percentages MUST equal exactly 1.0** - this is enforced by the backend
   - `growth_rate_of_jordanian_population` and `growth_rate_of_non_jordanian_population` must also be between 0 and 1 (inclusive)
7. All numeric fields must be numbers, not strings
8. All population count fields (`number_of_*_population_in_end_of_year`) must be non-negative integers
9. The model distinguishes between Jordanian and non-Jordanian population statistics
10. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
11. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
12. Permission checks are currently commented out but documented for future activation
