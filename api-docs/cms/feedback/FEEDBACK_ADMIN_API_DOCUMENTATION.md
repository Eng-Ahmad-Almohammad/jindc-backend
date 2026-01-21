# Feedback Admin API Documentation

This document describes the admin feedback endpoints and their validation rules. These endpoints are for employees to manage and reply to feedback submissions.

## Base URL

All endpoints are under `/api/v1/cms/feedback/` (exact base path may vary based on your Django URL configuration).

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

**Authentication Required** - All admin endpoints require authentication with JWT tokens.

**Access Context:** All endpoints require `EMPLOYEE` access context.

**Permissions Required:**
- List feedback: `cms.feedback.read_feedback` with `EMPLOYEE` context
- Export feedback (CSV): `cms.feedback.export_feedback` with `EMPLOYEE` context
- Reply to feedback: `cms.feedback.write_feedback` with `EMPLOYEE` context

---

## Feedback Admin Endpoints

### 1. List Feedback

**GET** `/feedback/admin/`

**Authentication:** Required (JWT token)

**Permission:** `cms.feedback.read_feedback` with `EMPLOYEE` access context

Returns a paginated list of all feedback submissions with comprehensive details including replies and employee information. Supports filtering, searching, and pagination.

**Query Parameters:**

- `limit` (Integer, optional, default: 20)
  - Number of results to return per page
  - Maximum value is typically 100
  - Error codes:
    - `invalid`: Invalid integer value

- `offset` (Integer, optional, default: 0)
  - Number of results to skip
  - Used for pagination
  - Error codes:
    - `invalid`: Invalid integer value

- `status` (String, optional)
  - Filter by feedback status
  - Valid values: `"open"` or `"closed"`
  - Error codes:
    - `invalid_choice`: Invalid status value

- `category` (String, optional, ULID format)
  - Filter by feedback category ID
  - Must be a valid FeedbackCategory ID
  - Error codes:
    - `invalid`: Invalid ID format

- `search` (String, optional)
  - Search term to filter feedback
  - Searches in: `name`, `email`, `reference_number`
  - Case-insensitive partial match
  - Error codes: None (empty string is ignored)

- `created_after` (DateTime, optional, ISO 8601 format)
  - Filter feedback created after this date/time
  - Format: `YYYY-MM-DDTHH:MM:SSZ` or `YYYY-MM-DDTHH:MM:SS+HH:MM`
  - Example: `2025-01-01T00:00:00Z`
  - Error codes:
    - `invalid`: Invalid datetime format

- `created_before` (DateTime, optional, ISO 8601 format)
  - Filter feedback created before this date/time
  - Format: `YYYY-MM-DDTHH:MM:SSZ` or `YYYY-MM-DDTHH:MM:SS+HH:MM`
  - Example: `2025-01-31T23:59:59Z`
  - Error codes:
    - `invalid`: Invalid datetime format

**Example Request:**

```
GET /api/v1/cms/feedback/admin/?limit=10&offset=0&status=open&search=john
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 45,
    "next": "http://example.com/api/v1/cms/feedback/admin/?limit=10&offset=10",
    "previous": null,
    "results": [
      {
        "id": "01KFAVHJY1SJHZZEVMMFNN09D3",
        "reference_number": "2025-001",
        "name": "John Doe",
        "email": "john.doe@example.com",
        "category": {
          "id": "01KFAVHTED6C4SZNRMVZMXHJH9",
          "name_en": "Technical Error",
          "name_ar": "خطأ فني",
          "description_en": "Technical issues, bugs, or system errors",
          "description_ar": "مشاكل تقنية أو أخطاء في النظام"
        },
        "subject": "Technical Issue with Dashboard",
        "feedback": "I encountered an error when trying to view the population dashboard. The chart is not loading properly.",
        "status": "open",
        "employee": null,
        "reply": null,
        "created_at": "2025-01-20T12:00:00Z",
        "updated_at": "2025-01-20T12:00:00Z",
        "replied_at": null
      },
      {
        "id": "01KFAVHJY1SJHZZEVMMFNN09D4",
        "reference_number": "2025-002",
        "name": "Jane Smith",
        "email": "jane.smith@example.com",
        "category": {
          "id": "01KFAVHTED5HTW7QVS5NS1FS0Q",
          "name_en": "Suggestion",
          "name_ar": "اقتراح",
          "description_en": "General suggestions and recommendations",
          "description_ar": "اقتراحات وتوصيات عامة"
        },
        "subject": "Feature Request",
        "feedback": "It would be great to add export functionality to the dashboard.",
        "status": "closed",
        "employee": {
          "id": "01JDQKUSER000000000001",
          "email": "employee@example.com",
          "full_name": "Support Employee",
          "phone_number": "+962791234567",
          "identity_number": null,
          "is_active": true,
          "created_at": "2024-01-01T00:00:00Z",
          "updated_at": "2024-01-01T00:00:00Z"
        },
        "reply": "Thank you for your suggestion. We will consider adding this feature in a future update.",
        "created_at": "2025-01-19T10:30:00Z",
        "updated_at": "2025-01-20T14:15:00Z",
        "replied_at": "2025-01-20T14:15:00Z"
      }
    ]
  }
}
```

