# Contact Us API Documentation

This document describes the Contact Us API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/cms/contact-us/` (exact base path may vary based on your Django URL configuration).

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
- **GET** `/contact-us/` - Public access (no authentication required)
- **POST** `/contact-us/admin/` - Requires authentication with JWT token and `EMPLOYEE` access context

**Permission Required:**
- Create/Update endpoint requires `cms.contactus.write_contactus` permission with `EMPLOYEE` access context

---

## Contact Us Endpoints

### 1. List Contact Us Information

**GET** `/contact-us/`

**Authentication:** Not required (public endpoint)

Retrieve the Contact Us information. Since this is a singleton model, it returns either the single record or an empty list if no record exists.

**Response (200 OK) - Record exists:**

```json
{
  "success": true,
  "data": [
    {
      "id": "01JDQKCONTACT0000000001",
      "phone_number": "+962791234567",
      "email": "contact@example.com",
      "address_ar": "عمان، الأردن",
      "address_en": "Amman, Jordan",
      "working_days_en": "Sunday - Thursday",
      "working_days_ar": "الأحد - الخميس",
      "working_hours": "09:00 - 17:00",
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

- `id`: String (ULID) - Unique identifier for the Contact Us record
- `phone_number`: String - Contact phone number (Jordanian format)
- `email`: String - Contact email address
- `address_ar`: String - Physical address in Arabic
- `address_en`: String - Physical address in English
- `working_days_en`: String - Working days in English (e.g., "Sunday - Thursday")
- `working_days_ar`: String - Working days in Arabic (e.g., "الأحد - الخميس")
- `working_hours`: String - Working hours in 24-hour format (e.g., "09:00 - 17:00")
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

---

### 2. Create or Update Contact Us Information (Upsert)

**POST** `/contact-us/admin/`

**Authentication:** Required (JWT token)

**Permission:** `cms.contactus.write_contactus` with `EMPLOYEE` access context

Create or update the Contact Us information. Since this is a singleton model:
- If no record exists, a new one will be created (returns 201 Created)
- If a record already exists, it will be updated (returns 200 OK)

**Request Body:**

```json
{
  "phone_number": "+962791234567",
  "email": "contact@example.com",
  "address_ar": "عمان، الأردن",
  "address_en": "Amman, Jordan",
  "working_days_en": "Sunday - Thursday",
  "working_days_ar": "الأحد - الخميس",
  "working_hours": "09:00 - 17:00"
}
```

**Validation Rules:**

#### Required Fields:

- `phone_number` (String)
  - Required
  - Maximum length: 200 characters
  - Must be a valid Jordanian phone number
  - Format: `+962(79|78|77)` followed by 7 digits
  - Valid examples: `+962791234567`, `+962781234567`, `+962771234567`
  - Error codes:
    - `invalid`: "Phone number is required." or "Phone number must be a valid Jordanian number. Format: +962(79|78|77) followed by 7 digits. Example: +962791234567"

- `email` (String)
  - Required
  - Maximum length: 200 characters
  - Must be a valid email address
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Enter a valid email address."
    - `max_length`: "Ensure this field has no more than 200 characters."

- `address_ar` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 255 characters
  - Physical address in Arabic
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 255 characters."

- `address_en` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 255 characters
  - Physical address in English
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 255 characters."

- `working_days_en` (String)
  - Required
  - Maximum length: 255 characters
  - Working days in English
  - Format: `"Day1 - Day2"` (e.g., `"Sunday - Thursday"`)
  - Valid day names: Sunday, Monday, Tuesday, Wednesday, Thursday, Friday, Saturday
  - Must contain exactly two day names separated by `" - "`
  - Error codes:
    - `invalid`: "Working days (English) is required." or "Working days must be in the format 'Day1 - Day2'. Example: 'Sunday - Thursday'" or "'{day}' is not a valid day name. Valid days: Sunday, Monday, Tuesday, Wednesday, Thursday, Friday, Saturday"

- `working_days_ar` (String)
  - Required
  - Maximum length: 255 characters
  - Working days in Arabic
  - Format: `"Day1 - Day2"` (e.g., `"الأحد - الخميس"`)
  - Valid day names: الأحد, الإثنين, الثلاثاء, الأربعاء, الخميس, الجمعة, السبت
  - Must contain exactly two day names separated by `" - "`
  - Error codes:
    - `invalid`: "Working days (Arabic) is required." or "Working days must be in the format 'Day1 - Day2'. Example: 'الأحد - الخميس'" or "'{day}' is not a valid day name. Valid days: الأحد, الإثنين, الثلاثاء, الأربعاء, الخميس, الجمعة, السبت"

- `working_hours` (String)
  - Required
  - Maximum length: 255 characters
  - Working hours in 24-hour format
  - Format: `"HH:MM - HH:MM"` (e.g., `"09:00 - 17:00"`)
  - Hours: 00-23, Minutes: 00-59
  - Must contain exactly two times separated by `" - "`
  - Error codes:
    - `invalid`: "Working hours is required." or "Working hours must be in the format 'HH:MM - HH:MM' (24-hour format). Example: '09:00 - 17:00'" or "'{time}' is not a valid time format. Format must be 'HH:MM' in 24-hour format (00:00 - 23:59). Example: '09:00'"

#### Read-Only Fields (Cannot be set in request):

- `id` - Contact Us identifier (automatically generated)
- `created_at` - Creation timestamp (automatically set)
- `updated_at` - Last update timestamp (automatically updated)

**Response (201 Created) - New record created:**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKCONTACT0000000001",
    "phone_number": "+962791234567",
    "email": "contact@example.com",
    "address_ar": "عمان، الأردن",
    "address_en": "Amman, Jordan",
    "working_days_en": "Sunday - Thursday",
    "working_days_ar": "الأحد - الخميس",
    "working_hours": "09:00 - 17:00",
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
    "id": "01JDQKCONTACT0000000001",
    "phone_number": "+962791234567",
    "email": "contact@example.com",
    "address_ar": "عمان، الأردن",
    "address_en": "Amman, Jordan",
    "working_days_en": "Sunday - Thursday",
    "working_days_ar": "الأحد - الخميس",
    "working_hours": "09:00 - 17:00",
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
        "attr": "phone_number",
        "code": "invalid",
        "detail": "Phone number must be a valid Jordanian number. Format: +962(79|78|77) followed by 7 digits. Example: +962791234567"
      },
      {
        "attr": "working_days_en",
        "code": "invalid",
        "detail": "Working days must be in the format 'Day1 - Day2'. Example: 'Sunday - Thursday'"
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
        "attr": "email",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

---

## Example Use Cases

### 1. Retrieve Contact Us Information

```javascript
fetch("/api/v1/cms/contact-us/")
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      if (data.data.length > 0) {
        console.log("Contact Us:", data.data[0]);
      } else {
        console.log("No contact information available");
      }
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Create Contact Us Information (First Time)

```javascript
const contactData = {
  phone_number: "+962791234567",
  email: "contact@example.com",
  address_ar: "عمان، الأردن",
  address_en: "Amman, Jordan",
  working_days_en: "Sunday - Thursday",
  working_days_ar: "الأحد - الخميس",
  working_hours: "09:00 - 17:00",
};

const token = "your-jwt-token";

fetch("/api/v1/cms/contact-us/admin/", {
  method: "POST",
  headers: {
    "Authorization": `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(contactData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Contact Us created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Update Contact Us Information

```javascript
const updatedContactData = {
  phone_number: "+962781234567",
  email: "newcontact@example.com",
  address_ar: "إربد، الأردن",
  address_en: "Irbid, Jordan",
  working_days_en: "Monday - Friday",
  working_days_ar: "الإثنين - الجمعة",
  working_hours: "08:00 - 16:00",
};

const token = "your-jwt-token";

fetch("/api/v1/cms/contact-us/admin/", {
  method: "POST",
  headers: {
    "Authorization": `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(updatedContactData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Contact Us updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Partial Update (Update only specific fields)

```javascript
const partialUpdate = {
  phone_number: "+962771234567",
  working_hours: "10:00 - 18:00",
};

const token = "your-jwt-token";

fetch("/api/v1/cms/contact-us/admin/", {
  method: "POST",
  headers: {
    "Authorization": `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(partialUpdate),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Contact Us partially updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Validation Details

### Phone Number Validation

- **Format**: Must start with `+962` followed by operator code `79`, `78`, or `77`, then exactly 7 digits
- **Valid examples**:
  - `+962791234567`
  - `+962781234567`
  - `+962771234567`
- **Invalid examples**:
  - `962791234567` (missing `+`)
  - `+96279123456` (only 6 digits after operator code)
  - `+962761234567` (invalid operator code `76`)
  - `+9627912345678` (too many digits)

### Working Days (English) Validation

- **Format**: `"Day1 - Day2"` (must contain `" - "` separator)
- **Valid day names**: Sunday, Monday, Tuesday, Wednesday, Thursday, Friday, Saturday (case-insensitive)
- **Valid examples**:
  - `"Sunday - Thursday"`
  - `"Monday - Friday"`
  - `"Saturday - Sunday"`
- **Invalid examples**:
  - `"Sunday Thursday"` (missing separator)
  - `"Sunday"` (only one day)
  - `"Sundae - Thursday"` (invalid day name)

### Working Days (Arabic) Validation

- **Format**: `"Day1 - Day2"` (must contain `" - "` separator)
- **Valid day names**: الأحد, الإثنين, الثلاثاء, الأربعاء, الخميس, الجمعة, السبت
- **Valid examples**:
  - `"الأحد - الخميس"`
  - `"الإثنين - الجمعة"`
  - `"السبت - الأحد"`
- **Invalid examples**:
  - `"الأحد الخميس"` (missing separator)
  - `"الأحد"` (only one day)
  - `"يوم - الخميس"` (invalid day name)

### Working Hours Validation

- **Format**: `"HH:MM - HH:MM"` in 24-hour format (must contain `" - "` separator)
- **Hours**: 00-23
- **Minutes**: 00-59
- **Valid examples**:
  - `"09:00 - 17:00"`
  - `"08:30 - 16:30"`
  - `"00:00 - 23:59"`
- **Invalid examples**:
  - `"9:00 - 17:00"` (hour should be two digits)
  - `"25:00 - 17:00"` (invalid hour `25`)
  - `"09:60 - 17:00"` (invalid minutes `60`)
  - `"09:00 17:00"` (missing separator)

---

## Notes

1. **Singleton Model**: This is a singleton model, meaning only one Contact Us record can exist in the database. The POST endpoint automatically handles both create and update operations (upsert).

2. **Authentication**: 
   - GET endpoint is public and does not require authentication
   - POST endpoint requires authentication with JWT token and `EMPLOYEE` access context
   - POST endpoint requires `cms.contactus.write_contactus` permission

3. **Upsert Behavior**: 
   - If no record exists, POST creates a new one (returns 201 Created)
   - If a record exists, POST updates it (returns 200 OK)
   - Partial updates are supported (only provided fields are updated)

4. **Read-only Fields**: `id`, `created_at`, and `updated_at` are automatically managed and cannot be set in requests.

5. **Multilingual Support**: The API supports both English and Arabic for addresses and working days.

6. **24-Hour Format**: Working hours use 24-hour format (00:00 - 23:59) instead of 12-hour format with AM/PM.

7. **Response Format**: All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`

8. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, and `detail` for each error.

9. **List Endpoint**: The GET endpoint returns an array. If a record exists, it contains one element. If no record exists, it returns an empty array.

10. **Phone Number**: Must be a valid Jordanian phone number with specific operator codes (79, 78, or 77).

11. **Address Validation**: Both Arabic and English addresses have a minimum length of 2 characters to ensure meaningful addresses.

12. **Datetime Format**: All datetime fields are in ISO 8601 format (UTC).

13. **ID Format**: Contact Us IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers).
