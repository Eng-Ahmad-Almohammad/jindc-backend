# Governorate API Documentation

This document describes all governorate-related endpoints and their validation rules. Use this as a reference for frontend implementation.

## Base URL

All endpoints are under `/api/v1/content/` (exact base path may vary based on your Django URL configuration).

---

## Governorate Endpoints

### 1. List All Governorates

**GET** `/governorate/`

**Query Parameters:**

- `code` (optional, string): Filter by governorate code (exact match). Example: `code=JO-AM` for Amman.

**Response (200 OK):**

```json
[
  {
    "id": "01JDQKGOV000000000001",
    "name_en": "Amman",
    "name_ar": "عمان",
    "description_en": "",
    "description_ar": "",
    "code": "JO-AM",
    "area": 7579.0,
    "number_of_population_in_end_of_year": 4500000,
    "growth_rate_of_population": 2.5,
    "region": {
      "id": "01JDQKREGION0000000002",
      "name_en": "Middle",
      "name_ar": "الوسط",
      "description_en": "Central region of the kingdom",
      "description_ar": "المنطقة الوسطى من المملكة",
      "created_at": "2025-11-22T12:00:00Z",
      "updated_at": "2025-11-22T12:00:00Z"
    },
    "districts_count": 9,
    "nearest_governorate_count": 5,
    "created_at": "2025-11-22T12:00:00Z",
    "updated_at": "2025-11-22T12:00:00Z"
  }
]
```

**Field Descriptions:**

- `id`: String (read-only, ULID) - Unique identifier for the governorate
- `name_en`: String (required, max 255 characters) - English name
- `name_ar`: String (required, max 255 characters) - Arabic name
- `description_en`: String (optional, can be null/empty) - English description
- `description_ar`: String (optional, can be null/empty) - Arabic description
- `code`: String (required, max 255 characters) - Governorate code (e.g., "JO-AM", "JO-IR")
- `area`: Float (required, default: 0.0) - Area in square kilometers
- `number_of_population_in_end_of_year`: Integer (required, default: 0) - Number of population at the end of the year
- `growth_rate_of_population`: Float (required, default: 0.0) - Growth rate of population as a percentage
- `region`: Object (read-only) - Region information
  - `id`: String - Region ID
  - `name_en`: String - Region English name
  - `name_ar`: String - Region Arabic name
  - `description_en`: String - Region English description
  - `description_ar`: String - Region Arabic description
  - `created_at`: ISO 8601 datetime
  - `updated_at`: ISO 8601 datetime
- `districts_count`: Integer (computed, read-only) - Number of districts in this governorate
- `nearest_governorate_count`: Integer (computed, read-only) - Number of nearest governorates
- `created_at`: ISO 8601 datetime (read-only)
- `updated_at`: ISO 8601 datetime (read-only)

**Example Requests:**

1. Get all governorates:

   ```
   GET /api/v1/content/governorate/
   ```

2. Get specific governorate by code:
   ```
   GET /api/v1/content/governorate/?code=JO-AM
   ```

---

### 2. Retrieve Governorate

**GET** `/governorate/{id}/`

**Path Parameters:**

- `id`: String (required) - Governorate ID (ULID format)

**Response (200 OK):**