**Response Field Descriptions:**

- `count`: Integer - Total number of feedback items matching the filters (across all pages)
- `next`: String (nullable) - URL to the next page of results, or `null` if this is the last page
- `previous`: String (nullable) - URL to the previous page of results, or `null` if this is the first page
- `results`: Array - List of feedback items for the current page

**Feedback Item Fields:**

- `id`: String (ULID) - Unique identifier for the feedback
- `reference_number`: String - Customer-friendly ticket number in format `YYYY-NNN` (e.g., `2025-001`)
- `name`: String - Submitter's name
- `email`: String - Submitter's email address
- `category`: Object - Feedback category details
  - `id`: String (ULID) - Category identifier
  - `name_en`: String - Category name in English
  - `name_ar`: String - Category name in Arabic
  - `description_en`: String (nullable) - Category description in English
  - `description_ar`: String (nullable) - Category description in Arabic
- `subject`: String - Feedback subject
- `feedback`: String - Feedback message
- `status`: String - Current status: `"open"` or `"closed"`
- `employee`: Object (nullable) - Employee who replied to the feedback
  - `id`: String (ULID) - Employee user ID
  - `email`: String (nullable) - Employee email address
  - `full_name`: String - Employee full name
  - `phone_number`: String (nullable) - Employee phone number
  - `identity_number`: String (nullable) - Employee identity number
  - `is_active`: Boolean - Whether the employee account is active
  - `created_at`: String - ISO 8601 datetime when employee account was created
  - `updated_at`: String - ISO 8601 datetime when employee account was last updated
- `reply`: String (nullable) - Employee reply text, or `null` if no reply yet
- `created_at`: String - ISO 8601 datetime when feedback was submitted
- `updated_at`: String - ISO 8601 datetime when feedback was last updated
- `replied_at`: String (nullable) - ISO 8601 datetime when feedback was replied to, or `null` if not replied

**Empty Results (200 OK):**

If no feedback matches the filters, an empty results array is returned:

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

