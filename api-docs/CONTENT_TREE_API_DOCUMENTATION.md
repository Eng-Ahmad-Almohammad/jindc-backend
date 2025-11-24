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
    "metadata": {
      "id": 1,
      "icon": "economy",
      "logo": "/media/topics/logos/logo.png",
      "banner": "/media/topics/banners/banner.png"
    },
    "sections": [
      {
        "id": "01J0SECTION123456789",
        "name_en": "Employment",
        "name_ar": "التوظيف",
        "description_en": "Section description",
        "description_ar": "وصف القسم",
        "metadata": {
          "id": 1,
          "methodology_en": "Methodology in English",
          "methodology_ar": "المنهجية بالعربية",
          "metadata_file": "/media/sections/metadata/file.pdf"
        },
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
  "metadata": {
    "id": 1,
    "methodology_en": "Methodology in English",
    "methodology_ar": "المنهجية بالعربية",
    "metadata_file": "/media/sections/metadata/file.pdf"
  },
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

**Note:** When requesting a topic subtree, the `metadata` field will contain topic metadata (icon, logo, banner). When requesting a section subtree, the `metadata` field will contain section metadata (methodology_en, methodology_ar, metadata_file).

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
| `metadata`              | object/null | Type-specific metadata object.                                  |
|                         |             | **For topics:** Contains `id`, `icon`, `logo`, `banner`.         |
|                         |             | **For sections:** Contains `id`, `methodology_en`, `methodology_ar`, `metadata_file`. |
|                         |             | **For folders/datasets:** Always `null`.                         |
| `sections`              | array       | Nested sections under a topic; array of folders under a section. |
| `folders`               | array       | Nested folders within a section.                                 |
| `datasets`              | array       | Datasets within a folder.                                        |
| `superset_dataset_id`   | string      | Superset identifier for datasets.                                |
| `is_published`          | boolean     | Dataset publication status.                                      |

### Metadata Field Details

#### Topic Metadata (`metadata` for topics)

```json
{
  "id": 1,
  "icon": "economy",
  "logo": "/media/topics/logos/logo.png",
  "banner": "/media/topics/banners/banner.png"
}
```

- `id`: Integer - Metadata record ID
- `icon`: String - Lucide icon name
- `logo`: String - Logo file URL
- `banner`: String - Banner file URL

#### Section Metadata (`metadata` for sections)

```json
{
  "id": 1,
  "methodology_en": "Methodology in English",
  "methodology_ar": "المنهجية بالعربية",
  "metadata_file": "/media/sections/metadata/file.pdf"
}
```

- `id`: Integer - Metadata record ID
- `methodology_en`: String - Methodology description in English
- `methodology_ar`: String - Methodology description in Arabic
- `metadata_file`: String or null - Metadata file URL (PDF, CSV, or Excel)

---

## Integration Notes

- The endpoint returns the full hierarchy in one response; paginate or virtualize in the UI to handle large trees.
- When requesting subtrees, validate the `node_id` on the client before issuing the request to avoid unnecessary 404s.
- The depth/structure is fixed:
  - Topic → sections
  - Section → folders
  - Folder → datasets
- The `metadata` field is type-aware:
  - For topics: Contains topic metadata (icon, logo, banner)
  - For sections: Contains section metadata (methodology_en, methodology_ar, metadata_file)
  - For folders/datasets: Always `null`
  - The field will be `null` if no metadata exists for the node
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
