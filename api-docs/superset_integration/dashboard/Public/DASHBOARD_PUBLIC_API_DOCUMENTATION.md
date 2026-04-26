# Dashboard Public API Documentation

This document describes the public Dashboard endpoints and their validation rules. Use this as a reference for frontend validation implementation.

> **Breaking change (Multi-BI refactor):** The `superset_dashboard_id_en`, `superset_dashboard_id_ar`, `embed_uuid_en`, and `embed_uuid_ar` fields have been **removed** from all response bodies. They are replaced by the `providers` array, which supports multiple BI providers (Superset, Flourish, Metabase, Power BI).
>
> A new dedicated endpoint `/dashboards/<id>/embed/` has been added that returns all active provider configs for a specific dashboard, allowing the frontend to render the correct embed for each provider and language.

## Base URL

All endpoints are under `/api/v1/superset/` (exact base path may vary based on your Django URL configuration).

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

---

## Authentication Overview

**These are public endpoints — no authentication required.**

All endpoints use `AllowAny` permission. Only published dashboards that have at least one active provider config and are not restricted to specific users are returned.

---

## Dashboard Public Endpoints

### 1. List Dashboards

**GET** `/dashboards/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

List all published dashboards. Returns only the latest published versions of dashboards that have at least one active provider config and are not restricted to specific users.

**Query Parameters:**

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `limit` | Integer | No | 20 | Max results to return |
| `offset` | Integer | No | 0 | Results to skip |
| `node` | String | No | — | Filter by section ContentNode ID |
| `user` | String | No | — | Filter by creator user ID |

#### Business Rules:

1. **Published Dashboards Only**: workflow status=`completed`, latest version only
2. **Active Provider Requirement**: Only dashboards with at least one `is_active=True` provider config are returned (replaces the old `embed_uuid` requirement)
3. **Public Access Only**: Excludes dashboards where `shared_with_users` is not empty

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 25,
    "next": "http://example.com/api/v1/superset/dashboards/?limit=20&offset=20",
    "previous": null,
    "results": [
      {
        "id": "01JDQKDASH00000000001",
        "name_en": "Population Dashboard",
        "name_ar": "لوحة معلومات السكان",
        "description_en": "Dashboard showing population statistics",
        "description_ar": "لوحة معلومات تعرض إحصائيات السكان",
        "providers": [
          {
            "id": "01JDQKPROV0000000001",
            "provider": "flourish",
            "language": "en",
            "embed_type": "script",
            "external_id": null,
            "embed_payload": {
              "html": "<div class='flourish-embed flourish-chart' data-src='visualisation/123'></div><script src='https://public.flourish.studio/resources/embed.js'></script>"
            },
            "is_active": true,
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z"
          }
        ],
        "status": "completed",
        "created_by": {
          "email": "john.doe@example.com",
          "full_name": "John Doe"
        },
        "shared_with_users": [],
        "entity_type": "section",
        "entity_id": "01JDQKSECTION0000000001",
        "entity_info": {
          "id": "01JDQKSECTION0000000001",
          "type": "section",
          "name_en": "Demographics",
          "name_ar": "التركيبة السكانية"
        },
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
      }
    ]
  }
}
```

---

### 2. Retrieve Dashboard

**GET** `/dashboards/<id>/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Retrieve a specific published dashboard by its ID, including all active provider configs.

**Path Parameters:**

- `id` (String, required) — Dashboard ID (ULID format)

**Response (200 OK):**

Same shape as a single item in the list response above.

**Error Responses:**

#### 404 Not Found - Dashboard does not exist or is not published:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [{ "attr": null, "code": "not_found", "detail": "Not found." }]
  }
}
```

This error occurs when:
- The dashboard ID does not exist
- The dashboard is not published (workflow status is not `completed`)
- The dashboard has no active provider configs
- The dashboard is restricted to specific users

---

### 3. Get Dashboard Embed Configs

