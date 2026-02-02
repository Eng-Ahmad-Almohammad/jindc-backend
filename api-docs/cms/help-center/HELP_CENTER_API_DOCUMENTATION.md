# Help Center API Documentation

This document describes the Help Center API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/cms/help-center/` (exact base path may vary based on your Django URL configuration).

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

- **GET** `/help-center/` - Public access (no authentication required)
- **GET** `/help-center/admin/` and `/help-center/admin/{id}/` - No authentication required (since public endpoints are open)
- **POST/PUT/PATCH/DELETE** `/help-center/admin/` and `/help-center/admin/{id}/` - Requires authentication with JWT token and `EMPLOYEE` access context

**Permission Required:**

- Admin write endpoints (POST, PUT, PATCH, DELETE) require:
  - `cms.helpcenter.write_helpcenter` with `EMPLOYEE` access context
- Admin read endpoints (GET) do not require any permission since the public endpoints are already open

---

## Help Center Endpoints

### 1. List Help Center Entries

**GET** `/help-center/`

**Authentication:** Not required (public endpoint)

Returns all help center entries with pagination, ordered by creation date (newest first).

**Query Parameters:**

#### Pagination Parameters:

- `limit` (Integer)
  - Maximum number of results to return
  - Default: Determined by pagination class settings
  - Must be positive integer (> 0)
  - If invalid or missing, uses default limit

- `offset` (Integer)
  - Number of results to skip before starting to return results
  - Default: `0`
  - Must be non-negative integer (>= 0)
  - If invalid or missing, defaults to 0

**Example Requests:**

- `GET /help-center/` - Get first page (default limit)
- `GET /help-center/?limit=10&offset=0` - Get first 10 entries
- `GET /help-center/?limit=10&offset=10` - Get next 10 entries

**Response (200 OK) - Entries exist:**

```json
{
  "success": true,
  "data": {
    "count": 25,
    "next": "http://example.com/api/v1/cms/help-center/?limit=10&offset=10",
    "previous": null,
    "results": [
      {
        "id": "01JDQKHELP0000000001",
        "name_ar": "مركز المساعدة",
        "name_en": "Help Center",
        "description_ar": "وصف مركز المساعدة بالعربية...",
        "description_en": "Help center description in English...",
        "media_file": "/api/v1/files/help_center/media/help_guide--a1b2c3d4-e5f6-7890-abcd-ef1234567890.pdf/download/",
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      },
      {
        "id": "01JDQKHELP0000000002",
        "name_ar": "دليل المستخدم",
        "name_en": "User Guide",
        "description_ar": "دليل المستخدم بالعربية...",
        "description_en": "User guide description in English...",
        "media_file": "/api/v1/files/help_center/media/user_guide--b2c3d4e5-f6g7-8901-bcde-f23456789012.pdf/download/",
        "created_at": "2024-01-02T00:00:00Z",
        "updated_at": "2024-01-02T00:00:00Z"
      },
      {
        "id": "01JDQKHELP0000000003",
        "name_ar": "مركز المساعدة بدون ملف",
        "name_en": "Help Center Without File",
        "description_ar": "وصف بدون ملف مرفق...",
        "description_en": "Description without attached file...",
        "media_file": null,
        "created_at": "2024-01-03T00:00:00Z",
        "updated_at": "2024-01-03T00:00:00Z"
      }
    ]
  }
}
```

**Response (200 OK) - No entries exist:**

```json
{
  "success": true,
  "data": {
    "count": 0,
    "next": null,
    "previous": null,
    "results": []
  }
}
```

**Pagination Response Fields:**

- `count`: Integer - Total number of help center entries available (before pagination)
- `next`: String or null - URL to the next page of results (null if no next page)
- `previous`: String or null - URL to the previous page of results (null if no previous page)
- `results`: Array - Paginated list of help center entry objects

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the help center entry
- `name_ar`: String - Name in Arabic (2-500 characters)
- `name_en`: String - Name in English (2-500 characters)
- `description_ar`: String - Description in Arabic (2-1000 characters)
- `description_en`: String - Description in English (2-1000 characters)
- `media_file`: String (nullable) - URL to download the PDF file (served via download proxy), or `null` if no file is attached
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

---

### 2. List Help Center Entries (Admin)

**GET** `/help-center/admin/`

**Authentication:** Not required (no permission required since public endpoints are open)

Returns all help center entries for admin interface with pagination, ordered by creation date (newest first). Same paginated format as public list endpoint.

**Query Parameters:**

Same pagination parameters as the public list endpoint:
- `limit` (Integer, optional) - Maximum number of results to return
- `offset` (Integer, optional, default: 0) - Number of results to skip

**Response (200 OK):**

Same paginated format as GET `/help-center/` with `count`, `next`, `previous`, and `results` fields.

---

### 3. Retrieve Single Help Center Entry (Admin)

**GET** `/help-center/admin/{id}/`

**Authentication:** Not required (no permission required since public endpoints are open)

Retrieve a single help center entry by its ID for admin interface.

**Parameters:**
- `id` (String, ULID) - The unique identifier of the help center entry

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKHELP0000000001",
    "name_ar": "مركز المساعدة",
    "name_en": "Help Center",
    "description_ar": "وصف مركز المساعدة بالعربية...",
    "description_en": "Help center description in English...",
    "media_file": "/api/v1/files/help_center/media/help_guide--a1b2c3d4-e5f6-7890-abcd-ef1234567890.pdf/download/",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Response (404 Not Found) - Entry not found:**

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

### 4. Create Help Center Entry

**POST** `/help-center/admin/`

**Authentication:** Required (JWT token)

**Permission:** `cms.helpcenter.write_helpcenter` with `EMPLOYEE` access context

Create a new help center entry.

**Request Body (multipart/form-data or JSON):**

**Example 1 - With media file (multipart/form-data):**

```
name_ar: "مركز المساعدة"
name_en: "Help Center"
description_ar: "وصف مركز المساعدة بالعربية..."
description_en: "Help center description in English..."
media_file: [File] (PDF file, max 10MB, optional)
```

**Example 2 - Without media file (JSON):**

```json
{
  "name_ar": "مركز المساعدة",
  "name_en": "Help Center",
  "description_ar": "وصف مركز المساعدة بالعربية...",
  "description_en": "Help center description in English..."
}
```

**Note:** Use `multipart/form-data` content type when including a file upload. Use `application/json` when creating without a file.

**Validation Rules:**

#### Required Fields:

- `name_ar` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 500 characters
  - Name in Arabic
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 500 characters."

- `name_en` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 500 characters
  - Name in English
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 500 characters."

- `description_ar` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 1000 characters
  - Description in Arabic
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 1000 characters."

- `description_en` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 1000 characters
  - Description in English
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 1000 characters."

- `media_file` (File, optional)
  - Optional - Can be omitted or set to `null` to remove existing file
  - File type: PDF only (if provided)
  - Maximum size: 10MB (if provided)
  - Error codes:
    - `max_file_size`: "The file size must not exceed 10 MB."
    - `invalid_mime_type`: "Invalid file type. Only the following types are allowed: PDF"

#### Read-Only Fields (Cannot be set in request):

- `id` - Help center entry identifier (automatically generated)
- `created_at` - Creation timestamp (automatically set)
- `updated_at` - Last update timestamp (automatically updated)

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKHELP0000000001",
    "name_ar": "مركز المساعدة",
    "name_en": "Help Center",
    "description_ar": "وصف مركز المساعدة بالعربية...",
    "description_en": "Help center description in English...",
    "media_file": "/api/v1/files/help_center/media/help_guide--a1b2c3d4-e5f6-7890-abcd-ef1234567890.pdf/download/",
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
        "attr": "description_en",
        "code": "max_length",
        "detail": "Ensure this field has no more than 1000 characters."
      },
      {
        "attr": "media_file",
        "code": "max_file_size",
        "detail": "The file size must not exceed 10 MB."
      }
    ]
  }
}
```

