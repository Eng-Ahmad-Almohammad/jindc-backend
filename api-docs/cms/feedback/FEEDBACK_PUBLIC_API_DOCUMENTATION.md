# Feedback Public API Documentation

This document describes the public feedback endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/cms/` (exact base path may vary based on your Django URL configuration).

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

**No authentication required** - All public endpoints are accessible without authentication tokens.

These endpoints are designed for public users to submit feedback anonymously and do not require any authentication or permissions.

---

## Feedback Public Endpoints

### 1. Submit Feedback

**POST** `/feedback/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Allows anonymous public users to submit feedback. Each submission receives a unique reference number (format: `YYYY-NNN`, e.g., `2025-001`) for tracking purposes.

**Request Body:**

All fields are required.

```json
{
  "name": "John Doe",
  "email": "john.doe@example.com",
  "category": "01KFAVHTED6C4SZNRMVZMXHJH9",
  "subject": "Technical Issue with Dashboard",
  "feedback": "I encountered an error when trying to view the population dashboard. The chart is not loading properly."
}
```

**Request Field Descriptions:**

- `name` (String, required, max_length: 200)
  - Submitter's full name
  - Cannot be empty or whitespace-only
  - Leading and trailing whitespace is automatically trimmed
  - Error codes:
    - `required`: Field is missing
    - `blank`: Field is empty or contains only whitespace
    - `max_length`: Exceeds 200 characters

- `email` (String, required, max_length: 200)
  - Submitter's email address
  - Must be a valid email format
  - Error codes:
    - `required`: Field is missing
    - `invalid`: Invalid email format
    - `max_length`: Exceeds 200 characters

- `category` (String, required, ULID format)
  - ID of the feedback category
  - Must be a valid FeedbackCategory ID
  - Error codes:
    - `required`: Field is missing
    - `does_not_exist`: Category with given ID doesn't exist
    - `invalid`: Invalid ID format

- `subject` (String, required, max_length: 200)
  - Brief subject/title of the feedback
  - Cannot be empty or whitespace-only
  - Leading and trailing whitespace is automatically trimmed
  - Error codes:
    - `required`: Field is missing
    - `blank`: Field is empty or contains only whitespace
    - `max_length`: Exceeds 200 characters

- `feedback` (String, required, max_length: 5000)
  - Detailed feedback message
  - Cannot be empty or whitespace-only
  - Leading and trailing whitespace is automatically trimmed
  - Error codes:
    - `required`: Field is missing
    - `blank`: Field is empty or contains only whitespace
    - `max_length`: Exceeds 5000 characters

**Response (201 Created):**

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
      "name_en": "Suggestion",
      "name_ar": "اقتراح",
      "description_en": "General suggestions and recommendations",
      "description_ar": "اقتراحات وتوصيات عامة"
    },
    "subject": "Technical Issue with Dashboard",
    "feedback": "I encountered an error when trying to view the population dashboard. The chart is not loading properly.",
    "status": "open",
    "created_at": "2025-01-20T12:00:00Z"
  }
}
```

**Response Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the feedback
- `reference_number`: String - Customer-friendly ticket number in format `YYYY-NNN` (e.g., `2025-001`)
- `name`: String - Submitter's name (as provided)
- `email`: String - Submitter's email address (as provided)
- `category`: Object - Feedback category details
  - `id`: String (ULID) - Category identifier
  - `name_en`: String - Category name in English
  - `name_ar`: String - Category name in Arabic
  - `description_en`: String (nullable) - Category description in English
  - `description_ar`: String (nullable) - Category description in Arabic
- `subject`: String - Feedback subject (as provided)
- `feedback`: String - Feedback message (as provided)
- `status`: String - Current status: `"open"` (default) or `"closed"`
- `created_at`: String - ISO 8601 datetime when feedback was submitted

**Error Responses:**

#### 400 Bad Request - Validation Error:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "name",
        "code": "blank",
        "detail": "Name cannot be empty."
      },
      {
        "attr": "email",
        "code": "invalid",
        "detail": "Enter a valid email address."
      },
      {
        "attr": "category",
        "code": "does_not_exist",
        "detail": "Invalid pk \"invalid-id\" - object does not exist."
      }
    ]
  }
}
```

