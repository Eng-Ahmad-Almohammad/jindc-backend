# Search API Documentation

This document describes the search endpoints exposed by the search app. Use it as a reference when integrating search functionality into the frontend or when designing QA test cases.

---

## Base URL

All routes are relative to the search API namespace, typically:

```
/api/v1/search/
```

---

## Endpoint Overview

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Full search with pagination and filters |
| `/autocomplete/` | GET | Text completions for search input (like Google) |

---

## Search Content

**GET** `/`

Executes a search across the configured providers (all providers by default) and returns a list of matching entries. Available providers: `content_nodes`, `datasets`, `dashboards`, `kpis`, `kpi_with_trends`, `governorates`, `regions`, `districts`.

#### Query Parameters

| Parameter      | Type   | Required | Default | Description                                                                                                  |
| -------------- | ------ | -------- | ------- | ------------------------------------------------------------------------------------------------------------ |
| `q`            | string | Yes      | —       | Search query. Must be non-empty.                                                                             |
| `limit`        | int    | No       | 10      | Maximum number of results to return (applies to combined results from all providers).                        |
| `offset`       | int    | No       | 0       | Number of results to skip (for pagination).                                                                  |
| `providers`    | string | No       | —       | Comma-separated list of provider names (e.g., `content_nodes,datasets,dashboards,kpis,governorates`). Available providers: `content_nodes`, `datasets`, `dashboards`, `kpis`, `kpi_with_trends`, `governorates`, `regions`, `districts`. |
| `type`         | string | No       | —       | Provider-specific filter. For `content_nodes`, accepts comma-separated types (`topic`, `section`, `folder`). |
| `is_published` | string | No       | —       | Provider-specific filter. For `datasets` and `dashboards`, accepts `true` or `false` to filter by publish status. |
| `categories`   | string | No       | —       | Comma-separated list of topic/section IDs to filter search results. Restricts results to the specified categories and their descendants. Applies to: `content_nodes`, `datasets`, `dashboards`, `kpis`, `kpi_with_trends`. |

Examples:

- `GET /?q=economy&limit=10&offset=0`
- `GET /?q=economy&limit=20&offset=10`
- `GET /?q=economy&is_published=true&limit=5`
- `GET /?q=معدل&categories=01KDMGZKQRCYGC27MCXPTEX8Q3` (search within a specific topic)
- `GET /?q=data&categories=01TOPIC1,01TOPIC2&providers=datasets,kpis` (search datasets and KPIs within multiple topics)

#### Behavior

