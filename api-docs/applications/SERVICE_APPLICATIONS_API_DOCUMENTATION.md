# Service Applications API Documentation

This document describes the Service Applications API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/applications/` (exact base path may vary based on your Django URL configuration).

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

**Access:**
- **GET** `/applications/` - Requires authentication with JWT token and `CITIZEN` access context
- **POST** `/applications/` - Requires authentication with JWT token and `CITIZEN` access context
- **GET** `/applications/<pk>/` - Requires authentication with JWT token and `CITIZEN` access context

**Security:**
- Users can only list and retrieve their own applications (filtered by `user=request.user`)
- Creating an application automatically associates it with the authenticated user

---

## Service Applications Endpoints

### 1. List Service Applications

**GET** `/applications/`

**Authentication:** Required (JWT token)

**Access Context:** `CITIZEN` required

Retrieve all service applications for the current user. Returns a paginated list ordered by creation date (newest first).

There are currently two application types:

- `researcher` – Researcher capability applications
- `request_data` – Statistical data request applications

**Query Parameters:**

#### Pagination Parameters:

- `limit` (Integer, optional)
  - Maximum number of results to return
  - Default: Determined by pagination class settings
  - Must be positive integer (> 0)

- `offset` (Integer, optional)
  - Number of results to skip before starting to return results
  - Default: `0`
  - Must be non-negative integer (>= 0)

#### Filter Parameters:

- `status` (String, optional)
  - Filter by workflow status
  - Valid values: `draft`, `submitted`, `active`, `paused`, `completed`, `cancelled`, `rejected`, `failed`, `archived`
  - Example: `?status=submitted`

- `application_number` (String, optional)
  - Filter by application number (partial match, case-insensitive)
  - Example: `?application_number=202603`

- `created_after` (DateTime, optional)
  - Filter applications created on or after this date
  - Format: ISO 8601 datetime string
  - Example: `?created_after=2026-01-01T00:00:00Z`

- `created_before` (DateTime, optional)
  - Filter applications created on or before this date
  - Format: ISO 8601 datetime string
  - Example: `?created_before=2026-12-31T23:59:59Z`

- `search` (String, optional)
  - Search in reason/details text and application number (case-insensitive partial match)
  - Example: `?search=researcher`

- `application_type` (String, optional)
  - Filter by application type
  - Valid values:
    - `researcher` – Only researcher applications
    - `request_data` – Only request data applications
  - When omitted, both types are returned in a single combined list.

**Example Requests:**

- `GET /applications/` - Get first page (default limit, both types)
- `GET /applications/?application_type=researcher` - Only researcher applications
- `GET /applications/?application_type=request_data` - Only request data applications
- `GET /applications/?limit=10&offset=0` - Get first 10 applications
- `GET /applications/?status=submitted` - Get only submitted applications
- `GET /applications/?search=capability` - Search in reason/details and application number
- `GET /applications/?application_number=2026030001` - Filter by application number
- `GET /applications/?created_after=2026-01-01T00:00:00Z&limit=20` - Combine filters with pagination

**Response (200 OK) - With records (combined types):**

```json
{
  "success": true,
  "data": {
    "count": 5,
    "next": "http://example.com/api/v1/applications/?limit=10&offset=10",
    "previous": null,
    "results": [
      {
        "id": "01JDQKAPP0000000001",
        "application_number": "2026030001",
        "application_type": "researcher",
        "status": "submitted",
        "reason": "I am a researcher and need access to researcher capabilities.",
        "terms_accepted": true,
        "proof_document": "http://example.com/media/applications/researcher_proofs/certificate--uuid.pdf",
        "created_at": "2026-03-01T10:00:00Z",
        "updated_at": "2026-03-01T10:00:00Z"
      },
      {
        "id": "01KKV1REQDATA000001",
        "application_number": "2026030002",
        "application_type": "request_data",
        "status": "active",
        "details": "I need aggregated statistics for 2024 by region.",
        "reason": "Studies and research",
        "directorate": "01JDQKDIR0000000001",
        "directorate_name_en": "Statistics Directorate",
        "directorate_name_ar": "إدارة الإحصاءات",
        "terms_accepted": true,
        "created_at": "2026-03-02T09:00:00Z",
        "updated_at": "2026-03-02T09:00:00Z"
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

**Field Descriptions:**

- `id`: String (ULID) - Unique identifier for the application
- `application_number`: String - Auto-generated application number (format: yyyymm0001)
- `status`: String or null - Workflow status from linked WorkflowInstance (`draft`, `submitted`, `active`, `paused`, `completed`, `cancelled`, `rejected`, `failed`, `archived`), or null if no workflow yet
- `reason`: String - Reason for requesting researcher capabilities
- `terms_accepted`: Boolean - Whether the user accepted the service terms
- `proof_document`: String - URL to the uploaded proof document (e.g. certificate, ID)
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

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

#### 403 Forbidden - Wrong access context (e.g. EMPLOYEE instead of CITIZEN):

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

---

### 2. Create Researcher Application

**POST** `/applications/?application_type=researcher`

**Authentication:** Required (JWT token)

**Access Context:** `CITIZEN` required

Create a new researcher capability application. On success, the application is automatically submitted to the workflow. The response returns the full application detail (same shape as the detail endpoint).

> **Note:** The application type is selected via the `application_type` **query parameter**, not a body field.

**Request Body (multipart/form-data for file upload):**

```json
{
  "reason": "I am a researcher and need access to researcher capabilities.",
  "terms_accepted": true,
  "proof_document": "<file>",
  "service_instruction": "01JDQKSI0000000001"
}
```

**Validation Rules:**

#### Required Fields:

- `reason` (String)
  - Required
  - Text reason for requesting researcher capabilities
  - Error codes:
    - `required`: "This field is required."

- `terms_accepted` (Boolean)
  - Required, must be `true`
  - User must accept the service terms to submit
  - Error codes:
    - `required`: "This field is required."
    - Validation error: "You must accept the service terms to submit an application."

- `proof_document` (File)
  - Required
  - Document or image proving the user is a researcher (e.g. certificate, ID card)
  - Maximum size: 5MB
  - Allowed types: PDF
  - Error codes:
    - `required`: "This field is required."
    - `max_file_size`: Message when file exceeds 5MB.
    - `invalid_mime_type`: Message when file type is not allowed (PDF only).

- `service_instruction` (String, ULID)
  - Required
  - Must be a ServiceInstruction for the "Transfer to Researcher" service
  - Error codes:
    - `required`: "Service instruction is required."
    - `invalid`: "Service instruction must be for the Transfer to Researcher service."
    - `does_not_exist`: "Invalid pk \"{value}\" - object does not exist."

#### Business Validation (whole request):

- User must not already have the verified RESEARCHER capability; otherwise error with `detail` and code in `errors`.
- User must not have an active researcher application (draft, submitted, active, or paused); otherwise error: "You already have an active researcher application. Please wait for it to be processed before submitting a new one."

#### Read-Only Fields (Cannot be set in request):

- `id` - Application identifier (automatically generated)
- `application_number` - Auto-generated on save
- `status` - Set by workflow
- `created_at`, `updated_at` - Automatically set

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKAPP0000000001",
    "application_number": "2026030001",
    "status": "submitted",
    "reason": "I am a researcher and need access to researcher capabilities.",
    "terms_accepted": true,
    "proof_document": "http://example.com/media/applications/researcher_proofs/certificate--uuid.pdf",
    "service_instruction": "01JDQKSI0000000001",
    "service_instruction_text_en": "Transfer to Researcher terms...",
    "service_instruction_text_ar": "شروط التحويل إلى باحث...",
    "created_at": "2026-03-01T10:00:00Z",
    "updated_at": "2026-03-01T10:00:00Z"
  }
}
```

**Error Responses:**

#### 400 Bad Request - Validation Error (e.g. terms not accepted, invalid service instruction):

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "terms_accepted",
        "code": "invalid",
        "detail": "You must accept the service terms to submit an application."
      }
    ]
  }
}
```

#### 400 Bad Request - Already has researcher capability:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": null,
        "code": "invalid",
        "detail": "You already have the researcher capability. You cannot submit a new application."
      }
    ]
  }
}
```

#### 400 Bad Request - Active application exists:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": null,
        "code": "invalid",
        "detail": "You already have an active researcher application. Please wait for it to be processed before submitting a new one."
      }
    ]
  }
}
```

