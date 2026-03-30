# Table metadata API documentation

This document describes **table metadata** endpoints (indicator/table documentation): **exactly one `TableMetadata` row per folder `ContentNode`** (database `OneToOneField`), plus nested **related concepts**. Use it as a reference for frontend validation and integration.

## Base URL

All endpoints are under `/api/v1/content/` (exact base path may vary based on your Django URL configuration).

| Area | Path prefix |
| ---- | ----------- |
| Public (read-only) | `/table-metadata/` |
| Admin (full CRUD) | `/admin/table-metadata/` |

## Response format

All API responses are wrapped by middleware in the following format:

**Success response (2xx status codes):**

```json
{
  "success": true,
  "data": { ... }
}
```

**Error response (4xx/5xx status codes):**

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

## Authentication overview

This API uses **JWT (JSON Web Tokens)** where authentication is required.

### Public endpoints (`/table-metadata/`)

- **List and retrieve**: No authentication (`AllowAny`).
- Data is **scoped** to rows whose **linked folder** is **published** (latest non-archived version with a completed workflow instance). If the folder is not published, the metadata row does not appear in public list/detail.

### Admin endpoints (`/admin/table-metadata/`)

- **GET (list, retrieve)**: Authenticated user with **`EMPLOYEE`** access context and permission **`content.contentnode.read_contentnode`**.
- **POST, PUT, PATCH, DELETE**: Authenticated user with **`EMPLOYEE`** access context and permission **`content.contentnode.write_contentnode`**.

### Authentication header

Authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Resource shape (list and detail)

List and detail use the **same serializer**; each item includes the same fields.

### Top-level fields

| Field | Type | Required on create | Notes |
| ----- | ---- | ------------------ | ----- |
| `id` | string (ULID) | — | Read-only |
| `table_name_ar` | string, max 500 | Yes | |
| `table_name_en` | string, max 500 | Yes | |
| `table_definition_ar` | string, max 500 | No | May be empty string |
| `table_definition_en` | string, max 500 | No | |
| `data_collecting_org_ar` | string, max 500 | No | |
| `data_collecting_org_en` | string, max 500 | No | |
| `indicator_calculating_org_ar` | string, max 500 | No | |
| `indicator_calculating_org_en` | string, max 500 | No | |
| `indicator_publishing_org_ar` | string, max 500 | No | |
| `indicator_publishing_org_en` | string, max 500 | No | |
| `search_keywords_ar` | string, max 500 | No | No server-side “max 7 words” validation |
| `search_keywords_en` | string, max 500 | No | |
| `table_objectives_ar` | string, max 500 | No | |
| `table_objectives_en` | string, max 500 | No | |
| `table_properties_ar` | string, max 500 | Yes | |
| `table_properties_en` | string, max 500 | Yes | |
| `methodology_name_ar` | string, max 500 | No | |
| `methodology_name_en` | string, max 500 | No | |
| `indicator_calculation_method_ar` | string, max 500 | No | |
| `indicator_calculation_method_en` | string, max 500 | No | |
| `periodicity_ar` | string, max 500 | No | |
| `periodicity_en` | string, max 500 | No | |
| `data_source_type_ar` | string, max 500 | Yes | |
| `data_source_type_en` | string, max 500 | Yes | |
| `data_source_name_ar` | string, max 500 | No | |
| `data_source_name_en` | string, max 500 | No | |
| `subject_name_ar` | string, max 500 | Yes | |
| `subject_name_en` | string, max 500 | Yes | |
| `base_year_ar` | string, max 500 | No | |
| `base_year_en` | string, max 500 | No | |
| `classifications_used_ar` | string, max 500 | No | |
| `classifications_used_en` | string, max 500 | No | |
| `contact_person_ar` | string, max 500 | No | |
| `contact_person_en` | string, max 500 | No | |
| `margin_of_error_ar` | string, max 500 | No | |
| `margin_of_error_en` | string, max 500 | No | |
| `notes_ar` | string, max 500 | No | |
| `notes_en` | string, max 500 | No | |
| `folder` | string (ULID) | **Yes** on create | `ContentNode` id with `type === "folder"`. **At most one** metadata row per folder; creating a duplicate returns **400**. Optional on PATCH (reassign only if target folder has no metadata). |
| `related_concepts` | array of objects | No | See below; omitted on PATCH leaves children unchanged |
| `created_at` | ISO 8601 datetime | — | Read-only |
| `updated_at` | ISO 8601 datetime | — | Read-only |

### `related_concepts[]` object

| Field | Type | Required | Notes |
| ----- | ---- | -------- | ----- |
| `id` | string (ULID) | — | Read-only on response; omit on create |
| `term_ar` | string, max 500 | No | |
| `definition_ar` | string, max 500 | No | |
| `term_en` | string, max 500 | No | |
| `definition_en` | string, max 500 | No | |
| `sort_order` | integer | No | Defaults to array index when creating rows |