#### 400 Bad Request - Invalid file type:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "media_file",
        "code": "invalid_mime_type",
        "detail": "Invalid file type. Only the following types are allowed: PDF"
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

### 5. Update Help Center Entry (Full Update)

**PUT** `/help-center/admin/{id}/`

**Authentication:** Required (JWT token)

**Permission:** `cms.helpcenter.write_helpcenter` with `EMPLOYEE` access context

Fully update an existing help center entry. All fields must be provided.

**Parameters:**
- `id` (String, ULID) - The unique identifier of the help center entry

**Request Body (multipart/form-data or JSON):**

**Example 1 - Full update with file (multipart/form-data):**

```
name_ar: "مركز المساعدة المحدث"
name_en: "Updated Help Center"
description_ar: "وصف محدث بالعربية..."
description_en: "Updated description in English..."
media_file: [File] (PDF file, max 10MB, optional)
```

**Example 2 - Full update without file (JSON):**

```json
{
  "name_ar": "مركز المساعدة المحدث",
  "name_en": "Updated Help Center",
  "description_ar": "وصف محدث بالعربية...",
  "description_en": "Updated description in English..."
}
```

**Example 3 - Remove existing file (JSON):**

```json
{
  "name_ar": "مركز المساعدة المحدث",
  "name_en": "Updated Help Center",
  "description_ar": "وصف محدث بالعربية...",
  "description_en": "Updated description in English...",
  "media_file": null
}
```

