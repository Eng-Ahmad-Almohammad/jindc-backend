# Calendar Events API Documentation

This document describes the Calendar Events API endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/calendar/events/` (exact base path may vary based on your Django URL configuration).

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
- **GET** `/events/` - Public access (no authentication required)
- **GET** `/events/<pk>/` - Public access (no authentication required)
- **GET** `/events/admin/` - Public access (no authentication required)
- **GET** `/events/admin/<pk>/` - Public access (no authentication required)
- **POST** `/events/admin/` - Requires authentication with JWT token and `EMPLOYEE` access context
- **PUT/PATCH** `/events/admin/<pk>/` - Requires authentication with JWT token and `EMPLOYEE` access context
- **DELETE** `/events/admin/<pk>/` - Requires authentication with JWT token and `EMPLOYEE` access context

**Permission Required:**
- Create/Update/Delete endpoints require `calendar_events.calendarevent.write_calendarevent` permission with `EMPLOYEE` access context

**Citizen Reminders:**
- **GET** `/reminders/` - Requires authentication and `CITIZEN` access context
- **POST** `/reminders/` - Requires authentication and `CITIZEN` access context
- **GET** `/reminders/<pk>/` - Requires authentication and `CITIZEN` access context
- **DELETE** `/reminders/<pk>/` - Requires authentication and `CITIZEN` access context

**Global Calendar Feed (ICS):**
- **GET** `/events/feed.ics` or `/events/feed.ics/` - Public access (no authentication required). Returns a global iCalendar (ICS) feed for subscription by URL in Google, Outlook, and Apple calendars.

---

## Global Calendar Feed (ICS Subscribe)

Users can **subscribe** to the full public calendar from Google Calendar, Outlook, and Apple Calendar by adding the feed URL. The calendar app will periodically re-fetch the feed so events stay in sync (adds, updates, and deletes on your side will appear after the provider’s next refresh).

**Base path:** `/api/v1/calendar/events/`

### Subscribe to calendar (feed URL)

**GET** `/events/feed.ics`  
**GET** `/events/feed.ics/`

**Authentication:** Not required (public endpoint).

**Response:**
- **Content-Type:** `text/calendar; charset=utf-8`
- **Body:** A single VCALENDAR (iCalendar format) containing all public calendar events from now up to 2 years ahead. Recurring events are expanded into individual occurrences. All times are in UTC.

**URLs:** Both with and without a trailing slash are supported (e.g. for Apple Calendar, which may request `feed.ics/`).

**Usage (subscribe by URL, not download):**
- **Google Calendar:** Settings → Add calendar → From URL → paste the feed URL.
- **Outlook / Microsoft 365:** Add calendar → Subscribe from web → paste the feed URL.
- **Apple Calendar:** File → New Calendar Subscription… → paste the feed URL (or use `webcal://` + your host + path).

**Sync behaviour:** The feed is pull-based. Google, Outlook, and Apple re-fetch on their own schedule (often every 8–24 hours). Changes (new, updated, or deleted events) in your system will appear in the user’s calendar after the next refresh. There is no way to force an immediate refresh from the server.

**Notes:**
- This endpoint is a plain HTTP view (not JSON). Do not send `Accept: application/json` when subscribing; calendar apps send `Accept: text/calendar`.
- Response is cached for up to 1 hour (`Cache-Control: public, max-age=3600`).

---

## Calendar Event Reminders (Citizen)

Citizen users can create reminders for calendar events. At the chosen time (one day before or one week before the event), the system sends an **email** and creates an **in-app notification**.

**Base path:** `/api/v1/calendar/reminders/`

### List My Reminders

**GET** `/reminders/`

**Authentication:** Required. `CITIZEN` access context.

Returns all reminders for the authenticated user. Supports `limit` and `offset` pagination.

**Response fields (per item):** `id`, `calendar_event` (ID), `calendar_event_detail` (nested event object), `reminder_offset` (stored value, e.g. `one_day_before`), `reminder_offset_display` (human-readable label, e.g. "One Day Before"), `created_at`, `updated_at`.

### Create Reminder

**POST** `/reminders/`

**Authentication:** Required. `CITIZEN` access context.

**Body:**
- `calendar_event` (string, required): Calendar event ID (ULID).
- `reminder_offset` (string, required): `one_day_before` or `one_week_before`.

One reminder per user per event (duplicate request returns validation error).

**Validation:**
- Cannot set a reminder for a past non-recurring event.

### Retrieve Reminder

**GET** `/reminders/<id>/`

**Authentication:** Required. `CITIZEN` access context. User can only access their own reminders.

### Delete Reminder

**DELETE** `/reminders/<id>/`

**Authentication:** Required. `CITIZEN` access context. User can only delete their own reminders.

---

## Calendar Events Endpoints

### 1. List Calendar Events (Public)

**GET** `/events/`

**Authentication:** Not required (public endpoint)

