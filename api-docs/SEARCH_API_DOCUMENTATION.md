# Search API Documentation

This document describes the unified search endpoint exposed by `SearchView`. Use it as a reference when integrating search functionality into the frontend or when designing QA test cases.

---

## Base URL

All routes are relative to the search API namespace, typically:

```
/api/v1/search/
```

---

## Endpoint Overview

### Search Content

**GET** `/`

Executes a search across the configured providers (content nodes by default) and returns a list of matching entries.

#### Query Parameters

| Parameter   | Type   | Required | Default | Description                                                                                                  |
| ----------- | ------ | -------- | ------- | ------------------------------------------------------------------------------------------------------------ |
| `q`         | string | Yes      | —       | Search query. Must be non-empty.                                                                             |
| `limit`     | int    | No       | 10      | Maximum number of results per provider.                                                                      |
| `providers` | string | No       | —       | Comma-separated list of provider names (e.g., `content_nodes`).                                              |
| `type`      | string | No       | —       | Provider-specific filter. For `content_nodes`, accepts comma-separated types (`topic`, `section`, `folder`). |

#### Behavior

1. Query is required; missing `q` returns **400 Bad Request**.
2. `providers` parameter selects which providers to query; if omitted, all registered providers are used (currently `content_nodes`).
3. `limit` is parsed as an integer (default 10); invalid values fall back to default.
4. Additional query parameters (such as `type`) are passed to providers as keyword filters.

---

## Responses

### Success (200 OK)

```json
{
  "count": 2,
  "results": [
    {
      "id": "01J0SECTION123456789",
      "type": "section",
      "title_en": "Employment",
      "title_ar": "التوظيف",
      "description_en": "Labor market analysis",
      "description_ar": "تحليل سوق العمل",
      "parent": {
        "id": "01J0TOPIC123456789",
        "type": "topic",
        "title_en": "Economy",
        "title_ar": "الاقتصاد",
        "description_en": "Topic description",
        "description_ar": "وصف الموضوع",
        "parent": null
      },
      "rank": 0.8734
    },
    {
      "id": "01J0FOLDER123456789",
      "type": "folder",
      "title_en": "Labor Surveys",
      "title_ar": "استطلاعات العمل",
      "description_en": "",
      "description_ar": "",
      "parent": {
        "id": "01J0SECTION123456789",
        "type": "section",
        "title_en": "Employment",
        "title_ar": "التوظيف",
        "description_en": "Labor market analysis",
        "description_ar": "تحليل سوق العمل",
        "parent": {
          "id": "01J0TOPIC123456789",
          "type": "topic",
          "title_en": "Economy",
          "title_ar": "الاقتصاد",
          "description_en": "Topic description",
          "description_ar": "وصف الموضوع",
          "parent": null
        }
      },
      "rank": null
    }
  ]
}
```

- `count` – Number of results returned (sum across providers).
- `results` – Provider-agnostic list of result objects.
  - `id` – Provider-specific identifier (ULID/UUID/PK).
  - `type` – Provider-specific type (e.g., `topic`, `section`, `folder`).
  - `title_en`, `title_ar` – Primary titles in English/Arabic.
  - `description_en`, `description_ar` – Optional descriptions.
  - `parent` – Recursive parent chain (topics have `parent = null`; folders include section → topic).
  - `rank` – Relevance score (only available for PostgreSQL full-text search).

### Validation Error (400 Bad Request)

```json
{ "error": "Missing search query" }
```

Returned when `q` is missing or empty.

---

## Error Responses

- **400 Bad Request** – Missing `q` or invalid query parameters.
- **401 Unauthorized** – Not expected (endpoint uses `AllowAny` by default).
- **403 Forbidden** – Not expected unless permissions change in the future.
- **429 Too Many Requests** – Reserved for future throttling.

---

## Provider Notes

Currently the only provider is `content_nodes` which searches the `ContentNode` model:

- **PostgreSQL**: Uses full-text search with ranking (`rank` reflects relevance).
- **SQLite**: Uses `icontains` fallback; `rank` is always `null`.
- `type` filter: comma-separated list of node types (topic/section/folder).
- Results include parent recursion: folder → section → topic.

Additional providers can be registered in `search/providers/`.

---

## Integration Checklist

- [ ] Always send `q` (trim whitespace before submitting).
- [ ] Provide `limit` when you need more/fewer than 10 results.
- [ ] Use `providers=content_nodes` to limit search scope if multiple providers are added later.
- [ ] Pass `type=topic,section` to restrict results to specific node types.
- [ ] Handle empty `results` gracefully (e.g., “No matches” messaging).
- [ ] Display parent breadcrumbs using the recursive `parent` object.
- [ ] For PostgreSQL deployments, show relevance `rank` (optional); hide when `null`.
- [ ] Debounce search input on the client to reduce load.

---

## Testing Scenarios

- Search with valid keyword; verify relevant results and parent chain.
- Search with `type=topic` and confirm only topics are returned.
- Search with unknown `node` types and expect an empty result set.
- Request with missing `q` and confirm a 400 response.
- Request with high `limit` values; ensure backend caps or handles gracefully.
- Compare PostgreSQL vs SQLite behavior (rank availability).

---
