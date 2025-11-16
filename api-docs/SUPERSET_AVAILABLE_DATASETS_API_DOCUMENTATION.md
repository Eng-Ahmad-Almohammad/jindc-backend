# Superset Available Datasets API Documentation

This document describes the Superset integration endpoint for retrieving datasets that are not yet published in the portal. Use it as a reference for frontend behavior, QA scenarios, and backend contract validation.

---

## Base URL

All routes are relative to the Superset integration base path, typically:

```
/api/v1/superset/
```

---

## Overview

- Lists datasets fetched from Apache Superset that have not been published locally (`Dataset.superset_dataset_id`).
- Supports pagination (page, page size) and case-insensitive search on `table_name`.
- Returns lightweight metadata (`id`, `table_name`); column names are fetched on demand via a separate endpoint.
- Superset responses are cached for five minutes to reduce load.

---

## Endpoints

### 1. List Available Datasets

**GET** `/datasets/available/`

Retrieve a paginated list of Superset datasets that can be published.

#### Query Parameters

| Parameter   | Type   | Required | Default | Description                                                    |
| ----------- | ------ | -------- | ------- | -------------------------------------------------------------- |
| `page`      | int    | No       | 1       | 0-based page number. Non-positive values fall back to default. |
| `page_size` | int    | No       | 10      | Number of datasets per page. Non-positive values fall back.    |
| `search`    | string | No       | —       | Case-insensitive substring filter on Superset `table_name`.    |

#### Example

```
GET /api/v1/superset-integration/datasets/available/?page=2&page_size=5&search=gov
```

#### Superset Query Mapping

When `search` is provided, the backend forwards this payload to Superset:

```json
{
  "filters": [
    {
      "col": "table_name",
      "opr": "ct",
      "value": "<search_term>"
    }
  ],
  "page": <page-1>,
  "page_size": <page_size>,
  "columns": ["id", "table_name"]
}
```

- Superset uses zero-based pages; the backend converts the 1-based `page` parameter accordingly.
- Published datasets are filtered out after the Superset response is received.

#### Response (200 OK)

```json
{
  "page": 2,
  "page_size": 5,
  "total": 37,
  "results": [
    {
      "id": 105,
      "table_name": "gov_employee_stats"
    },
    {
      "id": 112,
      "table_name": "gov_budget_overview"
    }
  ]
}
```

##### Field Reference

- `page`: Current page (minimum 0).
- `page_size`: Number of items returned in `results`.
- `total`: Total Superset datasets that match the filter before local exclusion.
- `results`: Array of dataset descriptors.
  - `id`: Superset dataset ID.
  - `table_name`: Superset table name.

#### Error Responses

- **500 Internal Server Error** – Superset API failure or unexpected payload.
  - Example: `{ "error": "Failed to fetch datasets: <details>" }`

---

### 2. Get Dataset Columns

**GET** `/datasets/available/{superset_id}/columns/`

Retrieve column names for a specific Superset dataset.

#### Path Parameters

| Parameter     | Type | Required | Description                 |
| ------------- | ---- | -------- | --------------------------- |
| `superset_id` | int  | Yes      | Superset dataset identifier |

#### Response (200 OK)

```json
{
  "superset_id": 105,
  "columns": ["employee_id", "department", "average_salary"]
}
```

#### Error Responses

- **400 Bad Request** – Reserved for future validation of malformed IDs.
- **404 Not Found** – Dataset not found in Superset.
- **500 Internal Server Error** – Superset API failure or unexpected payload.
- **429 Too Many Requests** – Reserved for future throttling support.

---

## Integration Checklist

- [ ] Provide `page` / `page_size` to control pagination; rely on defaults when unnecessary.
- [ ] Debounce `search` input to reduce Superset calls.
- [ ] Display empty-state messaging when `results` is an empty array.
- [ ] Fetch columns on demand via `GET /datasets/available/{superset_id}/columns/` when the user expands a dataset.
- [ ] After publishing a dataset via `POST /datasets/publish/`, refetch this endpoint so the dataset disappears.
- [ ] Consider caching responses client-side for quick back-and-forth navigation.

---

## Testing Scenarios

- Request without query parameters to confirm defaults.
- Request with `search` that yields results and one that yields none.
- Request with `page` beyond the dataset count to confirm empty `results`.
- Ensure locally published datasets no longer appear.
- Fetch column names for a dataset and confirm responses update after schema changes.
- Validate response times after initial cache warm-up.

---
