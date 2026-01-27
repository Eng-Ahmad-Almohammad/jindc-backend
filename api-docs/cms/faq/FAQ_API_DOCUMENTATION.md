# FAQ API Documentation

This document describes the FAQ API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/cms/faq/` (exact base path may vary based on your Django URL configuration).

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
- **GET** `/faq/` - Public access (no authentication required)
- **GET** `/faq/admin/` - Public access (no authentication required)
- **GET** `/faq/admin/<pk>/` - Public access (no authentication required)
- **POST** `/faq/admin/` - Requires authentication with JWT token and `EMPLOYEE` access context
- **PUT/PATCH** `/faq/admin/<pk>/` - Requires authentication with JWT token and `EMPLOYEE` access context
- **DELETE** `/faq/admin/<pk>/` - Requires authentication with JWT token and `EMPLOYEE` access context

**Permission Required:**
- Create/Update/Delete endpoints require `cms.faq.write_faq` permission with `EMPLOYEE` access context

---

## FAQ Endpoints

### 1. List FAQs (Public)

**GET** `/faq/`

**Authentication:** Not required (public endpoint)

Retrieve all FAQs with pagination. Returns a paginated list of FAQs ordered by creation date (newest first).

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

- `GET /faq/` - Get first page (default limit)
- `GET /faq/?limit=10&offset=0` - Get first 10 FAQs
- `GET /faq/?limit=10&offset=10` - Get next 10 FAQs

**Response (200 OK) - With records:**

```json
{
  "success": true,
  "data": {
    "count": 25,
    "next": "http://example.com/api/v1/cms/faq/?limit=10&offset=10",
    "previous": null,
    "results": [
      {
        "id": "01JDQKFAQ0000000001",
        "question_ar": "ما هي الخدمات المتاحة؟",
        "question_en": "What services are available?",
        "answer_ar": "نوفر مجموعة متنوعة من الخدمات الإحصائية...",
        "answer_en": "We provide a variety of statistical services...",
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      },
      {
        "id": "01JDQKFAQ0000000002",
        "question_ar": "كيف يمكنني طلب البيانات؟",
        "question_en": "How can I request data?",
        "answer_ar": "يمكنك طلب البيانات من خلال...",
        "answer_en": "You can request data through...",
        "created_at": "2024-01-02T00:00:00Z",
        "updated_at": "2024-01-02T00:00:00Z"
      }
    ]
  }
}
```

**Response (200 OK) - No records:**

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

- `count`: Integer - Total number of FAQs available (before pagination)
- `next`: String or null - URL to the next page of results (null if no next page)
- `previous`: String or null - URL to the previous page of results (null if no previous page)
- `results`: Array - Paginated list of FAQ objects

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the FAQ
- `question_ar`: String - Question text in Arabic (2-500 characters)
- `question_en`: String - Question text in English (2-500 characters)
- `answer_ar`: String - Answer text in Arabic (2-5000 characters)
- `answer_en`: String - Answer text in English (2-5000 characters)
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

---

### 2. List FAQs (Admin)

**GET** `/faq/admin/`

**Authentication:** Not required (public endpoint, but intended for admin UI)

Retrieve all FAQs for admin interface with pagination. Returns the same paginated format as the public list endpoint.

**Query Parameters:**

Same pagination parameters as the public list endpoint:
- `limit` (Integer, optional) - Maximum number of results to return
- `offset` (Integer, optional, default: 0) - Number of results to skip

**Response (200 OK):**

Same paginated format as GET `/faq/` with `count`, `next`, `previous`, and `results` fields.

---

### 3. Create FAQ

**POST** `/faq/admin/`

**Authentication:** Required (JWT token)

**Permission:** `cms.faq.write_faq` with `EMPLOYEE` access context

Create a new FAQ entry.

**Request Body:**

```json
{
  "question_ar": "ما هي الخدمات المتاحة؟",
  "question_en": "What services are available?",
  "answer_ar": "نوفر مجموعة متنوعة من الخدمات الإحصائية...",
  "answer_en": "We provide a variety of statistical services..."
}
```

**Validation Rules:**

#### Required Fields:

- `question_ar` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 500 characters
  - Question text in Arabic
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 500 characters."

- `question_en` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 500 characters
  - Question text in English
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 500 characters."

- `answer_ar` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 5000 characters
  - Answer text in Arabic
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 5000 characters."

- `answer_en` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 5000 characters
  - Answer text in English
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 5000 characters."

#### Read-Only Fields (Cannot be set in request):

- `id` - FAQ identifier (automatically generated)
- `created_at` - Creation timestamp (automatically set)
- `updated_at` - Last update timestamp (automatically updated)

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKFAQ0000000001",
    "question_ar": "ما هي الخدمات المتاحة؟",
    "question_en": "What services are available?",
    "answer_ar": "نوفر مجموعة متنوعة من الخدمات الإحصائية...",
    "answer_en": "We provide a variety of statistical services...",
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
        "attr": "question_en",
        "code": "max_length",
        "detail": "Ensure this field has no more than 500 characters."
      },
      {
        "attr": "answer_ar",
        "code": "min_length",
        "detail": "Ensure this field has at least 2 characters."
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
        "attr": "question_ar",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

---

### 4. Retrieve FAQ

**GET** `/faq/admin/<pk>/`

**Authentication:** Not required (public endpoint)

**Parameters:**
- `pk` (String, ULID) - The unique identifier of the FAQ

Retrieve a specific FAQ by its ID.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKFAQ0000000001",
    "question_ar": "ما هي الخدمات المتاحة؟",
    "question_en": "What services are available?",
    "answer_ar": "نوفر مجموعة متنوعة من الخدمات الإحصائية...",
    "answer_en": "We provide a variety of statistical services...",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Responses:**

#### 404 Not Found - FAQ does not exist:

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

### 5. Update FAQ

**PUT** `/faq/admin/<pk>/` or **PATCH** `/faq/admin/<pk>/`

**Authentication:** Required (JWT token)

**Permission:** `cms.faq.write_faq` with `EMPLOYEE` access context

**Parameters:**
- `pk` (String, ULID) - The unique identifier of the FAQ

Update an existing FAQ. PUT requires all fields, PATCH allows partial updates.

**Request Body (PUT - all fields required):**

```json
{
  "question_ar": "ما هي الخدمات المتاحة؟",
  "question_en": "What services are available?",
  "answer_ar": "نوفر مجموعة متنوعة من الخدمات الإحصائية المحدثة...",
  "answer_en": "We provide a variety of updated statistical services..."
}
```

**Request Body (PATCH - partial update):**

```json
{
  "answer_en": "Updated answer text in English"
}
```

**Validation Rules:**

Same as Create endpoint - all field validation rules apply.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKFAQ0000000001",
    "question_ar": "ما هي الخدمات المتاحة؟",
    "question_en": "What services are available?",
    "answer_ar": "نوفر مجموعة متنوعة من الخدمات الإحصائية المحدثة...",
    "answer_en": "We provide a variety of updated statistical services...",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

**Error Responses:**

Same as Create endpoint, plus:

#### 404 Not Found - FAQ does not exist:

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

### 6. Delete FAQ

**DELETE** `/faq/admin/<pk>/`

**Authentication:** Required (JWT token)

**Permission:** `cms.faq.write_faq` with `EMPLOYEE` access context

**Parameters:**
- `pk` (String, ULID) - The unique identifier of the FAQ

Delete a FAQ entry.

**Response (204 No Content):**

Empty response body with 204 status code.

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

#### 404 Not Found - FAQ does not exist:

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

### 1. Retrieve All FAQs (Public) with Pagination

```javascript
// Get first page
fetch("/api/v1/cms/faq/?limit=10&offset=0")
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Total FAQs: ${data.data.count}`);
      console.log("FAQs:", data.data.results);
      data.data.results.forEach((faq) => {
        console.log(`Q: ${faq.question_en}`);
        console.log(`A: ${faq.answer_en}`);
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

### 1a. Paginate Through All FAQs

```javascript
async function getAllFAQs() {
  let allFAQs = [];
  let offset = 0;
  const limit = 10;
  let hasMore = true;

  while (hasMore) {
    const response = await fetch(
      `/api/v1/cms/faq/?limit=${limit}&offset=${offset}`
    );
    const data = await response.json();

    if (data.success) {
      allFAQs = allFAQs.concat(data.data.results);
      hasMore = data.data.next !== null;
      offset += limit;
    } else {
      console.error("Error:", data.error);
      break;
    }
  }

  console.log(`Retrieved ${allFAQs.length} FAQs`);
  return allFAQs;
}
```

### 2. Create FAQ

```javascript
const faqData = {
  question_ar: "ما هي الخدمات المتاحة؟",
  question_en: "What services are available?",
  answer_ar: "نوفر مجموعة متنوعة من الخدمات الإحصائية...",
  answer_en: "We provide a variety of statistical services...",
};