#### 400 Bad Request - Missing Required Fields:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "name",
        "code": "required",
        "detail": "This field is required."
      },
      {
        "attr": "email",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

#### 400 Bad Request - Field Length Exceeded:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "subject",
        "code": "max_length",
        "detail": "Subject cannot exceed 200 characters."
      },
      {
        "attr": "feedback",
        "code": "max_length",
        "detail": "Feedback cannot exceed 5000 characters."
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

### 2. List Feedback Categories

**GET** `/feedback/categories/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Returns all available feedback categories that users can choose from when submitting feedback. Categories are ordered alphabetically by English name.

**Query Parameters:** None

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "id": "01KFAVHTED6C4SZNRMVZMXHJH9",
      "name_en": "Suggestion",
      "name_ar": "اقتراح",
      "description_en": "General suggestions and recommendations",
      "description_ar": "اقتراحات وتوصيات عامة"
    },
    {
      "id": "01KFAVHTED5HTW7QVS5NS1FS0Q",
      "name_en": "Technical Error",
      "name_ar": "خطأ فني",
      "description_en": "Technical issues, bugs, or system errors",
      "description_ar": "مشاكل تقنية أو أخطاء في النظام"
    },
    {
      "id": "01KFAVHTEDPE497GN6Y67CKFDD",
      "name_en": "Inaccurate Data",
      "name_ar": "بيانات غير دقيقة",
      "description_en": "Reports of inaccurate or incorrect data",
      "description_ar": "تقارير عن بيانات غير دقيقة أو خاطئة"
    }
  ]
}
```

**Response Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the category
- `name_en`: String - Category name in English
- `name_ar`: String - Category name in Arabic
- `description_en`: String (nullable) - Category description in English
- `description_ar`: String (nullable) - Category description in Arabic

**Empty Response (200 OK):**

If no categories exist, an empty array is returned:

```json
{
  "success": true,
  "data": []
}
```

**Error Responses:**

This endpoint typically doesn't return error responses (4xx/5xx) for normal operations. However, server errors (5xx) may occur for unexpected issues:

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

## Example Use Cases

### 1. Get Available Categories

```javascript
fetch("/api/v1/cms/feedback/categories/", {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Available categories:", data.data);
      // Populate category dropdown in feedback form
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Submit Feedback

```javascript
const feedbackData = {
  name: "John Doe",
  email: "john.doe@example.com",
  category: "01KFAVHTED6C4SZNRMVZMXHJH9", // Suggestion category ID
  subject: "Technical Issue with Dashboard",
  feedback: "I encountered an error when trying to view the population dashboard. The chart is not loading properly.",
};

fetch("/api/v1/cms/feedback/", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
  },
  body: JSON.stringify(feedbackData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Feedback submitted successfully!");
      console.log("Reference number:", data.data.reference_number);
      // Show success message with reference number to user
      alert(`Thank you! Your feedback has been submitted. Reference: ${data.data.reference_number}`);
    } else {
      console.error("Validation errors:", data.error);
      // Display validation errors to user
      data.error.errors.forEach((error) => {
        console.error(`${error.attr}: ${error.detail}`);
      });
    }
  })
  .catch((error) => {
    console.error("Network error:", error);
  });
```

### 3. Submit Feedback with Form Validation

```javascript
function validateFeedbackForm(formData) {
  const errors = {};

  // Validate name
  if (!formData.name || !formData.name.trim()) {
    errors.name = "Name is required";
  } else if (formData.name.trim().length > 200) {
    errors.name = "Name cannot exceed 200 characters";
  }

  // Validate email
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  if (!formData.email) {
    errors.email = "Email is required";
  } else if (!emailRegex.test(formData.email)) {
    errors.email = "Invalid email format";
  } else if (formData.email.length > 200) {
    errors.email = "Email cannot exceed 200 characters";
  }

  // Validate category
  if (!formData.category) {
    errors.category = "Category is required";
  }

  // Validate subject
  if (!formData.subject || !formData.subject.trim()) {
    errors.subject = "Subject is required";
  } else if (formData.subject.trim().length > 200) {
    errors.subject = "Subject cannot exceed 200 characters";
  }

  // Validate feedback
  if (!formData.feedback || !formData.feedback.trim()) {
    errors.feedback = "Feedback is required";
  } else if (formData.feedback.trim().length > 5000) {
    errors.feedback = "Feedback cannot exceed 5000 characters";
  }

  return errors;
}

