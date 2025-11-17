# Delete Dataset API Documentation

This document describes the endpoint responsible for deleting a locally stored Superset dataset.
It follows the same structure as the other Superset integration API docs and includes expected status codes.

---

## Base URL

All routes are mounted under the Superset integration namespace:

```
/api/v1/superset/
```

---

## Endpoint Overview

### Delete Dataset

**DELETE** `/datasets/<id>/`

Deletes a `Dataset` record by its local identifier. This action removes the local linkage and configuration only; it does not modify or delete any dataset in Apache Superset.

#### Path Parameters

| Param | Type | Required | Description                     |
| ----- | ---- | -------- | ------------------------------- |
| `id`  | int  | Yes      | Local dataset primary key (PK). |

Example:

- `DELETE /datasets/42/`

---

## Responses

### 204 No Content

Returned when the dataset is successfully deleted. The response body is empty.

```
(no body)
```

### 401 Unauthorized _(future permission enforcement)_

```json
{ "detail": "Authentication credentials were not provided." }
```

### 403 Forbidden _(future permission enforcement)_

```json
{ "detail": "You do not have permission to perform this action." }
```

### 404 Not Found

Returned when the dataset with the specified `id` does not exist.

```json
{ "detail": "Not found." }
```

### 429 Too Many Requests _(reserved for throttling)_

```json
{ "detail": "Request was throttled. Expected available in 1 second." }
```

### 500 Internal Server Error

Unexpected server error:

```json
{ "detail": "Internal Server Error" }
```

---

## Integration Notes

- This operation only affects the local application state; Superset itself is not modified.
- Ensure the item is not referenced by other objects in your UI (e.g., confirm before deleting).
- After successful deletion (204), refresh the dataset list to remove the item client-side.