**Write behavior:** On **create**, sending `related_concepts` creates rows after the parent is saved. On **update**, if the request body **includes** the key `related_concepts`, existing rows are **replaced** by the new list (send `[]` to clear). If **`related_concepts` is omitted** on **PATCH**, existing rows are **not** changed.

---

## Public endpoints

---

### 1. List table metadata (public)

**GET** `/table-metadata/`

**Authentication:** Not required.

**Query parameters:**

- `folder` (optional, string): Exact folder `ContentNode` id; only returns the row for that folder if it exists **and** (for public list) the folder is published.
- `search` (optional, string): Case-insensitive search across `table_name_en`, `table_name_ar`, `subject_name_en`, `subject_name_ar`.

**Response (200 OK):**

Array of full table metadata objects (same shape as retrieve). Example (abbreviated):

```json
{
  "success": true,
  "data": [
    {
      "id": "01JDQKTMD0000000000001",
      "table_name_ar": "جدول",
      "table_name_en": "Table",
      "table_definition_ar": "",
      "table_definition_en": "",
      "data_collecting_org_ar": "",
      "data_collecting_org_en": "",
      "indicator_calculating_org_ar": "",
      "indicator_calculating_org_en": "",
      "indicator_publishing_org_ar": "",
      "indicator_publishing_org_en": "",
      "search_keywords_ar": "",
      "search_keywords_en": "",
      "table_objectives_ar": "",
      "table_objectives_en": "",
      "table_properties_ar": "…",
      "table_properties_en": "…",
      "methodology_name_ar": "",
      "methodology_name_en": "",
      "indicator_calculation_method_ar": "",
      "indicator_calculation_method_en": "",
      "periodicity_ar": "",
      "periodicity_en": "",
      "data_source_type_ar": "…",
      "data_source_type_en": "…",
      "data_source_name_ar": "",
      "data_source_name_en": "",
      "subject_name_ar": "…",
      "subject_name_en": "…",
      "base_year_ar": "",
      "base_year_en": "",
      "classifications_used_ar": "",
      "classifications_used_en": "",
      "contact_person_ar": "",
      "contact_person_en": "",
      "margin_of_error_ar": "",
      "margin_of_error_en": "",
      "notes_ar": "",
      "notes_en": "",
      "folder": "01JDQKCNODE0000000000F1",
      "related_concepts": [
        {
          "id": "01JDQKTRC0000000000001",
          "term_ar": "",
          "definition_ar": "",
          "term_en": "Term",
          "definition_en": "Definition",
          "sort_order": 0
        }
      ],
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    }
  ]
}
```

---

### 2. Retrieve table metadata (public)

**GET** `/table-metadata/{id}/`

**Authentication:** Not required.

**Path parameters:**

- `id` (string, required): Table metadata ULID.

**Response (200 OK):** Single object; same fields as list item.

**Error responses:**

- **404 Not Found** if the id does not exist **or** the row is not linked to any **published** folder (public queryset).

---

## Admin endpoints

---

### 3. List table metadata (admin)

**GET** `/admin/table-metadata/`

**Authentication:** Required (`EMPLOYEE` + `content.contentnode.read_contentnode`).

**Query parameters:** Same as public list (`folder`, `search`).

**Response (200 OK):** Array of full objects (same shape as public list/detail). Includes **all** rows, not only those tied to published folders.

**Error responses:**

- **401** – Missing or invalid authentication.
- **403** – Missing permission or wrong access context.

---

### 4. Create table metadata (admin)

**POST** `/admin/table-metadata/`

**Authentication:** Required (`EMPLOYEE` + `content.contentnode.write_contentnode`).

**Request body (JSON):** All **required** scalar fields (see table above) plus **`folder`** (single folder ULID, required) and optional `related_concepts` (array).

**Minimal example:**

```json
{
  "table_name_ar": "جدول",
  "table_name_en": "Table",
  "table_properties_ar": "خصائص",
  "table_properties_en": "Properties",
  "data_source_type_ar": "نوع",
  "data_source_type_en": "Type",
  "subject_name_ar": "موضوع",
  "subject_name_en": "Subject",
  "folder": "01JDQKCNODE0000000000F1",
  "related_concepts": [
    {
      "term_en": "KPI",
      "definition_en": "Key performance indicator",
      "sort_order": 0
    }
  ]
}
```

**Response (201 Created):** Created object (same shape as retrieve).

**Validation notes:**

- `folder` must reference an existing `ContentNode` with `type` **folder**; otherwise **`400`** on `folder`. A second create for the same folder returns **400** (unique per folder).

---

### 5. Retrieve table metadata (admin)

**GET** `/admin/table-metadata/{id}/`

**Authentication:** Required (`EMPLOYEE` + `content.contentnode.read_contentnode`).

**Path parameters:**

- `id` (string, required): Table metadata ULID.

**Response (200 OK):** Full object.