---

### 3. Create Request Data Application

**POST** `/applications/?application_type=request_data`

**Authentication:** Required (JWT token)

**Access Context:** `CITIZEN` required

Create a new statistical data request application. On success, the application is automatically submitted to the Request Data workflow. The response returns the full application detail.

> **Note:** The application type is selected via the `application_type` **query parameter**, not a body field.

**Request Body (JSON or form-data):**

```json
{
  "details": "I need aggregated statistics for 2024 by governorate.",
  "reason": "studies_and_research",
  "directorate": "01JDQKDIR0000000001",
  "terms_accepted": true,
  "service_instruction": "01JDQKSI0000000002"
}
```

**Validation Rules:**

#### Required Fields:

- `details` (String)
  - Required
  - Long text describing the data request

- `reason` (String)
  - Required
  - Must be one of: `studies_and_research`, `standard_comparisons`, `for_publication`, `other`

- `directorate` (String, ULID)
  - Required
  - Must refer to an active `Directorate`

- `terms_accepted` (Boolean)
  - Required, must be `true`
  - User must accept the service terms to submit

- `service_instruction` (String, ULID)
  - Required
  - Must be a `ServiceInstruction` for the `STATISTICAL_DATA_REQUEST` service

#### Business Validation (whole request):

- User may have at most **3 active** Request Data applications (`draft`, `submitted`, `active`, `paused`). If this limit is exceeded, a validation error is returned.

