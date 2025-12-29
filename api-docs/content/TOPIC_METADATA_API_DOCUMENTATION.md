# Topic Metadata API Documentation

This document describes all topic metadata-related endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/content/` (exact base path may vary based on your Django URL configuration).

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

## Overview

Topic Metadata provides icon information for topics. Each topic can have exactly one metadata record containing:

- Icon: Lucide icon name (string)

**Important Notes:**

- Each topic can only have **one** metadata record
- Metadata **cannot be deleted** - use update to set fields to null/empty
- All endpoints are nested under topics: `/topics/{topic_id}/metadata/`

---

## Topic Metadata Endpoints

---

### 1. List Topic Metadata

**GET** `/topics/{topic_id}/metadata/`

**Authentication:** Not required (public endpoint)

**Path Parameters:**

- `topic_id`: String (ULID format, required) - The ID of the topic whose metadata you want to retrieve

**Query Parameters:** None

**Response (200 OK):**

If metadata exists:

```json
{
  "success": true,
  "data": [
    {
      "id": "01JDQKMETA000000000001",
      "icon": "home",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    }
  ]
}
```

If no metadata exists:

```json
{
  "success": true,
  "data": []
}
```

**Field Descriptions:**

- `id`: String (ULID format, read-only, auto-generated) - Unique identifier for the metadata record
- `icon`: String (read-only) - Lucide icon name (e.g., "home", "user", "settings")
- `created_at`: ISO 8601 datetime (read-only) - Timestamp when metadata was created
- `updated_at`: ISO 8601 datetime (read-only) - Timestamp when metadata was last updated

**Error Responses:**

- **404 Not Found** - Topic does not exist:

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

### 2. Retrieve Topic Metadata

**GET** `/topics/{topic_id}/metadata/{id}/`

**Authentication:** Not required (public endpoint)

**Path Parameters:**

- `topic_id`: String (ULID format, required) - The ID of the topic
- `id`: String (ULID format, required) - The ID of the metadata record

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKMETA000000000001",
    "node": "01JDQKTOPIC000000000001",
    "icon": "home",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Field Descriptions:**

- `id`: String (ULID format, read-only, auto-generated) - Unique identifier for the metadata record
- `node`: String (ULID format, read-only) - The topic ID this metadata belongs to
- `icon`: String (read-only) - Lucide icon name (e.g., "home", "user", "settings")
- `created_at`: ISO 8601 datetime (read-only) - Timestamp when metadata was created
- `updated_at`: ISO 8601 datetime (read-only) - Timestamp when metadata was last updated

**Error Responses:**

- **404 Not Found** - Metadata or topic does not exist:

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

### 3. Create Topic Metadata

**POST** `/topics/{topic_id}/metadata/`

**Authentication:** Required (JWT Token)

**Headers:**

```
Authorization: Bearer <access_token>
```

**Path Parameters:**

- `topic_id`: String (ULID format, required) - The ID of the topic to create metadata for

**Request Body (application/json):**

```json
{
  "icon": "home"
}
```

**Validation Rules:**

#### Required Fields:

- `icon` (String - Lucide Icon Name)

  - Must be provided
  - Must be a non-empty string
  - Max Length: 100 characters
  - Format: Must contain only lowercase letters, numbers, hyphens, and underscores
  - Examples: `"home"`, `"user"`, `"settings"`, `"file-text"`, `"arrow-right"`
  - Pattern: `^[a-z0-9_-]+$` (case-insensitive, but stored as provided)
  - Error codes:
    - `required`: "Icon name is required."
    - `invalid`: "Icon name must contain only lowercase letters, numbers, hyphens, and underscores."
    - `invalid`: "Icon name must be 100 characters or less."

#### Forbidden Fields:

- `node`: MUST NOT be provided (read-only, set automatically from topic_id)
- `id`: MUST NOT be provided (read-only, auto-generated)
- `created_at`: MUST NOT be provided (read-only)
- `updated_at`: MUST NOT be provided (read-only)

#### Business Rules:

1. **One Metadata Per Topic**: Each topic can only have one metadata record. If metadata already exists for the topic, creation will fail with error code `invalid`:

   ```json
   {
     "success": false,
     "error": {
       "type": "validation_error",
       "errors": [
         {
           "attr": "node",
           "code": "invalid",
           "detail": "Metadata already exists for this topic."
         }
       ]
     }
   }
   ```

2. **Topic Type Validation**: Metadata can only be created for topic nodes. The system validates this automatically based on the topic_id. If the topic_id refers to a non-topic node (section or folder), validation will fail:

   ```json
   {
     "success": false,
     "error": {
       "type": "validation_error",
       "errors": [
         {
           "attr": "node",
           "code": "invalid",
           "detail": "Metadata can only be created for topic nodes."
         }
       ]
     }
   }
   ```

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01JDQKMETA000000000001",
    "node": "01JDQKTOPIC000000000001",
    "icon": "home",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Responses:**

- **400 Bad Request** - Validation errors:

  ```json
  {
    "success": false,
    "error": {
      "type": "validation_error",
      "errors": [
        {
          "attr": "icon",
          "code": "required",
          "detail": "Icon name is required."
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
          "attr": "icon",
          "code": "invalid",
          "detail": "Icon name must contain only lowercase letters, numbers, hyphens, and underscores."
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
          "attr": "icon",
          "code": "invalid",
          "detail": "Icon name must be 100 characters or less."
        }
      ]
    }
  }
  ```

- **401 Unauthorized** - Not authenticated:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": null,
          "code": "not_authenticated",
          "detail": "Authentication credentials were not provided."
        }
      ]
    }
  }
  ```