```json
{
  "id": "01JDQKGOV000000000001",
  "name_en": "Amman",
  "name_ar": "عمان",
  "description_en": "",
  "description_ar": "",
    "code": "JO-AM",
    "area": 7579.0,
    "number_of_population_in_end_of_year": 4500000,
    "growth_rate_of_population": 2.5,
    "region": {
      "id": "01JDQKREGION0000000002",
      "name_en": "Middle",
      "name_ar": "الوسط",
      "description_en": "Central region of the kingdom",
      "description_ar": "المنطقة الوسطى من المملكة",
      "created_at": "2025-11-22T12:00:00Z",
      "updated_at": "2025-11-22T12:00:00Z"
    },
    "districts": [
    {
      "id": "01JDQKDIST000003",
      "name_en": "Jizeh",
      "name_ar": "الجيزة",
      "description_en": "",
      "description_ar": "",
      "governorate": "01JDQKGOV000000000001",
      "created_at": "2025-11-22T12:00:00Z",
      "updated_at": "2025-11-22T12:00:00Z"
    },
    {
      "id": "01JDQKDIST000004",
      "name_en": "Mowaqqar",
      "name_ar": "الموقر",
      "description_en": "",
      "description_ar": "",
      "governorate": "01JDQKGOV000000000001",
      "created_at": "2025-11-22T12:00:00Z",
      "updated_at": "2025-11-22T12:00:00Z"
    }
  ],
  "nearest_governorate": [
    {
      "id": "01JDQKGOV000000000003",
      "name_en": "Zarqa",
      "name_ar": "الزرقاء",
      "code": "JO-AZ"
    },
    {
      "id": "01JDQKGOV000000000008",
      "name_en": "Balqa",
      "name_ar": "البلقاء",
      "code": "JO-BA"
    }
  ],
  "created_at": "2025-11-22T12:00:00Z",
  "updated_at": "2025-11-22T12:00:00Z"
}
```

**Field Descriptions:**

- `districts`: Array (read-only) - List of all districts in this governorate
  - `id`: String - District ID (ULID)
  - `name_en`: String - District English name
  - `name_ar`: String - District Arabic name
  - `description_en`: String - District English description
  - `description_ar`: String - District Arabic description
  - `governorate`: String - Governorate ID (reference)
  - `created_at`: ISO 8601 datetime
  - `updated_at`: ISO 8601 datetime
- `nearest_governorate`: Array (read-only) - List of nearest governorates
  - `id`: String - Nearest governorate ID (ULID)
  - `name_en`: String - Nearest governorate English name
  - `name_ar`: String - Nearest governorate Arabic name
  - `code`: String - Nearest governorate code

**Error Responses:**

- **404 Not Found** - Governorate does not exist
  ```json
  {
    "detail": "Not found."
  }
  ```

---

## Filtering

### Filter by Code

Filter governorates by their code using the `code` query parameter.

**Query Parameter:**

- `code` (string, exact match): Filter by governorate code

**Examples:**

1. Get Amman governorate:

   ```
   GET /api/v1/content/governorate/?code=JO-AM
   ```

2. Get Irbid governorate:
   ```
   GET /api/v1/content/governorate/?code=JO-IR
   ```

**Supported Governorate Codes:**

- `JO-AM` - Amman
- `JO-IR` - Irbid
- `JO-AZ` - Zarqa
- `JO-MA` - Mafraq
- `JO-AJ` - Ajloun
- `JO-JA` - Jerash
- `JO-MD` - Madaba
- `JO-BA` - Balqa
- `JO-KA` - Karak
- `JO-AT` - Tafilah
- `JO-MN` - Ma'an
- `JO-AQ` - Aqaba

**Response Format:**

When filtering by code, the response follows the same format as the list endpoint. If a governorate with the specified code is found, it will be returned in the array. If not found, an empty array is returned.

**Example Response (Filtered):**

```json
[
  {
    "id": "01JDQKGOV000000000001",
    "name_en": "Amman",
    "name_ar": "عمان",
    "code": "JO-AM",
    "area": 7579.0,
    "number_of_population_in_end_of_year": 4500000,
    "growth_rate_of_population": 2.5,
    "region": { ... },
    "districts_count": 9,
    "nearest_governorate_count": 5,
    "created_at": "2025-11-22T12:00:00Z",
    "updated_at": "2025-11-22T12:00:00Z"
  }
]
```

---

## Frontend Implementation Guide

### Governorate List Request

```javascript
// Get all governorates
fetch("/api/v1/content/governorate/")
  .then((response) => response.json())
  .then((data) => {
    console.log("All governorates:", data);
  });

// Get specific governorate by code
fetch("/api/v1/content/governorate/?code=JO-AM")
  .then((response) => response.json())
  .then((data) => {
    console.log("Amman governorate:", data);
  });
```

