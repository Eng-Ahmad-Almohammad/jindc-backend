# Dashboard Available Sections API Documentation

This document describes the dashboard available sections endpoint and its validation rules. Use this as a reference for frontend validation implementation.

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

The error format follows DRF Standardized Errors handler structure.

---

## Authentication Overview

This API uses **JWT (JSON Web Tokens)** for authentication. All endpoints require:

- **Access Token**: Short-lived token (1 hour) used for API requests
- **Access Context**: Must be `EMPLOYEE` context
- **Permissions**:
  - `superset_integration.dashboard.create_dashboard` for GET requests

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Dashboard Endpoints

### 1. Get Available Sections for Dashboard Placement

**GET** `/dashboards/available-sections/`

**Authentication:** Required (EMPLOYEE context)

**Permission:** `superset_integration.dashboard.create_dashboard` with `EMPLOYEE` access context

Get a list of all sections that are available for dashboard placement. Returns only sections that don't have a dashboard yet, so the frontend can show only available options in the dashboard creation wizard.

**Query Parameters:**

#### Optional Parameters:

- `search` (String)

  - Search term to filter sections by name
  - Optional, can be empty
  - Performs case-insensitive partial match on `name_en` or `name_ar`
  - Whitespace is trimmed
  - No error codes (optional field)

**Validation Rules:**

#### Query Parameter Validation:

1. **Search Validation**:
   - Optional parameter
   - Empty strings are treated as no search
   - Whitespace is trimmed
   - Searches both English (`name_en`) and Arabic (`name_ar`) names

#### Business Rules:

1. **Available Sections**:
   - Only returns sections that don't have a dashboard assigned
   - Each section can have only one dashboard (one-to-one relationship)
   - Sections with existing dashboards are excluded from the results

2. **Search Filtering**:
   - If `search` parameter is provided, filters sections where `name_en` or `name_ar` contains the search term (case-insensitive, partial match)
   - Uses Django ORM `icontains` filter for both fields with OR logic

3. **Response Structure**:
   - Returns a flat list of available sections
   - Each section includes basic information needed for selection in the frontend

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "sections": [
      {
        "id": "01KDWN24ES262ZAKER5ATD945X",
        "name_en": "GDP Statistics",
        "name_ar": "إحصائيات الناتج المحلي",
        "description_en": "Gross Domestic Product statistics",
        "description_ar": "إحصائيات الناتج المحلي الإجمالي",
        "available": true
      },
      {
        "id": "01KDWN24ES262ZAKER5ATD945Y",
        "name_en": "Population Data",
        "name_ar": "بيانات السكان",
        "description_en": "Population statistics and demographics",
        "description_ar": "إحصائيات السكان والديموغرافيا",
        "available": true
      }
    ]
  }
}
```

**Field Descriptions:**

- `sections`: Array - List of available section objects
  - `id`: String (ULID) - Unique identifier for the section (ContentNode ID)
  - `name_en`: String - Section name in English
  - `name_ar`: String - Section name in Arabic
  - `description_en`: String (nullable) - Section description in English, or `null` if not provided
  - `description_ar`: String (nullable) - Section description in Arabic, or `null` if not provided
  - `available`: Boolean - Always `true` (only available sections are returned)

**Error Responses:**

#### 401 Unauthorized - Missing or invalid authentication:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "authentication_failed",
        "detail": "Authentication credentials were not provided."
      }
    ]
  }
}
```