#### 400 Bad Request - Invalid query parameters:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "status",
        "code": "invalid_choice",
        "detail": "\"invalid_status\" is not a valid choice."
      },
      {
        "attr": "limit",
        "code": "invalid",
        "detail": "A valid integer is required."
      }
    ]
  }
}
```

#### 500 Internal Server Error:

```json
{
  "success": false,
  "error": {
    "type": "server_error",
    "errors": [
      {
        "attr": null,
        "code": "server_error",
        "detail": "A server error occurred."
      }
    ]
  }
}
```

---

### 1b. Export Feedback (CSV)

**GET** `/feedback/admin/export/csv/`

**Authentication:** Required (JWT token)

**Permission:** `cms.feedback.export_feedback` with `EMPLOYEE` access context

Exports feedback as a **CSV attachment**. This endpoint is implemented as a **streaming response** to support very large datasets without loading all rows into memory.

**Query Parameters:**

Supports the same filters as **List Feedback**:
- `status` (String, optional): `"open"` or `"closed"`
- `category` (String, optional): FeedbackCategory ID
- `search` (String, optional): searches in `name`, `email`, `reference_number`
- `created_after` (DateTime, optional, ISO 8601)
- `created_before` (DateTime, optional, ISO 8601)

**Notes:**
- Pagination params like `limit`/`offset` are **not used** for export.
- Prefer filtering by status/date range when exporting large datasets.

**Example Request:**

```
GET /api/v1/cms/feedback/admin/export/csv/?status=open&created_after=2025-01-01T00:00:00Z
```

**Response (200 OK):**

- Content-Type: `text/csv`
- Content-Disposition: `attachment; filename="feedback_export_YYYYMMDD_HHMMSS.csv"`

---

### 2. Reply to Feedback

**PATCH/PUT** `/feedback/admin/<feedback_id>/reply/`

**Authentication:** Required (JWT token)

**Permission:** `cms.feedback.write_feedback` with `EMPLOYEE` access context

Allows employees to reply to feedback submissions. When a reply is added:
- The feedback status is automatically set to `"closed"`
- The `employee` field is set to the current authenticated user
- The `replied_at` timestamp is automatically set
- An email notification is sent to the feedback submitter
- The reply is only saved if the email is sent successfully (prevents false negatives)

**URL Parameters:**

- `feedback_id` (String, required, ULID format)
  - The ID of the feedback to reply to
  - Must be a valid Feedback ID
  - Error codes:
    - `not_found`: Feedback with given ID doesn't exist

**Request Body:**

```json
{
  "reply": "Thank you for your feedback. We have resolved this issue and the dashboard should now work correctly."
}
```

**Request Field Descriptions:**

- `reply` (String, required, max_length: 5000)
  - Employee's reply message to the feedback submitter
  - Cannot be empty or whitespace-only
  - Leading and trailing whitespace is automatically trimmed
  - The reply text is sent as-is to the submitter (no translation or modification)
  - Error codes:
    - `required`: Field is missing
    - `blank`: Field is empty or contains only whitespace
    - `max_length`: Exceeds 5000 characters

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01KFAVHJY1SJHZZEVMMFNN09D3",
    "reference_number": "2025-001",
    "name": "John Doe",
    "email": "john.doe@example.com",
    "category": {
      "id": "01KFAVHTED6C4SZNRMVZMXHJH9",
      "name_en": "Technical Error",
      "name_ar": "خطأ فني",
      "description_en": "Technical issues, bugs, or system errors",
      "description_ar": "مشاكل تقنية أو أخطاء في النظام"
    },
    "subject": "Technical Issue with Dashboard",
    "feedback": "I encountered an error when trying to view the population dashboard. The chart is not loading properly.",
    "status": "closed",
    "employee": {
      "id": "01JDQKUSER000000000001",
      "email": "employee@example.com",
      "full_name": "Support Employee",
      "phone_number": "+962791234567",
      "identity_number": null,
      "is_active": true,
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    "reply": "Thank you for your feedback. We have resolved this issue and the dashboard should now work correctly.",
    "created_at": "2025-01-20T12:00:00Z",
    "updated_at": "2025-01-20T15:30:00Z",
    "replied_at": "2025-01-20T15:30:00Z"
  }
}
```

**Response Field Descriptions:**

All fields are the same as in the list endpoint response. The response includes the updated feedback with:
- `status`: Automatically set to `"closed"`
- `employee`: Set to the current authenticated user
- `reply`: The reply text that was added
- `replied_at`: Timestamp when the reply was added
- `updated_at`: Updated timestamp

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

#### 404 Not Found - Feedback does not exist:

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

