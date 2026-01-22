# Platforms API Documentation

This document describes the Platforms API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/cms/platforms/` (exact base path may vary based on your Django URL configuration).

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

- **GET** `/platforms/` - Public access (no authentication required)
- **GET** `/platforms/admin/` and `/platforms/admin/{id}/` - No authentication required (since public endpoints are open)
- **POST/PUT/PATCH/DELETE** `/platforms/admin/` and `/platforms/admin/{id}/` - Requires authentication with JWT token and `EMPLOYEE` access context

**Permission Required:**

- Admin write endpoints (POST, PUT, PATCH, DELETE) require:
  - `cms.platform.write_platform` with `EMPLOYEE` access context
- Admin read endpoints (GET) do not require any permission since the public endpoints are already open

---

## Platforms Endpoints

### 1. List Platforms

**GET** `/platforms/`

**Authentication:** Not required (public endpoint)

Returns all platforms that exist, ordered by creation date (newest first).

**Response (200 OK) - Platforms exist:**

```json
{
  "success": true,
  "data": [
    {
      "id": "01KXXXXXXX0000000000000000",
      "name_ar": "منصة الاختبار",
      "name_en": "Test Platform",
      "url": "https://example.com",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    {
      "id": "01KXXXXXXX0000000000000001",
      "name_ar": "منصة أخرى",
      "name_en": "Another Platform",
      "url": "https://another-example.com",
      "created_at": "2024-01-02T00:00:00Z",
      "updated_at": "2024-01-02T00:00:00Z"
    }
  ]
}
```

**Response (200 OK) - No platforms exist:**

```json
{
  "success": true,
  "data": []
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the platform
- `name_ar`: String - Platform name in Arabic
- `name_en`: String - Platform name in English
- `url`: String - Platform URL
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

---

### 2. List Platforms (Admin)

**GET** `/platforms/admin/`

**Authentication:** Not required (no permission required since public endpoints are open)

Returns all platforms for admin interface, ordered by creation date (newest first). Same response format as public list endpoint.

**Response (200 OK) - Platforms exist:**

```json
{
  "success": true,
  "data": [
    {
      "id": "01KXXXXXXX0000000000000000",
      "name_ar": "منصة الاختبار",
      "name_en": "Test Platform",
      "url": "https://example.com",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    {
      "id": "01KXXXXXXX0000000000000001",
      "name_ar": "منصة أخرى",
      "name_en": "Another Platform",
      "url": "https://another-example.com",
      "created_at": "2024-01-02T00:00:00Z",
      "updated_at": "2024-01-02T00:00:00Z"
    }
  ]
}
```

**Response (200 OK) - No platforms exist:**

```json
{
  "success": true,
  "data": []
}
```

---

### 3. Retrieve Single Platform (Admin)

**GET** `/platforms/admin/{id}/`

**Authentication:** Not required (no permission required since public endpoints are open)

Retrieve a single platform by its ID for admin interface.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01KXXXXXXX0000000000000000",
    "name_ar": "منصة الاختبار",
    "name_en": "Test Platform",
    "url": "https://example.com",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Response (404 Not Found) - Platform not found:**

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

### 4. Create Platform

**POST** `/platforms/admin/`

**Authentication:** Required (JWT token)

**Permission:** `cms.platform.write_platform` with `EMPLOYEE` access context

Create a new platform.

**Request Body:**

```json
{
  "name_ar": "منصة الاختبار",
  "name_en": "Test Platform",
  "url": "https://example.com"
}
```

**Validation Rules:**

#### Required Fields:

- `name_ar` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 500 characters
  - Platform name in Arabic
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 500 characters."

- `name_en` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 500 characters
  - Platform name in English
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 500 characters."

- `url` (String)
  - Required
  - Must be a valid URL format
  - Platform URL
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Enter a valid URL."

#### Read-Only Fields (Cannot be set in request):

- `id` - Platform identifier (automatically generated)
- `created_at` - Creation timestamp (automatically set)
- `updated_at` - Last update timestamp (automatically updated)

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01KXXXXXXX0000000000000000",
    "name_ar": "منصة الاختبار",
    "name_en": "Test Platform",
    "url": "https://example.com",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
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
        "attr": "name_ar",
        "code": "min_length",
        "detail": "Ensure this field has at least 2 characters."
      },
      {
        "attr": "name_en",
        "code": "max_length",
        "detail": "Ensure this field has no more than 500 characters."
      },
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
        "attr": "name_ar",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

---

### 5. Update Platform (Full Update)

**PUT** `/platforms/admin/{id}/`

**Authentication:** Required (JWT token)

**Permission:** `cms.platform.write_platform` with `EMPLOYEE` access context

Fully update an existing platform. All fields must be provided.

**Request Body:**

```json
{
  "name_ar": "منصة محدثة",
  "name_en": "Updated Platform",
  "url": "https://updated-example.com"
}
```

**Validation Rules:** Same as create endpoint.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01KXXXXXXX0000000000000000",
    "name_ar": "منصة محدثة",
    "name_en": "Updated Platform",
    "url": "https://updated-example.com",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

**Error Responses:** Same as create endpoint, plus:

#### 404 Not Found - Platform not found:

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

### 6. Update Platform (Partial Update)

**PATCH** `/platforms/admin/{id}/`

**Authentication:** Required (JWT token)

**Permission:** `cms.platform.write_platform` with `EMPLOYEE` access context

Partially update an existing platform. Only provided fields will be updated.

**Request Body:**

```json
{
  "name_en": "New Platform Name",
  "url": "https://new-url.com"
}
```

**Validation Rules:** Same as create endpoint, but only provided fields are validated.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01KXXXXXXX0000000000000000",
    "name_ar": "منصة الاختبار",
    "name_en": "New Platform Name",
    "url": "https://new-url.com",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

**Error Responses:** Same as PUT endpoint.

---

### 7. Delete Platform

**DELETE** `/platforms/admin/{id}/`

**Authentication:** Required (JWT token)

**Permission:** `cms.platform.write_platform` with `EMPLOYEE` access context

Delete an existing platform.

**Response (204 No Content):**

No response body.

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

#### 404 Not Found - Platform not found:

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

## Example Use Cases

### 1. Retrieve All Platforms

```javascript
fetch("/api/v1/cms/platforms/")
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Platforms:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Create Platform

```javascript
const platformData = {
  name_ar: "منصة الاختبار",
  name_en: "Test Platform",
  url: "https://example.com",
};

const token = "your-jwt-token";

fetch("/api/v1/cms/platforms/admin/", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(platformData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Platform created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Update Platform (Full Update)

```javascript
const updatedPlatformData = {
  name_ar: "منصة محدثة",
  name_en: "Updated Platform",
  url: "https://updated-example.com",
};

const token = "your-jwt-token";
const platformId = "01KXXXXXXX0000000000000000";

fetch(`/api/v1/cms/platforms/admin/${platformId}/`, {
  method: "PUT",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(updatedPlatformData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Platform updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Update Platform (Partial Update)

```javascript
const partialUpdate = {
  name_en: "New Platform Name",
  url: "https://new-url.com",
};

const token = "your-jwt-token";
const platformId = "01KXXXXXXX0000000000000000";

fetch(`/api/v1/cms/platforms/admin/${platformId}/`, {
  method: "PATCH",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(partialUpdate),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Platform partially updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Delete Platform

```javascript
const token = "your-jwt-token";
const platformId = "01KXXXXXXX0000000000000000";

fetch(`/api/v1/cms/platforms/admin/${platformId}/`, {
  method: "DELETE",
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => {
    if (response.status === 204) {
      console.log("Platform deleted successfully");
    } else {
      return response.json().then((data) => {
        console.error("Error:", data.error);
      });
    }
  });
```

---

## Validation Details

### Name (Arabic) Validation

- **Format**: String
- **Length**: 2-500 characters
- **Valid examples**:
  - `منصة الاختبار`
  - `منصة أخرى`
- **Invalid examples**:
  - `م` (too short, less than 2 characters)
  - Empty string (required field)
  - String exceeding 500 characters

### Name (English) Validation

- **Format**: String
- **Length**: 2-500 characters
- **Valid examples**:
  - `Test Platform`
  - `Another Platform`
  - `Platform Name`
- **Invalid examples**:
  - `A` (too short, less than 2 characters)
  - Empty string (required field)
  - String exceeding 500 characters

### URL Validation

- **Format**: Must be a valid URL
- **Valid examples**:
  - `https://example.com`
  - `http://example.com`
  - `https://subdomain.example.com/path`
  - `https://example.com:8080`
- **Invalid examples**:
  - `not-a-url` (invalid URL format)
  - `example.com` (missing protocol)
  - Empty string (required field)

---

## Notes

1. **Dynamic Platforms**: Admin can create any number of platforms. Each platform has a unique ID.

2. **Authentication**:
   - Public GET endpoint (`/platforms/`) does not require authentication
   - Admin GET endpoints do not require authentication since public endpoints are already open
   - Admin write endpoints (POST, PUT, PATCH, DELETE) require authentication with JWT token and `EMPLOYEE` access context
   - Admin write endpoints require `cms.platform.write_platform` permission

3. **Multilingual Support**: The API supports both English and Arabic for platform names, allowing full bilingual content management.

4. **Read-only Fields**: `id`, `created_at`, and `updated_at` are automatically managed and cannot be set in requests.

5. **Response Format**: All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`

6. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, and `detail` for each error.

7. **List Endpoints**: Public and admin list endpoints return arrays of all platforms.

8. **Ordering**: Platforms are ordered by creation date (newest first) in list endpoints.

9. **Partial Updates**: PATCH endpoint allows updating only specific fields without requiring all fields.

10. **Datetime Format**: All datetime fields are in ISO 8601 format (UTC).

11. **ID Format**: Platform IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers).

12. **Admin Interface**: Admin endpoints are designed for frontend admin interfaces, providing full CRUD operations with proper permission checks.

13. **URL Field**: The `url` field must be a valid URL format. It can include protocols (http/https), subdomains, paths, and ports.

14. **Name Length**: Both `name_ar` and `name_en` have a minimum length of 2 characters to ensure meaningful names and a maximum length of 500 characters.