**GET** `/dashboards/<dashboard_id>/embed/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Returns **all active provider configs** for a given published dashboard. The frontend uses this response to decide which embed to render for each provider and language combination.

**Path Parameters:**

- `dashboard_id` (String, required) — Dashboard ID (ULID format)

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "id": "01JDQKPROV0000000001",
      "provider": "flourish",
      "language": "en",
      "embed_type": "script",
      "external_id": null,
      "embed_payload": {
        "html": "<div class='flourish-embed flourish-chart' data-src='visualisation/123'></div><script src='https://public.flourish.studio/resources/embed.js'></script>"
      },
      "is_active": true,
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    {
      "id": "01JDQKPROV0000000002",
      "provider": "superset",
      "language": "en",
      "embed_type": "token",
      "external_id": "123",
      "embed_payload": {
        "embed_uuid": "abc123-def456-ghi789"
      },
      "is_active": true,
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    }
  ]
}
```

**Field Descriptions:**

- `provider`: `"superset"` | `"flourish"` | `"metabase"` | `"power_bi"`
- `language`: `"en"` | `"ar"` | `"multi"`
- `embed_type`: `"script"` | `"iframe"` | `"token"`
- `external_id`: Provider-specific external ID (e.g. Superset integer dashboard ID); `null` for Flourish
- `embed_payload`: Provider-specific data — see shapes below

**embed_payload shapes:**

| Provider | embed_type | Shape |
|---|---|---|
| `flourish` | `script` | `{ "html": "<div ...>...</div><script ...></script>" }` |
| `superset` | `token` | `{ "embed_uuid": "abc123-def456-ghi789" }` — use with `/embed-token/` endpoint |
| `metabase` | `iframe` | `{ "embed_url": "https://metabase.example.com/embed/...", "token": "..." }` |
| `power_bi` | `iframe` | `{ "embed_url": "https://app.powerbi.com/reportEmbed?...", "token": "..." }` |

**Error Responses:**

#### 404 Not Found:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [{ "attr": null, "code": "not_found", "detail": "Not found." }]
  }
}
```

---

### 4. Get Embed Token (Superset only)

**GET** `/dashboards/<dashboard_id>/embed-token/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Generate a Superset guest token for embedding a Superset dashboard. This endpoint is **Superset-specific** — for other providers (Flourish, Metabase, Power BI) use the `/embed/` endpoint instead.

**Query Parameters:**

- `language` (String, optional): `"en"` or `"ar"`. Selects which Superset provider config to use. Defaults to `"en"` if not provided.

**Path Parameters:**

- `dashboard_id` (String, required) — Dashboard ID (ULID format)

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "expires_at": "2024-01-01T12:00:00Z",
    "dashboard_id": "01JDQKDASH00000000001"
  }
}
```

**Field Descriptions:**

- `token`: JWT guest token for Superset embedding
- `expires_at`: ISO 8601 datetime when the token expires
- `dashboard_id`: ULID of the dashboard

**Business Rules:**

1. Only works for dashboards with an active Superset provider config (`provider="superset"`) for the requested language
2. The system generates the guest token via the Superset API using the `embed_uuid` stored in the provider config's `embed_payload`
3. For Flourish/Metabase/Power BI dashboards, do not call this endpoint — use the `/embed/` endpoint instead

**Error Responses:**

#### 400 Bad Request - No Superset provider config found:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "invalid",
        "detail": "No active Superset provider config found for this dashboard and language."
      }
    ]
  }
}
```

#### 404 Not Found - Dashboard not found or not published:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [{ "attr": null, "code": "not_found", "detail": "Not found." }]
  }
}
```

#### 500 Internal Server Error - Superset API failure:

```json
{
  "success": false,
  "error": {
    "type": "server_error",
    "errors": [{ "attr": null, "code": "server_error", "detail": "Failed to generate embed token: <error_message>" }]
  }
}
```

---

## Example Use Cases

### 1. List All Published Dashboards

```javascript
fetch("/api/v1/superset/dashboards/")
  .then((r) => r.json())
  .then((data) => {
    console.log("Dashboards:", data.data.results);
    console.log("Total:", data.data.count);
  });
