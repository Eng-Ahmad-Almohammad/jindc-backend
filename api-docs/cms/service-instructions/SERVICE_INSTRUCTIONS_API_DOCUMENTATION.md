# Service Instructions API Documentation

This document describes the Service Instructions API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/cms/service-instructions/` (exact base path may vary based on your Django URL configuration).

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
- **GET** `/service-instructions/` - Public access (no authentication required)
- **GET** `/service-instructions/admin/` - Public access (no authentication required)
- **GET** `/service-instructions/admin/<pk>/` - Public access (no authentication required)
- **POST** `/service-instructions/admin/` - Requires authentication with JWT token and `EMPLOYEE` access context
- **PUT/PATCH** `/service-instructions/admin/<pk>/` - Requires authentication with JWT token and `EMPLOYEE` access context
- **DELETE** `/service-instructions/admin/<pk>/` - Requires authentication with JWT token and `EMPLOYEE` access context

**Permission Required:**
- Create/Update/Delete endpoints require `cms.serviceinstruction.write_serviceinstruction` permission with `EMPLOYEE` access context

---

## Service Instructions Endpoints

### 1. List Service Instructions (Public)

**GET** `/service-instructions/`

**Authentication:** Not required (public endpoint)

Retrieve all service instructions. Returns an array of service instructions ordered by creation date (newest first).

**Response (200 OK) - With records:**

```json
{
  "success": true,
  "data": [
    {
      "id": "01JDQKSERVICE0000000001",
      "service": "transfer_to_researcher",
      "text_ar": "تعليمات خدمة تحويل الى باحث",
      "text_en": "Instructions for Transfer to Researcher Service",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    {
      "id": "01JDQKSERVICE0000000002",
      "service": "statistical_data_request",
      "text_ar": "تعليمات خدمة طلب بيانات احصائية",
      "text_en": "Instructions for Statistical Data Request Service",
      "created_at": "2024-01-02T00:00:00Z",
      "updated_at": "2024-01-02T00:00:00Z"
    }
  ]
}
```

**Response (200 OK) - No records:**

```json
{
  "success": true,
  "data": []
}
```

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the service instruction
- `service`: String - Service type (see Service Choices section below)
- `text_ar`: String - Instruction text in Arabic
- `text_en`: String - Instruction text in English
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

---

### 2. List Service Instructions (Admin)

**GET** `/service-instructions/admin/`

**Authentication:** Not required (public endpoint, but intended for admin UI)

Retrieve all service instructions for admin interface. Returns the same format as the public list endpoint.

**Response (200 OK):**

Same format as GET `/service-instructions/`

---

### 3. Create Service Instruction

**POST** `/service-instructions/admin/`

**Authentication:** Required (JWT token)

**Permission:** `cms.serviceinstruction.write_serviceinstruction` with `EMPLOYEE` access context

Create a new service instruction. Maximum 2 service instructions are allowed (one per service type).

**Request Body:**

```json
{
  "service": "transfer_to_researcher",
  "text_ar": "تعليمات خدمة تحويل الى باحث",
  "text_en": "Instructions for Transfer to Researcher Service"
}
```

**Validation Rules:**

#### Required Fields:

- `service` (String)
  - Required
  - Maximum length: 50 characters
  - Must be one of the valid service choices (see Service Choices section)
  - Must be unique (only one instruction per service type)
  - Error codes:
    - `required`: "This field is required."
    - `invalid_choice`: "Invalid choice. Must be one of: transfer_to_researcher, statistical_data_request"
    - `unique`: "An instruction for this service already exists. Please update the existing instruction instead."
    - `max_service_instructions_allowed`: "Maximum 2 service instructions allowed (one per service). Please delete an existing instruction before creating a new one."

- `text_ar` (String)
  - Required
  - Instruction text in Arabic
  - Error codes:
    - `required`: "This field is required."

- `text_en` (String)
  - Required
  - Instruction text in English
  - Error codes:
    - `required`: "This field is required."

#### Read-Only Fields (Cannot be set in request):

- `id` - Service instruction identifier (automatically generated)
- `created_at` - Creation timestamp (automatically set)
- `updated_at` - Last update timestamp (automatically updated)

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKSERVICE0000000001",
    "service": "transfer_to_researcher",
    "text_ar": "تعليمات خدمة تحويل الى باحث",
    "text_en": "Instructions for Transfer to Researcher Service",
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
        "attr": "service",
        "code": "unique",
        "detail": "An instruction for this service already exists. Please update the existing instruction instead."
      }
    ]
  }
}
```

#### 400 Bad Request - Maximum limit reached:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "service",
        "code": "max_service_instructions_allowed",
        "detail": "Maximum 2 service instructions allowed (one per service). Please delete an existing instruction before creating a new one."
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
        "attr": "text_ar",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

---

### 4. Retrieve Service Instruction

**GET** `/service-instructions/admin/<pk>/`

**Authentication:** Not required (public endpoint)

**Parameters:**
- `pk` (String, ULID) - The unique identifier of the service instruction

Retrieve a specific service instruction by its ID.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKSERVICE0000000001",
    "service": "transfer_to_researcher",
    "text_ar": "تعليمات خدمة تحويل الى باحث",
    "text_en": "Instructions for Transfer to Researcher Service",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Responses:**

#### 404 Not Found - Service instruction does not exist:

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

### 5. Update Service Instruction

**PUT** `/service-instructions/admin/<pk>/` or **PATCH** `/service-instructions/admin/<pk>/`

**Authentication:** Required (JWT token)

**Permission:** `cms.serviceinstruction.write_serviceinstruction` with `EMPLOYEE` access context

**Parameters:**
- `pk` (String, ULID) - The unique identifier of the service instruction

Update an existing service instruction. PUT requires all fields, PATCH allows partial updates.

**Request Body (PUT - all fields required):**

```json
{
  "service": "transfer_to_researcher",
  "text_ar": "تعليمات محدثة لخدمة تحويل الى باحث",
  "text_en": "Updated instructions for Transfer to Researcher Service"
}
```

**Request Body (PATCH - partial update):**

```json
{
  "text_en": "Updated instructions for Transfer to Researcher Service"
}
```

**Validation Rules:**

Same as Create endpoint, except:
- `service` field uniqueness is not checked on update (you can update the text without changing the service)
- All validation rules for individual fields still apply

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKSERVICE0000000001",
    "service": "transfer_to_researcher",
    "text_ar": "تعليمات محدثة لخدمة تحويل الى باحث",
    "text_en": "Updated instructions for Transfer to Researcher Service",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
}
```

**Error Responses:**

Same as Create endpoint, plus:

#### 404 Not Found - Service instruction does not exist:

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

### 6. Delete Service Instruction

**DELETE** `/service-instructions/admin/<pk>/`

**Authentication:** Required (JWT token)

**Permission:** `cms.serviceinstruction.write_serviceinstruction` with `EMPLOYEE` access context

**Parameters:**
- `pk` (String, ULID) - The unique identifier of the service instruction

Delete a service instruction.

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

#### 404 Not Found - Service instruction does not exist:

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

## Service Choices

The `service` field accepts one of the following values:

| Value | Display Name |
|-------|--------------|
| `transfer_to_researcher` | Transfer to Researcher Service |
| `statistical_data_request` | Statistical Data Request Service |

**Note:** The service field is unique, meaning only one instruction can exist per service type.

---

## Example Use Cases

### 1. Retrieve All Service Instructions (Public)

```javascript
fetch("/api/v1/cms/service-instructions/")
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Service Instructions:", data.data);
      data.data.forEach((instruction) => {
        console.log(`${instruction.service}: ${instruction.text_en}`);
      });
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Create Service Instruction