Retrieve all calendar events with optional recurrence expansion and filtering. When `from_date` and `to_date` are provided, recurring events are expanded into individual occurrences within the date range. Otherwise, events are returned as-is with their original `event_date`.

**Query Parameters:**

#### Date Range Parameters (for recurrence expansion):

- `from_date` (DateTime, optional)
  - Start date for filtering and occurrence expansion (inclusive)
  - Format: ISO 8601 datetime string (e.g., `2026-01-01T00:00:00Z` or `2026-01-01T00:00:00+03:00`)
  - If both `from_date` and `to_date` are provided, recurring events are expanded into occurrences
  - If only one is provided, events are returned as-is (no expansion)

- `to_date` (DateTime, optional)
  - End date for filtering and occurrence expansion (inclusive)
  - Format: ISO 8601 datetime string (e.g., `2026-12-31T23:59:59Z` or `2026-12-31T23:59:59+03:00`)
  - If both `from_date` and `to_date` are provided, recurring events are expanded into occurrences
  - If only one is provided, events are returned as-is (no expansion)

#### Filter Parameters:

- `topic` (String, optional)
  - Filter by topic ID (ULID)
  - Only returns events related to the specified topic

- `section` (String, optional)
  - Filter by section ID (ULID)
  - Only returns events related to the specified section

- `recurrence` (String, optional)
  - Filter by recurrence type
  - Valid values: `no_repeat`, `yearly`, `quarterly`, `monthly`

- `search` (String, optional)
  - Search term to filter events by name
  - Searches in both Arabic (`name_ar`) and English (`name_en`) event names
  - Case-insensitive partial match
  - Returns events where the search term appears in either name field
  - Error codes: None (empty string is ignored)

#### Pagination Parameters:

- `limit` (Integer, optional)
  - Maximum number of results to return
  - Default: Determined by pagination class settings
  - Must be positive integer (> 0)

- `offset` (Integer, optional)
  - Number of results to skip before starting to return results
  - Default: `0`
  - Must be non-negative integer (>= 0)

**Example Requests:**

- `GET /events/` - Get all events (no expansion, no filtering)
- `GET /events/?from_date=2026-01-01T00:00:00Z&to_date=2026-12-31T23:59:59Z` - Get events with recurrence expansion for 2026
- `GET /events/?topic=01JDQK0001TOPIC0000000001` - Get events for a specific topic
- `GET /events/?recurrence=yearly` - Get only yearly recurring events
- `GET /events/?search=conference` - Search for events with "conference" in the name (Arabic or English)
- `GET /events/?search=مؤتمر` - Search for events with "مؤتمر" in the Arabic name
- `GET /events/?from_date=2026-01-01T00:00:00Z&to_date=2026-12-31T23:59:59Z&limit=10&offset=0` - Get paginated occurrences
- `GET /events/?search=meeting&topic=01JDQK0001TOPIC0000000001` - Search for events by name and filter by topic

**Response (200 OK) - With date range (recurrence expansion):**

```json
{
  "success": true,
  "data": {
    "count": 15,
    "next": "http://example.com/api/v1/calendar/events/?limit=10&offset=10&from_date=2026-01-01T00:00:00Z&to_date=2026-12-31T23:59:59Z",
    "previous": null,
    "results": [
      {
        "id": "01KG2CKS8TC7FNDYXQTT31609W",
        "event_date": "2026-08-01T00:00:00+03:00",
        "occurrence_date": "2026-08-01T00:00:00+03:00",
        "name_ar": "جدول الزراعة",
        "name_en": "Agriculture Calendar",
        "topic": {
          "id": "01JDQK0001TOPIC0000000001",
          "name_ar": "الرعاية الصحية",
          "name_en": "Healthcare"
        },
        "section": null,
        "description_ar": "اصدار الجدول المتعلق بالزراعة",
        "description_en": "Release of agriculture calendar",
        "place_ar": "عمان",
        "place_en": "Amman",
        "recurrence": "yearly",
        "event_color": "#10b981",
        "image": "http://localhost:8000/media/calendar/events/images/image.jpg",
        "created_at": "2026-01-28T16:27:46.204288+03:00",
        "updated_at": "2026-01-28T16:27:46.204314+03:00"
      },
      {
        "id": "01KG2CKS8TC7FNDYXQTT31609W",
        "event_date": "2026-08-01T00:00:00+03:00",
        "occurrence_date": "2027-08-01T00:00:00+03:00",
        "name_ar": "جدول الزراعة",
        "name_en": "Agriculture Calendar",
        "topic": {
          "id": "01JDQK0001TOPIC0000000001",
          "name_ar": "الرعاية الصحية",
          "name_en": "Healthcare"
        },
        "section": null,
        "description_ar": "اصدار الجدول المتعلق بالزراعة",
        "description_en": "Release of agriculture calendar",
        "place_ar": "عمان",
        "place_en": "Amman",
        "recurrence": "yearly",
        "event_color": "#10b981",
        "image": "http://localhost:8000/media/calendar/events/images/image.jpg",
        "created_at": "2026-01-28T16:27:46.204288+03:00",
        "updated_at": "2026-01-28T16:27:46.204314+03:00"
      }
    ]
  }
}
```

