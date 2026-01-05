# Dashboard Topic Sections API Documentation

This document describes the public dashboard topic sections endpoint and its validation rules. This endpoint returns sections that belong to a specific topic and have dashboards connected to them.

## Base URL

All endpoints are under `/api/v1/superset-integration/` (exact base path may vary based on your Django URL configuration).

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

**No authentication required** - This is a public endpoint accessible without authentication tokens.

This endpoint is designed for public users to discover sections with dashboards within a specific topic without requiring authentication.

---

## Dashboard Endpoints

### 1. Get Sections with Dashboards by Topic

**GET** `/dashboards/topic-sections/`

**Authentication:** Not required (public endpoint)

Returns a list of sections that belong to the specified topic and have at least one dashboard connected to them. This endpoint is lightweight and does not include dashboard data to save bandwidth.

**Query Parameters:**

- `topic_id` (String, required)
  - ID of the topic ContentNode (ULID format)
  - Must be a valid topic that exists in the system
  - Error codes:
    - `required`: "This field is required."
    - `not_found`: "Topic with id '{topic_id}' not found"

**Validation Rules:**

#### Query Parameter Validation:

1. **Topic ID Validation**:
   - `topic_id` is required
   - Must be a valid ContentNode of type `"topic"`
   - If the topic doesn't exist or is not a topic type, returns a validation error

#### Business Rules:

1. **Section Filtering**:

   - Only returns sections that belong to the specified topic (sections where `parent` equals the topic)
   - Only returns sections that have at least one dashboard connected to them
   - Sections without dashboards are excluded from the results
   - Sections are ordered by `created_at`

2. **Response Structure**:

   - Returns a flat list of sections with dashboards
   - Each section includes basic information (id, names, descriptions, icon)
   - Does not include dashboard data to keep the response lightweight

3. **Empty Results**:
   - If the topic has no sections, returns an empty array
   - If the topic has sections but none have dashboards, returns an empty array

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
        "icon": "chart-line"
      },
      {
        "id": "01KDWN24ES262ZAKER5ATD945Y",
        "name_en": "Population Data",
        "name_ar": "بيانات السكان",
        "description_en": "Population statistics and demographics",
        "description_ar": "إحصائيات السكان والديموغرافيا",
        "icon": "users"
      }
    ]
  }
}
```

**Field Descriptions:**

- `sections`: Array - List of section objects that have dashboards
  - `id`: String (ULID) - Unique identifier for the section (ContentNode ID)
  - `name_en`: String - Section name in English
  - `name_ar`: String - Section name in Arabic
  - `description_en`: String (nullable) - Section description in English, or `null` if not provided
  - `description_ar`: String (nullable) - Section description in Arabic, or `null` if not provided
  - `icon`: String (nullable) - Lucide icon name from section metadata, or `null` if not provided

**Error Responses:**

#### 400 Bad Request - Missing Topic ID

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "topic_id",
        "code": "required",
        "detail": "This field is required."
      }
    ]
  }
}
```

#### 400 Bad Request - Topic Not Found

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "topic_id",
        "code": "not_found",
        "detail": "Topic with id '01JDQKTOPIC00000000001' not found"
      }
    ]
  }
}
```

#### 200 OK - Empty Result (No Sections with Dashboards)

```json
{
  "success": true,
  "data": {
    "sections": []
  }
}
```

This response is returned when:

- The topic exists but has no sections
- The topic has sections but none of them have dashboards connected

---

## Example Use Cases

### 1. Get Sections with Dashboards for a Topic

```javascript
const topicId = "01JDQKTOPIC00000000001";
fetch(
  `/api/v1/superset-integration/dashboards/topic-sections/?topic_id=${topicId}`
)
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Sections with dashboards:", data.data.sections);
      // Display sections to user
      data.data.sections.forEach((section) => {
        console.log(`${section.name_en} (${section.name_ar})`);
      });
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Display Sections in a Topic View