#### 403 Forbidden - Missing permission:

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "permission_denied",
        "detail": "You do not have permission to perform this action."
      }
    ]
  }
}
```

#### 500 Internal Server Error - Server error:

```json
{
  "success": false,
  "error": {
    "type": "server_error",
    "errors": [
      {
        "attr": null,
        "code": "server_error",
        "detail": "Internal server error"
      }
    ]
  }
}
```

---

## Example Use Cases

### 1. Get All Available Sections

```javascript
fetch("/api/v1/superset/dashboards/available-sections/", {
  headers: {
    Authorization: "Bearer <access_token>",
  },
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Available sections:", data.data.sections);
      // Display sections in dropdown/select for dashboard creation
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Search for Sections by Name

```javascript
const searchTerm = "GDP";
fetch(
  `/api/v1/superset/dashboards/available-sections/?search=${encodeURIComponent(
    searchTerm,
  )}`,
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  },
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Matching sections:", data.data.sections);
      // Filter sections by search term
    }
  });
```

### 3. Search in Arabic

```javascript
const searchTerm = "إحصائيات";
fetch(
  `/api/v1/superset/dashboards/available-sections/?search=${encodeURIComponent(
    searchTerm,
  )}`,
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  },
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Arabic search results:", data.data.sections);
    }
  });
```

### 4. Integration with Dashboard Creation Wizard

```javascript
// Step 1: Fetch available sections
const sectionsResponse = await fetch(
  "/api/v1/superset/dashboards/available-sections/",
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  },
);
const sectionsData = await sectionsResponse.json();

// Step 2: Display sections in dropdown/select
const sectionOptions = sectionsData.data.sections.map((section) => ({
  value: section.id,
  label: section.name_en,
  labelAr: section.name_ar,
  description: section.description_en,
}));

// Step 3: User selects section, use section.id as entity_id when creating dashboard
const selectedSectionId = sectionOptions[0].value;

// Step 4: Create dashboard with selected section
const createDashboardResponse = await fetch(
  "/api/v1/superset/dashboards/",
  {
    method: "POST",
    headers: {
      Authorization: "Bearer <access_token>",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      name_en: "New Dashboard",
      name_ar: "لوحة جديدة",
      superset_dashboard_id: "123",
      entity_id: selectedSectionId, // Use the selected section ID
      is_published: false,
    }),
  },
);
```

### 5. Real-time Search with Debouncing

```javascript
let searchTimeout;

function searchSections(searchTerm) {
  clearTimeout(searchTimeout);

  searchTimeout = setTimeout(async () => {
    const url = searchTerm
      ? `/api/v1/superset/dashboards/available-sections/?search=${encodeURIComponent(
          searchTerm,
        )}`
      : "/api/v1/superset/dashboards/available-sections/";

    const response = await fetch(url, {
      headers: {
        Authorization: "Bearer <access_token>",
      },
    });

    const data = await response.json();
    if (data.success) {
      updateSectionDropdown(data.data.sections);
    }
  }, 300); // 300ms debounce
}

// Usage in input field
document
  .getElementById("section-search")
  .addEventListener("input", (e) => {
    searchSections(e.target.value);
  });
```

---

## Notes

1. **Section IDs**: All section IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
2. **One-to-One Relationship**: Each section can have only one dashboard. Sections with existing dashboards are automatically excluded from the results
3. **Search Functionality**: 
   - Search is case-insensitive
   - Searches both English and Arabic names simultaneously
   - Uses partial matching (contains)
   - Empty search returns all available sections
4. **Response Wrapping**: All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`
5. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
6. **Authentication**: Requires valid JWT token with `EMPLOYEE` access context
7. **Permission**: Requires `superset_integration.dashboard.create_dashboard` permission
8. **Null Descriptions**: If a section doesn't have a description, the `description_en` and `description_ar` fields will be `null` instead of empty strings
9. **Performance**: The endpoint is optimized to fetch only sections without dashboards, reducing unnecessary data transfer
10. **Use Case**: This endpoint is designed to be used in dashboard creation wizards to show only sections that are available for dashboard placement, improving user experience by preventing selection of sections that already have dashboards

---

## Integration with Dashboard Creation

This endpoint is typically used in the dashboard creation wizard:

1. **Step 1**: Frontend calls this endpoint to list available sections
2. **Step 2**: User selects a section from the list (or searches for a specific section)
3. **Step 3**: Frontend uses the section `id` as `entity_id` when creating the dashboard
4. **Step 4**: Backend validates the section exists and doesn't have a dashboard during dashboard creation

**Recommended Frontend Flow:**

```javascript
// Step 1: Fetch available sections
const sectionsResponse = await fetch(
  "/api/v1/superset/dashboards/available-sections/",
  {
    headers: {
      Authorization: "Bearer <access_token>",
    },
  },
);
const sectionsData = await sectionsResponse.json();

// Step 2: Display sections in dropdown/select with search
const sectionOptions = sectionsData.data.sections.map((section) => ({
  value: section.id,
  label: `${section.name_en} (${section.name_ar})`,
  description: section.description_en || section.description_ar,
}));

// Step 3: User selects section
const selectedSection = sectionOptions.find(
  (opt) => opt.value === userSelectedId,
);

// Step 4: Create dashboard with selected section
const dashboardData = {
  name_en: "My Dashboard",
  name_ar: "لوحتي",
  superset_dashboard_id: "456",
  entity_id: selectedSection.value, // Section ID
  is_published: false,
};

const createResponse = await fetch("/api/v1/superset/dashboards/", {
  method: "POST",
  headers: {
    Authorization: "Bearer <access_token>",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(dashboardData),
});
```

---

## Comparison with Dashboard Creation

When creating a dashboard, you must provide `entity_id` which should be one of the section IDs returned by this endpoint. The dashboard creation endpoint will validate:

- The `entity_id` exists and is a valid ContentNode
- The ContentNode is of type "section"
- The section doesn't already have a dashboard (one-to-one relationship)

Using this endpoint before creating a dashboard ensures you only show valid, available sections to the user, preventing validation errors and improving the user experience.