#### 400 Bad Request - Validation Error:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "reply",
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
        "attr": "reply",
        "code": "blank",
        "detail": "Reply cannot be empty."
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
        "attr": "reply",
        "code": "max_length",
        "detail": "Reply cannot exceed 5000 characters."
      }
    ]
  }
}
```

#### 500 Internal Server Error - Email sending failed:

```json
{
  "success": false,
  "error": {
    "type": "server_error",
    "errors": [
      {
        "attr": null,
        "code": "server_error",
        "detail": "Failed to send email notification. Please try again."
      }
    ]
  }
}
```

**Note:** If email sending fails, the reply is NOT saved to the database. This prevents false negative situations where a reply is saved but the submitter is not notified. The employee should retry the request.

#### 500 Internal Server Error - General server error:

```json
{
  "success": false,
  "error": {
    "type": "server_error",
    "errors": [
      {
        "attr": null,
        "code": "server_error",
        "detail": "A server error occurred."
      }
    ]
  }
}
```

---

## Example Use Cases

### 1. List All Open Feedback

```javascript
const token = "your-jwt-token";

fetch("/api/v1/cms/feedback/admin/?status=open&limit=20&offset=0", {
  method: "GET",
  headers: {
    "Authorization": `Bearer ${token}`,
    "Content-Type": "application/json",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Total feedback:", data.data.count);
      console.log("Feedback items:", data.data.results);
      // Display feedback list in admin interface
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Search Feedback by Reference Number

```javascript
const token = "your-jwt-token";
const referenceNumber = "2025-001";

fetch(`/api/v1/cms/feedback/admin/?search=${referenceNumber}`, {
  method: "GET",
  headers: {
    "Authorization": `Bearer ${token}`,
    "Content-Type": "application/json",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const feedback = data.data.results.find(
        (item) => item.reference_number === referenceNumber,
      );
      if (feedback) {
        console.log("Found feedback:", feedback);
      } else {
        console.log("Feedback not found");
      }
    }
  });
```

### 3. Filter Feedback by Date Range

```javascript
const token = "your-jwt-token";
const startDate = "2025-01-01T00:00:00Z";
const endDate = "2025-01-31T23:59:59Z";

fetch(
  `/api/v1/cms/feedback/admin/?created_after=${startDate}&created_before=${endDate}`,
  {
    method: "GET",
    headers: {
      "Authorization": `Bearer ${token}`,
      "Content-Type": "application/json",
    },
  },
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Found ${data.data.count} feedback items in date range`);
    }
  });
```

### 4. Reply to Feedback

```javascript
const token = "your-jwt-token";
const feedbackId = "01KFAVHJY1SJHZZEVMMFNN09D3";
const replyText = "Thank you for your feedback. We have resolved this issue.";