**Response (200 OK) - Without date range (no expansion):**

```json
{
  "success": true,
  "data": {
    "count": 5,
    "next": null,
    "previous": null,
    "results": [
      {
        "id": "01KG2CKS8TC7FNDYXQTT31609W",
        "event_date": "2026-08-01T00:00:00+03:00",
        "occurrence_date": "2026-08-01T00:00:00+03:00",
        "name_ar": "جدول الزراعة",
        "name_en": "Agriculture Calendar",
        "topic": {
          "id": "01JDQK0001TOPIC0000000001",
          "name_ar": "الرعاية الصحية",
          "name_en": "Healthcare"
        },
        "section": null,
        "description_ar": "اصدار الجدول المتعلق بالزراعة",
        "description_en": "Release of agriculture calendar",
        "place_ar": "عمان",
        "place_en": "Amman",
        "recurrence": "yearly",
        "image": "http://localhost:8000/media/calendar/events/images/image.jpg",
        "created_at": "2026-01-28T16:27:46.204288+03:00",
        "updated_at": "2026-01-28T16:27:46.204314+03:00"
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

- `id`: String (ULID) - Unique identifier for the calendar event
- `event_date`: String (ISO 8601 datetime) - Original event date/time when the event starts
- `occurrence_date`: String (ISO 8601 datetime) - For recurring events with date range, this is the calculated occurrence date. For non-recurring events or when no date range is provided, this equals `event_date`
- `is_reminder`: Boolean - `true` if the authenticated user has created a reminder for this calendar event, otherwise `false`. When not authenticated, this is `false`.
- `name_ar`: String - Event name in Arabic (2-200 characters)
- `name_en`: String - Event name in English (2-200 characters)
- `topic`: Object - Related topic with `id`, `name_ar`, and `name_en`
- `section`: Object or null - Related section with `id`, `name_ar`, and `name_en` (optional)
- `description_ar`: String - Event description in Arabic (2-500 characters)
- `description_en`: String - Event description in English (2-500 characters)
- `place_ar`: String - Event place/location in Arabic (2-200 characters)
- `place_en`: String - Event place/location in English (2-200 characters)
- `recurrence`: String - Recurrence type: `no_repeat`, `yearly`, `quarterly`, or `monthly`
- `event_color`: String - Hex color code for the event (e.g., `#10b981`, max 7 characters)
- `image`: String - URL to the event image (PNG, JPG, JPEG - max 5MB)
- `created_at`: String - ISO 8601 datetime (read-only)
- `updated_at`: String - ISO 8601 datetime (read-only)

**Recurrence Expansion Notes:**

- When both `from_date` and `to_date` are provided, recurring events are expanded into individual occurrences
- Each occurrence has the same event data but a different `occurrence_date`
- The same event ID may appear multiple times in the results (once per occurrence)
- Non-recurring events appear once if their `event_date` falls within the range
- Events that start before `from_date` will only generate occurrences from `from_date` onwards

---

### 2. Retrieve Calendar Event (Public)

**GET** `/events/<pk>/`

**Authentication:** Not required (public endpoint)

**Parameters:**
- `pk` (String, ULID) - The unique identifier of the calendar event