```

### 2. Retrieve a Specific Dashboard

```javascript
fetch(`/api/v1/superset/dashboards/01JDQKDASH00000000001/`)
  .then((r) => r.json())
  .then((data) => console.log("Dashboard:", data.data));
```

### 3. Render a Flourish Embed

```javascript
async function renderFlourishDashboard(dashboardId, language = "en") {
  const response = await fetch(`/api/v1/superset/dashboards/${dashboardId}/embed/`);
  const { data } = await response.json();

  // Find the Flourish script config for the requested language
  const config = data.find(
    (c) => c.provider === "flourish" && (c.language === language || c.language === "multi")
  );

  if (!config) {
    console.warn("No Flourish embed found for language:", language);
    return;
  }

  // Inject the HTML (which contains both <div> and <script>)
  const container = document.getElementById("dashboard-container");
  container.innerHTML = config.embed_payload.html;
}

renderFlourishDashboard("01JDQKDASH00000000001", "en");
```

### 4. Render a Superset Embed

```javascript
async function renderSupersetDashboard(dashboardId, language = "en") {
  // Step 1: Get embed configs
  const embedRes = await fetch(`/api/v1/superset/dashboards/${dashboardId}/embed/`);
  const { data: configs } = await embedRes.json();

  const supersetConfig = configs.find(
    (c) => c.provider === "superset" && c.language === language
  );
  if (!supersetConfig) {
    console.warn("No Superset embed found for language:", language);
    return;
  }

  const embedUuid = supersetConfig.embed_payload.embed_uuid;

  // Step 2: Get guest token
  const tokenRes = await fetch(
    `/api/v1/superset/dashboards/${dashboardId}/embed-token/?language=${language}`
  );
  const { data: tokenData } = await tokenRes.json();

  // Step 3: Create iframe
  const iframe = document.createElement("iframe");
  iframe.src = `https://superset.example.com/superset/dashboard/${embedUuid}/?standalone=true&guest_token=${tokenData.token}`;
  iframe.width = "100%";
  iframe.height = "600px";
  document.getElementById("dashboard-container").appendChild(iframe);
}

renderSupersetDashboard("01JDQKDASH00000000001", "en");
```

### 5. Provider-Agnostic Embed Router

```javascript
async function embedDashboard(dashboardId, language = "en") {
  const res = await fetch(`/api/v1/superset/dashboards/${dashboardId}/embed/`);
  const { data: configs } = await res.json();

  // Pick the best config for the requested language (prefer exact match, fall back to "multi")
  const pick = (provider) =>
    configs.find((c) => c.provider === provider && c.language === language) ||
    configs.find((c) => c.provider === provider && c.language === "multi");

  const flourishConfig = pick("flourish");
  if (flourishConfig) {
    document.getElementById("dashboard-container").innerHTML =
      flourishConfig.embed_payload.html;
    return;
  }

  const supersetConfig = pick("superset");
  if (supersetConfig) {
    await renderSupersetDashboard(dashboardId, language);
    return;
  }

  console.warn("No supported embed config found for dashboard:", dashboardId);
}
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Dashboard IDs are ULIDs
3. **Public Access**: All endpoints are public and do not require authentication
4. **Published Only**: Only published dashboards (workflow status=`completed`) are returned
5. **Active Provider Requirement**: At least one active `DashboardProviderConfig` is required for a dashboard to appear in public endpoints
6. **No User Sharing**: Dashboards restricted to specific users are excluded from public endpoints
7. **Embed endpoint** (`/embed/`): Returns all provider configs for a dashboard — use this to decide which embed to render
8. **Embed token** (`/embed-token/`): Superset-only, generates a JWT guest token for Superset iframes
9. For Flourish dashboards, inject `embed_payload.html` directly — no token call is needed
10. All responses are wrapped: `{success: true, data: ...}` or `{success: false, error: ...}`
