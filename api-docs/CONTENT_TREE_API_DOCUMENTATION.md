# Content Tree API Documentation

This document describes the `/tree/` endpoint that returns the hierarchical content structure (topics → sections → folders → datasets). Use it as a reference for frontend development, integration testing, and QA.

---

## Base URL

All routes are relative to the content API namespace:

```
/api/v1/content/
```

---

## Endpoint Overview

### Retrieve Content Tree / Subtree

**GET** `/tree/`

Returns either the entire hierarchy or a subtree rooted at a specific node.

#### Query Parameters

| Parameter | Type   | Required | Description                                                           |
| --------- | ------ | -------- | --------------------------------------------------------------------- |
| `node_id` | string | No       | ULID/UUID/ID of the node to retrieve. If omitted, returns all topics. |

#### Behavior

- **No `node_id`** – Response is an array of topics, each containing nested sections, folders, and datasets.
- **With `node_id`** – Response is a single object representing the requested node and its descendants. If the node does not exist, a 404 error is returned.

#### Responses

##### Full Tree (200 OK, `node_id` omitted)

```json
[
  {
    "id": "01J0TOPIC123456789",
    "name_en": "Economy",
    "name_ar": "الاقتصاد",
    "description_en": "Topic description",
    "description_ar": "وصف الموضوع",
    "sections": [
      {
        "id": "01J0SECTION123456789",
        "name_en": "Employment",
        "name_ar": "التوظيف",
        "folders": [
          {
            "id": "01J0FOLDER123456789",
            "name_en": "Labor Surveys",
            "name_ar": "استطلاعات العمل",
            "datasets": [
              {
                "id": 42,
                "name_en": "Labor_statistics_2024",
                "name_ar": "إحصاءات العمل 2024",
                "superset_dataset_id": "123",
                "is_published": true
              }
            ]
          }
        ]
      }
    ]
  }
]
```

##### Subtree (200 OK, `node_id` provided)

```json
{
  "id": "01J0SECTION123456789",
  "name_en": "Employment",
  "name_ar": "التوظيف",
  "description_en": "Section description",
  "description_ar": "وصف القسم",
  "sections": [
    {
      "id": "01J0FOLDER123456789",
      "name_en": "Labor Surveys",
      "name_ar": "استطلاعات العمل",
      "folders": [
        {
          "id": "01J0DATASETNODE",
          "name_en": "Labor_statistics_2024",
          "name_ar": "إحصاءات العمل 2024",
          "datasets": [
            {
              "id": 42,
              "name_en": "Labor_statistics_2024",
              "name_ar": "إحصاءات العمل 2024",
              "superset_dataset_id": "123",
              "is_published": true
            }
          ]
        }
      ]
    }
  ]
}
```

> **Note:** The serializer is recursive: topics contain a `sections` array, sections contain a `folders` array, and folders contain a `datasets` array.

#### Empty / Not Found Handling

- If `node_id` is provided and no matching node exists, the endpoint returns:

  ```json
  { "detail": "Node with id '<node_id>' not found." }
  ```

  with HTTP status **404 Not Found**.

- If there are no topics and `node_id` is omitted, the endpoint returns an empty array `[]` with **200 OK**.

#### Error Responses

- **401 Unauthorized** – Missing or invalid authentication.
- **403 Forbidden** – Authenticated but lacking permission.
- **404 Not Found** – Node ID not found (when provided).
- **429 Too Many Requests** – Reserved for future rate limiting.

---

## Field Reference

| Field                   | Type        | Description                                                      |
| ----------------------- | ----------- | ---------------------------------------------------------------- |
| `id`                    | string/int  | ULID/UUID for topics/sections/folders; integer for datasets.     |
| `name_en`, `name_ar`    | string      | Node name in English / Arabic.                                   |
| `description_en`, `_ar` | string/null | Descriptions for topics/sections (folders/datasets omit these).  |
| `sections`              | array       | Nested sections under a topic; array of folders under a section. |
| `folders`               | array       | Nested folders within a section.                                 |
| `datasets`              | array       | Datasets within a folder.                                        |
| `superset_dataset_id`   | string      | Superset identifier for datasets.                                |
| `is_published`          | boolean     | Dataset publication status.                                      |

---

## Integration Notes

- The endpoint returns the full hierarchy in one response; paginate or virtualize in the UI to handle large trees.
- When requesting subtrees, validate the `node_id` on the client before issuing the request to avoid unnecessary 404s.
- The depth/structure is fixed:
  - Topic → sections
  - Section → folders
  - Folder → datasets
- Dataset entries include only basic metadata; fetch additional details from Superset integration endpoints if needed.

---

## Testing Scenarios

- Fetch the full tree with no `node_id`.
- Fetch a topic subtree (`node_id` for a topic).
- Fetch a section subtree.
- Fetch a folder subtree.
- Request with an invalid `node_id` and verify the 404 response.
- Validate performance and UI behavior with large content trees.

---