Retrieve a specific calendar event by its ID.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01KG2CKS8TC7FNDYXQTT31609W",
    "event_date": "2026-08-01T00:00:00+03:00",
    "occurrence_date": "2026-08-01T00:00:00+03:00",
    "name_ar": "جدول الزراعة",
    "name_en": "Agriculture Calendar",
    "topic": {
      "id": "01JDQK0001TOPIC0000000001",
      "name_ar": "الرعاية الصحية",
      "name_en": "Healthcare"
    },
    "section": null,
    "description_ar": "اصدار الجدول المتعلق بالزراعة",
    "description_en": "Release of agriculture calendar",
    "place_ar": "عمان",
    "place_en": "Amman",
    "recurrence": "yearly",
    "event_color": "#10b981",
    "image": "http://localhost:8000/media/calendar/events/images/image.jpg",
    "created_at": "2026-01-28T16:27:46.204288+03:00",
    "updated_at": "2026-01-28T16:27:46.204314+03:00"
  }
}
```

**Error Responses:**

#### 404 Not Found - Event does not exist:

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

### 3. List Calendar Events (Admin)

**GET** `/events/admin/`

**Authentication:** Not required (public endpoint, but intended for admin UI)

Retrieve all calendar events for admin interface with the same filtering and recurrence expansion capabilities as the public list endpoint.

**Query Parameters:**

Same as the public list endpoint:
- `from_date` (DateTime, optional) - Start date for filtering and occurrence expansion
- `to_date` (DateTime, optional) - End date for filtering and occurrence expansion
- `topic` (String, optional) - Filter by topic ID
- `section` (String, optional) - Filter by section ID
- `recurrence` (String, optional) - Filter by recurrence type
- `search` (String, optional) - Search in event names (Arabic and English)
- `limit` (Integer, optional) - Maximum number of results to return
- `offset` (Integer, optional, default: 0) - Number of results to skip

**Response (200 OK):**

Same format as the public list endpoint. Uses `CalendarEventSerializer` which returns nested `topic` and `section` objects with `id`, `name_ar`, and `name_en` fields (same as the public endpoint).

---

### 4. Create Calendar Event

**POST** `/events/admin/`

**Authentication:** Required (JWT token)

**Permission:** `calendar_events.calendarevent.write_calendarevent` with `EMPLOYEE` access context

Create a new calendar event.

**Request Body (multipart/form-data for file upload):**

```json
{
  "event_date": "2026-08-01T00:00:00+03:00",
  "name_ar": "جدول الزراعة",
  "name_en": "Agriculture Calendar",
  "topic": "01JDQK0001TOPIC0000000001",
  "section": null,
  "description_ar": "اصدار الجدول المتعلق بالزراعة",
  "description_en": "Release of agriculture calendar",
  "place_ar": "عمان",
  "place_en": "Amman",
  "recurrence": "yearly",
  "event_color": "#10b981",
  "image": <file>
}
```

**Validation Rules:**

#### Required Fields:

- `event_date` (DateTime)
  - Required
  - Format: ISO 8601 datetime string
  - Date and time when the event starts
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Datetime has wrong format. Use one of these formats instead: YYYY-MM-DDThh:mm[:ss[.uuuuuu]][+HH:MM|-HH:MM|Z]."

- `name_ar` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 200 characters
  - Event name in Arabic
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 200 characters."

- `name_en` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 200 characters
  - Event name in English
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 200 characters."

- `topic` (String, ULID)
  - Required
  - Must be a ContentNode with type "topic"
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Topic must be a ContentNode with type 'topic'."
    - `does_not_exist`: "Invalid pk \"{value}\" - object does not exist."

- `description_ar` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 500 characters
  - Event description in Arabic
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 500 characters."

- `description_en` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 500 characters
  - Event description in English
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 500 characters."

- `place_ar` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 200 characters
  - Event place/location in Arabic
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 200 characters."

- `place_en` (String)
  - Required
  - Minimum length: 2 characters
  - Maximum length: 200 characters
  - Event place/location in English
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 200 characters."

- `recurrence` (String)
  - Required
  - Valid choices: `no_repeat`, `yearly`, `quarterly`, `monthly`
  - Default: `no_repeat`
  - Error codes:
    - `required`: "This field is required."
    - `invalid_choice`: "\"{value}\" is not a valid choice."

- `event_color` (String)
  - Required
  - Maximum length: 7 characters
  - Must be a valid hex color code (format: `#RRGGBB` - 6 hexadecimal digits after the `#`)
  - Hex color code for the event (e.g., `#10b981`)
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 7 characters."
    - `invalid_color`: "Color must be a valid hex color code (e.g., #10b981)"

- `image` (File)
  - Required
  - Maximum size: 5MB
  - Allowed types: PNG, JPG, JPEG
  - Error codes:
    - `required`: "This field is required."
    - `max_file_size`: "File size exceeds maximum allowed size of 5MB."
    - `invalid_mime_type`: "File type not allowed. Allowed types: PNG, JPG, JPEG."

#### Optional Fields:

- `section` (String, ULID, optional)
  - Must be a ContentNode with type "section"
  - If provided, must belong to the selected topic
  - Error codes:
    - `invalid`: "Section must be a ContentNode with type 'section'."
    - `invalid`: "Section must belong to the selected topic."
    - `does_not_exist`: "Invalid pk \"{value}\" - object does not exist."

#### Read-Only Fields (Cannot be set in request):

