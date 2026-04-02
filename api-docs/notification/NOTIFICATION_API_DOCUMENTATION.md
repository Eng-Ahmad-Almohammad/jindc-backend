# Notification API Documentation

This document describes the notification endpoints and their validation rules. Use this as a reference for frontend implementation.

## Base URL

All endpoints are under `/api/v1/notifications/` (exact base path may vary based on your Django URL configuration).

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

This API uses **JWT (JSON Web Tokens)** for authentication. All endpoints require:

- **Access Token**: Short-lived token (1 hour) used for API requests
- **Authentication**: All endpoints require authenticated users

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Notification Endpoints

### 1. List Notifications

**GET** `/`

**Authentication:** Required

List all notifications for the authenticated user with pagination and filtering capabilities.

**Query Parameters:**

#### Pagination Parameters:

- `limit` (Integer)

  - Maximum number of results to return
  - Default: `10`
  - Maximum: `100`
  - Must be positive integer (> 0)
  - If invalid or missing, defaults to 10

- `offset` (Integer)
  - Number of results to skip before starting to return results
  - Default: `0`
  - Must be non-negative integer (>= 0)
  - If invalid or missing, defaults to 0

#### Filter Parameters:

- `is_read` (Boolean)

  - Filter by read status
  - Optional
  - Valid values: `true`, `false`, `"true"`, `"false"`, `"1"`, `"0"`
  - Example: `?is_read=false` to get only unread notifications

- `notification_type` (String)

  - Filter by notification type
  - Optional
  - Valid values:
    - `"workflow_submitted"` - Workflow submitted notification
    - `"workflow_ready_for_review"` - Workflow ready for review notification
    - `"workflow_assigned"` - Workflow assigned notification
    - `"workflow_approved"` - Workflow approved notification
    - `"workflow_rejected"` - Workflow rejected notification
    - `"workflow_cancelled"` - Workflow cancelled notification
    - `"workflow_returned"` - Workflow returned notification
    - `"workflow_status_change"` - Workflow status change notification
    - `"feedback_received"` - Feedback received notification
  - Example: `?notification_type=workflow_submitted`

**Validation Rules:**

1. **Pagination Validation**:
   - `limit`: Must be positive integer. Invalid values default to 10. Maximum is 100.
   - `offset`: Must be non-negative integer. Invalid values default to 0.