#### Read-Only Fields (Cannot be set in request):

- `id` - Application identifier (automatically generated)
- `application_number` - Auto-generated on save
- `status` - Set by workflow
- `created_at`, `updated_at` - Automatically set

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01KKV1REQDATA000001",
    "application_number": "2026030002",
    "status": "submitted",
    "details": "I need aggregated statistics for 2024 by governorate.",
    "reason": "Studies and research",
    "directorate": "01JDQKDIR0000000001",
    "directorate_name_en": "Statistics Directorate",
    "directorate_name_ar": "إدارة الإحصاءات",
    "department": null,
    "department_name_en": null,
    "department_name_ar": null,
    "terms_accepted": true,
    "service_instruction": "01JDQKSI0000000002",
    "service_instruction_text_en": "Request Data service terms...",
    "service_instruction_text_ar": "شروط خدمة طلب البيانات...",
    "output": null,
    "created_by": {
      "email": "citizen@example.com",
      "full_name": "Citizen User",
      "phone_number": "+966500000000"
    },
    "created_at": "2026-03-02T09:00:00Z",
    "updated_at": "2026-03-02T09:00:00Z"
  }
}
```

**Error Responses:**

- 400 Validation errors for invalid directorate, reason, service_instruction, or active-application limit, following the standard validation error format.

---

### 4. Retrieve Service Application Detail

**GET** `/applications/<pk>/`

**Authentication:** Required (JWT token)

**Access Context:** `CITIZEN` required

**Path Parameters:**

- `pk` (String, ULID) - The unique identifier of the application

Retrieve a specific service application by ID. Only applications belonging to the current user are accessible.

**Response (200 OK) – Researcher application:**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKAPP0000000001",
    "application_number": "2026030001",
    "application_type": "researcher",
    "status": "submitted",
    "reason": "I am a researcher and need access to researcher capabilities.",
    "terms_accepted": true,
    "proof_document": "http://example.com/media/applications/researcher_proofs/certificate--uuid.pdf",
    "service_instruction": "01JDQKSI0000000001",
    "service_instruction_text_en": "Transfer to Researcher terms...",
    "service_instruction_text_ar": "شروط التحويل إلى باحث...",
    "created_at": "2026-03-01T10:00:00Z",
    "updated_at": "2026-03-01T10:00:00Z"
  }
}
```

**Response (200 OK) – Request Data application:**

