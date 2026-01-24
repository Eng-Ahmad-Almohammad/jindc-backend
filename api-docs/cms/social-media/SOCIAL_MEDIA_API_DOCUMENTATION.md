# Social Media API Documentation

This document describes the Social Media API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/cms/social-media/` (exact base path may vary based on your Django URL configuration).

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

- **GET** `/social-media/` - Public access (no authentication required)
- **GET** `/social-media/admin/` and `/social-media/admin/{id}/` - No authentication required (since public endpoints are open)
- **POST/PUT/PATCH/DELETE** `/social-media/admin/` and `/social-media/admin/{id}/` - Requires authentication with JWT token and `EMPLOYEE` access context

**Permission Required:**

- Admin write endpoints (POST, PUT, PATCH, DELETE) require:
  - `cms.socialmedia.write_socialmedia` with `EMPLOYEE` access context
- Admin read endpoints (GET) do not require any permission since the public endpoints are already open

---

## Social Media Endpoints

### 1. List Social Media

**GET** `/social-media/`

**Authentication:** Not required (public endpoint)

Returns all social media entries that exist, ordered by creation date (newest first). **Maximum 5 entries allowed.**

**Response (200 OK) - Social media entries exist:**

```json
{
  "success": true,
  "data": [
    {
      "id": "01KXXXXXXX0000000000000000",
      "icon": "facebook",
      "url": "https://facebook.com/example",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    {
      "id": "01KXXXXXXX0000000000000001",
      "icon": "twitter",
      "url": "https://twitter.com/example",
      "created_at": "2024-01-02T00:00:00Z",
      "updated_at": "2024-01-02T00:00:00Z"
    }
  ]
}
```

**Response (200 OK) - No social media entries exist:**

```json
{
  "success": true,
  "data": []
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the social media entry
- `icon`: String - Lucide icon name (e.g., "facebook", "twitter", "instagram")
- `url`: String - Social media URL
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

---

### 2. List Social Media (Admin)

**GET** `/social-media/admin/`

**Authentication:** Not required (no permission required since public endpoints are open)

Returns all social media entries for admin interface, ordered by creation date (newest first). Same response format as public list endpoint.

**Response (200 OK) - Social media entries exist:**

```json
{
  "success": true,
  "data": [
    {
      "id": "01KXXXXXXX0000000000000000",
      "icon": "facebook",
      "url": "https://facebook.com/example",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    {
      "id": "01KXXXXXXX0000000000000001",
      "icon": "twitter",
      "url": "https://twitter.com/example",
      "created_at": "2024-01-02T00:00:00Z",
      "updated_at": "2024-01-02T00:00:00Z"
    }
  ]
}
```

**Response (200 OK) - No social media entries exist:**

```json
{
  "success": true,
  "data": []
}
```

---

### 3. Retrieve Single Social Media Entry (Admin)

**GET** `/social-media/admin/{id}/`

**Authentication:** Not required (no permission required since public endpoints are open)

Retrieve a single social media entry by its ID for admin interface.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01KXXXXXXX0000000000000000",
    "icon": "facebook",
    "url": "https://facebook.com/example",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Response (404 Not Found) - Social media entry not found:**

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

### 4. Create Social Media Entry

**POST** `/social-media/admin/`

**Authentication:** Required (JWT token)

**Permission:** `cms.socialmedia.write_socialmedia` with `EMPLOYEE` access context

Create a new social media entry. **Maximum 5 entries allowed.** If 5 entries already exist, you must delete an existing entry before creating a new one.

**Request Body:**

```json
{
  "icon": "facebook",
  "url": "https://facebook.com/example"
}
```

**Validation Rules:**

#### Required Fields:

- `icon` (String)
  - Required
  - Maximum length: 100 characters
  - Lucide icon name (e.g., "facebook", "twitter", "instagram", "linkedin", "youtube")
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 100 characters."

- `url` (String)
  - Required
  - Must be a valid URL format
  - Social media URL
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Enter a valid URL."

#### Business Rules:

- **Maximum 5 entries**: Only 5 social media entries can exist at any time. If you try to create a 6th entry, you will receive a validation error.

#### Read-Only Fields (Cannot be set in request):

- `id` - Social media entry identifier (automatically generated)
- `created_at` - Creation timestamp (automatically set)
- `updated_at` - Last update timestamp (automatically updated)

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01KXXXXXXX0000000000000000",
    "icon": "facebook",
    "url": "https://facebook.com/example",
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

#### 400 Bad Request - Maximum entries limit reached:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "url",
        "code": "invalid",
        "detail": "Maximum 5 social media entries allowed. Please delete an existing entry before creating a new one."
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
        "attr": "icon",
        "code": "max_length",
        "detail": "Ensure this field has no more than 100 characters."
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
        "attr": "icon",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

---

### 5. Update Social Media Entry (Full Update)

**PUT** `/social-media/admin/{id}/`

**Authentication:** Required (JWT token)

**Permission:** `cms.socialmedia.write_socialmedia` with `EMPLOYEE` access context

Fully update an existing social media entry. All fields must be provided.

**Request Body:**

```json
{
  "icon": "instagram",
  "url": "https://instagram.com/example"
}
```

**Validation Rules:** Same as create endpoint (except maximum entries limit only applies to creation, not updates).

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01KXXXXXXX0000000000000000",
    "icon": "instagram",
    "url": "https://instagram.com/example",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

**Error Responses:** Same as create endpoint, plus:

#### 404 Not Found - Social media entry not found:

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

### 6. Update Social Media Entry (Partial Update)

**PATCH** `/social-media/admin/{id}/`

**Authentication:** Required (JWT token)

**Permission:** `cms.socialmedia.write_socialmedia` with `EMPLOYEE` access context

Partially update an existing social media entry. Only provided fields will be updated.

**Request Body:**

```json
{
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
    "icon": "facebook",
    "url": "https://new-url.com",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

**Error Responses:** Same as PUT endpoint.

---

### 7. Delete Social Media Entry

**DELETE** `/social-media/admin/{id}/`

**Authentication:** Required (JWT token)

**Permission:** `cms.socialmedia.write_socialmedia` with `EMPLOYEE` access context

Delete an existing social media entry.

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

#### 404 Not Found - Social media entry not found:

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

### 1. Retrieve All Social Media Entries

```javascript
fetch("/api/v1/cms/social-media/")
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Social Media:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Create Social Media Entry

```javascript
const socialMediaData = {
  icon: "facebook",
  url: "https://facebook.com/example",
};

const token = "your-jwt-token";

fetch("/api/v1/cms/social-media/admin/", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(socialMediaData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Social Media created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Update Social Media Entry (Full Update)

```javascript
const updatedSocialMediaData = {
  icon: "instagram",
  url: "https://instagram.com/example",
};

const token = "your-jwt-token";
const socialMediaId = "01KXXXXXXX0000000000000000";

fetch(`/api/v1/cms/social-media/admin/${socialMediaId}/`, {
  method: "PUT",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(updatedSocialMediaData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Social Media updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Update Social Media Entry (Partial Update)

```javascript
const partialUpdate = {
  url: "https://new-url.com",
};

const token = "your-jwt-token";
const socialMediaId = "01KXXXXXXX0000000000000000";

fetch(`/api/v1/cms/social-media/admin/${socialMediaId}/`, {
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
      console.log("Social Media partially updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Delete Social Media Entry

```javascript
const token = "your-jwt-token";
const socialMediaId = "01KXXXXXXX0000000000000000";

fetch(`/api/v1/cms/social-media/admin/${socialMediaId}/`, {
  method: "DELETE",
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => {
    if (response.status === 204) {
      console.log("Social Media deleted successfully");
    } else {
      return response.json().then((data) => {
        console.error("Error:", data.error);
      });
    }
  });
```

### 6. Handle Maximum Entries Limit

```javascript
const socialMediaData = {
  icon: "linkedin",
  url: "https://linkedin.com/example",
};

const token = "your-jwt-token";

fetch("/api/v1/cms/social-media/admin/", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(socialMediaData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Social Media created:", data.data);
    } else {
      if (data.error?.errors?.some((e) => e.detail?.includes("Maximum 5"))) {
        console.error("Maximum 5 entries reached. Please delete an entry first.");
      } else {
        console.error("Error:", data.error);
      }
    }
  });
```

---

## Validation Details

### Icon Validation

- **Format**: String
- **Length**: Maximum 100 characters
- **Purpose**: Lucide icon name for displaying social media icons
- **Valid examples**:
  - `facebook`
  - `twitter`
  - `instagram`
  - `linkedin`
  - `youtube`
  - `github`
  - `whatsapp`
- **Invalid examples**:
  - Empty string (required field)
  - String exceeding 100 characters

### URL Validation

- **Format**: Must be a valid URL
- **Valid examples**:
  - `https://facebook.com/example`
  - `http://twitter.com/example`
  - `https://instagram.com/example/profile`
  - `https://linkedin.com/company/example`
- **Invalid examples**:
  - `not-a-url` (invalid URL format)
  - `facebook.com` (missing protocol)
  - Empty string (required field)

### Maximum Entries Limit

- **Limit**: Maximum 5 social media entries
- **Enforcement**: Validation occurs when creating a new entry (POST)
- **Behavior**: 
  - If 5 entries already exist, attempting to create a 6th entry will return a 400 error
  - Updating existing entries does not count toward the limit
  - Deleting an entry allows creating a new one
- **Error Message**: "Maximum 5 social media entries allowed. Please delete an existing entry before creating a new one."

---

## Notes

1. **Maximum Entries**: Only 5 social media entries can exist at any time. This limit is enforced at the API level to maintain a clean and manageable social media section.

2. **Authentication**:
   - Public GET endpoint (`/social-media/`) does not require authentication
   - Admin GET endpoints do not require authentication since public endpoints are already open
   - Admin write endpoints (POST, PUT, PATCH, DELETE) require authentication with JWT token and `EMPLOYEE` access context
   - Admin write endpoints require `cms.socialmedia.write_socialmedia` permission

3. **Icon Field**: The `icon` field stores Lucide icon names. These are used by the frontend to display appropriate icons for each social media platform. Common icons include: `facebook`, `twitter`, `instagram`, `linkedin`, `youtube`, `github`, `whatsapp`, etc.

4. **Read-only Fields**: `id`, `created_at`, and `updated_at` are automatically managed and cannot be set in requests.

5. **Response Format**: All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`

6. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, and `detail` for each error.

7. **List Endpoints**: Public and admin list endpoints return arrays of all social media entries.

8. **Ordering**: Social media entries are ordered by creation date (newest first) in list endpoints.

9. **Partial Updates**: PATCH endpoint allows updating only specific fields without requiring all fields.

10. **Datetime Format**: All datetime fields are in ISO 8601 format (UTC).

11. **ID Format**: Social media entry IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers).

12. **Admin Interface**: Admin endpoints are designed for frontend admin interfaces, providing full CRUD operations with proper permission checks.

13. **URL Field**: The `url` field must be a valid URL format. It can include protocols (http/https), subdomains, paths, and ports.

14. **Icon Names**: Icon names should match Lucide icon library names. The frontend will use these names to render the appropriate icons.

15. **Entry Management**: When the maximum of 5 entries is reached, users must delete an existing entry before creating a new one. This ensures the social media section remains focused and manageable.
