# KPI API Documentation

This document describes all KPI-related endpoints and their validation rules. Use this as a reference for frontend implementation.

## Base URL

All endpoints are under `/api/v1/superset/` (exact base path may vary based on your Django URL configuration).

**Note:** The actual endpoint paths are `/api/v1/superset/kpis/` based on the current URL configuration.

---

## KPI Endpoints

### 1. List KPIs

**GET** `/kpis/`

**Query Parameters (Required):**

- `place` (required, string): Filter by placement type. Must be one of: `main`, `gov`, `topic`, `section`
- `id` (conditional, string): Required when `place=gov`, `place=topic`, or `place=section`. Entity ID

**Important:** The `place` parameter is **required**. Without it, the endpoint will return a 400 error to prevent returning all KPIs.

**Filtering Rules:**

1. **Main Page (`place=main`)**

   - No additional parameters required
   - Returns all KPIs placed on the MainPage
   - Example: `GET /kpis/?place=main`

2. **Governorate (`place=gov`)**

   - **Required:** `id` parameter (Governorate ID)
   - Returns KPIs placed on the specified Governorate
   - Example: `GET /kpis/?place=gov&id=01JDQKGOV000000000001`

3. **Topic (`place=topic`)**

   - **Required:** `id` parameter (ContentNode ID)
   - Returns KPIs placed on the specified Topic
   - Example: `GET /kpis/?place=topic&id=01JDQK0001TOPIC0000000001`

4. **Section (`place=section`)**
   - **Required:** `id` parameter (ContentNode ID)
   - Returns KPIs placed on the specified Section
   - Example: `GET /kpis/?place=section&id=01JDQK1001SECTION00000001`

**Response (200 OK):**

```json
[
  {
    "id": "01JDQKKPI000000000001",
    "name_en": "Total Population",
    "name_ar": "إجمالي السكان",
    "description_en": "Total population count",
    "description_ar": "عدد إجمالي السكان",
    "superset_dataset_id": "12345",
    "has_arrow": true,
    "last_value": "11,500,000",
    "icon": "users",
    "placements_count": 2,
    "placements": [
      {
        "id": "01JDQKPLACE0000000001",
        "entity_type": "main",
        "entity_id": "01JDQKMAINPAGE0000000001",
        "entity_info": {
          "id": "01JDQKMAINPAGE0000000001",
          "type": "mainpage"
        },
        "created_at": "2025-11-22T12:00:00Z",
        "updated_at": "2025-11-22T12:00:00Z"
      },
      {
        "id": "01JDQKPLACE0000000002",
        "entity_type": "gov",
        "entity_id": "01JDQKGOV000000000001",
        "entity_info": {
          "id": "01JDQKGOV000000000001",
          "code": "JO-AM",
          "name_en": "Amman",
          "name_ar": "عمان"
        },
        "created_at": "2025-11-22T12:00:00Z",
        "updated_at": "2025-11-22T12:00:00Z"
      }
    ],
    "created_at": "2025-11-22T12:00:00Z",
    "updated_at": "2025-11-22T12:00:00Z"
  }
]
```

**Field Descriptions:**

- `id`: String (read-only, ULID) - Unique identifier for the KPI
- `name_en`: String (required, max 255 characters) - English name
- `name_ar`: String (required, max 255 characters) - Arabic name
- `description_en`: String (optional, can be null/empty) - English description
- `description_ar`: String (optional, can be null/empty) - Arabic description
- `superset_dataset_id`: String (required, max 100 characters, unique) - Superset dataset ID
- `has_arrow`: Boolean (default: false) - Whether to display an arrow indicator
- `last_value`: String (optional, max 255 characters) - Last calculated value for the KPI
- `icon`: String (required, max 100 characters) - Lucide icon name (e.g., 'home', 'user', 'settings')
- `placements_count`: Integer (computed, read-only) - Number of places this KPI is placed on
- `placements`: Array (read-only) - List of placement information
  - `id`: String - Placement ID
  - `entity_type`: String - Type of entity: `"main"`, `"gov"`, `"topic"`, or `"section"`
  - `entity_id`: String - ID of the entity where KPI is placed
  - `entity_info`: Object - Basic information about the entity
- `created_at`: ISO 8601 datetime (read-only)
- `updated_at`: ISO 8601 datetime (read-only)

**Error Responses:**

- **400 Bad Request** - Missing or invalid place filter:

  ```json
  {
    "detail": [
      "The 'place' query parameter is required. Use 'place=main', 'place=gov&id=<id>', 'place=topic&id=<id>', or 'place=section&id=<id>'"
    ]
  }
  ```

