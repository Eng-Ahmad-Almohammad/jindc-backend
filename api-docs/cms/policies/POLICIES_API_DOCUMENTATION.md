# Policies API Documentation

This document describes the Policies API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/cms/policies/` (exact base path may vary based on your Django URL configuration).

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

- **GET** `/policies/` - Public access (no authentication required)
- **GET** `/policies/{slug}/` - Public access (no authentication required)
- **GET** `/policies/admin/` and `/policies/admin/{id}/` - No authentication required (since public endpoints are open)
- **POST/PUT/PATCH/DELETE** `/policies/admin/` and `/policies/admin/{id}/` - Requires authentication with JWT token and `EMPLOYEE` access context

**Permission Required:**

- Admin write endpoints (POST, PUT, PATCH, DELETE) require:
  - `cms.policypage.write_policypage` with `EMPLOYEE` access context
- Admin read endpoints (GET) do not require any permission since the public endpoints are already open

---

## Policies Endpoints

### 1. List Policies

**GET** `/policies/`

**Authentication:** Not required (public endpoint)

Returns all policy pages that exist, ordered by creation date (newest first). **Descriptions are excluded to reduce payload size.** Use the detail endpoint to retrieve full policy content.

**Response (200 OK) - Policies exist:**

```json
{
  "success": true,
  "data": [
    {
      "id": "01KXXXXXXX0000000000000000",
      "slug": "usage-policy",
      "title_ar": "سياسة الاستخدام",
      "title_en": "Usage Policy",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    {
      "id": "01KXXXXXXX0000000000000001",
      "slug": "privacy-policy",
      "title_ar": "سياسة الخصوصية",
      "title_en": "Privacy Policy",
      "created_at": "2024-01-02T00:00:00Z",
      "updated_at": "2024-01-02T00:00:00Z"
    }
  ]
}
```

**Response (200 OK) - No policies exist:**

```json
{
  "success": true,
  "data": []
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the policy page
- `slug`: String - Unique slug used in URLs (e.g., "usage-policy")
- `title_ar`: String - Policy title in Arabic
- `title_en`: String - Policy title in English
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

**Note:** `description_ar` and `description_en` are excluded from list responses to reduce payload size. Use the detail endpoint (`GET /policies/{slug}/`) to retrieve full policy content with descriptions.

---

### 2. Retrieve Single Policy (by slug)

**GET** `/policies/{slug}/`

**Authentication:** Not required (public endpoint)

Retrieve a single policy page by its slug with full content including descriptions. Returns either the policy wrapped in a list or an empty list if not found.

**Response (200 OK) - Policy exists:**

```json
{
  "success": true,
  "data": [
    {
      "id": "01KXXXXXXX0000000000000000",
      "slug": "usage-policy",
      "title_ar": "سياسة الاستخدام",
      "title_en": "Usage Policy",
      "description_ar": "نص عربي مفصل عن سياسة الاستخدام...",
      "description_en": "Detailed English text about usage policy...",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    }
  ]
}
```

**Response (200 OK) - Policy not found:**

```json
{
  "success": true,
  "data": []
}
```

---

### 3. List Policies (Admin)

**GET** `/policies/admin/`

**Authentication:** Not required (no permission required since public endpoints are open)

Returns all policy pages for admin interface, ordered by creation date (newest first). **Descriptions are excluded to reduce payload size.** Same response format as public list endpoint. Use the detail endpoint (`GET /policies/admin/{id}/`) to retrieve full policy content with descriptions.

**Response (200 OK) - Policies exist:**

```json
{
  "success": true,
  "data": [
    {
      "id": "01KXXXXXXX0000000000000000",
      "slug": "usage-policy",
      "title_ar": "سياسة الاستخدام",
      "title_en": "Usage Policy",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    {
      "id": "01KXXXXXXX0000000000000001",
      "slug": "privacy-policy",
      "title_ar": "سياسة الخصوصية",
      "title_en": "Privacy Policy",
      "created_at": "2024-01-02T00:00:00Z",
      "updated_at": "2024-01-02T00:00:00Z"
    }
  ]
}
```

**Response (200 OK) - No policies exist:**

```json
{
  "success": true,
  "data": []
}
```

---

### 4. Retrieve Single Policy (Admin)

**GET** `/policies/admin/{id}/`

**Authentication:** Not required (no permission required since public endpoints are open)

Retrieve a single policy page by its ID for admin interface with full content including descriptions.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01KXXXXXXX0000000000000000",
    "slug": "usage-policy",
    "title_ar": "سياسة الاستخدام",
    "title_en": "Usage Policy",
    "description_ar": "نص عربي مفصل عن سياسة الاستخدام...",
    "description_en": "Detailed English text about usage policy...",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Response (404 Not Found) - Policy not found:**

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

### 5. Create Policy

**POST** `/policies/admin/`

**Authentication:** Required (JWT token)

**Permission:** `cms.policypage.write_policypage` with `EMPLOYEE` access context

Create a new policy page.

**Request Body:**

```json
{
  "slug": "usage-policy",
  "title_ar": "سياسة الاستخدام",
  "title_en": "Usage Policy",
  "description_ar": "نص عربي مفصل عن سياسة الاستخدام...",
  "description_en": "Detailed English text about usage policy..."
}
```

**Validation Rules:**

#### Required Fields:

- `slug` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 100 characters
  - Must be unique across all policies
  - Valid slug format (letters, numbers, hyphens, underscores, and Unicode characters allowed)
  - Used in URLs (e.g., `/policies/usage-policy/`)
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 100 characters."
    - `unique`: "policy page with this slug already exists."
    - `invalid`: "Enter a valid slug."

- `title_ar` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 255 characters
  - Must be unique across all policies
  - Policy title in Arabic
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 255 characters."
    - `unique`: "policy page with this title (Arabic) already exists."

- `title_en` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 255 characters
  - Must be unique across all policies
  - Policy title in English
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 255 characters."
    - `unique`: "policy page with this title (English) already exists."

- `description_ar` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 5000 characters
  - Policy content/description in Arabic
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 5000 characters."

- `description_en` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 5000 characters
  - Policy content/description in English
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 5000 characters."

#### Read-Only Fields (Cannot be set in request):

- `id` - Policy identifier (automatically generated)
- `created_at` - Creation timestamp (automatically set)
- `updated_at` - Last update timestamp (automatically updated)

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01KXXXXXXX0000000000000000",
    "slug": "usage-policy",
    "title_ar": "سياسة الاستخدام",
    "title_en": "Usage Policy",
    "description_ar": "نص عربي مفصل عن سياسة الاستخدام...",
    "description_en": "Detailed English text about usage policy...",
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
        "attr": "slug",
        "code": "unique",
        "detail": "policy page with this slug already exists."
      },
      {
        "attr": "title_ar",
        "code": "min_length",
        "detail": "Ensure this field has at least 2 characters."
      },
      {
        "attr": "description_en",
        "code": "max_length",
        "detail": "Ensure this field has no more than 5000 characters."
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
        "attr": "slug",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

---

### 6. Update Policy (Full Update)

**PUT** `/policies/admin/{id}/`

**Authentication:** Required (JWT token)

**Permission:** `cms.policypage.write_policypage` with `EMPLOYEE` access context

Fully update an existing policy page. All fields must be provided.

**Request Body:**

```json
{
  "slug": "updated-usage-policy",
  "title_ar": "سياسة الاستخدام المحدثة",
  "title_en": "Updated Usage Policy",
  "description_ar": "نص عربي محدث...",
  "description_en": "Updated English text..."
}
```

**Validation Rules:** Same as create endpoint.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01KXXXXXXX0000000000000000",
    "slug": "updated-usage-policy",
    "title_ar": "سياسة الاستخدام المحدثة",
    "title_en": "Updated Usage Policy",
    "description_ar": "نص عربي محدث...",
    "description_en": "Updated English text...",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

**Error Responses:** Same as create endpoint, plus:

#### 404 Not Found - Policy not found:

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

### 7. Update Policy (Partial Update)

**PATCH** `/policies/admin/{id}/`

**Authentication:** Required (JWT token)

**Permission:** `cms.policypage.write_policypage` with `EMPLOYEE` access context

Partially update an existing policy page. Only provided fields will be updated.

**Request Body:**

```json
{
  "title_en": "New Title",
  "description_ar": "نص عربي محدث فقط"
}
```

**Validation Rules:** Same as create endpoint, but only provided fields are validated.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01KXXXXXXX0000000000000000",
    "slug": "usage-policy",
    "title_ar": "سياسة الاستخدام",
    "title_en": "New Title",
    "description_ar": "نص عربي محدث فقط",
    "description_en": "Detailed English text about usage policy...",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

**Error Responses:** Same as PUT endpoint.

---

### 8. Delete Policy

**DELETE** `/policies/admin/{id}/`

**Authentication:** Required (JWT token)

**Permission:** `cms.policypage.write_policypage` with `EMPLOYEE` access context

Delete an existing policy page.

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

#### 404 Not Found - Policy not found:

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

### 1. Retrieve All Policies

```javascript
fetch("/api/v1/cms/policies/")
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Policies:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Retrieve Single Policy by Slug

```javascript
fetch("/api/v1/cms/policies/usage-policy/")
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      if (data.data.length > 0) {
        console.log("Policy:", data.data[0]);
      } else {
        console.log("Policy not found");
      }
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Create Policy

```javascript
const policyData = {
  slug: "usage-policy",
  title_ar: "سياسة الاستخدام",
  title_en: "Usage Policy",
  description_ar: "نص عربي مفصل عن سياسة الاستخدام...",
  description_en: "Detailed English text about usage policy...",
};

const token = "your-jwt-token";

fetch("/api/v1/cms/policies/admin/", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(policyData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Policy created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Update Policy (Full Update)

```javascript
const updatedPolicyData = {
  slug: "updated-usage-policy",
  title_ar: "سياسة الاستخدام المحدثة",
  title_en: "Updated Usage Policy",
  description_ar: "نص عربي محدث...",
  description_en: "Updated English text...",
};

const token = "your-jwt-token";
const policyId = "01KXXXXXXX0000000000000000";

fetch(`/api/v1/cms/policies/admin/${policyId}/`, {
  method: "PUT",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(updatedPolicyData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Policy updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Update Policy (Partial Update)

```javascript
const partialUpdate = {
  title_en: "New Title",
  description_ar: "نص عربي محدث فقط",
};

const token = "your-jwt-token";
const policyId = "01KXXXXXXX0000000000000000";

fetch(`/api/v1/cms/policies/admin/${policyId}/`, {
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
      console.log("Policy partially updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 6. Delete Policy

```javascript
const token = "your-jwt-token";
const policyId = "01KXXXXXXX0000000000000000";

fetch(`/api/v1/cms/policies/admin/${policyId}/`, {
  method: "DELETE",
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => {
    if (response.status === 204) {
      console.log("Policy deleted successfully");
    } else {
      return response.json().then((data) => {
        console.error("Error:", data.error);
      });
    }
  });
```

---

## Validation Details

### Slug Validation

- **Format**: Valid slug format (letters, numbers, hyphens, underscores, and Unicode characters allowed)
- **Length**: 2-100 characters
- **Uniqueness**: Must be unique across all policies
- **Usage**: Used in URLs (e.g., `/policies/usage-policy/`)
- **Valid examples**:
  - `usage-policy`
  - `privacy-policy`
  - `terms_and_conditions`
  - `سياسة-الاستخدام` (Unicode allowed)
- **Invalid examples**:
  - `u` (too short, less than 2 characters)
  - `a` (too short)
  - `usage policy` (spaces not allowed in slug format, though Unicode slugs may contain them)

### Title (Arabic) Validation

- **Format**: String
- **Length**: 2-255 characters
- **Uniqueness**: Must be unique across all policies
- **Valid examples**:
  - `سياسة الاستخدام`
  - `سياسة الخصوصية`
- **Invalid examples**:
  - `س` (too short, less than 2 characters)
  - Empty string (required field)

### Title (English) Validation

- **Format**: String
- **Length**: 2-255 characters
- **Uniqueness**: Must be unique across all policies
- **Valid examples**:
  - `Usage Policy`
  - `Privacy Policy`
  - `Terms and Conditions`
- **Invalid examples**:
  - `A` (too short, less than 2 characters)
  - Empty string (required field)

### Description (Arabic) Validation

- **Format**: Text (multi-line allowed)
- **Length**: 2-5000 characters
- **Valid examples**:
  - `نص عربي مفصل عن سياسة الاستخدام...`
  - Multi-line text with paragraphs
- **Invalid examples**:
  - `ن` (too short, less than 2 characters)
  - Empty string (required field)
  - Text exceeding 5000 characters

### Description (English) Validation

- **Format**: Text (multi-line allowed)
- **Length**: 2-5000 characters
- **Valid examples**:
  - `Detailed English text about usage policy...`
  - Multi-line text with paragraphs
- **Invalid examples**:
  - `A` (too short, less than 2 characters)
  - Empty string (required field)
  - Text exceeding 5000 characters

---

## Notes

1. **Dynamic Policies**: Admin can create any number of policies. Each policy is uniquely identified by its `slug`, `title_ar`, and `title_en`.

2. **Authentication**:
   - Public GET endpoints (`/policies/` and `/policies/{slug}/`) do not require authentication
   - Admin GET endpoints do not require authentication since public endpoints are already open
   - Admin write endpoints (POST, PUT, PATCH, DELETE) require authentication with JWT token and `EMPLOYEE` access context
   - Admin write endpoints require `cms.policypage.write_policypage` permission

3. **Slug Usage**: The `slug` field is used in public URLs to retrieve policies (e.g., `/policies/usage-policy/`). It must be unique and URL-friendly.

4. **Uniqueness Constraints**:
   - `slug` must be unique across all policies
   - `title_ar` must be unique across all policies
   - `title_en` must be unique across all policies

5. **Multilingual Support**: The API supports both English and Arabic for titles and descriptions, allowing full bilingual content management.

6. **Read-only Fields**: `id`, `created_at`, and `updated_at` are automatically managed and cannot be set in requests.

7. **Response Format**: All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`

8. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, and `detail` for each error.

9. **List Endpoints**: Public list endpoints return arrays. The detail-by-slug endpoint returns `[item]` if found or `[]` if not found. **List endpoints exclude descriptions to reduce payload size** - use detail endpoints to retrieve full content.

10. **Ordering**: Policies are ordered by creation date (newest first) in list endpoints.

11. **Payload Optimization**: List endpoints (`GET /policies/` and `GET /policies/admin/`) exclude `description_ar` and `description_en` fields to reduce response size. Detail endpoints (`GET /policies/{slug}/` and `GET /policies/admin/{id}/`) include full descriptions.

12. **Partial Updates**: PATCH endpoint allows updating only specific fields without requiring all fields.

13. **Datetime Format**: All datetime fields are in ISO 8601 format (UTC).

14. **ID Format**: Policy IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers).

15. **Unicode Support**: Slug field supports Unicode characters (`allow_unicode=True`), allowing Arabic and other Unicode characters in slugs.

16. **Admin Interface**: Admin endpoints are designed for frontend admin interfaces, providing full CRUD operations with proper permission checks.

17. **Public vs Admin Endpoints**: Public list endpoints use `PolicyPageListSerializer` (without descriptions), public detail endpoints use `PolicyPageSerializer` (with descriptions), and admin endpoints use `PolicyPageAdminSerializer` (with descriptions for detail, without for list).