- `id` - Event identifier (automatically generated)
- `created_at` - Creation timestamp (automatically set)
- `updated_at` - Last update timestamp (automatically updated)

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "id": "01KG2CKS8TC7FNDYXQTT31609W",
    "event_date": "2026-08-01T00:00:00+03:00",
    "name_ar": "جدول الزراعة",
    "name_en": "Agriculture Calendar",
    "topic": "01JDQK0001TOPIC0000000001",
    "section": null,
    "topic_detail": {
      "id": "01JDQK0001TOPIC0000000001",
      "name_ar": "التركيبة السكانية",
      "name_en": "Demographics"
    },
    "section_detail": null,
    "description_ar": "اصدار الجدول المتعلق بالزراعة",
    "description_en": "Release of agriculture calendar",
    "place_ar": "عمان",
    "place_en": "Amman",
    "recurrence": "yearly",
    "event_color": "#10b981",
    "image": "http://localhost:8000/media/calendar/events/images/image.jpg",
    "created_at": "2026-01-28T16:27:46.204288+03:00",
    "updated_at": "2026-01-28T16:27:46.204314+03:00"
  }
}
```

Create and update responses include **`topic_detail`** and **`section_detail`**: read-only objects with `id`, `name_ar`, and `name_en` for the linked topic and section (or `null` for `section_detail` when no section is set).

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
        "attr": "name_en",
        "code": "max_length",
        "detail": "Ensure this field has no more than 200 characters."
      },
      {
        "attr": "section",
        "code": "invalid",
        "detail": "Section must belong to the selected topic."
      },
      {
        "attr": "image",
        "code": "max_file_size",
        "detail": "File size exceeds maximum allowed size of 5MB."
      }
    ]
  }
}
```

---

### 5. Retrieve Calendar Event (Admin)

**GET** `/events/admin/<pk>/`

**Authentication:** Not required (public endpoint)

**Parameters:**
- `pk` (String, ULID) - The unique identifier of the calendar event

Retrieve a specific calendar event by its ID for admin interface.

**Response (200 OK):**

Same format as the public detail endpoint. Uses `CalendarEventSerializer` which returns nested `topic` and `section` objects with `id`, `name_ar`, and `name_en` fields (same as the public endpoint).

**Error Responses:**

#### 404 Not Found - Event does not exist:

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

### 6. Update Calendar Event

**PUT** `/events/admin/<pk>/` or **PATCH** `/events/admin/<pk>/`

**Authentication:** Required (JWT token)

**Permission:** `calendar_events.calendarevent.write_calendarevent` with `EMPLOYEE` access context

**Parameters:**
- `pk` (String, ULID) - The unique identifier of the calendar event

Update an existing calendar event. PUT requires all fields, PATCH allows partial updates. When the image is updated, the old image is deleted asynchronously from storage.

**Request Body (PUT - all fields required, multipart/form-data for file upload):**

```json
{
  "event_date": "2026-08-01T00:00:00+03:00",
  "name_ar": "جدول الزراعة",
  "name_en": "Agriculture Calendar",
  "topic": "01JDQK0001TOPIC0000000001",
  "section": null,
  "description_ar": "اصدار الجدول المتعلق بالزراعة المحدث",
  "description_en": "Updated release of agriculture calendar",
  "place_ar": "عمان",
  "place_en": "Amman",
  "recurrence": "yearly",
  "event_color": "#10b981",
  "image": <file>
}
```

**Request Body (PATCH - partial update, multipart/form-data for file upload):**

```json
{
  "description_en": "Updated description in English only"
}
```

**Validation Rules:**

Same as Create endpoint - all field validation rules apply.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "01KG2CKS8TC7FNDYXQTT31609W",
    "event_date": "2026-08-01T00:00:00+03:00",
    "name_ar": "جدول الزراعة",
    "name_en": "Agriculture Calendar",
    "topic": "01JDQK0001TOPIC0000000001",
    "section": null,
    "topic_detail": {
      "id": "01JDQK0001TOPIC0000000001",
      "name_ar": "التركيبة السكانية",
      "name_en": "Demographics"
    },
    "section_detail": null,
    "description_ar": "اصدار الجدول المتعلق بالزراعة المحدث",
    "description_en": "Updated release of agriculture calendar",
    "place_ar": "عمان",
    "place_en": "Amman",
    "recurrence": "yearly",
    "event_color": "#10b981",
    "image": "http://localhost:8000/media/calendar/events/images/new-image.jpg",
    "created_at": "2026-01-28T16:27:46.204288+03:00",
    "updated_at": "2026-01-28T17:30:00.000000+03:00"
  }
}
```

**Error Responses:**

Same as Create endpoint, plus:

#### 404 Not Found - Event does not exist:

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

**Image Update Notes:**

- When updating the image, the old image file is deleted asynchronously from storage using Celery
- The deletion happens in the background and does not block the response
- If image deletion fails, it is logged but does not affect the update operation

---

### 7. Delete Calendar Event

**DELETE** `/events/admin/<pk>/`

**Authentication:** Required (JWT token)

**Permission:** `calendar_events.calendarevent.write_calendarevent` with `EMPLOYEE` access context

**Parameters:**
- `pk` (String, ULID) - The unique identifier of the calendar event

Delete a calendar event. The associated image is deleted asynchronously from storage.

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

#### 404 Not Found - Event does not exist:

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

**Image Deletion Notes:**

- When deleting an event, the associated image file is deleted asynchronously from storage using Celery
- The deletion happens in the background and does not block the response
- If image deletion fails, it is logged but does not affect the delete operation

---

## Example Use Cases

### 1. Retrieve All Events (Public) with Recurrence Expansion

```javascript
// Get all events for 2026 with recurrence expansion
const fromDate = encodeURIComponent("2026-01-01T00:00:00Z");
const toDate = encodeURIComponent("2026-12-31T23:59:59Z");