// Usage
const formData = {
  name: document.getElementById("name").value,
  email: document.getElementById("email").value,
  category: document.getElementById("category").value,
  subject: document.getElementById("subject").value,
  feedback: document.getElementById("feedback").value,
};

const validationErrors = validateFeedbackForm(formData);
if (Object.keys(validationErrors).length > 0) {
  // Display validation errors
  console.error("Validation errors:", validationErrors);
  return;
}

// Submit if validation passes
fetch("/api/v1/cms/feedback/", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
  },
  body: JSON.stringify(formData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Feedback submitted:", data.data.reference_number);
    } else {
      console.error("Server validation errors:", data.error);
    }
  });
```

### 4. Handle Feedback Submission with Error Display

```javascript
async function submitFeedback(feedbackData) {
  try {
    const response = await fetch("/api/v1/cms/feedback/", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(feedbackData),
    });

    const result = await response.json();

    if (result.success) {
      // Success - show reference number
      showSuccessMessage(
        `Feedback submitted successfully! Reference: ${result.data.reference_number}`,
      );
      return result.data;
    } else {
      // Validation errors
      const errorMessages = result.error.errors.map(
        (error) => `${error.attr}: ${error.detail}`,
      );
      showErrorMessage(errorMessages.join("\n"));
      return null;
    }
  } catch (error) {
    // Network or other errors
    showErrorMessage("Failed to submit feedback. Please try again.");
    console.error("Error:", error);
    return null;
  }
}
```

---

## Notes

1. **Public Access**: All endpoints do not require authentication. They are designed for public consumption.
2. **Anonymous Submission**: Users can submit feedback without creating an account or logging in.
3. **Reference Numbers**: Each feedback submission receives a unique reference number in the format `YYYY-NNN` (e.g., `2025-001`). This number increments per year and can be used by users to track their feedback.
4. **Auto-Generated Fields**: The following fields are automatically generated and cannot be set by the user:
   - `id`: ULID identifier
   - `reference_number`: Year-incremental ticket number
   - `status`: Always set to `"open"` initially
   - `created_at`: Timestamp of submission
5. **Field Trimming**: The `name`, `subject`, and `feedback` fields are automatically trimmed (leading and trailing whitespace removed) before validation.
6. **Status**: Feedback status starts as `"open"` and can be changed to `"closed"` by employees when they reply or resolve the feedback.
7. **Category Validation**: The `category` field must reference an existing FeedbackCategory ID. Use the `/feedback/categories/` endpoint to get valid category IDs.
8. **Ordering**: Categories are ordered alphabetically by English name (`name_en`).
9. **No Pagination**: The categories endpoint does not support pagination. All categories are returned in a single response.
10. **Read-Only Response Fields**: All fields in the response are read-only. Users cannot modify submitted feedback through this endpoint.
11. **Email Format**: The email field must be a valid email address format (standard email validation).
12. **Character Limits**:
    - `name`: Maximum 200 characters
    - `email`: Maximum 200 characters
    - `subject`: Maximum 200 characters
    - `feedback`: Maximum 5000 characters
13. All datetime fields are in ISO 8601 format (UTC)
14. Feedback and Category IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
15. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: {...}}`
    - Error responses: `{success: false, error: ...}`
16. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
17. **Reference Number Format**: Reference numbers follow the pattern `YYYY-NNN` where:
    - `YYYY` is the current year (e.g., `2025`)
    - `NNN` is a zero-padded 3-digit number starting from `001` for each year
    - Example: `2025-001`, `2025-002`, `2025-003`, etc.
    - The counter resets to `001` at the start of each new year