```javascript
async function loadTopicSections(topicId) {
  try {
    const response = await fetch(
      `/api/v1/superset-integration/dashboards/topic-sections/?topic_id=${topicId}`
    );
    const data = await response.json();

    if (data.success) {
      const sections = data.data.sections;

      if (sections.length === 0) {
        // Show message: "No sections with dashboards available"
        displayEmptyState();
      } else {
        // Render sections as cards or list items
        sections.forEach((section) => {
          renderSectionCard({
            id: section.id,
            title: section.name_en,
            titleAr: section.name_ar,
            description: section.description_en || section.description_ar,
            icon: section.icon,
          });
        });
      }
    }
  } catch (error) {
    console.error("Failed to load sections:", error);
  }
}
```

### 3. Integration with Topic Navigation

```javascript
// User navigates to a topic page
function onTopicSelected(topicId) {
  // Step 1: Load sections with dashboards for this topic
  fetch(
    `/api/v1/superset-integration/dashboards/topic-sections/?topic_id=${topicId}`
  )
    .then((response) => response.json())
    .then((data) => {
      if (data.success) {
        const sections = data.data.sections;

        // Step 2: Display sections in navigation or content area
        updateTopicView({
          topicId: topicId,
          sections: sections,
        });

        // Step 3: User can click on a section to view its dashboard
        sections.forEach((section) => {
          addSectionClickHandler(section.id, () => {
            navigateToDashboard(section.id);
          });
        });
      }
    });
}
```

### 4. Filter Sections by Topic in Dashboard List

```javascript
// Get all topics first
const topicsResponse = await fetch("/api/v1/content/topics/");
const topicsData = await topicsResponse.json();

// User selects a topic
const selectedTopic = topicsData.data.topics[0];

// Get sections with dashboards for selected topic
const sectionsResponse = await fetch(
  `/api/v1/superset-integration/dashboards/topic-sections/?topic_id=${selectedTopic.id}`
);
const sectionsData = await sectionsResponse.json();

// Display sections that have dashboards
if (sectionsData.success && sectionsData.data.sections.length > 0) {
  renderSectionsList(sectionsData.data.sections);
} else {
  showMessage("No dashboards available for this topic");
}
```

### 5. Complete User Flow: Topic → Sections → Dashboard

```javascript
// Step 1: User selects a topic
const topicId = "01JDQKTOPIC00000000001";

// Step 2: Get sections with dashboards for the topic
const sectionsResponse = await fetch(
  `/api/v1/superset-integration/dashboards/topic-sections/?topic_id=${topicId}`
);
const sectionsData = await sectionsResponse.json();

if (sectionsData.success) {
  const sections = sectionsData.data.sections;

  // Step 3: Display sections to user
  sections.forEach((section) => {
    createSectionCard({
      id: section.id,
      name: section.name_en,
      nameAr: section.name_ar,
      icon: section.icon,
      onClick: () => {
        // Step 4: User clicks on section, navigate to dashboard
        window.location.href = `/dashboards/${section.id}`;
      },
    });
  });
}
```

### 6. Error Handling

```javascript
async function getTopicSections(topicId) {
  try {
    const response = await fetch(
      `/api/v1/superset-integration/dashboards/topic-sections/?topic_id=${topicId}`
    );
    const data = await response.json();

    if (!data.success) {
      // Handle validation errors
      const error = data.error;
      if (error.type === "validation_error") {
        error.errors.forEach((err) => {
          if (err.code === "required") {
            console.error(`Missing parameter: ${err.attr}`);
          } else if (err.code === "not_found") {
            console.error(`Topic not found: ${err.detail}`);
            // Show user-friendly message
            showErrorMessage("The selected topic does not exist.");
          }
        });
      }
      return null;
    }

    return data.data.sections;
  } catch (error) {
    console.error("Network error:", error);
    showErrorMessage("Failed to load sections. Please try again.");
    return null;
  }
}
```

---

## Notes

