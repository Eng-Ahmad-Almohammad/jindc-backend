# Dashboard Embed API Documentation

This document describes the `GET /dashboards/<id>/embed/` endpoint — a public endpoint that returns all active provider configurations for a published dashboard. The frontend uses this to decide which embed to render (Flourish script, Superset iframe, etc.) for each provider and language.

---

## Base URL

```
/api/v1/superset/
```

---

## Authentication

**Public endpoint — no authentication required.**

---

## Endpoint

### Get Dashboard Embed Configs

**GET** `/dashboards/<dashboard_id>/embed/`

Returns an array of active `DashboardProviderConfig` objects for the specified published dashboard.

**Path Parameters:**

| Parameter | Type | Required | Description |
|---|---|---|---|
| `dashboard_id` | String (ULID) | Yes | Dashboard ID |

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
      "provider": "flourish",
      "language": "ar",
      "embed_type": "script",
      "external_id": null,
      "embed_payload": {
        "html": "<div class='flourish-embed flourish-chart' data-src='visualisation/456'></div><script src='https://public.flourish.studio/resources/embed.js'></script>"
      },
      "is_active": true,
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-01T00:00:00Z"
    },
    {
      "id": "01JDQKPROV0000000003",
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

**Field Reference:**

| Field | Type | Description |
|---|---|---|
| `id` | String (ULID) | Unique identifier for this config row |
| `provider` | String | `"superset"` \| `"flourish"` \| `"metabase"` \| `"power_bi"` |
| `language` | String | `"en"` \| `"ar"` \| `"multi"` — `"multi"` means the embed is language-neutral |
| `embed_type` | String | `"script"` \| `"iframe"` \| `"token"` |
| `external_id` | String (nullable) | Provider-specific external ID (e.g. Superset integer dashboard ID) |
| `embed_payload` | Object | Provider-specific data — see shapes below |
| `is_active` | Boolean | Always `true` (inactive configs are not returned) |
| `created_at` | String | ISO 8601 datetime |
| `updated_at` | String | ISO 8601 datetime |

---

## embed_payload Shapes by Provider

### Flourish (`embed_type: "script"`)

```json
{
  "html": "<div class='flourish-embed flourish-chart' data-src='visualisation/123'></div><script src='https://public.flourish.studio/resources/embed.js'></script>"
}
```

Inject this HTML directly into your page. The `<script>` tag will bootstrap the Flourish embed automatically.

### Superset (`embed_type: "token"`)

```json
{
  "embed_uuid": "abc123-def456-ghi789"
}
```

Use `embed_uuid` with the `/embed-token/` endpoint to generate a Superset guest JWT token, then build the iframe `src`:
```
https://<superset-host>/superset/dashboard/<embed_uuid>/?standalone=true&guest_token=<token>
```

`/embed-token/` now accepts an optional `language` query param:
- `?language=en` or `?language=ar` (also accepts locale forms like `en-US`, `ar-SA`)
- Resolution priority:
  1. `language` query param
  2. `Accept-Language` header
  3. default `en`

### Metabase (`embed_type: "iframe"`)

```json
{
  "embed_url": "https://metabase.example.com/embed/dashboard/...",
  "token": "eyJhbGciOiJIUzI1NiJ9..."
}
```

### Power BI (`embed_type: "iframe"`)

```json
{
  "embed_url": "https://app.powerbi.com/reportEmbed?reportId=...",
  "token": "eyJhbGciOiJIUzI1NiJ9..."
}
```

---

## Business Rules

1. The dashboard must be published (workflow status=`completed`)
2. The dashboard must not be restricted to specific users (`shared_with_users` must be empty)
3. Only `is_active=True` provider configs are returned
4. Returns an empty array `[]` if a published dashboard has no active provider configs (rather than 404)
5. If the dashboard does not exist or is not published/public, returns 404
6. For Superset token generation, language selection uses query param first (`?language=...`) and falls back to `Accept-Language`

---

## Error Responses

### 404 Not Found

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

## Example: Provider-Agnostic Embed Router

```javascript
async function embedDashboard(dashboardId, language = "en") {
  const res = await fetch(`/api/v1/superset/dashboards/${dashboardId}/embed/`);
  if (!res.ok) {
    console.error("Dashboard not found or not published");
    return;
  }

  const { data: configs } = await res.json();

  // Helper: find config for given provider and language (falls back to "multi")
  const pick = (provider) =>
    configs.find((c) => c.provider === provider && c.language === language) ||
    configs.find((c) => c.provider === provider && c.language === "multi");

  const container = document.getElementById("dashboard-container");

  // --- Flourish (no server token needed) ---
  const flourishConfig = pick("flourish");
  if (flourishConfig) {
    container.innerHTML = flourishConfig.embed_payload.html;
    return;
  }

  // --- Superset (needs a guest token) ---
  const supersetConfig = pick("superset");
  if (supersetConfig) {
    const tokenRes = await fetch(
      `/api/v1/superset/dashboards/${dashboardId}/embed-token/?language=${language}`
    );
    const { data: tokenData } = await tokenRes.json();
    const iframe = document.createElement("iframe");
    iframe.src = `https://superset.example.com/superset/dashboard/${supersetConfig.embed_payload.embed_uuid}/?standalone=true&guest_token=${tokenData.token}`;
    iframe.width = "100%";
    iframe.height = "600px";
    container.appendChild(iframe);
    return;
  }

  // --- Metabase / Power BI (pre-signed URL) ---
  const iframeConfig = pick("metabase") || pick("power_bi");
  if (iframeConfig) {
    const iframe = document.createElement("iframe");
    iframe.src = iframeConfig.embed_payload.embed_url;
    iframe.width = "100%";
    iframe.height = "600px";
    container.appendChild(iframe);
    return;
  }

  console.warn("No supported embed config found for dashboard:", dashboardId);
}
```

---

## Notes

- This endpoint is intentionally **provider-agnostic** — the frontend should not hard-code provider-specific logic; instead branch on `provider` and `embed_type` fields from the response
- A dashboard may have multiple configs for the same provider but different languages (`"en"`, `"ar"`, `"multi"`)
- A dashboard may simultaneously have configs for multiple providers (e.g. both Flourish and Superset), giving the frontend the flexibility to display either
- All responses are wrapped: `{success: true, data: [...]}` or `{success: false, error: ...}`