**Note:** Use `multipart/form-data` content type when including a file upload. Use `application/json` when updating without a file or to remove an existing file.

**Validation Rules:** Same as create endpoint.

**Important:** 
- When updating with a new file, the old file is automatically deleted from storage asynchronously via Celery task.
- When setting `media_file` to `null`, the existing file is removed and deleted from storage asynchronously.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKHELP0000000001",
    "name_ar": "مركز المساعدة المحدث",
    "name_en": "Updated Help Center",
    "description_ar": "وصف محدث بالعربية...",
    "description_en": "Updated description in English...",
    "media_file": "/api/v1/files/help_center/media/updated_guide--c3d4e5f6-g7h8-9012-cdef-g34567890123.pdf/download/",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

**Error Responses:** Same as create endpoint, plus:

#### 404 Not Found - Entry not found:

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

### 6. Update Help Center Entry (Partial Update)

**PATCH** `/help-center/admin/{id}/`

**Authentication:** Required (JWT token)

**Permission:** `cms.helpcenter.write_helpcenter` with `EMPLOYEE` access context

Partially update an existing help center entry. Only provided fields will be updated.

**Parameters:**
- `id` (String, ULID) - The unique identifier of the help center entry

**Request Body (multipart/form-data or JSON):**

**Example 1 - Update text fields only (JSON):**

```json
{
  "name_en": "New Help Center Name",
  "description_en": "New description"
}
```

**Example 2 - Update file only (multipart/form-data):**

```
media_file: [File] (PDF file, max 10MB)
```

**Example 3 - Update multiple fields including file (multipart/form-data):**

```
name_en: "New Name"
description_en: "New Description"
media_file: [File] (PDF file, max 10MB)
```

**Example 4 - Remove existing file (JSON):**

```json
{
  "media_file": null
}
```

**Validation Rules:** Same as create endpoint, but only provided fields are validated.

**Important:** 
- When updating with a new file, the old file is automatically deleted from storage asynchronously via Celery task.
- To remove the file, send `media_file` as `null` in JSON request (backend clears the file reference and deletes the old file asynchronously).

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKHELP0000000001",
    "name_ar": "مركز المساعدة",
    "name_en": "New Help Center Name",
    "description_ar": "وصف مركز المساعدة بالعربية...",
    "description_en": "New description",
    "media_file": "/api/v1/files/help_center/media/new_file--d4e5f6g7-h8i9-0123-defg-h45678901234.pdf/download/",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

**Error Responses:** Same as PUT endpoint.

---

### 7. Delete Help Center Entry

**DELETE** `/help-center/admin/{id}/`

**Authentication:** Required (JWT token)

**Permission:** `cms.helpcenter.write_helpcenter` with `EMPLOYEE` access context

Delete an existing help center entry.

**Parameters:**
- `id` (String, ULID) - The unique identifier of the help center entry

**Important:** When deleting an entry, the associated PDF file is automatically deleted from storage asynchronously via Celery task.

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

#### 404 Not Found - Entry not found:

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

### 1. Retrieve All Help Center Entries (Public) with Pagination

```javascript
// Get first page
fetch("/api/v1/cms/help-center/?limit=10&offset=0")
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Total entries: ${data.data.count}`);
      console.log("Help Center Entries:", data.data.results);
      data.data.results.forEach((entry) => {
        console.log(`${entry.name_en}: ${entry.description_en}`);
        console.log(`PDF: ${entry.media_file}`);
      });
      // Check if there's a next page
      if (data.data.next) {
        console.log("Next page available:", data.data.next);
      }
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Create Help Center Entry

```javascript
const formData = new FormData();
formData.append("name_ar", "مركز المساعدة");
formData.append("name_en", "Help Center");
formData.append("description_ar", "وصف مركز المساعدة بالعربية...");
formData.append("description_en", "Help center description in English...");
formData.append("media_file", fileInput.files[0]); // PDF file from input

const token = "your-jwt-token";

fetch("/api/v1/cms/help-center/admin/", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
    // Don't set Content-Type header - browser will set it with boundary for multipart/form-data
  },
  body: formData,
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Help Center entry created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Update Help Center Entry (Full Update)

```javascript
const formData = new FormData();
formData.append("name_ar", "مركز المساعدة المحدث");
formData.append("name_en", "Updated Help Center");
formData.append("description_ar", "وصف محدث بالعربية...");
formData.append("description_en", "Updated description in English...");
formData.append("media_file", fileInput.files[0]); // New PDF file