2. **Filter Validation**:
   - `is_read`: Must be a valid boolean representation (if provided)
   - `notification_type`: Must be a valid notification type (if provided)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 25,
    "next": "http://example.com/api/v1/notifications/?limit=10&offset=10",
    "previous": null,
    "results": [
      {
        "id": "01KJA0VZKHC416NNAW3C8FA1Z3",
        "notification_type": "workflow_submitted",
        "title_en": "Request submitted",
        "title_ar": "تم تقديم الطلب",
        "message_en": "Your request has been submitted successfully: Content Publishing Workflow.",
        "message_ar": "تم تقديم طلبك بنجاح: Content Publishing Workflow.",
        "channels": ["email", "in_app"],
        "sent_channels": ["in_app"],
        "failed_channels": ["email"],
        "is_read": false,
        "read_at": null,
        "sent_at": "2026-02-25T12:07:51.113953+03:00",
        "metadata": {
          "workflow_status": "submitted"
        },
        "created_at": "2026-02-25T12:07:51.026127+03:00",
        "updated_at": "2026-02-25T12:07:51.114051+03:00"
      }
    ]
  }
}
```

**Field Descriptions:**

- `count`: Integer - Total number of notifications matching the filters
- `next`: String (nullable) - URL to the next page of results, or `null` if no next page
- `previous`: String (nullable) - URL to the previous page of results, or `null` if no previous page
- `results`: Array - List of notification objects
  - `id`: String (ULID) - Unique identifier for the notification
  - `notification_type`: String - Type of notification (see valid values above)
  - `title_en`: String - Notification title in English
  - `title_ar`: String - Notification title in Arabic
  - `message_en`: String - Notification message in English
  - `message_ar`: String - Notification message in Arabic
  - `channels`: Array of Strings - Requested delivery channels: `"in_app"`, `"email"`, `"sms"`, `"push"`
  - `sent_channels`: Array of Strings - Successfully delivered channels
  - `failed_channels`: Array of Strings - Failed delivery channels
  - `is_read`: Boolean - Whether the notification has been read
  - `read_at`: String (nullable) - ISO 8601 datetime when notification was marked as read, or `null`
  - `sent_at`: String (nullable) - ISO 8601 datetime when notification was sent, or `null`
  - `metadata`: Object - Additional metadata (varies by notification type)
  - `created_at`: String - ISO 8601 datetime when notification was created
  - `updated_at`: String - ISO 8601 datetime when notification was last updated

---

### 2. Get Notification Detail

**GET** `/<pk>/`

**Authentication:** Required

Retrieve a specific notification by ID. Users can only retrieve their own notifications.

**Path Parameters:**

- `pk` (String, required)
  - Notification ID (ULID format)
  - Must belong to the authenticated user

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01KJA0VZKHC416NNAW3C8FA1Z3",
    "notification_type": "workflow_submitted",
    "title_en": "Request submitted",
    "title_ar": "تم تقديم الطلب",
    "message_en": "Your request has been submitted successfully: Content Publishing Workflow.",
    "message_ar": "تم تقديم طلبك بنجاح: Content Publishing Workflow.",
    "channels": ["email", "in_app"],
    "sent_channels": ["in_app"],
    "failed_channels": ["email"],
    "is_read": false,
    "read_at": null,
    "sent_at": "2026-02-25T12:07:51.113953+03:00",
    "metadata": {
      "workflow_status": "submitted"
    },
    "created_at": "2026-02-25T12:07:51.026127+03:00",
    "updated_at": "2026-02-25T12:07:51.114051+03:00"
  }
}
```

**Error Responses:**

#### 404 Not Found - Notification not found or doesn't belong to user:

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

### 3. Mark Notifications as Read

**POST** `/mark-read/`

**Authentication:** Required

Mark one or more notifications as read. Can mark specific notifications or all unread notifications.

**Request Body:**

```json
{
  "notification_ids": ["01KJA0VZKHC416NNAW3C8FA1Z3", "01KJA0VZKHC416NNAW3C8FA1Z4"],
  "mark_all": false
}
```

**Validation Rules:**

#### Request Body Fields:

- `notification_ids` (Array of Strings, optional)

  - List of notification IDs to mark as read
  - Required if `mark_all` is `false`
  - Must not be empty if provided
  - Only notifications belonging to the authenticated user will be marked
  - Error codes:
    - `invalid`: "This list may not be empty." (if empty array provided)

- `mark_all` (Boolean, optional)
  - If `true`, marks all unread notifications for the user as read
  - Default: `false`
  - If `true`, `notification_ids` is ignored
  - If `false`, `notification_ids` must be provided

**Business Rules:**

1. **Mark Specific Notifications**:
   - Provide `notification_ids` array with notification IDs
   - Set `mark_all` to `false` (or omit it)
   - Only unread notifications belonging to the user will be updated

2. **Mark All Unread**:
   - Set `mark_all` to `true`
   - All unread notifications for the authenticated user will be marked as read
   - `notification_ids` is ignored when `mark_all` is `true`

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "updated": 2
  }
}
```

**Field Descriptions:**

- `updated`: Integer - Number of notifications that were marked as read

**Error Responses:**

#### 400 Bad Request - Validation Error:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "notification_ids",
        "code": "invalid",
        "detail": "This list may not be empty."
      }
    ]
  }
}
```

#### 400 Bad Request - Missing notification_ids when mark_all is false:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "non_field_errors",
        "code": "invalid",
        "detail": "Either provide notification_ids or set mark_all to true."
      }
    ]
  }
}
```

---

### 4. Get Unread Notification Count

**GET** `/unread-count/`

**Authentication:** Required

Get the count of unread in-app notifications for the authenticated user. Useful for polling to update notification badges.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 5
  }
}
```