1. Query is required; missing `q` returns **400 Bad Request**.
2. `providers` parameter selects which providers to query; if omitted, all registered providers are used (currently: `content_nodes`, `datasets`, `dashboards`, `kpis`, `kpi_with_trends`, `governorates`, `regions`, `districts`).
3. `limit` and `offset` control pagination of the combined results from all providers (default: `limit=10`, `offset=0`).
4. Results are fetched from each provider (up to 100 per provider), then combined and paginated.
5. Additional query parameters (such as `type`, `is_published`, or `categories`) are passed to providers as keyword filters.
6. `categories` parameter filters results to items within the specified topic/section IDs and their descendants. This is useful for scoped searches within a specific content hierarchy.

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
      "providers": [
        {
          "id": "01JDQKPROV0000000001",
          "provider": "flourish",
          "language": "en",
          "embed_type": "script",
          "external_id": null,
          "embed_payload": {
            "html": "<div class='flourish-embed'...></div><script src='https://public.flourish.studio/resources/embed.js'></script>"
          },
          "is_active": true
        },
        {
          "id": "01JDQKPROV0000000002",
          "provider": "superset",
          "language": "en",
          "embed_type": "token",
          "external_id": "123",
          "embed_payload": {
            "embed_uuid": "abc-123-def-456"
          },
          "is_active": true
        }
      ],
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
    },
    {
      "id": "01JDQKKPI000000000001",
      "type": "kpi",
      "title_en": "Total Population",
      "title_ar": "إجمالي السكان",
      "description_en": "Total population count",
      "description_ar": "عدد السكان الإجمالي",
      "icon": "users",
      "icon_color": "#10b981",
      "positive_change_color": "#10b981",
      "negative_change_color": "#ef4444",
      "current_value": "1050000.00",
      "previous_value": "1000000.00",
      "unit_en": "people",
      "unit_ar": "أشخاص",
      "parent": {
        "id": "01JDQKTOPIC00000000001",
        "type": "topic",
        "title_en": "Economy",
        "title_ar": "الاقتصاد",
        "description_en": "Economic indicators",
        "description_ar": "مؤشرات اقتصادية",
        "parent": null
      },
      "rank": 0.7892,
      "source": "kpis"
    },
    {
      "id": "01JDQKKPIWT00000000001",
      "type": "kpi_with_trends",
      "name_en": "GDP Growth Rate",
      "name_ar": "معدل نمو الناتج المحلي",
      "description_en": "Annual GDP growth rate with trend",
      "description_ar": "معدل نمو الناتج المحلي السنوي مع الاتجاه",
      "source_en": "Ministry of Economy",
      "source_ar": "وزارة الاقتصاد",
      "icon": "trending-up",
      "x_axis_label_en": "Year",
      "x_axis_label_ar": "السنة",
      "y_axis_label_en": "Growth Rate (%)",
      "y_axis_label_ar": "معدل النمو (%)",
      "positive_change_color": "#10b981",
      "negative_change_color": "#ef4444",
      "cached_value": "3.50",
      "cached_year": "2025",
      "cached_trend_points": [...],
      "cached_trend_color": "#10b981",
      "unit_en": "percentage",
      "unit_ar": "نسبة مئوية",
      "parent": {
        "id": "01JDQKMAIN00000000001",
        "type": "mainpage",
        "title_en": "Main Page",
        "title_ar": "الصفحة الرئيسية",
        "parent": null
      },
      "topic": {
        "id": "01JDQKTOPIC00000000001",
        "type": "topic",
        "title_en": "Economy",
        "title_ar": "الاقتصاد",
        "description_en": "Economic indicators",
        "description_ar": "مؤشرات اقتصادية",
        "parent": null
      },
      "rank": 0.7123,
      "source": "kpi_with_trends"
    },
    {
      "id": "01JDQKGOV000000000001",
      "type": "governorate",
      "title_en": "Amman",
      "title_ar": "عمان",
      "description_en": "Capital governorate",
      "description_ar": "المحافظة العاصمة",
      "code": "AM",
      "parent": {
        "id": "01JDQKREGION0000000001",
        "type": "region",
        "title_en": "Central Region",
        "title_ar": "المنطقة الوسطى",
        "description_en": "Central region of Jordan",
        "description_ar": "المنطقة الوسطى من الأردن",
        "parent": null
      },
      "rank": 0.6543,
      "source": "governorates"
    },
    {
      "id": "01JDQKREGION0000000001",
      "type": "region",
      "title_en": "Central Region",
      "title_ar": "المنطقة الوسطى",
      "description_en": "Central region of Jordan",
      "description_ar": "المنطقة الوسطى من الأردن",
      "parent": null,
      "governorates": [
        {
          "id": "01JDQKGOV000000000001",
          "type": "governorate",
          "title_en": "Amman",
          "title_ar": "عمان",
          "description_en": "Capital governorate",
          "description_ar": "المحافظة العاصمة",
          "code": "AM"
        },
        {
          "id": "01JDQKGOV000000000002",
          "type": "governorate",
          "title_en": "Zarqa",
          "title_ar": "الزرقاء",
          "description_en": "Industrial governorate",
          "description_ar": "المحافظة الصناعية",
          "code": "ZA"
        }
      ],
      "rank": 0.6123,
      "source": "regions"
    },
    {
      "id": "01JDQKDISTRICT0000000001",
      "type": "district",
      "title_en": "Downtown Amman",
      "title_ar": "وسط البلد",
      "description_en": "Central district of Amman",
      "description_ar": "المنطقة الوسطى من عمان",
      "parent": {
        "id": "01JDQKGOV000000000001",
        "type": "governorate",
        "title_en": "Amman",
        "title_ar": "عمان",
        "description_en": "Capital governorate",
        "description_ar": "المحافظة العاصمة",
        "code": "AM",
        "parent": {
          "id": "01JDQKREGION0000000001",
          "type": "region",
          "title_en": "Central Region",
          "title_ar": "المنطقة الوسطى",
          "description_en": "Central region of Jordan",
          "description_ar": "المنطقة الوسطى من الأردن",
          "parent": null
        }
      },
      "rank": 0.5432,
      "source": "districts"
    }
  ]
}
```

- `count` – Total number of results available (before pagination).
- `next` – URL for the next page of results (null if there are no more results).
- `previous` – URL for the previous page of results (null if on the first page).
- `results` – Paginated list of result objects (limited by `limit` and `offset`).
  - `id` – Provider-specific identifier (ULID/UUID/PK).
  - `type` – Provider-specific type (e.g., `topic`, `section`, `folder`, `dataset`, `kpi`, `kpi_with_trends`, `governorate`, `region`, `district`).
  - `title_en`, `title_ar` – Primary titles in English/Arabic (or `name_en`, `name_ar` for `kpi_with_trends`).
  - `description_en`, `description_ar` – Optional descriptions (varies by provider).
  - `parent` – Recursive parent chain (topics have `parent = null`; folders include section → topic; datasets include folder → section → topic; KPIs include placement entity; governorates include region; districts include governorate → region).
  - `rank` – Relevance score (only available for PostgreSQL full-text search).
  - `source` – Provider name that returned this result (`content_nodes`, `datasets`, `dashboards`, `kpis`, `kpi_with_trends`, `governorates`, `regions`, `districts`).
  - `superset_dataset_id` – Superset dataset ID (datasets only).
  - `providers` – Array of active provider configs (dashboards only). Each item contains `id`, `provider`, `language`, `embed_type`, `external_id`, `embed_payload`, `is_active`. Use the `provider` and `language` fields to select the correct embed for each user's language. For Flourish configs (`embed_type: "script"`), inject `embed_payload.html`. For Superset configs (`embed_type: "token"`), use `embed_payload.embed_uuid` with the `/embed-token/` endpoint.
  - `is_published` – Publish status (datasets and dashboards only).
  - `icon`, `icon_color` – Icon information (KPIs and KPI With Trends only).
  - `unit_en`, `unit_ar` – Unit of measurement (KPIs and KPI With Trends only).
  - `code` – Governorate code (governorates only).
  - `governorates` – Array of governorates (regions only).
  - `topic` – Associated topic (KPI With Trends only).
  - `current_value`, `previous_value` – KPI snapshot values (KPIs only).
  - `source_en`, `source_ar` – Information source (KPI With Trends only).
  - `cached_value`, `cached_year`, `cached_trend_points`, `cached_trend_color` – Cached trend data (KPI With Trends only).
  - `x_axis_label_en`, `x_axis_label_ar`, `y_axis_label_en`, `y_axis_label_ar` – Chart axis labels (KPI With Trends only).

### Validation Error (400 Bad Request)

```json
{ "error": "Missing search query" }
```

Returned when `q` is missing or empty.

---

## Autocomplete (Text Completion)

**GET** `/autocomplete/`

Returns text completions for the search input, similar to Google search autocomplete. As the user types, this endpoint returns matching titles/names from existing content to help complete their query.

### Query Parameters

| Parameter   | Type   | Required | Default | Description |
|-------------|--------|----------|---------|-------------|
| `q`         | string | Yes      | —       | Search query. Must be at least 2 characters. |
| `limit`     | int    | No       | 5       | Maximum number of completions (max 10). |

### Examples

- `GET /autocomplete/?q=eco` — Get completions for "eco" → ["Economy", "Economic Growth", ...]
- `GET /autocomplete/?q=معدل` — Get Arabic completions → ["معدل البطالة", "معدل التضخم", ...]
- `GET /autocomplete/?q=pop&limit=3` — Get max 3 completions

### Success Response (200 OK)

```json
{
  "completions": [
    "Economy",
    "Economic Growth Rate",
    "Economic Indicators",
    "الاقتصاد",
    "المؤشرات الاقتصادية"
  ]
}
```

### Response Fields

- `completions` — Array of text strings (max 10)
  - Sorted by relevance: prefix matches first, then by length
  - Includes both English and Arabic titles that match the query
  - Deduplicated (no duplicate strings)

### Notes

- Returns empty `completions` array if query is less than 2 characters
- Searches across: topics, sections, folders, datasets, dashboards, KPIs
- Prefix matches are prioritized (e.g., "eco" matches "Economy" before "Macroeconomics")
- Use with debouncing on the frontend (recommended: 200-300ms delay)
- When user selects a completion, use it as the `q` parameter for the full search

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

- **PostgreSQL**: Uses full-text search (FTS) combined with trigram word similarity for fuzzy matching. Ranking combines linguistic relevance (FTS) and word-level similarity scores.
- **SQLite**: Uses `icontains` fallback; `rank` is always `null`.
- `type` filter: comma-separated list of node types (`topic`, `section`, `folder`).
- `categories` filter: restricts results to the specified topic/section IDs and their descendants.
- Results include parent recursion: folder → section → topic.
- Searches in: node names (English/Arabic) and descriptions (English/Arabic).

### `datasets` Provider

Searches the `Dataset` model (Superset datasets):

- **PostgreSQL**: Uses full-text search (FTS) combined with trigram word similarity for fuzzy matching. Also searches in JSONB `selected_columns` labels.
- **SQLite**: Uses `icontains` fallback; `rank` is always `null`.
- `is_published` filter: `true` or `false` to filter by publish status.
- `categories` filter: restricts results to datasets in folders under the specified topic/section IDs.
- Results include parent recursion: dataset → folder → section → topic.
- Searches in: dataset names (English/Arabic), folder names, section names, topic names, and column labels.

### `dashboards` Provider

Searches the `Dashboard` model (multi-BI dashboards):

- **PostgreSQL**: Uses full-text search (FTS) combined with trigram word similarity for fuzzy matching.
- **SQLite**: Uses `icontains` fallback; `rank` is always `null`.
- `is_published` filter: `true` or `false` to filter by publish status.
- `categories` filter: restricts results to dashboards placed on ContentNodes within the specified topic/section IDs and their descendants.
- Results include entity information: dashboard → entity (ContentNode, MainPage, Governorate, etc.).
- For ContentNode entities, results include parent recursion: dashboard → folder → section → topic (if applicable).
- Searches in: dashboard names (English/Arabic).
- Returns a `providers` array containing all active `DashboardProviderConfig` entries (Superset, Flourish, Metabase, Power BI). The legacy `superset_dashboard_id_en/ar` and `embed_uuid_en/ar` fields are **no longer returned**.

### `kpis` Provider

Searches the `KPI` model (Key Performance Indicators):

- **PostgreSQL**: Uses full-text search (FTS) combined with trigram word similarity for fuzzy matching.
- **SQLite**: Uses `icontains` fallback; `rank` is always `null`.
- `categories` filter: restricts results to KPIs placed on ContentNodes within the specified topic/section IDs and their descendants.
- Results include placement context: KPI → placement entity (MainPage, Governorate, Topic, Section).
- For ContentNode placements, results include parent recursion: KPI → section → topic (if applicable).
- For Governorate placements, results include region: KPI → governorate → region.
- Searches in: KPI names (English/Arabic) and descriptions (English/Arabic). **Does NOT search in unit fields** (`unit_en`, `unit_ar`).
- Returns: `icon`, `icon_color`, `unit_en`, `unit_ar`, `positive_change_color`, `negative_change_color`, `current_value`, `previous_value`.
- Unit fields are included in results but not used for search matching.

### `kpi_with_trends` Provider

Searches the `KPIWithTrends` model (KPIs with trend charts):

- **PostgreSQL**: Uses full-text search (FTS) combined with trigram word similarity for fuzzy matching.
- **SQLite**: Uses `icontains` fallback; `rank` is always `null`.
- `categories` filter: restricts results to KPIs With Trends placed on topics/sections within the specified IDs and their descendants.
- Results include placement context: KPI With Trends → place (MainPage or Governorate) + topic.
- For Governorate placements, results include region: KPI With Trends → governorate → region.
- Searches in: KPI names (English/Arabic), descriptions (English/Arabic), and sources (English/Arabic). **Does NOT search in unit fields** (`unit_en`, `unit_ar`).
- Returns: `name_en`, `name_ar` (instead of `title_en`, `title_ar`), `icon`, `unit_en`, `unit_ar`, `source_en`, `source_ar`, `topic`, `x_axis_label_en`, `x_axis_label_ar`, `y_axis_label_en`, `y_axis_label_ar`, `positive_change_color`, `negative_change_color`, `cached_value`, `cached_year`, `cached_trend_points`, `cached_trend_color`.
- Unit fields are included in results but not used for search matching.

### `governorates` Provider

Searches the `Governorate` model:

- **PostgreSQL**: Uses full-text search (FTS) combined with trigram word similarity for fuzzy matching.
- **SQLite**: Uses `icontains` fallback; `rank` is always `null`.
- Results include region relationship: governorate → region.
- Searches in: governorate names (English/Arabic), descriptions (English/Arabic), and code.
- Returns: `code` and region parent.
- Note: `categories` filter is not applicable to governorates (geographic entities are not part of the content hierarchy).

### `regions` Provider

Searches the `Region` model:

- **PostgreSQL**: Uses full-text search (FTS) combined with trigram word similarity for fuzzy matching.
- **SQLite**: Uses `icontains` fallback; `rank` is always `null`.
- Results include connected governorates: region → governorates array.
- Searches in: region names (English/Arabic) and descriptions (English/Arabic).
- Returns: `governorates` array containing all governorates in the region (with `id`, `type`, `title_en`, `title_ar`, `description_en`, `description_ar`, `code`).
- No parent (regions are top-level entities).
- Note: `categories` filter is not applicable to regions (geographic entities are not part of the content hierarchy).

### `districts` Provider

Searches the `District` model:

- **PostgreSQL**: Uses full-text search (FTS) combined with trigram word similarity for fuzzy matching.
- **SQLite**: Uses `icontains` fallback; `rank` is always `null`.
- Results include full geographic hierarchy: district → governorate → region.
- Searches in: district names (English/Arabic) and descriptions (English/Arabic).
- Returns: Full parent chain with governorate and region information.
- Note: `categories` filter is not applicable to districts (geographic entities are not part of the content hierarchy).

Additional providers can be registered in `search/providers/`.

---

## Integration Checklist

### Full Search (`/`)

- [ ] Always send `q` (trim whitespace before submitting).
- [ ] Use `limit` and `offset` for pagination (default: `limit=10`, `offset=0`).
- [ ] Use `providers=content_nodes,datasets,dashboards,kpis,governorates` to search specific providers, or omit to search all.
- [ ] Pass `type=topic,section` to restrict content node results to specific node types.
- [ ] Pass `is_published=true` to filter datasets and dashboards by publish status.
- [ ] Pass `categories=<topic_id>,<section_id>` to scope search results to specific content hierarchies.
- [ ] Handle empty `results` gracefully (e.g., "No matches" messaging).
- [ ] Display parent breadcrumbs using the recursive `parent` object.
- [ ] For PostgreSQL deployments, show relevance `rank` (optional); hide when `null`.

### Autocomplete (`/autocomplete/`)

- [ ] Use `/autocomplete/` endpoint for search-as-you-type text completion.
- [ ] Debounce input events (recommended: 200-300ms).
- [ ] Wait until user types at least 2 characters before making requests.
- [ ] Display completions in a dropdown below the search input.
- [ ] On completion click, fill the search input with the selected text.
- [ ] Then trigger the full search with the completed query.
- [ ] Use the `source` field to distinguish between different result types in the UI.
- [ ] For dashboards, inspect the `providers` array and select the config matching the user's language and your preferred provider (`flourish`, `superset`, etc.). For Flourish, inject `embed_payload.html`. For Superset, use `embed_payload.embed_uuid` with the `/embed-token/` endpoint.
- [ ] For KPIs, display `icon`, `icon_color`, and `unit_en`/`unit_ar` for proper visualization.
- [ ] For KPI With Trends, note that field names are `name_en`/`name_ar` (not `title_en`/`title_ar`).
- [ ] For regions, display the `governorates` array to show all governorates in the region.
- [ ] For governorates, display the `code` field for quick identification.
- [ ] Debounce search input on the client to reduce load.

---

## Testing Scenarios

- Search with valid keyword; verify relevant results and parent chain from all providers.
- Test pagination: use `limit=5&offset=0`, then `limit=5&offset=5` to verify pagination works.
- Search with `type=topic` and confirm only topics are returned from content_nodes.
- Search with `providers=datasets` and verify only dataset results are returned.
- Search with `providers=dashboards` and verify only dashboard results are returned.
- Search with `providers=kpis` and verify only KPI results are returned.
- Search with `providers=kpi_with_trends` and verify only KPI With Trends results are returned.
- Search with `providers=governorates` and verify only governorate results are returned.
- Search with `providers=regions` and verify only region results are returned (with governorates array).
- Search with `providers=districts` and verify only district results are returned.
- Search with `is_published=true` and confirm only published datasets/dashboards are returned.
- Search with `is_published=false` and confirm only unpublished datasets/dashboards are returned.
- Search with `providers=content_nodes,datasets,dashboards,kpis,governorates` and verify results from all specified providers.
- Verify dataset results include full parent chain (folder → section → topic).
- Verify dashboard results include entity information and parent chain (if entity is ContentNode).
- Verify KPI results include placement context (main page, governorate, topic, or section).
- Verify KPI With Trends results include both `parent` (place) and `topic` fields.
- Verify governorate results include region parent.
- Verify region results include `governorates` array with all connected governorates.
- Verify district results include full hierarchy (governorate → region).
- Verify that KPI searches do NOT match against unit fields (unit_en, unit_ar).
- Verify that KPI With Trends searches do NOT match against unit fields (unit_en, unit_ar).
- Verify that KPI With Trends searches match against source fields (source_en, source_ar).
- Verify that governorate searches match against code field.
- Search with unknown `node` types and expect an empty result set.
- Request with missing `q` and confirm a 400 response.
- Request with high `limit` values; ensure backend caps or handles gracefully.
- Request with `offset` beyond available results; verify empty results array.
- Compare PostgreSQL vs SQLite behavior (rank availability).
- Verify that dataset searches match against dataset names and parent node names.
- Verify that dashboard searches match against dashboard names (English/Arabic).
- Verify dashboard results include `superset_dashboard_id` and `embed_uuid` fields.
- Verify KPI results include `icon`, `icon_color`, `unit_en`, `unit_ar`, `current_value`, `previous_value`.
- Verify KPI With Trends results include `name_en`, `name_ar`, `source_en`, `source_ar`, `topic`, and cached trend data.

### Category Filter Testing

- Search with `categories=<topic_id>` and verify results are scoped to that topic and its descendants.
- Search with `categories=<topic_id>,<section_id>` (multiple categories) and verify results are scoped to both hierarchies.
- Search with `categories=<topic_id>&providers=kpis` and verify only KPIs placed on that topic or its descendants are returned.
- Search with `categories=<section_id>&providers=datasets` and verify only datasets in folders under that section are returned.
- Search with `categories=<topic_id>&providers=dashboards` and verify only dashboards placed on content nodes under that topic are returned.
- Verify that `categories` filter has no effect on `governorates`, `regions`, and `districts` providers (geographic entities).
- Search with `categories=<nonexistent_id>` and verify empty results are returned.
- Search with `categories=<topic_id>` that has KPIs placed directly on it and verify those KPIs are included in results.

### Autocomplete Endpoint Testing

- Request `/autocomplete/?q=eco` and verify text completions are returned.
- Request `/autocomplete/?q=a` (1 character) and verify empty completions array.
- Request `/autocomplete/?q=economy&limit=3` and verify max 3 completions.
- Request `/autocomplete/?q=test&limit=20` and verify max 10 completions (limit capped).
- Request `/autocomplete/?q=معدل` (Arabic) and verify Arabic completions are returned.
- Verify response contains `completions` array of strings.
- Verify prefix matches appear before substring matches.
- Verify no duplicate strings in completions.
- Verify autocomplete endpoint is faster than full search.
- Test with debounced input to simulate real autocomplete UX.

---