fetch(`/api/v1/calendar/events/?from_date=${fromDate}&to_date=${toDate}`)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Total occurrences: ${data.data.count}`);
      data.data.results.forEach((event) => {
        console.log(`Event: ${event.name_en}`);
        console.log(`Original date: ${event.event_date}`);
        console.log(`Occurrence date: ${event.occurrence_date}`);
        console.log(`Topic: ${event.topic.name_en}`);
      });
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Filter Events by Topic

```javascript
const topicId = "01JDQK0001TOPIC0000000001";

fetch(`/api/v1/calendar/events/?topic=${topicId}`)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Found ${data.data.results.length} events for topic`);
      data.data.results.forEach((event) => {
        console.log(`Event: ${event.name_en}`);
      });
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2b. Search Events by Name

```javascript
const searchTerm = "conference";

fetch(`/api/v1/calendar/events/?search=${encodeURIComponent(searchTerm)}`)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Found ${data.data.results.length} events matching "${searchTerm}"`);
      data.data.results.forEach((event) => {
        console.log(`Event: ${event.name_en} / ${event.name_ar}`);
      });
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2c. Search Events with Combined Filters

```javascript
const searchTerm = "meeting";
const topicId = "01JDQK0001TOPIC0000000001";

fetch(`/api/v1/calendar/events/?search=${encodeURIComponent(searchTerm)}&topic=${topicId}`)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Found ${data.data.results.length} events matching "${searchTerm}" in topic`);
      data.data.results.forEach((event) => {
        console.log(`Event: ${event.name_en}`);
      });
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 3. Search Events by Arabic Name

```javascript
const searchTerm = "مؤتمر";

fetch(`/api/v1/calendar/events/?search=${encodeURIComponent(searchTerm)}`)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Found ${data.data.results.length} events matching "${searchTerm}"`);
      data.data.results.forEach((event) => {
        console.log(`Event: ${event.name_ar} / ${event.name_en}`);
      });
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Get Events for a Specific Month with Recurrence Expansion

```javascript
// Get all events for August 2026
const fromDate = encodeURIComponent("2026-08-01T00:00:00Z");
const toDate = encodeURIComponent("2026-08-31T23:59:59Z");

fetch(`/api/v1/calendar/events/?from_date=${fromDate}&to_date=${toDate}`)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Found ${data.data.results.length} occurrences in August 2026`);
      data.data.results.forEach((event) => {
        console.log(`${event.name_en} on ${event.occurrence_date}`);
      });
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 4. Create Calendar Event

```javascript
const formData = new FormData();
formData.append("event_date", "2026-08-01T00:00:00+03:00");
formData.append("name_ar", "جدول الزراعة");
formData.append("name_en", "Agriculture Calendar");
formData.append("topic", "01JDQK0001TOPIC0000000001");
formData.append("description_ar", "اصدار الجدول المتعلق بالزراعة");
formData.append("description_en", "Release of agriculture calendar");
formData.append("place_ar", "عمان");
formData.append("place_en", "Amman");
formData.append("recurrence", "yearly");
formData.append("event_color", "#10b981");
formData.append("image", imageFile); // File object from input

const token = "your-jwt-token";

fetch("/api/v1/calendar/events/admin/", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
  },
  body: formData,
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Event created:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 6. Update Calendar Event (Full Update)

```javascript
const formData = new FormData();
formData.append("event_date", "2026-08-01T00:00:00+03:00");
formData.append("name_ar", "جدول الزراعة");
formData.append("name_en", "Agriculture Calendar");
formData.append("topic", "01JDQK0001TOPIC0000000001");
formData.append("description_ar", "اصدار الجدول المتعلق بالزراعة المحدث");
formData.append("description_en", "Updated release of agriculture calendar");
formData.append("place_ar", "عمان");
formData.append("place_en", "Amman");
formData.append("recurrence", "yearly");
formData.append("image", newImageFile);

const token = "your-jwt-token";
const eventId = "01KG2CKS8TC7FNDYXQTT31609W";

fetch(`/api/v1/calendar/events/admin/${eventId}/`, {
  method: "PUT",
  headers: {
    Authorization: `Bearer ${token}`,
  },
  body: formData,
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Event updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 7. Partial Update Calendar Event

```javascript
const formData = new FormData();
formData.append("description_en", "Updated description in English only");

const token = "your-jwt-token";
const eventId = "01KG2CKS8TC7FNDYXQTT31609W";