```javascript
const instructionData = {
  service: "transfer_to_researcher",
  text_ar: "تعليمات خدمة تحويل الى باحث",
  text_en: "Instructions for Transfer to Researcher Service",
};

const token = "your-jwt-token";

fetch("/api/v1/cms/service-instructions/admin/", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(instructionData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Service Instruction created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Update Service Instruction (Full Update)

```javascript
const updatedInstructionData = {
  service: "transfer_to_researcher",
  text_ar: "تعليمات محدثة لخدمة تحويل الى باحث",
  text_en: "Updated instructions for Transfer to Researcher Service",
};

const token = "your-jwt-token";
const instructionId = "01JDQKSERVICE0000000001";

fetch(`/api/v1/cms/service-instructions/admin/${instructionId}/`, {
  method: "PUT",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(updatedInstructionData),
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Service Instruction updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Partial Update Service Instruction

```javascript
const partialUpdate = {
  text_en: "Updated English instructions only",
};

const token = "your-jwt-token";
const instructionId = "01JDQKSERVICE0000000001";

fetch(`/api/v1/cms/service-instructions/admin/${instructionId}/`, {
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
      console.log("Service Instruction partially updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 5. Retrieve Single Service Instruction

```javascript
const instructionId = "01JDQKSERVICE0000000001";

fetch(`/api/v1/cms/service-instructions/admin/${instructionId}/`)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Service Instruction:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 6. Delete Service Instruction

```javascript
const token = "your-jwt-token";
const instructionId = "01JDQKSERVICE0000000001";

fetch(`/api/v1/cms/service-instructions/admin/${instructionId}/`, {
  method: "DELETE",
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => {
    if (response.status === 204) {
      console.log("Service Instruction deleted successfully");
    } else {
      return response.json().then((data) => {
        console.error("Error:", data.error);
      });
    }
  });
```

### 7. Get Instruction by Service Type

```javascript
fetch("/api/v1/cms/service-instructions/")
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const transferInstruction = data.data.find(
        (instruction) => instruction.service === "transfer_to_researcher"
      );
      if (transferInstruction) {
        console.log("Transfer to Researcher Instructions:", transferInstruction);
      } else {
        console.log("No instruction found for transfer_to_researcher");
      }
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Validation Details

### Service Field Validation

- **Required**: Yes
- **Type**: String (choice field)
- **Maximum length**: 50 characters
- **Valid choices**:
  - `transfer_to_researcher` - Transfer to Researcher Service
  - `statistical_data_request` - Statistical Data Request Service
- **Uniqueness**: Each service type can only have one instruction
- **Error codes**:
  - `required`: "This field is required."
  - `invalid_choice`: "Invalid choice. Must be one of: transfer_to_researcher, statistical_data_request"
  - `unique`: "An instruction for this service already exists. Please update the existing instruction instead."

### Text Fields Validation

- **text_ar** (Arabic text):
  - **Required**: Yes
  - **Type**: String (TextField)
  - **Error codes**:
    - `required`: "This field is required."

- **text_en** (English text):
  - **Required**: Yes
  - **Type**: String (TextField)
  - **Error codes**:
    - `required`: "This field is required."

### Maximum Instructions Limit

- **Maximum allowed**: 2 service instructions (one per service type)
- **Validation**: Checked on creation only (not on update)
- **Error code**: `max_service_instructions_allowed`
- **Error message**: "Maximum 2 service instructions allowed (one per service). Please delete an existing instruction before creating a new one."

---

## Notes

1. **Maximum Limit**: Only 2 service instructions are allowed in total (one per service type). This limit is enforced at both the model and serializer levels.

2. **Uniqueness**: The `service` field is unique, ensuring that only one instruction exists per service type. Attempting to create a duplicate service instruction will result in a validation error.

3. **Authentication**: 
   - GET endpoints are public and do not require authentication
   - POST, PUT, PATCH, and DELETE endpoints require authentication with JWT token and `EMPLOYEE` access context
   - POST, PUT, PATCH, and DELETE endpoints require `cms.serviceinstruction.write_serviceinstruction` permission

4. **Read-only Fields**: `id`, `created_at`, and `updated_at` are automatically managed and cannot be set in requests.

5. **Multilingual Support**: The API supports both English and Arabic text for instructions.

6. **Response Format**: All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`

7. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, and `detail` for each error.

8. **List Endpoint**: The GET endpoints return an array. If records exist, they are ordered by creation date (newest first). If no records exist, an empty array is returned.

9. **Partial Updates**: PATCH endpoint allows partial updates (only provided fields are updated), while PUT requires all fields.

10. **Delete Endpoint**: DELETE endpoint returns 204 No Content status with empty response body on success.

11. **Datetime Format**: All datetime fields are in ISO 8601 format (UTC).

12. **ID Format**: Service instruction IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers).

13. **Service Choices**: The service field uses a choice enum with two predefined services. The display names are in English, but the actual values stored in the database are the enum keys.

14. **Update Behavior**: When updating an existing instruction, the service uniqueness check is not performed (you can update the text without changing the service). However, you cannot change the service to one that already exists.
