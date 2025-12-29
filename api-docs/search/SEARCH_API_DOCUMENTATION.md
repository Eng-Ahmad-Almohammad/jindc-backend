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

Executes a search across the configured providers (content nodes, datasets, and dashboards by default) and returns a list of matching entries.

#### Query Parameters

| Parameter      | Type   | Required | Default | Description                                                                                                  |
| -------------- | ------ | -------- | ------- | ------------------------------------------------------------------------------------------------------------ |
| `q`            | string | Yes      | —       | Search query. Must be non-empty.                                                                             |
| `limit`        | int    | No       | 10      | Maximum number of results to return (applies to combined results from all providers).                        |
| `offset`       | int    | No       | 0       | Number of results to skip (for pagination).                                                                  |
| `providers`    | string | No       | —       | Comma-separated list of provider names (e.g., `content_nodes,datasets,dashboards`).                           |
| `type`         | string | No       | —       | Provider-specific filter. For `content_nodes`, accepts comma-separated types (`topic`, `section`, `folder`). |
| `is_published` | string | No       | —       | Provider-specific filter. For `datasets` and `dashboards`, accepts `true` or `false` to filter by publish status. |

Examples:

- `GET /?q=economy&limit=10&offset=0`
- `GET /?q=economy&limit=20&offset=10`
- `GET /?q=economy&is_published=true&limit=5`

#### Behavior

1. Query is required; missing `q` returns **400 Bad Request**.
2. `providers` parameter selects which providers to query; if omitted, all registered providers are used (currently `content_nodes`, `datasets`, and `dashboards`).
3. `limit` and `offset` control pagination of the combined results from all providers (default: `limit=10`, `offset=0`).
4. Results are fetched from each provider (up to 100 per provider), then combined and paginated.
5. Additional query parameters (such as `type` or `is_published`) are passed to providers as keyword filters.

---

## Responses

### Success (200 OK)

```json
{
  "count": 25,
  "next": "https://example.com/api/v1/search/?q=economy&limit=10&offset=10",
  "previous": null,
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
      "rank": 0.8734,
      "source": "content_nodes"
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
      "rank": null,
      "source": "content_nodes"
    },
    {
      "id": 42,
      "type": "dataset",
      "title_en": "Employment by Sector",
      "title_ar": "التوظيف حسب القطاع",
      "superset_dataset_id": "123",
      "is_published": true,
      "parent": {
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
        }
      },
      "rank": 0.6543,
      "source": "datasets"
    },
    {
      "id": "01KATFPEBC7YC1WYJK2RN07W24",
      "type": "dashboard",
      "title_en": "Economic Indicators Dashboard",
      "title_ar": "لوحة مؤشرات الاقتصاد",
      "superset_dashboard_id": "123",
      "embed_uuid": "abc-123-def-456",
      "is_published": true,
      "parent": {
        "id": "01J0TOPIC123456789",
        "type": "topic",
        "title_en": "Economy",
        "title_ar": "الاقتصاد",
        "description_en": "Topic description",
        "description_ar": "وصف الموضوع",
        "parent": null
      },
      "rank": 0.5234,
      "source": "dashboards"
    }
  ]
}
```

- `count` – Total number of results available (before pagination).
- `next` – URL for the next page of results (null if there are no more results).
- `previous` – URL for the previous page of results (null if on the first page).
- `results` – Paginated list of result objects (limited by `limit` and `offset`).
  - `id` – Provider-specific identifier (ULID/UUID/PK).
  - `type` – Provider-specific type (e.g., `topic`, `section`, `folder`, `dataset`).
  - `title_en`, `title_ar` – Primary titles in English/Arabic.
  - `description_en`, `description_ar` – Optional descriptions (content nodes only).
  - `parent` – Recursive parent chain (topics have `parent = null`; folders include section → topic; datasets include folder → section → topic).
  - `rank` – Relevance score (only available for PostgreSQL full-text search).
  - `source` – Provider name that returned this result (`content_nodes`, `datasets`, or `dashboards`).
  - `superset_dataset_id` – Superset dataset ID (datasets only).
  - `superset_dashboard_id` – Superset dashboard ID (dashboards only).
  - `embed_uuid` – Superset embed UUID for embedding (dashboards only, may be null).
  - `is_published` – Publish status (datasets and dashboards only).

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