**Error responses:**

- **404** – Unknown id.

---

### 6. Full update table metadata (admin)

**PUT** `/admin/table-metadata/{id}/`

**Authentication:** Required (`EMPLOYEE` + `content.contentnode.write_contentnode`).

**Request body:** Full representation: all writable scalar fields, **`folder`**, and `related_concepts` as needed. Read-only fields: `id`, `created_at`, `updated_at`.

**Related concepts:** If `related_concepts` is present, it **replaces** all existing rows.

**Folder:** Changing `folder` via PUT/PATCH is allowed only if the target folder does not already have table metadata (unless it is the same folder).

**Response (200 OK):** Updated object.

---

### 7. Partial update table metadata (admin)

**PATCH** `/admin/table-metadata/{id}/`

**Authentication:** Required (`EMPLOYEE` + `content.contentnode.write_contentnode`).

**Request body:** Only fields to change. Omit `related_concepts` to leave child rows unchanged; include `related_concepts` (including `[]`) to replace.

**Response (200 OK):** Updated object.

---

### 8. Delete table metadata (admin)

**DELETE** `/admin/table-metadata/{id}/`

**Authentication:** Required (`EMPLOYEE` + `content.contentnode.write_contentnode`).

**Response (204 No Content)** on success.

**Error responses:**

- **404** – Unknown id.

---

## Filtering

### `folder` (exact)

Restricts results to the metadata row for that folder id (if any).

**Examples:**

```
GET /api/v1/content/table-metadata/?folder=01JDQKCNODE0000000000F1
GET /api/v1/content/admin/table-metadata/?folder=01JDQKCNODE0000000000F1
```

### `search` (icontains)

Matches substrings in table name and subject name fields (EN/AR).

**Example:**

```
GET /api/v1/content/table-metadata/?search=population
```

---

## Permissions

| Operation | Public `/table-metadata/` | Admin `/admin/table-metadata/` |
| --------- | ------------------------- | ------------------------------ |
| List / retrieve | None | `content.contentnode.read_contentnode` + `EMPLOYEE` |
| Create / update / delete | N/A | `content.contentnode.write_contentnode` + `EMPLOYEE` |

Users with the **admin** role (or equivalent full-access behavior in your identity app) bypass normal permission checks.

---

## Frontend validation checklist

### Create (POST)

- [ ] **Auth** (admin only): Bearer token, `EMPLOYEE` context, write permission.
- [ ] **Required strings** (max length 500 each):  
  `table_name_ar`, `table_name_en`, `table_properties_ar`, `table_properties_en`,  
  `data_source_type_ar`, `data_source_type_en`,  
  `subject_name_ar`, `subject_name_en`.
- [ ] **`folder`**: Single folder `ContentNode` id; must be unique (no existing metadata for that folder).
- [ ] **`related_concepts`**: Optional; each item may include `term_*`, `definition_*`, `sort_order`.

### Update (PATCH)

- [ ] Send only changed fields.
- [ ] To **clear** related concepts, send `"related_concepts": []`.
- [ ] To **leave** related concepts unchanged, **omit** `related_concepts`.

### Public read

- [ ] No token required for `/table-metadata/`.
- [ ] Expect **empty list** or **404** when no published folder is linked.

---

## Example requests

### Public list

```javascript
fetch("/api/v1/content/table-metadata/?search=جدول", {
  headers: { "Content-Type": "application/json" },
})
  .then((r) => r.json())
  .then((data) => {
    if (data.success) console.log(data.data);
  });
```

### Admin create

```javascript
fetch("/api/v1/content/admin/table-metadata/", {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    table_name_ar: "…",
    table_name_en: "…",
    table_properties_ar: "…",
    table_properties_en: "…",
    data_source_type_ar: "…",
    data_source_type_en: "…",
    subject_name_ar: "…",
    subject_name_en: "…",
    folder: "<folder_ulid>",
    related_concepts: [],
  }),
})
  .then((r) => r.json())
  .then((data) => {
    if (data.success) console.log(data.data);
  });
```

### Admin delete

```javascript
fetch(`/api/v1/content/admin/table-metadata/${id}/`, {
  method: "DELETE",
  headers: { Authorization: "Bearer <access_token>" },
}).then((r) => {
  if (r.status === 204) console.log("Deleted");
});
```

---

## Notes

1. Datetimes are ISO 8601 (UTC).
2. Primary keys are ULIDs.
3. **List and detail** return the **same** field set for table metadata.
4. **Public** visibility depends on the **linked folder** being **published** (`get_latest_published_versions` semantics for `ContentNode` type `folder`).
5. **One row per folder** at the database level (`OneToOneField`).
6. **Write** permission implies **read** for hierarchical permission checks only where your identity layer implements that rule; admin **GET** still checks **read** permission explicitly in this viewset.
7. Success and error envelopes follow your API middleware (`success` / `data` / `error`).