- **404 Not Found** - Topic does not exist:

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

### 4. Update Topic Metadata (Full)

**PUT** `/topics/{topic_id}/metadata/{id}/`

**Authentication:** Required (JWT Token)

**Headers:**

```
Authorization: Bearer <access_token>
```

**Path Parameters:**

- `topic_id`: String (ULID format, required) - The ID of the topic
- `id`: String (ULID format, required) - The ID of the metadata record

**Request Body (application/json):**

```json
{
  "icon": "settings"
}
```

**Validation Rules:** Same as Create

**Response (200 OK):** Same format as Retrieve

**Error Responses:**

- **400 Bad Request** - Validation errors (same as Create)
- **401 Unauthorized** - Not authenticated (same as Create)
- **404 Not Found** - Metadata or topic does not exist (same as Create)

---

### 5. Partial Update Topic Metadata

**PATCH** `/topics/{topic_id}/metadata/{id}/`

**Authentication:** Required (JWT Token)

**Headers:**

```
Authorization: Bearer <access_token>
```

**Path Parameters:**

- `topic_id`: String (ULID format, required) - The ID of the topic
- `id`: String (ULID format, required) - The ID of the metadata record

**Request Body (application/json):**

Only include fields to update:

```json
{
  "icon": "settings"
}
```

**Validation Rules:**

- Same as Create for any provided fields
- Only provided fields are validated
- String fields can be omitted (keeps existing values)

**Response (200 OK):** Same format as Retrieve

**Error Responses:**

- **400 Bad Request** - Validation errors (same as Create)
- **401 Unauthorized** - Not authenticated (same as Create)
- **404 Not Found** - Metadata or topic does not exist (same as Create)

---

### 6. Delete Topic Metadata

**DELETE** `/topics/{topic_id}/metadata/{id}/`

**Note:** Delete operation is **NOT ALLOWED**. This endpoint will return a 405 Method Not Allowed error.

**Path Parameters:**

- `topic_id`: String (ULID format, required) - The ID of the topic
- `id`: String (ULID format, required) - The ID of the metadata record

**Error Responses:**