```json
{
  "success": true,
  "data": {
    "id": "01KKV1REQDATA000001",
    "application_number": "2026030002",
    "application_type": "request_data",
    "status": "submitted",
    "details": "I need aggregated statistics for 2024 by governorate.",
    "reason": "Studies and research",
    "directorate": "01JDQKDIR0000000001",
    "directorate_name_en": "Statistics Directorate",
    "directorate_name_ar": "إدارة الإحصاءات",
    "department": null,
    "department_name_en": null,
    "department_name_ar": null,
    "terms_accepted": true,
    "service_instruction": "01JDQKSI0000000002",
    "service_instruction_text_en": "Request Data service terms...",
    "service_instruction_text_ar": "شروط خدمة طلب البيانات...",
    "output": null,
    "created_by": {
      "email": "citizen@example.com",
      "full_name": "Citizen User",
      "phone_number": "+966500000000"
    },
    "created_at": "2026-03-02T09:00:00Z",
    "updated_at": "2026-03-02T09:00:00Z"
  }
}
```

**Field Descriptions:**

- For **researcher** applications:
  - Same fields as list/detail above, plus:
  - `service_instruction`, `service_instruction_text_en`, `service_instruction_text_ar`

- For **request_data** applications:
  - Key fields:
    - `details`, `reason`, `directorate`, `directorate_name_en`, `directorate_name_ar`
    - `department`, `department_name_en`, `department_name_ar`
    - `output` (may be `null` until the workflow is fully approved)

**Error Responses:**

#### 404 Not Found - Application does not exist or does not belong to current user:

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

#### 401 Unauthorized / 403 Forbidden:

Same as list endpoint.

---

## Example Use Cases

### 1. List My Applications with Pagination

```javascript
fetch("/api/v1/applications/?limit=10&offset=0", {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Total applications: ${data.data.count}`);
      data.data.results.forEach((app) => {
        console.log(`${app.application_number} - ${app.status}`);
      });
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Filter by Status and Search

```javascript
fetch("/api/v1/applications/?status=submitted&search=researcher", {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Filtered applications:", data.data.results);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Create Researcher Application

```javascript
const formData = new FormData();
formData.append("reason", "I am a researcher and need access to researcher capabilities.");
formData.append("terms_accepted", "true");
formData.append("proof_document", proofFile); // File object (PDF)
formData.append("service_instruction", "01JDQKSI0000000001");

fetch("/api/v1/applications/", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
  },
  body: formData,
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Application created:", data.data);
      console.log("Application number:", data.data.application_number);
      console.log("Status:", data.data.status);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Retrieve Application Detail

```javascript
const applicationId = "01JDQKAPP0000000001";
fetch(`/api/v1/applications/${applicationId}/`, {
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Application:", data.data);
      console.log("Service instruction (EN):", data.data.service_instruction_text_en);
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Notes

1. **Access Context**: All endpoints require `CITIZEN` access context. Users with only `EMPLOYEE` context cannot access these endpoints.

2. **Ownership**: Users can only list and retrieve their own applications. The backend filters by `user=request.user`.

3. **Workflow**: Creating an application automatically submits it to the configured workflow for researcher applications. The `status` field reflects the linked WorkflowInstance status.

4. **Proof Document**: 
   - Required on create
   - Allowed type: PDF only; max size 5MB
   - Use `multipart/form-data` when creating an application with a file

5. **Service Instruction**: Must reference a ServiceInstruction that belongs to the "Transfer to Researcher" service. Typically obtained from a CMS/service-instructions endpoint.

6. **One Active Application**: A user cannot submit a new researcher application while they have one in draft, submitted, active, or paused. They must wait for it to be completed, cancelled, or rejected.

7. **Researcher Capability**: If the user already has the verified RESEARCHER capability, they cannot submit a new application.

8. **Response Format**: All responses are wrapped by middleware: success `{success: true, data: ...}`, error `{success: false, error: ...}`.

9. **Pagination**: List uses limit/offset pagination with `count`, `next`, `previous`, and `results`.

10. **ID Format**: Application IDs are ULIDs. `application_number` is a human-readable string (e.g. `2026030001`).