### Governorate Detail Request

```javascript
// Get specific governorate with all related data
fetch("/api/v1/content/governorate/01JDQKGOV000000000001/")
  .then((response) => response.json())
  .then((data) => {
    console.log("Governorate details:", data);
    console.log("Districts:", data.districts);
    console.log("Nearest governorates:", data.nearest_governorate);
  });
```

### TypeScript Interfaces

```typescript
interface Region {
  id: string;
  name_en: string;
  name_ar: string;
  description_en: string | null;
  description_ar: string | null;
  created_at: string;
  updated_at: string;
}

interface District {
  id: string;
  name_en: string;
  name_ar: string;
  description_en: string | null;
  description_ar: string | null;
  governorate: string;
  created_at: string;
  updated_at: string;
}

interface NearestGovernorate {
  id: string;
  name_en: string;
  name_ar: string;
  code: string;
}

interface GovernorateListItem {
  id: string;
  name_en: string;
  name_ar: string;
  description_en: string | null;
  description_ar: string | null;
  code: string;
  area: number;
  number_of_population_in_end_of_year: number;
  growth_rate_of_population: number;
  region: Region;
  districts_count: number;
  nearest_governorate_count: number;
  created_at: string;
  updated_at: string;
}

interface GovernorateDetail extends GovernorateListItem {
  districts: District[];
  nearest_governorate: NearestGovernorate[];
  // Remove counts since we have full data
  districts_count?: never;
  nearest_governorate_count?: never;
}
```

---

## Common Error Response Format

All validation errors follow this format:

```json
{
  "detail": "Error message"
}
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. Governorate IDs use ULID format (26 characters)
3. The `code` field is case-sensitive
4. When filtering by `code`, the match is exact (not case-insensitive)
5. List endpoint returns summary data (counts), detail endpoint returns full nested data
6. All endpoints are read-only (GET requests only)
7. Districts are ordered by creation date
8. Nearest governorates are ordered by creation date
9. Region information is always included in both list and detail responses

---

## Example Use Cases

### 1. Display All Governorates in a Dropdown

```javascript
fetch("/api/v1/content/governorate/")
  .then((response) => response.json())
  .then((governorates) => {
    governorates.forEach((gov) => {
      console.log(`${gov.code}: ${gov.name_en} (${gov.name_ar})`);
    });
  });
```

### 2. Get Districts for a Specific Governorate

```javascript
const governorateCode = "JO-AM";
fetch(`/api/v1/content/governorate/?code=${governorateCode}`)
  .then((response) => response.json())
  .then((data) => {
    if (data.length > 0) {
      const governorateId = data[0].id;
      // Get full details with districts
      return fetch(`/api/v1/content/governorate/${governorateId}/`);
    }
  })
  .then((response) => response.json())
  .then((details) => {
    console.log("Districts:", details.districts);
  });
```

### 3. Get Nearest Governorates

```javascript
fetch("/api/v1/content/governorate/01JDQKGOV000000000001/")
  .then((response) => response.json())
  .then((data) => {
    console.log("Nearest governorates:", data.nearest_governorate);
    data.nearest_governorate.forEach((near) => {
      console.log(`${near.code}: ${near.name_en}`);
    });
  });
```

### 4. Filter Governorates by Region

Since the API doesn't support region filtering directly, you can filter on the frontend:

```javascript
fetch("/api/v1/content/governorate/")
  .then((response) => response.json())
  .then((governorates) => {
    const middleRegionGovernorates = governorates.filter(
      (gov) => gov.region.name_en === "Middle"
    );
    console.log("Middle region governorates:", middleRegionGovernorates);
  });
```

---

## Response Time Considerations

- List endpoint returns summary data and is optimized for performance
- Detail endpoint includes full nested data (districts and nearest governorates)
- For better performance, use list endpoint when you only need summary information
- Use detail endpoint when you need full district and nearest governorate information