const token = "your-jwt-token";

fetch("/api/v1/cms/faq/admin/", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(faqData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("FAQ created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Update FAQ (Full Update)

```javascript
const updatedFAQData = {
  question_ar: "ما هي الخدمات المتاحة؟",
  question_en: "What services are available?",
  answer_ar: "نوفر مجموعة متنوعة من الخدمات الإحصائية المحدثة...",
  answer_en: "We provide a variety of updated statistical services...",
};

const token = "your-jwt-token";
const faqId = "01JDQKFAQ0000000001";

fetch(`/api/v1/cms/faq/admin/${faqId}/`, {
  method: "PUT",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(updatedFAQData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("FAQ updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Partial Update FAQ

```javascript
const partialUpdate = {
  answer_en: "Updated answer text in English only",
};

const token = "your-jwt-token";
const faqId = "01JDQKFAQ0000000001";

fetch(`/api/v1/cms/faq/admin/${faqId}/`, {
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
      console.log("FAQ partially updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Retrieve Single FAQ

```javascript
const faqId = "01JDQKFAQ0000000001";

fetch(`/api/v1/cms/faq/admin/${faqId}/`)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("FAQ:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 6. Delete FAQ

```javascript
const token = "your-jwt-token";
const faqId = "01JDQKFAQ0000000001";

fetch(`/api/v1/cms/faq/admin/${faqId}/`, {
  method: "DELETE",
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => {
    if (response.status === 204) {
      console.log("FAQ deleted successfully");
    } else {
      return response.json().then((data) => {
        console.error("Error:", data.error);
      });
    }
  });
```

### 7. Search FAQs by Question Text (with Pagination)

```javascript
async function searchFAQs(searchTerm, limit = 10) {
  let matchingFAQs = [];
  let offset = 0;
  let hasMore = true;

  while (hasMore) {
    const response = await fetch(
      `/api/v1/cms/faq/?limit=${limit}&offset=${offset}`
    );
    const data = await response.json();

    if (data.success) {
      const pageResults = data.data.results.filter(
        (faq) =>
          faq.question_en.toLowerCase().includes(searchTerm.toLowerCase()) ||
          faq.answer_en.toLowerCase().includes(searchTerm.toLowerCase())
      );
      matchingFAQs = matchingFAQs.concat(pageResults);
      hasMore = data.data.next !== null;
      offset += limit;
    } else {
      console.error("Error:", data.error);
      break;
    }
  }

  console.log(`Found ${matchingFAQs.length} matching FAQs`);
  return matchingFAQs;
}

// Usage
searchFAQs("services").then((results) => {
  console.log("Matching FAQs:", results);
});
```

---

## Validation Details

### Question Fields Validation

- **question_ar** (Arabic question):
  - **Required**: Yes
  - **Type**: String (CharField)
  - **Minimum length**: 2 characters
  - **Maximum length**: 500 characters
  - **Error codes**:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 500 characters."

- **question_en** (English question):
  - **Required**: Yes
  - **Type**: String (CharField)
  - **Minimum length**: 2 characters
  - **Maximum length**: 500 characters
  - **Error codes**:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 500 characters."

### Answer Fields Validation

- **answer_ar** (Arabic answer):
  - **Required**: Yes
  - **Type**: String (TextField)
  - **Minimum length**: 2 characters
  - **Maximum length**: 5000 characters
  - **Error codes**:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 5000 characters."

- **answer_en** (English answer):
  - **Required**: Yes
  - **Type**: String (TextField)
  - **Minimum length**: 2 characters
  - **Maximum length**: 5000 characters
  - **Error codes**:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 5000 characters."

---

## Notes

1. **No Limit on FAQs**: There is no limit on the number of FAQs that can be created. You can create as many FAQ entries as needed.

2. **Authentication**: 
   - GET endpoints are public and do not require authentication
   - POST, PUT, PATCH, and DELETE endpoints require authentication with JWT token and `EMPLOYEE` access context
   - POST, PUT, PATCH, and DELETE endpoints require `cms.faq.write_faq` permission

3. **Read-only Fields**: `id`, `created_at`, and `updated_at` are automatically managed and cannot be set in requests.

4. **Multilingual Support**: The API supports both English and Arabic for questions and answers.

5. **Response Format**: All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`

6. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, and `detail` for each error.

7. **Pagination**: The list endpoints use limit/offset pagination:
   - Default limit is determined by the pagination class settings
   - Use `limit` and `offset` query parameters to control pagination
   - Response includes pagination metadata: `count`, `next`, `previous`, and `results`
   - `count` represents the total number of FAQs available
   - `next` and `previous` contain URLs to navigate between pages (null if no page exists)
   - `results` contains the paginated list of FAQ objects
   - FAQs are ordered by creation date (newest first)

8. **Partial Updates**: PATCH endpoint allows partial updates (only provided fields are updated), while PUT requires all fields.

9. **Delete Endpoint**: DELETE endpoint returns 204 No Content status with empty response body on success.

10. **Datetime Format**: All datetime fields are in ISO 8601 format (UTC).

11. **ID Format**: FAQ IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers).

12. **Character Limits**: 
    - Questions: 2-500 characters (CharField)
    - Answers: 2-5000 characters (TextField)

13. **Field Types**: 
    - Question fields use CharField (suitable for shorter text up to 500 characters)
    - Answer fields use TextField (suitable for longer text up to 5000 characters)

14. **Ordering**: FAQs are ordered by creation date in descending order (newest first) by default.
