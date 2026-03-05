# Topic Follow API Documentation

This document describes the Topic Follow endpoints and their validation rules. Use this as a reference for frontend validation implementation.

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

## Authentication Overview

**All endpoints in this document require authentication.**

- JWT token is required.
- Endpoint permission is `IsAuthenticated`.
- Follow action is additionally restricted to the identity used in the current token:
  - Token must contain `identity_id`
  - The identity account must be active
  - The identity account must allow citizen context (`allows_citizen_context=true`)

---

## Topic Follow Endpoints

### 1. Follow Topic

**POST** `/topics/<topic_id>/follow/`

**Authentication:** Required (JWT token)

Create a follow record for the authenticated user on the specified topic.

**Path Parameters:**

- `topic_id` (String, required)
  - Topic ID (ULID format)
  - Must exist and be a ContentNode with `type="topic"`

**Request Body:**

None (topic id is taken from path).

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01JFOLLOW0000000000000001",
    "topic": {
      "id": "01JDQKTOPIC00000000001",
      "type": "topic",
      "name_en": "Demographics",
      "name_ar": "التركيبة السكانية",
      "description_en": "Demographic statistics and information",
      "description_ar": "إحصائيات ومعلومات التركيبة السكانية",
      "parent": null,
      "children_count": 5,
      "has_metadata": true,
      "topic_metadata": {
        "id": "01JDQKMETA00000000001",
        "icon": "users",
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      },
      "status": "completed",
      "created_by": null,
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    "created_at": "2024-01-01T00:00:00Z"
  }
}
```

**Error Responses:**

#### 400 Bad Request - Already following topic

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "non_field_errors",
        "code": "invalid",
        "detail": "You are already following this topic."
      }
    ]
  }
}
```

#### 400 Bad Request - Invalid topic id

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "topic_id",
        "code": "invalid",
        "detail": "Topic with id '<topic_id>' does not exist."
      }
    ]
  }
}
```

#### 401 Unauthorized - Missing/invalid token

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

#### 403 Forbidden - Identity context restriction

Possible details:

- `"Identity information not found in request."`
- `"Identity account not found or inactive."`
- `"Only users with a provider that allows citizen context can follow topics."`

---

### 2. Unfollow Topic

**DELETE** `/topics/<topic_id>/follow/`

**Authentication:** Required (JWT token)

Delete the follow record for the authenticated user on the specified topic.

**Path Parameters:**

- `topic_id` (String, required)
  - Topic ID (ULID format)
  - Must exist and be a ContentNode with `type="topic"`

**Response (204 No Content):**

Empty response body.

**Error Responses:**

#### 401 Unauthorized - Missing/invalid token

#### 404 Not Found - Topic does not exist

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

#### 404 Not Found - User is not following this topic

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": "detail",
        "code": "not_found",
        "detail": "You are not following this topic."
      }
    ]
  }
}
```

---

### 3. List Current User Followed Topics

**GET** `/my-follows/`

**Authentication:** Required (JWT token)

Return all topic follow records for the authenticated user.

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "id": "01JFOLLOW0000000000000001",
      "topic": {
        "id": "01JDQKTOPIC00000000001",
        "type": "topic",
        "name_en": "Demographics",
        "name_ar": "التركيبة السكانية",
        "description_en": "Demographic statistics and information",
        "description_ar": "إحصائيات ومعلومات التركيبة السكانية",
        "parent": null,
        "children_count": 5,
        "has_metadata": true,
        "topic_metadata": null,
        "status": "completed",
        "created_by": null,
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      },
      "created_at": "2024-01-01T00:00:00Z"
    }
  ]
}
```

**Empty Response (200 OK):**

```json
{
  "success": true,
  "data": []
}
```

**Error Responses:**

#### 401 Unauthorized - Missing/invalid token

---

## Notes

1. Follow records are unique per `(user, topic)`; duplicate follows are rejected.
2. `POST /topics/<topic_id>/follow/` enforces citizen-capable identity based on the current token `identity_id`.
3. `DELETE /topics/<topic_id>/follow/` currently requires authentication but does not enforce citizen-context identity checks.
4. Topic details in follow responses use `ContentNodeListSerializer`.
5. Datetime fields are ISO 8601 UTC.