- **405 Method Not Allowed**:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": null,
          "code": "method_not_allowed",
          "detail": "Deletion of metadata is not allowed. Update fields to null/empty instead."
        }
      ]
    }
  }
  ```

---

## Permissions

### Permission Status

- **List and Retrieve**: Public access (no authentication required)
- **Create**: Requires authentication (JWT token)
- **Update (PUT/PATCH)**: Requires authentication (JWT token)
- **Delete**: Not allowed (endpoint disabled)

### System Admin Role

Users with the "admin" role automatically bypass all permission checks and have access to all operations (similar to superuser behavior).

---

## Frontend Validation Implementation Guide

### Topic Metadata Creation/Update Validation Checklist

Before sending a POST/PUT/PATCH request to `/topics/{topic_id}/metadata/`:

- [ ] **Authentication:**

  - [ ] Access token is available
  - [ ] Token is not expired
  - [ ] Authorization header is set: `Authorization: Bearer <token>`

- [ ] **icon validation:**

  - [ ] Field is present and not null (for POST/PUT)
  - [ ] Field is a non-empty string
  - [ ] Field length is 100 characters or less
  - [ ] Field contains only lowercase letters, numbers, hyphens, and underscores
  - [ ] Field matches pattern: `^[a-z0-9_-]+$` (case-insensitive)
  - [ ] Icon name is a valid Lucide icon name (frontend should validate against Lucide icon library)

- [ ] **Pre-Request Checks:**

  - [ ] Before creating metadata (POST), check if topic already has metadata by calling `GET /topics/{topic_id}/metadata/`
  - [ ] If metadata exists (array is not empty), use PUT/PATCH instead of POST
  - [ ] If metadata doesn't exist, proceed with POST

- [ ] **Read-only fields validation:**
  - [ ] `id` MUST NOT be included in request
  - [ ] `node` MUST NOT be included in request
  - [ ] `created_at` MUST NOT be included in request
  - [ ] `updated_at` MUST NOT be included in request

---

## Common Error Response Format

All validation errors follow the DRF Standardized Errors format wrapped by middleware:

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

For multiple field errors:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "icon",
        "code": "required",
        "detail": "Icon name is required."
      }
    ]
  }
}
```

### Common Error Codes

#### Validation Errors:

- `required`: "Icon name is required."
- `invalid`: "Icon name must contain only lowercase letters, numbers, hyphens, and underscores."
- `invalid`: "Icon name must be 100 characters or less."
- `invalid`: "Metadata already exists for this topic."
- `invalid`: "Metadata can only be created for topic nodes."

#### Authentication/Authorization Errors:

- `not_authenticated`: "Authentication credentials were not provided."
- `not_found`: "Not found."
- `method_not_allowed`: "Deletion of metadata is not allowed. Update fields to null/empty instead."

---

## Security Considerations

1. **Authentication:**

   - Create and update operations require JWT authentication
   - Access tokens must be included in the `Authorization` header
   - Tokens expire after 1 hour - implement automatic refresh

2. **Data Validation:**

   - All fields are validated on the backend
   - Icon names must match the expected format
   - Frontend should validate against the Lucide icon library

3. **Public Access:**

   - List and retrieve endpoints are publicly accessible
   - No authentication required for read operations

4. **Immutable Operations:**
   - Delete operations are disabled
   - Use update to modify metadata

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Topic Metadata IDs use ULID format (26 characters, alphanumeric)
3. **Icon Field**: The `icon` field is a string (Lucide icon name), not a file upload
4. **Icon Validation**: Icon names must match the pattern `^[a-z0-9_-]+$` and be 100 characters or less
5. **Lucide Icons**: The icon field stores the name of a Lucide icon. Frontend should use this name to render the icon from the Lucide React library (or equivalent)
6. **Metadata Uniqueness**: Always check if metadata exists before creating. Use `GET /topics/{topic_id}/metadata/` to check
7. **Deletion Not Allowed**: Metadata cannot be deleted. Use PATCH to update fields
8. **Request Format**: Use `application/json` for all requests (POST, PUT, PATCH)
9. All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`
10. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
