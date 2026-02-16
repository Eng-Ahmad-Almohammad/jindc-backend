# Content Statistics API Documentation

This document describes the public Content Statistics endpoint and its validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/content/` (exact base path may vary based on your Django URL configuration).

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

**This is a public endpoint - no authentication required.**

The endpoint uses default DRF permissions, meaning it can be accessed without authentication tokens. The endpoint returns aggregate statistics about content in the system.

---

## Content Statistics Endpoints

### Get Content Statistics

**GET** `/statistics/`

**Authentication:** Not required (public endpoint)

**Permission:** None (public access)

Get aggregate statistics about content in the system. Returns counts of topics, published datasets, governorates, and the year of the last topic update.

**Query Parameters:**

None. This endpoint does not support filtering or query parameters.

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "topics_count": 25,
    "published_datasets_count": 150,
    "last_topic_year": 2024,
    "governorates_count": 12
  }
}
```

**Field Descriptions:**

- `topics_count`: Integer - Total count of content nodes with `type="topic"` in the system
  - Includes all topics regardless of workflow status (draft, published, etc.)
  - Counts all versions, not just published ones

- `published_datasets_count`: Integer - Total count of datasets where `is_published=True`
  - Only includes published datasets
  - Excludes draft or unpublished datasets

- `last_topic_year`: Integer (nullable) - Year extracted from the `updated_at` date of the most recently updated topic
  - Returns `null` if no topics exist in the system
  - Based on the topic with the latest `updated_at` timestamp

- `governorates_count`: Integer - Total count of governorates in the system
  - Includes all governorates regardless of any status

**Response with No Topics (200 OK):**

If no topics exist in the system, `last_topic_year` will be `null`:

```json
{
  "success": true,
  "data": {
    "topics_count": 0,
    "published_datasets_count": 150,
    "last_topic_year": null,
    "governorates_count": 12
  }
}
```

**Error Responses:**

This endpoint typically doesn't return error responses (4xx/5xx) for normal operations. However, server errors (5xx) may occur for unexpected issues:

#### 500 Internal Server Error:

```json
{
  "success": false,
  "error": {
    "type": "server_error",
    "errors": [
      {
        "attr": null,
        "code": "server_error",
        "detail": "A server error occurred."
      }
    ]
  }
}
```

---

## Example Use Cases

### 1. Get Content Statistics

```javascript
fetch("/api/v1/content/statistics/", {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      console.log("Topics:", data.data.topics_count);
      console.log("Published Datasets:", data.data.published_datasets_count);
      console.log("Last Topic Year:", data.data.last_topic_year);
      console.log("Governorates:", data.data.governorates_count);
    } else {
      console.error("Error:", data.error);
    }
  });
```

### 2. Display Statistics Dashboard

```javascript
async function getStatistics() {
  try {
    const response = await fetch("/api/v1/content/statistics/");
    const result = await response.json();

    if (result.success) {
      const stats = result.data;
      
      // Display statistics in dashboard
      document.getElementById("topics-count").textContent = stats.topics_count;
      document.getElementById("datasets-count").textContent = stats.published_datasets_count;
      document.getElementById("governorates-count").textContent = stats.governorates_count;
      
      if (stats.last_topic_year) {
        document.getElementById("last-update-year").textContent = stats.last_topic_year;
      } else {
        document.getElementById("last-update-year").textContent = "N/A";
      }
    } else {
      console.error("Failed to fetch statistics:", result.error);
    }
  } catch (error) {
    console.error("Error fetching statistics:", error);
  }
}

// Call on page load
getStatistics();
```

### 3. Check System Health

```javascript
fetch("/api/v1/content/statistics/", {
  method: "GET",
})
  .then((response) => response.json())
  .then((data) => {
    if (data.success) {
      const stats = data.data;
      
      // Check if system has content
      if (stats.topics_count === 0) {
        console.warn("No topics found in the system");
      }
      
      if (stats.published_datasets_count === 0) {
        console.warn("No published datasets found");
      }
      
      if (stats.governorates_count === 0) {
        console.warn("No governorates found");
      }
      
      // Check last update year
      if (stats.last_topic_year) {
        const currentYear = new Date().getFullYear();
        const yearsSinceUpdate = currentYear - stats.last_topic_year;
        
        if (yearsSinceUpdate > 1) {
          console.warn(`Last topic update was ${yearsSinceUpdate} years ago`);
        }
      }
    }
  });
```

---

## Notes

1. **Public Access**: This endpoint does not require authentication. It's designed for public consumption.

2. **Read-Only**: This is a read-only endpoint. No create, update, or delete operations are available.

3. **Aggregate Data**: All counts are aggregate statistics calculated at request time. They reflect the current state of the database.

4. **Topics Count**:
   - Includes all topics regardless of workflow status
   - Counts all versions (including archived versions)
   - Not filtered by published status

5. **Published Datasets Count**:
   - Only includes datasets where `is_published=True`
   - Excludes draft or unpublished datasets
   - Reflects only published content

6. **Last Topic Year**:
   - Extracted from the `updated_at` field of the most recently updated topic
   - Returns `null` if no topics exist
   - Based on the topic with the latest `updated_at` timestamp, not `created_at`

7. **Governorates Count**:
   - Includes all governorates in the system
   - Not filtered by any status or condition

8. **Performance**: This endpoint performs database queries to calculate counts. For large datasets, response time may vary.

9. **No Caching**: Statistics are calculated in real-time and are not cached. Each request queries the database.

10. All datetime fields are in ISO 8601 format (UTC)

11. All responses are wrapped by middleware:
    - Success responses: `{success: true, data: ...}`
    - Error responses: `{success: false, error: ...}`

12. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error

13. **No Pagination**: This endpoint returns a single statistics object and does not support pagination.

14. **No Filtering**: This endpoint does not support filtering or query parameters. It returns aggregate statistics for the entire system.