- **400 Bad Request** - Missing required parameter:

  ```json
  {
    "detail": [
      "The 'id' query parameter is required when place='gov'. Example: ?place=gov&id=<entity_id>"
    ]
  }
  ```

  ```json
  {
    "detail": [
      "The 'id' query parameter is required when place='topic'. Example: ?place=topic&id=<entity_id>"
    ]
  }
  ```

- **400 Bad Request** - Invalid place type:
  ```json
  {
    "detail": ["Invalid place type. Must be one of: main, gov, topic, section"]
  }
  ```

---

### 2. Retrieve KPI

**GET** `/kpis/{id}/`

**Path Parameters:**

- `id`: String (required) - KPI ID (ULID format)

**Response (200 OK):**

```json
{
  "id": "01JDQKKPI000000000001",
  "name_en": "Total Population",
  "name_ar": "إجمالي السكان",
  "description_en": "Total population count",
  "description_ar": "عدد إجمالي السكان",
  "superset_dataset_id": "12345",
  "has_arrow": true,
  "last_value": "11,500,000",
  "icon": "users",
  "placements": [
    {
      "id": "01JDQKPLACE0000000001",
      "entity_type": "main",
      "entity_id": "01JDQKMAINPAGE0000000001",
      "entity_info": {
        "id": "01JDQKMAINPAGE0000000001",
        "type": "mainpage"
      },
      "created_at": "2025-11-22T12:00:00Z",
      "updated_at": "2025-11-22T12:00:00Z"
    }
  ],
  "created_at": "2025-11-22T12:00:00Z",
  "updated_at": "2025-11-22T12:00:00Z"
}
```

**Error Responses:**

- **404 Not Found** - KPI does not exist:
  ```json
  {
    "detail": ["Not found."]
  }
  ```

---

### 3. Create KPI

**POST** `/kpis/`

**Request Body:**

```json
{
  "name_en": "Total Population",
  "name_ar": "إجمالي السكان",
  "description_en": "Total population count",
  "description_ar": "عدد إجمالي السكان",
  "superset_dataset_id": "12345",
  "has_arrow": true,
  "icon": "users",
  "placements": [
    {
      "place": "main"
    },
    {
      "place": "gov",
      "id": "01JDQKGOV000000000001"
    },
    {
      "place": "topic",
      "id": "01JDQK0001TOPIC0000000001"
    },
    {
      "place": "section",
      "id": "01JDQK1001SECTION00000001"
    }
  ]
}
```

**Note:** The `placements` field is **required** for POST requests. At least one placement must be provided.

**Validation Rules:**

#### Required Fields:

- `name_en` (String, max 255 characters)
  - Must be provided
  - Cannot be empty string
- `name_ar` (String, max 255 characters)
  - Must be provided
  - Cannot be empty string
- `superset_dataset_id` (String, max 100 characters)
  - Must be provided
  - Must be unique (no other KPI can have the same ID)
  - Cannot be empty string
- `placements` (Array of Placement Objects) - **Required for POST/PUT**
  - Must be provided and contain at least one placement
  - Each placement object requires:
    - `place` (String, required): One of `"main"`, `"gov"`, `"topic"`, `"section"`
    - `id` (String, conditional): Required if `place="gov"`, `place="topic"`, or `place="section"` - Entity ID
  - Example: `[{"place": "main"}, {"place": "gov", "id": "01JDQKGOV000000000001"}, {"place": "topic", "id": "01JDQK0001TOPIC0000000001"}]`

#### Optional Fields:

- `description_en` (String, unlimited length)
  - Can be null, empty string, or omitted
- `description_ar` (String, unlimited length)
  - Can be null, empty string, or omitted
- `has_arrow` (Boolean)
  - Defaults to `false` if omitted
- `icon` (String, max 100 characters)
  - Required - Lucide icon name (e.g., 'home', 'user', 'settings')
  - Cannot be empty string
- `placements` (Array of Placement Objects) - **Optional for PATCH**
  - If omitted: existing placements are kept
  - If provided: all existing placements are deleted and replaced with new ones
  - Must contain at least one placement if provided

#### Forbidden Fields:

- `id`: MUST NOT be provided (read-only, auto-generated)
- `created_at`: MUST NOT be provided (read-only)
- `updated_at`: MUST NOT be provided (read-only)

**Response (201 Created):**