fetch(`/api/v1/calendar/events/admin/${eventId}/`, {
  method: "PATCH",
  headers: {
    Authorization: `Bearer ${token}`,
  },
  body: formData,
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Event partially updated:", data.data);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 8. Retrieve Single Event

```javascript
const eventId = "01KG2CKS8TC7FNDYXQTT31609W";

fetch(`/api/v1/calendar/events/${eventId}/`)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Event:", data.data);
      console.log(`Topic: ${data.data.topic.name_en}`);
      if (data.data.section) {
        console.log(`Section: ${data.data.section.name_en}`);
      }
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 9. Delete Calendar Event

```javascript
const token = "your-jwt-token";
const eventId = "01KG2CKS8TC7FNDYXQTT31609W";

fetch(`/api/v1/calendar/events/admin/${eventId}/`, {
  method: "DELETE",
  headers: {
    Authorization: `Bearer ${token}`,
  },
})
  .then((response) => {
    if (response.status === 204) {
      console.log("Event deleted successfully");
    } else {
      return response.json().then((data) => {
        console.error("Error:", data.error);
      });
    }
  });
```

### 10. Get Yearly Recurring Events for Multiple Years

```javascript
// Get yearly events for 2026-2028
const fromDate = encodeURIComponent("2026-01-01T00:00:00Z");
const toDate = encodeURIComponent("2028-12-31T23:59:59Z");

fetch(`/api/v1/calendar/events/?from_date=${fromDate}&to_date=${toDate}&recurrence=yearly`)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log(`Found ${data.data.results.length} yearly occurrences`);
      // Group by event ID to see all occurrences of each event
      const eventsById = {};
      data.data.results.forEach((occurrence) => {
        if (!eventsById[occurrence.id]) {
          eventsById[occurrence.id] = [];
        }
        eventsById[occurrence.id].push(occurrence.occurrence_date);
      });
      console.log("Events with occurrences:", eventsById);
    } else {
      console.error("Error:", data.error);
    }
  });
```

---

## Validation Details

### Event Date Validation

- **event_date** (Event date/time):
  - **Required**: Yes
  - **Type**: DateTime
  - **Format**: ISO 8601 datetime string
  - **Error codes**:
    - `required`: "This field is required."
    - `invalid`: "Datetime has wrong format. Use one of these formats instead: YYYY-MM-DDThh:mm[:ss[.uuuuuu]][+HH:MM|-HH:MM|Z]."

### Name Fields Validation

- **name_ar** (Arabic name):
  - **Required**: Yes
  - **Type**: String (CharField)
  - **Minimum length**: 2 characters
  - **Maximum length**: 200 characters
  - **Error codes**:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 200 characters."

- **name_en** (English name):
  - **Required**: Yes
  - **Type**: String (CharField)
  - **Minimum length**: 2 characters
  - **Maximum length**: 200 characters
  - **Error codes**:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 200 characters."

### Topic and Section Validation

- **topic** (Related topic):
  - **Required**: Yes
  - **Type**: String (ULID) - ContentNode ID
  - **Must be**: ContentNode with type "topic"
  - **Error codes**:
    - `required`: "This field is required."
    - `invalid`: "Topic must be a ContentNode with type 'topic'."
    - `does_not_exist`: "Invalid pk \"{value}\" - object does not exist."

- **section** (Related section):
  - **Required**: No (optional)
  - **Type**: String (ULID) - ContentNode ID or null
  - **Must be**: ContentNode with type "section" (if provided)
  - **Must belong to**: The selected topic (if provided)
  - **Error codes**:
    - `invalid`: "Section must be a ContentNode with type 'section'."
    - `invalid`: "Section must belong to the selected topic."
    - `does_not_exist`: "Invalid pk \"{value}\" - object does not exist."

### Description Fields Validation

- **description_ar** (Arabic description):
  - **Required**: Yes
  - **Type**: String (TextField)
  - **Minimum length**: 2 characters
  - **Maximum length**: 500 characters
  - **Error codes**:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 500 characters."

- **description_en** (English description):
  - **Required**: Yes
  - **Type**: String (TextField)
  - **Minimum length**: 2 characters
  - **Maximum length**: 500 characters
  - **Error codes**:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 500 characters."

### Place Fields Validation

- **place_ar** (Arabic place):
  - **Required**: Yes
  - **Type**: String (CharField)
  - **Minimum length**: 2 characters
  - **Maximum length**: 200 characters
  - **Error codes**:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 200 characters."

- **place_en** (English place):
  - **Required**: Yes
  - **Type**: String (CharField)
  - **Minimum length**: 2 characters
  - **Maximum length**: 200 characters
  - **Error codes**:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 2 characters."
    - `max_length`: "Ensure this field has no more than 200 characters."

### Recurrence Validation

- **recurrence** (Recurrence type):
  - **Required**: Yes
  - **Type**: String (CharField with choices)
  - **Valid choices**: `no_repeat`, `yearly`, `quarterly`, `monthly`
  - **Default**: `no_repeat`
  - **Error codes**:
    - `required`: "This field is required."
    - `invalid_choice`: "\"{value}\" is not a valid choice."

### Event Color Validation

- **event_color** (Event color):
  - **Required**: Yes
  - **Type**: String (CharField)
  - **Maximum length**: 7 characters
  - **Format**: Must be a valid hex color code (format: `#RRGGBB` - 6 hexadecimal digits after the `#`)
  - **Description**: Hex color code for the event (e.g., `#10b981`)
  - **Error codes**:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 7 characters."
    - `invalid_color`: "Color must be a valid hex color code (e.g., #10b981)"

