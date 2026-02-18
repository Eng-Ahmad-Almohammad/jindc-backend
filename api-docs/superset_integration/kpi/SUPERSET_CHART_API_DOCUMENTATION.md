# Superset Chart API Documentation

This document describes the chart listing endpoint used to fetch available Superset charts.

## Base URL

Superset integration endpoints are mounted under:

- `/api/v1/superset/`

## Response Wrapper

Responses are wrapped by middleware.

- Success:

```json
{
  "success": true,
  "data": {}
}
```

- Error:

```json
{
  "success": false,
  "error": {
    "type": "validation_error | client_error | server_error",
    "errors": [
      {
        "attr": "field_name_or_null",
        "code": "error_code",
        "detail": "Error message"
      }
    ]
  }
}
```

## Endpoint

### List Available Charts

- **Method:** `GET`
- **Path:** `/chart/`
- **Auth:** requires authenticated user with `EMPLOYEE` access context

### Query Parameters

- `chart_type` (optional, default: `big_number`)
  - allowed values:
    - `big_number`
    - `big_number_with_trend`
  - if invalid: `400` with code `invalid_chart_type`

- `search` (optional)
  - case-insensitive partial match on Superset chart name (`slice_name`)
  - trimmed; empty string behaves like not provided

- `page` (optional, default: `1`)
  - non-negative integer (`>= 0`)
  - invalid values fallback to default

- `page_size` (optional, default: `10`)
  - positive integer (`> 0`)
  - invalid values fallback to default

## Business Mapping

- `chart_type=big_number` maps to Superset `viz_type=big_number_total`
- `chart_type=big_number_with_trend` maps to Superset `viz_type=big_number`

The backend requests only these chart fields from Superset:

- `id`
- `slice_name`
- `viz_type`

## Success Response (200)

```json
{
  "success": true,
  "data": {
    "count": 25,
    "next": "http://example.com/api/v1/superset/chart/?chart_type=big_number&page=2&page_size=10",
    "previous": null,
    "results": [
      {
        "id": 123,
        "slice_name": "Total Population",
        "viz_type": "big_number_total"
      }
    ],
    "chart_type": "big_number"
  }
}
```

## Error Cases

### 400 Invalid `chart_type`

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": null,
        "code": "invalid_chart_type",
        "detail": "Invalid chart_type. Must be one of: big_number, big_number_with_trend"
      }
    ]
  }
}
```

### 401 Unauthorized

Returned when authentication is missing/invalid.

### 403 Forbidden

Returned when user does not have required access context.

### 500 Superset Failure

The endpoint returns `500` if Superset call fails with message:

- `Failed to fetch charts: <error>`

## Example Requests

### Big Number Charts

```javascript
fetch("/api/v1/superset/chart/?chart_type=big_number", {
  headers: { Authorization: "Bearer <token>" },
});
```

### Big Number with Trend

```javascript
fetch("/api/v1/superset/chart/?chart_type=big_number_with_trend", {
  headers: { Authorization: "Bearer <token>" },
});
```

### With Search and Pagination

```javascript
fetch(
  "/api/v1/superset/chart/?chart_type=big_number&search=population&page=1&page_size=20",
  {
    headers: { Authorization: "Bearer <token>" },
  },
);
```

## Notes

1. Response pagination keys are `count`, `next`, `previous`, `results`.
2. `chart_type` is echoed in response for UI convenience.
3. This endpoint is typically used by KPI creation UI to select a Superset chart.
