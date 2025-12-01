# Population Global Variables API Documentation

This document describes all PopulationGlobalVariables-related endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/config/` (exact base path may vary based on your Django URL configuration).

---

## Population Global Variables Endpoints

**Important Note:** This is a singleton resource. Only one PopulationGlobalVariables record can exist in the system. The `id` parameter in URLs is ignored for retrieve, update, and delete operations - they always operate on the single existing record.

---

### 1. List Population Global Variables

**GET** `/population-global-variables/`

**Query Parameters:** None

**Response (200 OK):**

If a record exists:

```json
[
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
```

If no record exists:

```json
[]
```

**Field Descriptions:**

- `id`: String (ULID format, read-only, auto-generated)
- `growth_rate_of_jordanian_population`: Float (required) - Growth rate of Jordanian population as a percentage
- `number_of_jordanian_population_in_end_of_year`: Integer (required) - Total Jordanian population at end of year
- `male_population_percentage`: Float (required) - Male population percentage as a decimal (0.0 to 1.0)
- `female_population_percentage`: Float (required) - Female population percentage as a decimal (0.0 to 1.0)
- `growth_rate_of_non_jordanian_population`: Float (required) - Growth rate of non-Jordanian population as a percentage
- `number_of_non_jordanian_population_in_end_of_year`: Integer (required) - Total non-Jordanian population at end of year
- `created_at`: ISO 8601 datetime (read-only)
- `updated_at`: ISO 8601 datetime (read-only)

---

### 2. Create Population Global Variables

**POST** `/population-global-variables/`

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

- `number_of_jordanian_population_in_end_of_year` (Integer)

  - Must be provided
  - Must be a valid integer
  - Cannot be null
  - Must be a non-negative number (0 or greater)

- `male_population_percentage` (Float)

  - Must be provided
  - Must be a valid floating-point number
  - Cannot be null
  - Must be between 0 and 1 (inclusive)
  - Represents a decimal percentage (e.g., 0.512 = 51.2%)

- `female_population_percentage` (Float)

  - Must be provided
  - Must be a valid floating-point number
  - Cannot be null
  - Must be between 0 and 1 (inclusive)
  - Represents a decimal percentage (e.g., 0.488 = 48.8%)

- `growth_rate_of_non_jordanian_population` (Float)

  - Must be provided
  - Must be a valid floating-point number
  - Cannot be null

- `number_of_non_jordanian_population_in_end_of_year` (Integer)

  - Must be provided
  - Must be a valid integer
  - Cannot be null
  - Must be a non-negative number (0 or greater)

#### Optional Fields:

None - all fields are required.

#### Forbidden Fields:

- `id`: MUST NOT be provided (read-only, auto-generated)
- `created_at`: MUST NOT be provided (read-only)
- `updated_at`: MUST NOT be provided (read-only)

#### Business Rules:

1. **Singleton Rule**: Only one PopulationGlobalVariables record can exist in the system. If a record already exists, creation will fail with:

   ```json
   {
     "non_field_errors": [
       "Only one PopulationGlobalVariables record is allowed. Please update the existing record instead of creating a new one."
     ]
   }
   ```

2. **Percentage Validation**:
   - `male_population_percentage` + `female_population_percentage` **MUST** equal exactly 1.0
   - Both percentages must be between 0 and 1 (inclusive)
   - If the sum does not equal 1.0, validation will fail with:
     ```json
     {
       "male_population_percentage": [
         "Male and female population percentages must sum to 1.0. Current sum: {sum}"
       ],
       "female_population_percentage": [
         "Male and female population percentages must sum to 1.0. Current sum: {sum}"
       ]
     }
     ```

**Response (201 Created):**

```json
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
```

**Error Responses:**

- **400 Bad Request** - Validation errors:

  ```json
  {
    "growth_rate_of_jordanian_population": ["This field is required."]
  }
  ```

  ```json
  {
    "number_of_jordanian_population_in_end_of_year": ["This field is required."]
  }
  ```

  ```json
  {
    "male_population_percentage": [
      "Male population percentage must be between 0 and 1."
    ]
  }
  ```

  ```json
  {
    "female_population_percentage": [
      "Female population percentage must be between 0 and 1."
    ]
  }
  ```

  ```json
  {
    "male_population_percentage": [
      "Male and female population percentages must sum to 1.0. Current sum: 1.2"
    ],
    "female_population_percentage": [
      "Male and female population percentages must sum to 1.0. Current sum: 1.2"
    ]
  }
  ```

  ```json
  {
    "non_field_errors": [
      "Only one PopulationGlobalVariables record is allowed. Please update the existing record instead of creating a new one."
    ]
  }
  ```

---

### 3. Retrieve Population Global Variables

**GET** `/population-global-variables/{id}/`

**Path Parameters:**

- `id`: String (ULID format) - **Note:** This parameter is ignored. The endpoint always returns the single existing record regardless of the ID provided.

**Response (200 OK):**

```json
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
```

**Error Responses:**

- **404 Not Found** - Record does not exist:

  ```json
  {
    "detail": "PopulationGlobalVariables record not found."
  }
  ```

---

### 4. Update Population Global Variables (Full)

**PUT** `/population-global-variables/{id}/`

**Path Parameters:**

- `id`: String (ULID format) - **Note:** This parameter is ignored. The endpoint always updates the single existing record regardless of the ID provided.

**Request Body:** Same as Create, all fields required

**Validation Rules:** Same as Create

**Response (200 OK):** Same format as Retrieve

**Error Responses:**

- **400 Bad Request** - Validation errors (same as Create)
- **404 Not Found** - Record does not exist:

  ```json
  {
    "detail": "PopulationGlobalVariables record not found."
  }
  ```

---

### 5. Partial Update Population Global Variables

**PATCH** `/population-global-variables/{id}/`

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

- **400 Bad Request** - Validation errors
- **404 Not Found** - Record does not exist

---

### 6. Delete Population Global Variables

**DELETE** `/population-global-variables/{id}/`

**Path Parameters:**

- `id`: String (ULID format) - **Note:** This parameter is ignored. The endpoint always deletes the single existing record regardless of the ID provided.

**Response (204 No Content)** - Empty body

**Error Responses:**

- **404 Not Found** - Record does not exist:

  ```json
  {
    "detail": "PopulationGlobalVariables record not found."
  }
  ```

---

## Frontend Validation Implementation Guide

### Population Global Variables Creation/Update Validation Checklist

Before sending a POST/PUT/PATCH request to `/population-global-variables/`:

- [ ] **growth_rate_of_jordanian_population validation:**

  - [ ] Field is present and not null
  - [ ] Field is a valid floating-point number
  - [ ] Field is a number (not string)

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

### Example Frontend Validation Code Structure

```javascript
// Population Global Variables validation function
function validatePopulationGlobalVariables(data, isUpdate = false) {
  const errors = {};

  // growth_rate_of_jordanian_population validation
  if (
    data.growth_rate_of_jordanian_population === undefined ||
    data.growth_rate_of_jordanian_population === null
  ) {
    errors.growth_rate_of_jordanian_population = ["This field is required."];
  } else if (typeof data.growth_rate_of_jordanian_population !== "number") {
    errors.growth_rate_of_jordanian_population = [
      "This field must be a number.",
    ];
  }

  // number_of_jordanian_population_in_end_of_year validation
  if (
    data.number_of_jordanian_population_in_end_of_year === undefined ||
    data.number_of_jordanian_population_in_end_of_year === null
  ) {
    errors.number_of_jordanian_population_in_end_of_year = [
      "This field is required.",
    ];
  } else if (
    !Number.isInteger(data.number_of_jordanian_population_in_end_of_year)
  ) {
    errors.number_of_jordanian_population_in_end_of_year = [
      "This field must be an integer.",
    ];
  } else if (data.number_of_jordanian_population_in_end_of_year < 0) {
    errors.number_of_jordanian_population_in_end_of_year = [
      "This field must be a non-negative number.",
    ];
  }

  // male_population_percentage validation
  if (
    data.male_population_percentage === undefined ||
    data.male_population_percentage === null
  ) {
    errors.male_population_percentage = ["This field is required."];
  } else if (typeof data.male_population_percentage !== "number") {
    errors.male_population_percentage = ["This field must be a number."];
  } else if (
    data.male_population_percentage < 0 ||
    data.male_population_percentage > 1
  ) {
    errors.male_population_percentage = [
      "Male population percentage must be between 0 and 1.",
    ];
  }

  // female_population_percentage validation
  if (
    data.female_population_percentage === undefined ||
    data.female_population_percentage === null
  ) {
    errors.female_population_percentage = ["This field is required."];
  } else if (typeof data.female_population_percentage !== "number") {
    errors.female_population_percentage = ["This field must be a number."];
  } else if (
    data.female_population_percentage < 0 ||
    data.female_population_percentage > 1
  ) {
    errors.female_population_percentage = [
      "Female population percentage must be between 0 and 1.",
    ];
  }

  // growth_rate_of_non_jordanian_population validation
  if (
    data.growth_rate_of_non_jordanian_population === undefined ||
    data.growth_rate_of_non_jordanian_population === null
  ) {
    errors.growth_rate_of_non_jordanian_population = [
      "This field is required.",
    ];
  } else if (typeof data.growth_rate_of_non_jordanian_population !== "number") {
    errors.growth_rate_of_non_jordanian_population = [
      "This field must be a number.",
    ];
  }

  // number_of_non_jordanian_population_in_end_of_year validation
  if (
    data.number_of_non_jordanian_population_in_end_of_year === undefined ||
    data.number_of_non_jordanian_population_in_end_of_year === null
  ) {
    errors.number_of_non_jordanian_population_in_end_of_year = [
      "This field is required.",
    ];
  } else if (
    !Number.isInteger(data.number_of_non_jordanian_population_in_end_of_year)
  ) {
    errors.number_of_non_jordanian_population_in_end_of_year = [
      "This field must be an integer.",
    ];
  } else if (data.number_of_non_jordanian_population_in_end_of_year < 0) {
    errors.number_of_non_jordanian_population_in_end_of_year = [
      "This field must be a non-negative number.",
    ];
  }

  // Percentage sum validation (required)
  if (
    data.male_population_percentage !== undefined &&
    data.female_population_percentage !== undefined &&
    Math.abs(
      data.male_population_percentage + data.female_population_percentage - 1.0
    ) > 0.0001
  ) {
    const sum =
      data.male_population_percentage + data.female_population_percentage;
    errors.male_population_percentage = [
      `Male and female population percentages must sum to 1.0. Current sum: ${sum}`,
    ];
    errors.female_population_percentage = [
      `Male and female population percentages must sum to 1.0. Current sum: ${sum}`,
    ];
  }

  // Ensure read-only fields are not included
  const readOnlyFields = ["id", "created_at", "updated_at"];
  readOnlyFields.forEach((field) => {
    if (field in data) {
      errors[field] = [`${field} is read-only and must not be included`];
    }
  });

  return errors;
}

// Check if record exists before creating
async function checkRecordExists() {
  try {
    const response = await fetch("/api/v1/config/population-global-variables/");
    const data = await response.json();
    return data.length > 0;
  } catch (error) {
    console.error("Failed to check if record exists:", error);
    return false;
  }
}

// Usage example
async function savePopulationGlobalVariables(formData) {
  // Validate before submission
  const errors = validatePopulationGlobalVariables(formData);
  if (Object.keys(errors).length > 0) {
    // Display errors to user
    displayValidationErrors(errors);
    return;
  }

  // Check if record exists
  const recordExists = await checkRecordExists();
  const method = recordExists ? "PUT" : "POST";
  const url = recordExists
    ? "/api/v1/config/population-global-variables/any-id/" // ID is ignored
    : "/api/v1/config/population-global-variables/";

  try {
    const response = await fetch(url, {
      method: method,
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        growth_rate_of_jordanian_population:
          formData.growth_rate_of_jordanian_population,
        number_of_jordanian_population_in_end_of_year:
          formData.number_of_jordanian_population_in_end_of_year,
        male_population_percentage: formData.male_population_percentage,
        female_population_percentage: formData.female_population_percentage,
        growth_rate_of_non_jordanian_population:
          formData.growth_rate_of_non_jordanian_population,
        number_of_non_jordanian_population_in_end_of_year:
          formData.number_of_non_jordanian_population_in_end_of_year,
      }),
    });

    if (!response.ok) {
      const errorData = await response.json();
      // Handle API validation errors
      displayValidationErrors(errorData);
      return;
    }

    const result = await response.json();
    console.log("Population Global Variables saved:", result);
  } catch (error) {
    console.error("Failed to save Population Global Variables:", error);
  }
}
```

---

## Common Error Response Format

All validation errors follow this format:

```json
{
  "field_name": ["Error message 1", "Error message 2"]
}
```

For singleton validation errors:

```json
{
  "non_field_errors": [
    "Only one PopulationGlobalVariables record is allowed. Please update the existing record instead of creating a new one."
  ]
}
```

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
7. All numeric fields must be numbers, not strings
8. All population count fields (`number_of_*_population_in_end_of_year`) must be non-negative integers
9. The model distinguishes between Jordanian and non-Jordanian population statistics