### Image Validation

- **image** (Event image):
  - **Required**: Yes
  - **Type**: File (ImageField)
  - **Maximum size**: 5MB
  - **Allowed types**: PNG, JPG, JPEG
  - **Error codes**:
    - `required`: "This field is required."
    - `max_file_size`: "File size exceeds maximum allowed size of 5MB."
    - `invalid_mime_type`: "File type not allowed. Allowed types: PNG, JPG, JPEG."

---

## Notes

1. **Recurrence Expansion**: 
   - When both `from_date` and `to_date` are provided, recurring events are automatically expanded into individual occurrences
   - Each occurrence has the same event data but a different `occurrence_date`
   - The same event ID may appear multiple times in results (once per occurrence)
   - Non-recurring events appear once if their `event_date` falls within the range
   - Events that start before `from_date` will only generate occurrences from `from_date` onwards

2. **Recurrence Types**:
   - `no_repeat`: Event occurs only once on `event_date`
   - `yearly`: Event repeats every year on the same date
   - `quarterly`: Event repeats every 3 months
   - `monthly`: Event repeats every month

3. **Authentication**: 
   - GET endpoints are public and do not require authentication
   - POST, PUT, PATCH, and DELETE endpoints require authentication with JWT token and `EMPLOYEE` access context
   - POST, PUT, PATCH, and DELETE endpoints require `calendar_events.calendarevent.write_calendarevent` permission

4. **Read-only Fields**: `id`, `created_at`, `updated_at`, and `occurrence_date` are automatically managed and cannot be set in requests.

5. **Multilingual Support**: The API supports both English and Arabic for names, descriptions, and places.

6. **Response Format**: All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`

7. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, and `detail` for each error.

8. **Pagination**: The list endpoints use limit/offset pagination:
   - Default limit is determined by the pagination class settings
   - Use `limit` and `offset` query parameters to control pagination
   - Response includes pagination metadata: `count`, `next`, `previous`, and `results`
   - `count` represents the total number of events/occurrences available
   - `next` and `previous` contain URLs to navigate between pages (null if no page exists)
   - `results` contains the paginated list of event objects
   - Events are ordered by `event_date` and `created_at` (newest first)

9. **Partial Updates**: PATCH endpoint allows partial updates (only provided fields are updated), while PUT requires all fields.

10. **Delete Endpoint**: DELETE endpoint returns 204 No Content status with empty response body on success.

11. **Datetime Format**: All datetime fields are in ISO 8601 format (timezone-aware).

12. **ID Format**: Event IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers).

13. **Character Limits**: 
    - Names: 2-200 characters (CharField)
    - Descriptions: 2-500 characters (TextField)
    - Places: 2-200 characters (CharField)

14. **File Upload**: 
    - Image uploads use `multipart/form-data` content type
    - Images are stored in MinIO/S3 and served via proxy endpoint
    - Old images are deleted asynchronously when updated or when event is deleted

15. **Topic/Section Relationship**: 
    - Section is optional but if provided, must belong to the selected topic
    - Topic must be a ContentNode with type "topic"
    - Section must be a ContentNode with type "section"

16. **Date Range Filtering**: 
    - When filtering by date range, the database performs efficient pre-filtering
    - Recurring events that could have occurrences in the range are included
    - Final occurrence generation and filtering happens in Python for precision
    - This approach balances performance with accuracy

18. **URL Encoding**: 
   - Date parameters in URLs should be URL-encoded (e.g., `+` becomes `%2B`, `:` becomes `%3A`)
   - Search terms should also be URL-encoded, especially when containing special characters or Arabic text
   - Use `encodeURIComponent()` in JavaScript or similar functions in other languages

19. **Nested Objects**: 
   - **GET endpoints** (both public and admin): Return `topic` and `section` as nested objects with `id`, `name_ar`, and `name_en` fields
   - **POST/PUT/PATCH endpoints** (admin only): Accept `topic` and `section` as their respective ULIDs (strings); responses include `topic_detail` and `section_detail` with the same shape (`id`, `name_ar`, `name_en`) for the linked topic and section

20. **Asynchronous File Deletion**: 
   - Image deletion happens asynchronously using Celery tasks
   - This prevents blocking the API response
   - Deletion failures are logged but don't affect the operation

21. **Ordering**: Events are ordered by `event_date` (ascending) and `created_at` (descending) by default.