**Field Descriptions:**

- `count`: Integer - Number of unread notifications for the authenticated user

**Usage Notes:**

- This endpoint is optimized for frequent polling (e.g., every 5 seconds)
- Returns only the count, not the full notification data
- Count includes all unread notifications regardless of notification type

---

### 5. Get Notification Preferences

**GET** `/preferences/`

**Authentication:** Required

Get the current user's notification preferences. Preferences are automatically created with defaults if they don't exist.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "email_enabled": true,
    "in_app_enabled": true,
    "sms_enabled": false,
    "push_enabled": false,
    "type_preferences": {}
  }
}
```

**Field Descriptions:**

- `email_enabled`: Boolean - Whether email notifications are enabled (default: `true`)
- `in_app_enabled`: Boolean - Whether in-app notifications are enabled (default: `true`)
- `sms_enabled`: Boolean - Whether SMS notifications are enabled (default: `false`)
- `push_enabled`: Boolean - Whether push notifications are enabled (default: `false`)
- `type_preferences`: Object - Per-notification-type preferences (future use, currently empty object)

---

### 6. Update Notification Preferences

**PATCH** `/preferences/`

**Authentication:** Required

Update the current user's notification preferences. Only provided fields will be updated.

**Request Body:**

```json
{
  "email_enabled": false,
  "in_app_enabled": true,
  "sms_enabled": false,
  "push_enabled": false,
  "type_preferences": {}
}
```

**Validation Rules:**

#### Request Body Fields (all optional):

- `email_enabled` (Boolean, optional)

  - Enable or disable email notifications
  - Default: `true`
  - Error codes:
    - `invalid`: "Must be a valid boolean."

- `in_app_enabled` (Boolean, optional)

  - Enable or disable in-app notifications
  - Default: `true`
  - Error codes:
    - `invalid`: "Must be a valid boolean."

- `sms_enabled` (Boolean, optional)

  - Enable or disable SMS notifications
  - Default: `false`
  - Error codes:
    - `invalid`: "Must be a valid boolean."

- `push_enabled` (Boolean, optional)

  - Enable or disable push notifications
  - Default: `false`
  - Error codes:
    - `invalid`: "Must be a valid boolean."

- `type_preferences` (Object, optional)
  - Per-notification-type preferences (future use)
  - Default: `{}`
  - Must be a valid JSON object
  - Error codes:
    - `invalid`: "Must be a valid JSON object."

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "email_enabled": false,
    "in_app_enabled": true,
    "sms_enabled": false,
    "push_enabled": false,
    "type_preferences": {}
  }
}
```

**Error Responses:**

#### 400 Bad Request - Validation Error:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "email_enabled",
        "code": "invalid",
        "detail": "Must be a valid boolean."
      }
    ]
  }
}
```

---

## Example Use Cases

### 1. List All Unread Notifications

```javascript
fetch("/api/v1/notifications/?is_read=false&limit=20&offset=0", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Unread notifications:", data.data.results);
    console.log("Total:", data.data.count);
  });
```

### 2. Filter by Notification Type

```javascript
fetch("/api/v1/notifications/?notification_type=workflow_submitted", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Workflow submitted notifications:", data.data.results);
  });
```

### 3. Mark Specific Notifications as Read

```javascript
fetch("/api/v1/notifications/mark-read/", {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    notification_ids: [
      "01KJA0VZKHC416NNAW3C8FA1Z3",
      "01KJA0VZKHC416NNAW3C8FA1Z4",
    ],
    mark_all: false,
  }),
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Marked as read:", data.data.updated);
  });
```

### 4. Mark All Notifications as Read

```javascript
fetch("/api/v1/notifications/mark-read/", {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    mark_all: true,
  }),
})
  .then((response) => response.json())
  .then((data) => {
    console.log("All marked as read:", data.data.updated);
  });