fetch(`/api/v1/cms/feedback/admin/${feedbackId}/reply/`, {
  method: "PATCH",
  headers: {
    "Authorization": `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    reply: replyText,
  }),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Reply sent successfully!");
      console.log("Feedback status:", data.data.status); // Should be "closed"
      console.log("Replied at:", data.data.replied_at);
      // Show success message to employee
    } else {
      if (data.error.errors[0].detail.includes("email")) {
        // Email failed - show retry message
        console.error("Email failed. Please retry.");
      } else {
        // Other validation errors
        console.error("Validation errors:", data.error);
      }
    }
  })
  .catch((error) => {
    console.error("Network error:", error);
  });
```

### 5. Paginate Through Feedback

```javascript
const token = "your-jwt-token";

async function fetchAllFeedback(filters = {}) {
  let allFeedback = [];
  let offset = 0;
  const limit = 20;
  let hasMore = true;

  while (hasMore) {
    const queryParams = new URLSearchParams({
      limit: limit.toString(),
      offset: offset.toString(),
      ...filters,
    });

    const response = await fetch(
      `/api/v1/cms/feedback/admin/?${queryParams}`,
      {
        method: "GET",
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json",
        },
      },
    );

    const data = await response.json();

    if (data.success) {
      allFeedback = allFeedback.concat(data.data.results);
      hasMore = data.data.next !== null;
      offset += limit;
    } else {
      console.error("Error:", data.error);
      break;
    }
  }

  return allFeedback;
}

// Usage
fetchAllFeedback({ status: "open" }).then((feedback) => {
  console.log(`Fetched ${feedback.length} open feedback items`);
});
```

### 6. Handle Reply with Error Retry

```javascript
async function replyToFeedback(feedbackId, replyText, maxRetries = 3) {
  const token = "your-jwt-token";

  for (let attempt = 1; attempt <= maxRetries; attempt++) {
    try {
      const response = await fetch(
        `/api/v1/cms/feedback/admin/${feedbackId}/reply/`,
        {
          method: "PATCH",
          headers: {
            "Authorization": `Bearer ${token}`,
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ reply: replyText }),
        },
      );

      const data = await response.json();

      if (data.success) {
        return { success: true, data: data.data };
      }

      // Check if it's an email error
      if (
        data.error.errors[0].detail.includes("email") ||
        data.error.errors[0].detail.includes("Failed to send")
      ) {
        if (attempt < maxRetries) {
          console.log(`Email failed, retrying (attempt ${attempt + 1})...`);
          await new Promise((resolve) => setTimeout(resolve, 1000 * attempt)); // Exponential backoff
          continue;
        }
      }

      return { success: false, error: data.error };
    } catch (error) {
      if (attempt < maxRetries) {
        console.log(`Network error, retrying (attempt ${attempt + 1})...`);
        await new Promise((resolve) => setTimeout(resolve, 1000 * attempt));
        continue;
      }
      return { success: false, error: error.message };
    }
  }
}

// Usage
replyToFeedback("01KFAVHJY1SJHZZEVMMFNN09D3", "Thank you for your feedback.")
  .then((result) => {
    if (result.success) {
      console.log("Reply sent successfully!");
    } else {
      console.error("Failed to send reply:", result.error);
    }
  });
```

---

## Notes

1. **Authentication Required**: All admin endpoints require JWT authentication with `EMPLOYEE` access context.

2. **Permissions**: 
   - List endpoint requires `cms.feedback.read_feedback` permission
   - Reply endpoint requires `cms.feedback.write_feedback` permission

3. **Pagination**: The list endpoint uses limit/offset pagination:
   - Default limit: 20 items per page
   - Use `limit` and `offset` query parameters
   - Response includes `count`, `next`, `previous`, and `results`

4. **Ordering**: Feedback items are ordered by `created_at` in descending order (newest first).

5. **Filtering**: Multiple filters can be combined:
   - `status` + `category` + `created_after` + `created_before`
   - All filters are applied with AND logic

6. **Search**: The `search` parameter searches across:
   - `name` (submitter's name)
   - `email` (submitter's email)
   - `reference_number` (ticket reference number)
   - Search is case-insensitive and uses partial matching

7. **Reply Behavior**:
   - When a reply is added, status is automatically set to `"closed"`
   - The `employee` field is automatically set to the current authenticated user
   - The `replied_at` timestamp is automatically set
   - An email notification is sent to the feedback submitter
   - The reply is only saved if the email is sent successfully

8. **Email Notification**: 
   - Email is sent to the feedback submitter's email address
   - Email includes the reply text as-is (no translation or modification)
   - If email fails, the reply is NOT saved (prevents false negatives)
   - Employee should retry if email fails

9. **Status Management**: 
   - Status cannot be manually changed through the reply endpoint
   - Status is automatically set to `"closed"` when a reply is added
   - Use the list endpoint to filter by status

10. **Read-Only Fields**: All response fields are read-only. Feedback data cannot be modified except through the reply endpoint.

11. **Character Limits**:
    - `reply`: Maximum 5000 characters
    - Reply text is trimmed (leading/trailing whitespace removed)

12. **DateTime Formats**: All datetime fields are in ISO 8601 format (UTC)

13. **IDs**: All IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)

14. **Response Wrapping**: All responses are wrapped by middleware:
    - Success responses: `{success: true, data: {...}}`
    - Error responses: `{success: false, error: ...}`

15. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error

16. **Email Language**: The reply text is sent to the submitter exactly as written by the employee, preserving the original language (Arabic, English, or mixed)

17. **Employee Information**: The `employee` field in responses includes full user details (id, email, full_name, phone_number, etc.) for the employee who replied

19. **Null Values**: 
    - `employee`: `null` if no reply has been added yet
    - `reply`: `null` if no reply has been added yet
    - `replied_at`: `null` if no reply has been added yet

20. **Category Information**: Category details are included as nested objects with both English and Arabic names and descriptions