const token = "your-jwt-token";
const entryId = "01JDQKHELP0000000001";

fetch(`/api/v1/cms/help-center/admin/${entryId}/`, {
  method: "PUT",
  headers: {
    Authorization: `Bearer ${token}`,
  },
  body: formData,
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Help Center entry updated:", data.data);
      // Old file is automatically deleted asynchronously
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Partial Update Help Center Entry (Text Only)

```javascript
const updateData = {
  name_en: "New Help Center Name",
  description_en: "New description",
};

const token = "your-jwt-token";
const entryId = "01JDQKHELP0000000001";

fetch(`/api/v1/cms/help-center/admin/${entryId}/`, {
  method: "PATCH",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(updateData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Help Center entry partially updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Partial Update Help Center Entry (File Only)

```javascript
const formData = new FormData();
formData.append("media_file", fileInput.files[0]); // New PDF file

const token = "your-jwt-token";
const entryId = "01JDQKHELP0000000001";

fetch(`/api/v1/cms/help-center/admin/${entryId}/`, {
  method: "PATCH",
  headers: {
    Authorization: `Bearer ${token}`,
  },
  body: formData,
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Help Center file updated:", data.data);
      // Old file is automatically deleted asynchronously
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5b. Remove Media File from Help Center Entry

```javascript
const token = "your-jwt-token";
const entryId = "01JDQKHELP0000000001";

fetch(`/api/v1/cms/help-center/admin/${entryId}/`, {
  method: "PATCH",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    media_file: null,
  }),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Media file removed:", data.data);
      console.log("media_file:", data.data.media_file); // Should be null
      // Old file is automatically deleted asynchronously
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 6. Delete Help Center Entry

```javascript
const token = "your-jwt-token";
const entryId = "01JDQKHELP0000000001";

fetch(`/api/v1/cms/help-center/admin/${entryId}/`, {
  method: "DELETE",
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => {
    if (response.status === 204) {
      console.log("Help Center entry deleted successfully");
      // Associated file is automatically deleted asynchronously
    } else {
      return response.json().then((data) => {
        console.error("Error:", data.error);
      });
    }
  });
```

### 7. Download PDF File

```javascript
// The media_file URL is a download proxy endpoint
const pdfUrl = "/api/v1/files/help_center/media/help_guide--a1b2c3d4-e5f6-7890-abcd-ef1234567890.pdf/download/";

// Open in new tab or download
window.open(pdfUrl, "_blank");

// Or trigger download
const link = document.createElement("a");
link.href = pdfUrl;
link.download = "help_guide.pdf";
link.click();
```

### 8. Paginate Through All Help Center Entries

```javascript
async function getAllHelpCenterEntries() {
  let allEntries = [];
  let offset = 0;
  const limit = 10;
  let hasMore = true;

  while (hasMore) {
    const response = await fetch(
      `/api/v1/cms/help-center/?limit=${limit}&offset=${offset}`
    );
    const data = await response.json();

    if (data.success) {
      allEntries = allEntries.concat(data.data.results);
      hasMore = data.data.next !== null;
      offset += limit;
    } else {
      console.error("Error:", data.error);
      break;
    }
  }

  console.log(`Retrieved ${allEntries.length} help center entries`);
  return allEntries;
}
```

---

## Validation Details

### Name Fields Validation

- **name_ar** (Arabic name):
  - **Required**: Yes
  - **Type**: String (CharField)
  - **Minimum length**: 2 characters
  - **Maximum length**: 500 characters
  - **Error codes**:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 500 characters."

- **name_en** (English name):
  - **Required**: Yes
  - **Type**: String (CharField)
  - **Minimum length**: 2 characters
  - **Maximum length**: 500 characters
  - **Error codes**:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 500 characters."

### Description Fields Validation

- **description_ar** (Arabic description):
  - **Required**: Yes
  - **Type**: String (TextField)
  - **Minimum length**: 2 characters
  - **Maximum length**: 1000 characters
  - **Error codes**:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 1000 characters."

- **description_en** (English description):
  - **Required**: Yes
  - **Type**: String (TextField)
  - **Minimum length**: 2 characters
  - **Maximum length**: 1000 characters
  - **Error codes**:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 1000 characters."

### Media File Validation

- **media_file** (PDF file):
  - **Required**: No (optional field)
  - **Type**: File (FileField) or null
  - **Allowed types**: PDF only (if provided)
  - **Maximum size**: 10MB (10,485,760 bytes) (if provided)
  - **Storage**: Files are stored in MinIO and served via download proxy
  - **Removing files**: Set to `null` in JSON request to remove an existing file
  - **Error codes**:
    - `max_file_size`: "The file size must not exceed 10 MB."
    - `invalid_mime_type`: "Invalid file type. Only the following types are allowed: PDF"

**Valid file examples:**
- `help_guide.pdf` (5MB)
- `user_manual.pdf` (8MB)
- `instructions.pdf` (10MB)

**Invalid file examples:**
- `help_guide.docx` (wrong file type - only PDF allowed)
- `help_guide.pdf` (15MB - exceeds 10MB limit)
- `help_guide.doc` (wrong file type)

---

## Notes

1. **File Upload**: All create and update endpoints that include a file require `multipart/form-data` content type. Do not set the `Content-Type` header manually when using `FormData` - the browser will automatically set it with the correct boundary.

2. **File Storage**: Files are stored in MinIO using `ProxiedS3DownloadStorage` and are served via a download proxy endpoint (`/api/v1/files/{path}/download/`). The file URL in responses points to this proxy endpoint.

3. **File Deletion**: 
   - When updating an entry with a new file, the old file is automatically deleted from MinIO asynchronously via Celery task
   - When deleting an entry, the associated file is automatically deleted from MinIO asynchronously via Celery task
   - File deletion happens in the background and does not block the API response

4. **Authentication**: 
   - Public GET endpoint (`/help-center/`) does not require authentication
   - Admin GET endpoints do not require authentication since public endpoints are already open
   - Admin write endpoints (POST, PUT, PATCH, DELETE) require authentication with JWT token and `EMPLOYEE` access context
   - Admin write endpoints require `cms.helpcenter.write_helpcenter` permission

5. **Pagination**: The list endpoints use limit/offset pagination:
   - Default limit is determined by the pagination class settings
   - Use `limit` and `offset` query parameters to control pagination
   - Response includes pagination metadata: `count`, `next`, `previous`, and `results`
   - `count` represents the total number of help center entries available
   - `next` and `previous` contain URLs to navigate between pages (null if no page exists)
   - `results` contains the paginated list of help center entry objects
   - Entries are ordered by creation date (newest first)

6. **Multilingual Support**: The API supports both English and Arabic for names and descriptions, allowing full bilingual content management.

7. **Read-only Fields**: `id`, `created_at`, and `updated_at` are automatically managed and cannot be set in requests.

8. **Response Format**: All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`

9. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, and `detail` for each error.

10. **Partial Updates**: PATCH endpoint allows updating only specific fields without requiring all fields. You can update text fields using JSON or update the file using multipart/form-data. To remove an existing file, send `media_file: null` in a JSON request.

11. **File URL Format**: The `media_file` field returns a download proxy URL in the format:
    `/api/v1/files/{path}/download/`
    The path includes the original filename (sanitized) with a UUID separator, allowing the frontend to extract the original filename.

12. **Datetime Format**: All datetime fields are in ISO 8601 format (UTC).

13. **ID Format**: Help center entry IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers).

14. **File Size Limit**: The maximum file size is 10MB. Files larger than this will be rejected with a validation error.

15. **File Type Restriction**: Only PDF files are allowed. Other file types (DOC, DOCX, PPT, PPTX, etc.) will be rejected with a validation error.

16. **Asynchronous File Deletion**: File deletion from MinIO happens asynchronously via Celery tasks, ensuring API responses are not blocked by storage operations. If file deletion fails, it will be retried automatically (up to 3 times).

17. **Filename Format**: When files are stored, the backend preserves the original filename and appends a UUID using the pattern:
    `{sanitized_original_name}--{uuid}.pdf`
    - Original name is sanitized (spaces and hyphens → underscores, non-alphanumeric removed)
    - The `--` separator is unique; frontend can split on it to recover the original name
    - Example: `"Help Guide 2024.pdf"` becomes `"Help_Guide_2024--e2f3c4d5-6789-4abc-8123-0fedcba98765.pdf"`

18. **Content-Type for File Uploads**: When uploading files, use `multipart/form-data`. When updating text fields only (without files) or removing files (setting `media_file` to `null`), you can use `application/json`.

19. **Optional Media File**: The `media_file` field is optional when creating or updating help center entries. You can create entries without a file, and you can remove existing files by setting `media_file` to `null` in a PATCH request. When a file is removed, the old file is automatically deleted from storage asynchronously.