```

### 5. Poll for Unread Count

```javascript
// Poll every 5 seconds
setInterval(() => {
  fetch("/api/v1/notifications/unread-count/", {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  })
    .then((response) => response.json())
    .then((data) => {
      const count = data.data.count;
      // Update notification badge
      updateNotificationBadge(count);
    });
}, 5000);
```

### 6. Get Notification Details

```javascript
const notificationId = "01KJA0VZKHC416NNAW3C8FA1Z3";
fetch(`/api/v1/notifications/${notificationId}/`, {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Notification details:", data.data);
  });
```

### 7. Update Notification Preferences

```javascript
fetch("/api/v1/notifications/preferences/", {
  method: "PATCH",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    email_enabled: false,
    in_app_enabled: true,
  }),
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Preferences updated:", data.data);
  });
```

### 8. Combined Filters

```javascript
fetch(
  "/api/v1/notifications/?is_read=false&notification_type=workflow_submitted&limit=10&offset=0",
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  }
)
  .then((response) => response.json())
  .then((data) => {
    console.log("Filtered notifications:", data.data.results);
  });
```

### 9. Register or refresh FCM device token (push)

**POST** `/device-tokens/`

**Authentication:** Required

Registers or updates the Firebase Cloud Messaging (FCM) device token for the authenticated user. Call this after login and whenever the client receives a new token (FCM token refresh). The same token string is upserted globally; if the token was previously associated with another user, it is reassigned to the current user.

**Request body (JSON):**

| Field      | Type   | Required | Description                                      |
| ---------- | ------ | -------- | ------------------------------------------------ |
| `token`    | String | Yes      | FCM registration token (max 255 characters)    |
| `platform` | String | Yes    | One of: `ios`, `android`, `web`                |

**Success:** `204 No Content` (empty body; wrapped by middleware as usual).

**Example:**

```javascript
fetch("/api/v1/notifications/device-tokens/", {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    token: "<fcm_registration_token>",
    platform: "android",
  }),
});
```

### 10. Unregister FCM device token (push)

**DELETE** `/device-tokens/`

**Authentication:** Required

Marks the given token as inactive for the current user (e.g. logout on this device, or token invalidated). Idempotent: deleting a token that is unknown to this user still returns `204`.

**Request body (JSON):**

| Field   | Type   | Required | Description           |
| ------- | ------ | -------- | --------------------- |
| `token` | String | Yes      | FCM token to revoke   |

**Success:** `204 No Content`

**Example:**

```javascript
fetch("/api/v1/notifications/device-tokens/", {
  method: "DELETE",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify({ token: "<fcm_registration_token>" }),
});
```

### Preferences: SMS and push

Enable delivery on each channel via **PATCH** `/preferences/`:

- `sms_enabled` — allows SMS when the user has a phone number, `NOTIFICATION_SMS_ENABLED` is true in the environment, and private SMS API credentials (`SMS_API_*`) are configured.
- `push_enabled` — allows push when `NOTIFICATION_PUSH_ENABLED` is true, Firebase credentials are configured, and the user has at least one active device token from **POST** `/device-tokens/`.

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC or with timezone offset)
2. Notification IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. All endpoints require authentication (JWT token)
4. Users can only access their own notifications
5. Response format uses limit/offset pagination for list endpoint
6. Filtering is case-sensitive for notification types
7. Notification preferences are automatically created with defaults if they don't exist
8. Marking notifications as read updates `is_read`, `read_at`, and `updated_at` fields
9. `sent_channels` and `failed_channels` indicate delivery status for each channel
10. `metadata` field contains additional context specific to each notification type
11. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`
12. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
13. The unread count endpoint is optimized for frequent polling (e.g., every 5 seconds)
14. Notification channels include: `in_app`, `email`, `sms`, and `push`. SMS requires the private SMS API settings and user preferences; push requires Firebase credentials, user preferences, and a registered device token.
