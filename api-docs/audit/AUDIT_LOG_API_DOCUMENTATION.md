# Audit Log API Documentation

This document describes the **centralized audit trail** read endpoints. Use this as a reference for frontend implementation and filtering.

## Base URL

All endpoints are under `/api/v1/audit/`.

## Response Format

All API responses are wrapped by middleware in the following format:

**Success Response (2xx status codes):**

```json
{
  "success": true,
  "data": { }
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

The error format follows the DRF Standardized Errors handler structure.

---

## Authentication Overview

These endpoints require authentication with JWT token and **`EMPLOYEE`** access context.

**Permission Required:**

- `audit.auditlog.read_auditlog` with `EMPLOYEE` access context

---

## Audit Log Endpoints

### 1) List Audit Logs

**GET** `/logs/`

**Authentication:** Required (JWT token)  
**Access Context:** `EMPLOYEE` required  
**Permission:** `audit.auditlog.read_auditlog`

Returns audit log entries ordered by `timestamp` descending (newest first).

#### Query Parameters (Filtering)

- `module` (string, optional)
  - One of the supported module values:
    - `researcher_application`
    - `request_data_applications`
    - `external_entity_excel_application`
    - `organization`
    - `calendar_events`
    - `contact_us`
    - `faq`
    - `feedback`
    - `help_center`
    - `platforms`
    - `policies`
    - `right_to_access_information`
    - `service_instruction`
    - `social_media`
    - `population_clock`
    - `topic`
    - `section`
    - `folder`
    - `users`
    - `roles`
    - `kpi`
    - `kpi_with_trends`
    - `governorate_kpi`
    - `dataset`
    - `dataset_configuration`
    - `dashboard`
    - `workflow_actions`

- `action` (string, optional)
  - Case-insensitive partial match (icontains)
  - Example: `?action=created`
  - Example: `?action=step_completed`

- `result` (string, optional)
  - Case-insensitive exact match (iexact)
  - Example: `?result=success`

- `actor_id` (string, optional)
  - Exact match on user ULID
  - Example: `?actor_id=01JDQKUSR000000000001`

- `object_id` (string, optional)
  - Exact match on object ULID (the audited object id)
  - Example: `?object_id=01JDQKKPI000000000001`

- `content_type_id` (integer, optional)
  - Exact match on Django `ContentType` id
  - Example: `?content_type_id=42`

- `timestamp_after` (datetime, optional)
  - Filter entries where `timestamp >= timestamp_after`
  - Example: `?timestamp_after=2026-01-01T00:00:00Z`

- `timestamp_before` (datetime, optional)
  - Filter entries where `timestamp <= timestamp_before`
  - Example: `?timestamp_before=2026-12-31T23:59:59Z`

- `search` (string, optional)
  - Case-insensitive partial match (icontains) on:
    - `actor.full_name`
    - `source_ip`
  - Examples:
    - `?search=john`
    - `?search=192.168`

#### Pagination

This endpoint uses limit/offset pagination.

- `limit` (integer, optional)
- `offset` (integer, optional)

**Note:** Depending on your global pagination configuration, the response `data` can be:

- A paginated object: `{count, next, previous, results}`
- Or a raw array of items (if pagination is not applied)

#### Response Fields (per item)

- `id` (string)
- `timestamp` (string, ISO 8601 datetime)
- `actor` (object | null)
  - `id`, `full_name`, `email`
- `action` (string)
- `module` (string)
- `module_display` (string)
- `result` (string)
- `content_type` (integer | null)
- `content_type_model` (string | null)
- `object_id` (string)
- `source_ip` (string | null)

#### Example Response (200 OK)

```json
{
  "success": true,
  "data": {
    "count": 2,
    "next": null,
    "previous": null,
    "results": [
      {
        "id": "01KM0DEM7DBXZMKX66S08HB3V7",
        "timestamp": "2026-03-18T12:06:44.205684Z",
        "actor": null,
        "action": "updated",
        "module": "kpi",
        "module_display": "KPI",
        "result": "success",
        "content_type": null,
        "content_type_model": null,
        "object_id": "",
        "source_ip": null
      },
      {
        "id": "01KM0DF2CKKJ9P1G0JP7YQWJ5K",
        "timestamp": "2026-03-18T12:05:10.100000Z",
        "actor": {
          "id": "01JDQKUSR000000000001",
          "full_name": "Audit Reader",
          "email": "audit.reader@example.com"
        },
        "action": "created",
        "module": "faq",
        "module_display": "FAQ",
        "result": "success",
        "content_type": 18,
        "content_type_model": "faq",
        "object_id": "01JDQKFAQ000000000001",
        "source_ip": "203.0.113.10"
      }
    ]
  }
}
```

---

### 2) Retrieve Audit Log Detail

**GET** `/logs/<id>/`

**Authentication:** Required (JWT token)  
**Access Context:** `EMPLOYEE` required  
**Permission:** `audit.auditlog.read_auditlog`

Returns a single audit log entry including the diff fields.

#### Path Parameters

- `id` (string, required)
  - AuditLog ULID

#### Response Fields

- `id`
- `timestamp`
- `actor` (object | null)
- `action`
- `module`
- `module_display`
- `result`
- `content_type` (integer | null)
- `content_type_model` (string | null)
- `object_id`
- `source_ip`
- `user_agent`
- `data_before` (object)
- `data_after` (object)
- `additional_data` (object)

#### Example Response (200 OK)

```json
{
  "success": true,
  "data": {
    "id": "01KM0DF2CKKJ9P1G0JP7YQWJ5K",
    "timestamp": "2026-03-18T12:05:10.100000Z",
    "actor": {
      "id": "01JDQKUSR000000000001",
      "full_name": "Audit Reader",
      "email": "audit.reader@example.com"
    },
    "action": "updated",
    "module": "kpi",
    "module_display": "KPI",
    "result": "success",
    "content_type": 12,
    "content_type_model": "kpi",
    "object_id": "01JDQKKPI000000000001",
    "source_ip": "203.0.113.10",
    "user_agent": "Mozilla/5.0 ...",
    "data_before": {
      "name_en": "Old KPI name"
    },
    "data_after": {
      "name_en": "New KPI name"
    },
    "additional_data": {
      "workflow_instance_id": "01JDQKWI000000000001"
    }
  }
}
```