### `content_nodes` Provider

Searches the `ContentNode` model (topics, sections, folders):

- **PostgreSQL**: Uses full-text search with ranking (`rank` reflects relevance).
- **SQLite**: Uses `icontains` fallback; `rank` is always `null`.
- `type` filter: comma-separated list of node types (`topic`, `section`, `folder`).
- Results include parent recursion: folder → section → topic.
- Searches in: node names (English/Arabic) and descriptions (English/Arabic).

### `datasets` Provider

Searches the `Dataset` model (Superset datasets):

- **PostgreSQL**: Uses full-text search with ranking (`rank` reflects relevance).
- **SQLite**: Uses `icontains` fallback; `rank` is always `null`.
- `is_published` filter: `true` or `false` to filter by publish status.
- Results include parent recursion: dataset → folder → section → topic.
- Searches in: dataset names (English/Arabic), folder names, section names, and topic names.

### `dashboards` Provider

Searches the `Dashboard` model (Superset dashboards):

- **PostgreSQL**: Uses full-text search with ranking (`rank` reflects relevance).
- **SQLite**: Uses `icontains` fallback; `rank` is always `null`.
- `is_published` filter: `true` or `false` to filter by publish status.
- Results include entity information: dashboard → entity (ContentNode, MainPage, Governorate, etc.).
- For ContentNode entities, results include parent recursion: dashboard → folder → section → topic (if applicable).
- Searches in: dashboard names (English/Arabic).
- Returns `superset_dashboard_id` and `embed_uuid` (may be null) for embedding purposes.

Additional providers can be registered in `search/providers/`.

---

## Integration Checklist

- [ ] Always send `q` (trim whitespace before submitting).
- [ ] Use `limit` and `offset` for pagination (default: `limit=10`, `offset=0`).
- [ ] Use `providers=content_nodes,datasets,dashboards` to search specific providers, or omit to search all.
- [ ] Pass `type=topic,section` to restrict content node results to specific node types.
- [ ] Pass `is_published=true` to filter datasets and dashboards by publish status.
- [ ] Handle empty `results` gracefully (e.g., "No matches" messaging).
- [ ] Display parent breadcrumbs using the recursive `parent` object.
- [ ] For PostgreSQL deployments, show relevance `rank` (optional); hide when `null`.
- [ ] Use the `source` field to distinguish between content nodes, datasets, and dashboards in the UI.
- [ ] For dashboards, use `embed_uuid` (if available) for embedding Superset dashboards.
- [ ] Debounce search input on the client to reduce load.

---

## Testing Scenarios

- Search with valid keyword; verify relevant results and parent chain from all providers.
- Test pagination: use `limit=5&offset=0`, then `limit=5&offset=5` to verify pagination works.
- Search with `type=topic` and confirm only topics are returned from content_nodes.
- Search with `providers=datasets` and verify only dataset results are returned.
- Search with `providers=dashboards` and verify only dashboard results are returned.
- Search with `is_published=true` and confirm only published datasets/dashboards are returned.
- Search with `is_published=false` and confirm only unpublished datasets/dashboards are returned.
- Search with `providers=content_nodes,datasets,dashboards` and verify results from all providers.
- Verify dataset results include full parent chain (folder → section → topic).
- Verify dashboard results include entity information and parent chain (if entity is ContentNode).
- Search with unknown `node` types and expect an empty result set.
- Request with missing `q` and confirm a 400 response.
- Request with high `limit` values; ensure backend caps or handles gracefully.
- Request with `offset` beyond available results; verify empty results array.
- Compare PostgreSQL vs SQLite behavior (rank availability).
- Verify that dataset searches match against dataset names and parent node names.
- Verify that dashboard searches match against dashboard names (English/Arabic).
- Verify dashboard results include `superset_dashboard_id` and `embed_uuid` fields.

---