Returns the created KPI with all placements (placements are always included since they're required):

```json
{
  "id": "01JDQKKPI000000000001",
  "name_en": "Total Population",
  "name_ar": "إجمالي السكان",
  "description_en": "Total population count",
  "description_ar": "عدد إجمالي السكان",
  "superset_dataset_id": "12345",
  "has_arrow": true,
  "last_value": null,
  "icon": "users",
  "placements": [
    {
      "id": "01JDQKPLACE0000000001",
      "entity_type": "main",
      "entity_id": "01JDQKMAINPAGE0000000001",
      "entity_info": {
        "id": "01JDQKMAINPAGE0000000001",
        "type": "mainpage"
      },
      "created_at": "2025-11-22T12:00:00Z",
      "updated_at": "2025-11-22T12:00:00Z"
    },
    {
      "id": "01JDQKPLACE0000000002",
      "entity_type": "gov",
      "entity_id": "01JDQKGOV000000000001",
      "entity_info": {
        "id": "01JDQKGOV000000000001",
        "code": "JO-AM",
        "name_en": "Amman",
        "name_ar": "عمان"
      },
      "created_at": "2025-11-22T12:00:00Z",
      "updated_at": "2025-11-22T12:00:00Z"
    }
  ],
  "created_at": "2025-11-22T12:00:00Z",
  "updated_at": "2025-11-22T12:00:00Z"
}
```

**Error Responses:**

- **400 Bad Request** - Validation errors:
  ```json
  {
    "name_en": ["This field is required."]
  }
  ```
  ```json
  {
    "superset_dataset_id": ["KPI with this Superset Dataset ID already exists."]
  }
  ```
  ```json
  {
    "placements": ["At least one placement is required."]
  }
  ```
  ```json
  {
    "placements": ["Entity ID is required when place='gov'"]
  }
  ```
  ```json
  {
    "placements": ["Governorate with id '01JDQKGOV000000000001' not found"]
  }
  ```
  ```json
  {
    "placements": ["ContentNode with id 'xxx' is not a topic"]
  }
  ```
  ```json
  {
    "placements": ["This KPI is already placed on this entity (main)"]
  }
  ```

---

### 4. Update KPI (Full)

**PUT** `/kpis/{id}/`

**Path Parameters:**

- `id`: String (required) - KPI ID (ULID format)

**Request Body:** Same as Create, all fields required except optional ones. **Placements are required** and will replace all existing placements.

**Validation Rules:** Same as Create

**Important:** When placements are provided in the request body, **all existing placements are deleted and replaced** with the new placements from the request.

**Response (200 OK):** Same format as Retrieve

**Error Responses:**

- **400 Bad Request** - Validation errors
- **404 Not Found** - KPI does not exist

---

### 5. Partial Update KPI

**PATCH** `/kpis/{id}/`

**Path Parameters:**

- `id`: String (required) - KPI ID (ULID format)

**Request Body:** Only include fields to update

**Example 1: Update KPI fields only (keep existing placements)**

```json
{
  "last_value": "12,000,000",
  "has_arrow": false,
  "icon": "trending-up"
}
```

**Example 2: Update placements (replace all existing placements)**

```json
{
  "last_value": "12,000,000",
  "icon": "trending-up",
  "placements": [
    {
      "place": "main"
    },
    {
      "place": "gov",
      "id": "01JDQKGOV000000000001"
    }
  ]
}
```

**Validation Rules:**

- Same as Create for any provided fields
- Only provided fields are validated
- Missing fields are allowed (uses existing values)
- `placements` field is **optional** for PATCH
  - If omitted: existing placements are kept
  - If provided: **all existing placements are deleted and replaced** with the new placements

**Important:** When `placements` is provided in a PATCH request, all existing placements are deleted and replaced with the new ones, similar to PUT.

**Response (200 OK):** Same format as Retrieve

**Error Responses:**

- **400 Bad Request** - Validation errors
- **404 Not Found** - KPI does not exist

---

### 6. Delete KPI

**DELETE** `/kpis/{id}/`

**Path Parameters:**

- `id`: String (required) - KPI ID (ULID format)

**Response (204 No Content)** - Empty body

**Error Responses:**

- **404 Not Found** - KPI does not exist

**Note:** Deleting a KPI will cascade delete all its placements (KPIPlacement records).

---

## Frontend Implementation Guide

### KPI List Request Examples

```javascript
// Get KPIs on MainPage
fetch("/api/v1/superset/kpis/?place=main")
  .then((response) => response.json())
  .then((data) => {
    console.log("MainPage KPIs:", data);
  });

// Get KPIs on a Governorate
fetch("/api/v1/superset/kpis/?place=gov&id=01JDQKGOV000000000001")
  .then((response) => response.json())
  .then((data) => {
    console.log("Amman KPIs:", data);
  });

// Get KPIs on a Topic
fetch("/api/v1/superset/kpis/?place=topic&id=01JDQK0001TOPIC0000000001")
  .then((response) => response.json())
  .then((data) => {
    console.log("Topic KPIs:", data);
  });

// Get KPIs on a Section
fetch("/api/v1/superset/kpis/?place=section&id=01JDQK1001SECTION00000001")
  .then((response) => response.json())
  .then((data) => {
    console.log("Section KPIs:", data);
  });
```

### KPI Create Request

```javascript
// Create KPI with placements
fetch("/api/v1/superset/kpis/", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    name_en: "Total Population",
    name_ar: "إجمالي السكان",
    description_en: "Total population count",
    description_ar: "عدد إجمالي السكان",
    superset_dataset_id: "12345",
    has_arrow: true,
    icon: "users",
    placements: [
      { place: "main" },
      { place: "gov", id: "01JDQKGOV000000000001" },
      { place: "topic", id: "01JDQK0001TOPIC0000000001" },
      { place: "section", id: "01JDQK1001SECTION00000001" },
    ],
  }),
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Created KPI with placements:", data);
  });
```

### KPI Update Request

```javascript
// Update KPI with new placements (replaces all existing)
fetch("/api/v1/superset/kpis/01JDQKKPI000000000001/", {
  method: "PUT",
  headers: {
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    name_en: "Updated KPI Name",
    name_ar: "اسم محدث",
    superset_dataset_id: "12345",
    placements: [
      { place: "main" },
      { place: "gov", id: "01JDQKGOV000000000001" },
    ],
  }),
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Updated KPI:", data);
  });

// Partial update - only update KPI fields (keep existing placements)
fetch("/api/v1/superset/kpis/01JDQKKPI000000000001/", {
  method: "PATCH",
  headers: {
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    last_value: "12,000,000",
    has_arrow: false,
    icon: "trending-up",
  }),
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Partially updated KPI:", data);
  });

// Partial update - replace placements
fetch("/api/v1/superset/kpis/01JDQKKPI000000000001/", {
  method: "PATCH",
  headers: {
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    placements: [{ place: "topic", id: "01JDQK0001TOPIC0000000001" }],
  }),
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Updated KPI placements:", data);
  });
```

### TypeScript Interfaces

```typescript
interface KPIPlacement {
  id: string;
  entity_type: "main" | "gov" | "topic" | "section";
  entity_id: string;
  entity_info: {
    id: string;
    type?: string;
    code?: string;
    name_en?: string;
    name_ar?: string;
  };
  created_at: string;
  updated_at: string;
}

interface KPI {
  id: string;
  name_en: string;
  name_ar: string;
  description_en: string | null;
  description_ar: string | null;
  superset_dataset_id: string;
  has_arrow: boolean;
  last_value: string | null;
  icon: string;
  placements?: KPIPlacement[];
  placements_count?: number;
  created_at: string;
  updated_at: string;
}

interface KPICreate {
  name_en: string;
  name_ar: string;
  description_en?: string | null;
  description_ar?: string | null;
  superset_dataset_id: string;
  has_arrow?: boolean;
  last_value?: string | null;
  icon: string;
  placements: KPIPlacementData[]; // Required for POST/PUT
}

interface KPIUpdate {
  name_en?: string;
  name_ar?: string;
  description_en?: string | null;
  description_ar?: string | null;
  superset_dataset_id?: string;
  has_arrow?: boolean;
  last_value?: string | null;
  icon?: string;
  placements?: KPIPlacementData[]; // Optional for PATCH
}

interface KPIPlacementData {
  place: "main" | "gov" | "topic" | "section";
  id?: string; // Required if place='gov', 'topic', or 'section'
}
```

### Validation Checklist

Before sending a POST request to `/kpis/`:

- [ ] **name_en validation:**

  - [ ] Field is present and not empty
  - [ ] Length is 255 characters or less
  - [ ] Field is a string

- [ ] **name_ar validation:**

  - [ ] Field is present and not empty
  - [ ] Length is 255 characters or less
  - [ ] Field is a string

- [ ] **superset_dataset_id validation:**

  - [ ] Field is present and not empty
  - [ ] Length is 100 characters or less
  - [ ] Check uniqueness (call GET `/kpis/?place=main` to verify)
  - [ ] Field is a string

- [ ] **has_arrow validation:**

  - [ ] Field is optional (defaults to `false`)
  - [ ] If provided, must be boolean

- [ ] **last_value validation:**

  - [ ] Field is optional
  - [ ] Length is 255 characters or less if provided

- [ ] **icon validation:**

  - [ ] Field is present and not empty
  - [ ] Length is 100 characters or less
  - [ ] Field is a string
  - [ ] Valid Lucide icon name

- [ ] **placements validation:**
  - [ ] Field is **required** for POST/PUT
  - [ ] Must contain at least one placement
  - [ ] Each placement must have `place` field
  - [ ] If `place="gov"`, `place="topic"`, or `place="section"`, `id` field is required
  - [ ] All placement entities must exist and match their types

Before sending a GET request to `/kpis/`:

- [ ] **place filter validation:**
  - [ ] `place` parameter is provided
  - [ ] `place` is one of: `"main"`, `"gov"`, `"topic"`, `"section"`
  - [ ] If `place="gov"`, `place="topic"`, or `place="section"`, `id` parameter is provided

---

## Common Error Response Format

All validation errors follow this format:

```json
{
  "field_name": ["Error message 1", "Error message 2"]
}
```

For detail errors (always returns a list):

```json
{
  "detail": ["Error message"]
}
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. KPI IDs use ULID format (26 characters)
3. The `place` filter is **mandatory** for list requests - this prevents accidentally returning all KPIs
4. A KPI can be placed on multiple entities (MainPage, Governorate, Topic, Section)
5. Placements are **required** when creating (POST) or fully updating (PUT) a KPI
6. Placements are **optional** when partially updating (PATCH) a KPI - if omitted, existing placements are kept
7. When placements are provided in PUT/PATCH requests, **all existing placements are deleted and replaced** with the new ones
8. `superset_dataset_id` must be unique across all KPIs
9. All placement types use `id` parameter (governorates use id, not code)
10. When filtering by place, the response includes all placements for each KPI, not just the filtered one
11. The list endpoint shows summary placement information, the detail endpoint shows full placement details
12. Arrow color choices are: `"red"` or `"green"` (case-sensitive)
13. All error responses return lists for consistent frontend schema

---

## Example Use Cases

### 1. Get All KPIs for MainPage

```javascript
fetch("/api/v1/superset/kpis/?place=main")
  .then((response) => response.json())
  .then((kpis) => {
    kpis.forEach((kpi) => {
      console.log(`${kpi.name_en}: ${kpi.last_value}`);
    });
  });
```

### 2. Get KPIs for a Specific Governorate

```javascript
const governorateId = "01JDQKGOV000000000001";
fetch(`/api/v1/superset/kpis/?place=gov&id=${governorateId}`)
  .then((response) => response.json())
  .then((kpis) => {
    console.log(`KPIs for governorate ${governorateId}:`, kpis);
  });
```

### 3. Create KPI with Placements (Required)

```javascript
// Create KPI with placements in a single request (placements are required)
const createKPI = async () => {
  const kpiResponse = await fetch("/api/v1/superset/kpis/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name_en: "GDP Growth",
      name_ar: "نمو الناتج المحلي الإجمالي",
      superset_dataset_id: "67890",
      has_arrow: true,
      icon: "trending-up",
      placements: [
        { place: "main" },
        { place: "gov", id: "01JDQKGOV000000000001" },
        { place: "topic", id: "01JDQK0001TOPIC0000000001" },
        { place: "section", id: "01JDQK1001SECTION00000001" },
      ],
    }),
  });
  const kpi = await kpiResponse.json();
  console.log("Created KPI with placements:", kpi);
};
```

### 4. Update KPI Placements (Replace All)

```javascript
// Update KPI and replace all placements
const kpiId = "01JDQKKPI000000000001";

fetch(`/api/v1/superset/kpis/${kpiId}/`, {
  method: "PUT",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    name_en: "Updated KPI Name",
    name_ar: "اسم محدث",
    superset_dataset_id: "12345",
    icon: "bar-chart",
    placements: [
      { place: "main" },
      { place: "gov", id: "01JDQKGOV000000000001" },
    ],
  }),
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Updated KPI with new placements:", data);
  });
```

### 5. Partial Update - Replace Placements Only

```javascript
// Update only placements using PATCH
const kpiId = "01JDQKKPI000000000001";

fetch(`/api/v1/superset/kpis/${kpiId}/`, {
  method: "PATCH",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    placements: [
      { place: "topic", id: "01JDQK0001TOPIC0000000001" },
      { place: "section", id: "01JDQK1001SECTION00000001" },
    ],
  }),
})
  .then((response) => response.json())
  .then((data) => {
    console.log("Updated KPI placements:", data);
    // All previous placements were deleted and replaced with new ones
  });
```