1. **Public Endpoint**: No authentication required - accessible to all users
2. **Section IDs**: All section IDs are ULIDs (Universally Unique Lexicographically Sortable Identifiers)
3. **Topic Relationship**: Sections must belong to the specified topic (parent-child relationship)
4. **Dashboard Filtering**: Only sections with at least one dashboard are returned
5. **Response Wrapping**: All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`
6. **Error Format**: Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
7. **Null Values**: If a section doesn't have a description or icon, the fields will be `null` instead of empty strings
8. **Performance**: The endpoint is optimized to:
   - Only fetch sections that belong to the topic
   - Only include sections that have dashboards
   - Use database queries efficiently with `select_related` for metadata
9. **Ordering**: Sections are ordered by `created_at` (oldest first)
10. **Use Case**: This endpoint is designed for public users to discover which sections within a topic have dashboards available, enabling navigation from topics to dashboards
11. **Lightweight Response**: Does not include dashboard data to keep response size small and improve performance
12. **Empty Results**: Returns an empty array (not an error) when:
    - Topic has no sections
    - Topic has sections but none have dashboards

---

## Comparison with Other Endpoints

### vs. Available Sections Endpoint

- **Available Sections** (`/dashboards/available-sections/`):

  - Returns sections **without** dashboards (for dashboard creation)
  - Requires authentication (EMPLOYEE context)
  - Includes all sections across all topics
  - Supports search functionality

- **Topic Sections with Dashboards** (`/dashboards/topic-sections/`):
  - Returns sections **with** dashboards (for public navigation)
  - No authentication required (public endpoint)
  - Filtered by specific topic
  - No search functionality (topic-based filtering)

### vs. Dashboard List Endpoint

- **Dashboard List** (`/dashboards/`):

  - Returns full dashboard objects with all details
  - Requires authentication
  - Can be filtered by various criteria

- **Topic Sections with Dashboards** (`/dashboards/topic-sections/`):
  - Returns only section metadata (no dashboard details)
  - No authentication required
  - Filtered by topic only
  - Lightweight response for navigation purposes

---

## Integration with Frontend

This endpoint is typically used in topic-based navigation flows:

1. **Step 1**: User navigates to a topic page
2. **Step 2**: Frontend calls this endpoint to get sections with dashboards for the topic
3. **Step 3**: Display sections as cards or list items
4. **Step 4**: User clicks on a section to view its dashboard

**Recommended Frontend Flow:**

```javascript
// Topic page component
function TopicPage({ topicId }) {
  const [sections, setSections] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadSections() {
      setLoading(true);
      try {
        const response = await fetch(
          `/api/v1/superset-integration/dashboards/topic-sections/?topic_id=${topicId}`
        );
        const data = await response.json();

        if (data.success) {
          setSections(data.data.sections);
        } else {
          // Handle error
          console.error("Failed to load sections:", data.error);
        }
      } catch (error) {
        console.error("Network error:", error);
      } finally {
        setLoading(false);
      }
    }

    loadSections();
  }, [topicId]);

  if (loading) {
    return <LoadingSpinner />;
  }

  if (sections.length === 0) {
    return <EmptyState message="No dashboards available for this topic" />;
  }

  return (
    <div className="sections-grid">
      {sections.map((section) => (
        <SectionCard
          key={section.id}
          id={section.id}
          nameEn={section.name_en}
          nameAr={section.name_ar}
          description={section.description_en || section.description_ar}
          icon={section.icon}
          onClick={() => navigateToDashboard(section.id)}
        />
      ))}
    </div>
  );
}
```

---

## Data Flow

```
User selects Topic
    ↓
GET /dashboards/topic-sections/?topic_id=<topic_id>
    ↓
Backend:
  1. Validates topic_id
  2. Gets topic (ContentNode with type="topic")
  3. Gets all sections where parent=topic and type="section"
  4. Filters to only sections with dashboards
  5. Returns section metadata
    ↓
Frontend receives sections with dashboards
    ↓
User clicks on section
    ↓
Navigate to dashboard view
```
