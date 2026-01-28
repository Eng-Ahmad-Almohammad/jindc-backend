# Right to Access Information API Documentation

This document describes the Right to Access Information API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/cms/right-to-access-information/` (exact base path may vary based on your Django URL configuration).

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
- **GET** `/right-to-access-information/` - Public access (no authentication required)
- **POST** `/right-to-access-information/admin/` - Requires authentication with JWT token and `EMPLOYEE` access context

**Permission Required:**
- Create/Update endpoint requires `cms.righttoaccessinformation.write_righttoaccessinformation` permission with `EMPLOYEE` access context

---

## Right to Access Information Endpoints

### 1. List Right to Access Information

**GET** `/right-to-access-information/`

**Authentication:** Not required (public endpoint)

Retrieve the Right to Access Information. Since this is a singleton model, it returns either the single record or an empty list if no record exists.

**Response (200 OK) - Record exists:**

```json
{
  "success": true,
  "data": [
    {
      "id": "01JDQKRTAI0000000001",
      "url": "https://example.com/right-to-access-information",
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

- `id`: String (ULID) - Unique identifier for the Right to Access Information record
- `url`: String - URL for the right to access information
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

---

### 2. Create or Update Right to Access Information (Upsert)

**POST** `/right-to-access-information/admin/`

**Authentication:** Required (JWT token)

**Permission:** `cms.righttoaccessinformation.write_righttoaccessinformation` with `EMPLOYEE` access context

Create or update the Right to Access Information. Since this is a singleton model:
- If no record exists, a new one will be created (returns 201 Created)
- If a record already exists, it will be updated (returns 200 OK)

**Request Body:**

```json
{
  "url": "https://example.com/right-to-access-information"
}
```

**Validation Rules:**

#### Required Fields:

- `url` (String)
  - Required
  - Must be a valid URL format
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Enter a valid URL."

#### Read-Only Fields (Cannot be set in request):

- `id` - Right to Access Information identifier (automatically generated)
- `created_at` - Creation timestamp (automatically set)
- `updated_at` - Last update timestamp (automatically updated)

**Response (201 Created) - New record created:**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKRTAI0000000001",
    "url": "https://example.com/right-to-access-information",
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
    "id": "01JDQKRTAI0000000001",
    "url": "https://example.com/updated-right-to-access-information",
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

#### 400 Bad Request - Validation Error:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "url",
        "code": "invalid",
        "detail": "Enter a valid URL."
      }
    ]
  }
}
```

#### 400 Bad Request - Missing required field:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "url",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

---

## Example Use Cases

### 1. Retrieve Right to Access Information

```javascript
fetch("/api/v1/cms/right-to-access-information/")
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      if (data.data.length > 0) {
        console.log("Right to Access Information:", data.data[0]);
        console.log("URL:", data.data[0].url);
      } else {
        console.log("No right to access information available");
      }
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Create Right to Access Information (First Time)

```javascript
const rightToAccessData = {
  url: "https://example.com/right-to-access-information",
};

const token = "your-jwt-token";

fetch("/api/v1/cms/right-to-access-information/admin/", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(rightToAccessData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Right to Access Information created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Update Right to Access Information

```javascript
const updatedRightToAccessData = {
  url: "https://example.com/updated-right-to-access-information",
};

const token = "your-jwt-token";

fetch("/api/v1/cms/right-to-access-information/admin/", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(updatedRightToAccessData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Right to Access Information updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Check if Right to Access Information Exists

```javascript
fetch("/api/v1/cms/right-to-access-information/")
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const exists = data.data.length > 0;
      if (exists) {
        console.log("Right to Access Information exists:", data.data[0].url);
      } else {
        console.log("Right to Access Information does not exist yet");
      }
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Validation Details

### URL Field Validation

- **Required**: Yes
- **Type**: String (URLField)
- **Format**: Must be a valid URL
- **Valid examples**:
  - `https://example.com/right-to-access-information`
  - `http://example.com/information`
  - `https://www.example.com/path/to/information`
- **Invalid examples**:
  - `not-a-url` (not a valid URL format)
  - `example.com` (missing protocol)
  - `ftp://example.com` (protocol may be restricted depending on configuration)
- **Error codes**:
  - `required`: "This field is required."
  - `invalid`: "Enter a valid URL."

---

## Notes

1. **Singleton Model**: This is a singleton model, meaning only one Right to Access Information record can exist in the database. The POST endpoint automatically handles both create and update operations (upsert).

2. **Authentication**: 
   - GET endpoint is public and does not require authentication
   - POST endpoint requires authentication with JWT token and `EMPLOYEE` access context
   - POST endpoint requires `cms.righttoaccessinformation.write_righttoaccessinformation` permission

3. **Upsert Behavior**: 
   - If no record exists, POST creates a new one (returns 201 Created)
   - If a record exists, POST updates it (returns 200 OK)
   - Partial updates are supported (only provided fields are updated)

4. **Read-only Fields**: `id`, `created_at`, and `updated_at` are automatically managed and cannot be set in requests.

5. **Response Format**: All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`

6. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, and `detail` for each error.

7. **List Endpoint**: The GET endpoint returns an array. If a record exists, it contains one element. If no record exists, it returns an empty array.

8. **URL Validation**: The URL field must be a valid URL format. Django's URLField validates that the input is a properly formatted URL.

9. **Datetime Format**: All datetime fields are in ISO 8601 format (UTC).

10. **ID Format**: Right to Access Information IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers).

11. **Simple Model**: This model only contains a single URL field, making it straightforward to manage the right to access information link.

12. **Singleton Pattern**: The singleton pattern ensures that only one instance of this information exists, preventing duplicate entries and maintaining data consistency.
