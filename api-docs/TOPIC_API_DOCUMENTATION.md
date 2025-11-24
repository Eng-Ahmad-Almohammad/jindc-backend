# Topic API Documentation

This document describes all topic-related endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/content/` (exact base path may vary based on your Django URL configuration).

---

## Topic Endpoints

### 1. List All Topics

**GET** `/topics/`

**Query Parameters:** None

**Response (200 OK):**

```json
[
  {
    "id": 1,
    "type": "topic",
    "name_en": "English Name",
    "name_ar": "Arabic Name",
    "description_en": "English description",
    "description_ar": "Arabic description",
    "parent": null,
    "children_count": 2,
    "kpi_count": 5,
    "has_metadata": true,
    "topic_metadata": {
      "id": 1,
      "icon": "economy",
      "logo": "/media/topics/logos/logo.png",
      "banner": "/media/topics/banners/banner.png"
    },
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
]
```

**Field Descriptions:**

- `id`: Integer (read-only, auto-generated)
- `type`: String, always "topic" (read-only)
- `name_en`: String (required, max 255 characters)
- `name_ar`: String (required, max 255 characters)
- `description_en`: String (optional, can be null/empty)
- `description_ar`: String (optional, can be null/empty)
- `parent`: Always null for topics (read-only)
- `children_count`: Integer (computed, read-only)
- `kpi_count`: Integer (computed, read-only)
- `has_metadata`: Boolean (computed, read-only)
- `topic_metadata`: Object or null (read-only) - Topic metadata if available, null otherwise
  - `id`: Integer - Metadata ID
  - `icon`: String - Lucide icon name
  - `logo`: String - Logo file URL
  - `banner`: String - Banner file URL
- `created_at`: ISO 8601 datetime (read-only)
- `updated_at`: ISO 8601 datetime (read-only)

---

### 2. Create Topic

**POST** `/topics/`

**Request Body:**

```json
{
  "name_en": "English Topic Name",
  "name_ar": "Arabic Topic Name",
  "description_en": "English description (optional)",
  "description_ar": "Arabic description (optional)",
  "metadata": {
    "custom_key": "custom_value"
  }
}
```

**Validation Rules:**

#### Required Fields:

- `name_en` (String, max 255 characters)
  - Must be provided
  - Must be unique among all topics (case-sensitive)
  - Cannot be empty string
- `name_ar` (String, max 255 characters)
  - Must be provided
  - Must be unique among all topics (case-sensitive)
  - Cannot be empty string

#### Optional Fields:

- `description_en` (String, unlimited length)
  - Can be null, empty string, or omitted
  - No character limit
- `description_ar` (String, unlimited length)

  - Can be null, empty string, or omitted
  - No character limit

- `metadata` (JSON object)
  - Can be omitted (defaults to empty object `{}`)
  - Must be valid JSON if provided
  - No validation on structure or keys

#### Forbidden Fields:

- `parent`: MUST NOT be provided (will cause validation error)
- `type`: MUST NOT be provided (read-only, set automatically to "topic")
- `id`: MUST NOT be provided (read-only, auto-generated)
- `created_at`: MUST NOT be provided (read-only)
- `updated_at`: MUST NOT be provided (read-only)

#### Business Rules:

1. **No Parent Rule**: Topics cannot have a parent. If `parent` is provided in request, validation will fail with:

   ```json
   {
     "parent": ["Topics cannot have a parent."]
   }
   ```

2. **Name Uniqueness Rule**:
   - `name_en` must be unique among all existing topics
   - `name_ar` must be unique among all existing topics
   - The same name can exist in different types (topic vs section vs folder)
   - Case-sensitive comparison
   - Error format:
     ```json
     {
       "name_en": ["A topic with this English name already exists."]
     }
     ```
     or
     ```json
     {
       "name_ar": ["A topic with this Arabic name already exists."]
     }
     ```

**Response (201 Created):**

```json
{
  "id": 1,
  "type": "topic",
  "name_en": "English Topic Name",
  "name_ar": "Arabic Topic Name",
  "description_en": "English description (optional)",
  "description_ar": "Arabic description (optional)",
  "parent": null,
  "metadata": {
    "custom_key": "custom_value"
  },
  "id": 1,
  "created_at": "2024-01-01T00:00:00Z",
  "updated_at": "2024-01-01T00:00:00Z"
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
    "name_ar": ["This field is required."]
  }
  ```
  ```json
  {
    "parent": ["Topics cannot have a parent."]
  }
  ```
  ```json
  {
    "name_en": ["A topic with this English name already exists."]
  }
  ```

---

### 3. Retrieve Topic

**GET** `/topics/{id}/`

**Path Parameters:**

- `id`: Integer (required) - Topic ID

**Response (200 OK):**

```json
{
  "id": 1,
  "type": "topic",
  "name_en": "English Topic Name",
  "name_ar": "Arabic Topic Name",
  "description_en": "English description",
  "description_ar": "Arabic description",
  "parent": null,
  "metadata": {
    "custom_key": "custom_value"
  },
  "children_count": 2,
  "kpi_count": 5,
  "folder_count": 0,
  "dataset_count": 0,
  "topic_metadata": {
    "id": 1,
    "icon": "economy",
    "logo": "/media/topics/logos/logo.png",
    "banner": "/media/topics/banners/banner.png"
  },
  "created_at": "2024-01-01T00:00:00Z",
  "updated_at": "2024-01-01T00:00:00Z"
}
```

**Field Descriptions:**

- `topic_metadata`: Object or null (read-only) - Topic metadata if available, null otherwise
  - `id`: Integer - Metadata ID
  - `icon`: String - Lucide icon name
  - `logo`: String - Logo file URL
  - `banner`: String - Banner file URL

**Error Responses:**

- **404 Not Found** - Topic does not exist

---

### 4. Update Topic (Full)

**PUT** `/topics/{id}/`

**Path Parameters:**

- `id`: Integer (required) - Topic ID

**Request Body:** Same as Create, all fields required except optional ones

**Validation Rules:** Same as Create, plus:

#### Additional Update Rules:

1. **Type Immutability**: Cannot change the type of an existing topic. The `type` field is read-only and will be ignored.
2. **Name Uniqueness**: Updated names must be unique among all topics, excluding the current topic.

**Response (200 OK):** Same format as Retrieve

**Error Responses:**

- **400 Bad Request** - Validation errors
- **404 Not Found** - Topic does not exist

---

### 5. Partial Update Topic

**PATCH** `/topics/{id}/`

**Path Parameters:**

- `id`: Integer (required) - Topic ID

**Request Body:** Only include fields to update

```json
{
  "name_en": "Updated English Name"
}
```

**Validation Rules:**

- Same as Create for any provided fields
- Only provided fields are validated
- Missing required fields are allowed (uses existing values)

**Response (200 OK):** Same format as Retrieve

**Error Responses:**

- **400 Bad Request** - Validation errors
- **404 Not Found** - Topic does not exist

---

### 6. Delete Topic

**DELETE** `/topics/{id}/`

**Path Parameters:**

- `id`: Integer (required) - Topic ID

**Response (204 No Content)** - Empty body

**Error Responses:**

- **404 Not Found** - Topic does not exist

**Note:** Deleting a topic will cascade delete all its sections, folders, and related data.

---

## Topic Metadata Endpoints

### 1. List Topic Metadata

**GET** `/topics/{topic_id}/metadata/`

**Path Parameters:**

- `topic_id`: Integer (required) - Topic ID

**Response (200 OK):**

```json
[
  {
    "id": 1,
    "node": 1,
    "icon": "/media/topics/icons/icon.png",
    "logo": "/media/topics/logos/logo.png",
    "banner": "/media/topics/banners/banner.png",
    "quality_standards_file": "/media/topics/quality_standards/file.pdf",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
]
```

**Field Descriptions:**

- `id`: Integer (read-only, auto-generated)
- `node`: Integer (read-only, set automatically from topic_id)
- `icon`: File URL string (required)
- `logo`: File URL string (required)
- `banner`: File URL string (required)
- `quality_standards_file`: File URL string (optional, can be null)
- `created_at`: ISO 8601 datetime (read-only)
- `updated_at`: ISO 8601 datetime (read-only)

---

### 2. Create Topic Metadata

**POST** `/topics/{topic_id}/metadata/`

**Path Parameters:**

- `topic_id`: Integer (required) - Topic ID

**Request Body (multipart/form-data):**

```
icon: [File]
logo: [File]
banner: [File]
quality_standards_file: [File] (optional)
```

**Validation Rules:**

#### Required Fields:

- `icon` (Image File)

  - **File Types Allowed**: PNG, JPEG, JPG, SVG
  - **Max File Size**: 5 MB (5,242,880 bytes)
  - **MIME Types Accepted**:
    - `image/png`
    - `image/jpeg`
    - `image/jpg`
    - `image/svg+xml`
  - **Validation Errors**:
    - If file type is invalid: `["Invalid file type. Allowed types: PNG, JPEG, JPG, SVG"]`
    - If file exceeds 5MB: `["File size exceeds maximum allowed size of 5 MB"]`
  - **Security Note**: SVG files can contain JavaScript and pose XSS risks. Consider sanitizing SVG uploads.

- `logo` (Image File)

  - **File Types Allowed**: PNG, JPEG, JPG, SVG
  - **Max File Size**: 5 MB (5,242,880 bytes)
  - **MIME Types Accepted**:
    - `image/png`
    - `image/jpeg`
    - `image/jpg`
    - `image/svg+xml`
  - **Validation Errors**: Same as icon
  - **Security Note**: SVG files can contain JavaScript and pose XSS risks.

- `banner` (Image File)
  - **File Types Allowed**: PNG, JPEG, JPG, SVG
  - **Max File Size**: 5 MB (5,242,880 bytes)
  - **MIME Types Accepted**:
    - `image/png`
    - `image/jpeg`
    - `image/jpg`
    - `image/svg+xml`
  - **Validation Errors**: Same as icon
  - **Security Note**: SVG files can contain JavaScript and pose XSS risks.

#### Optional Fields:

- `quality_standards_file` (PDF File)
  - **File Types Allowed**: PDF only
  - **Max File Size**: 50 MB (52,428,800 bytes)
  - **MIME Types Accepted**:
    - `application/pdf`
  - **Validation Errors**:
    - If file type is invalid: `["Invalid file type. Allowed types: PDF"]`
    - If file exceeds 50MB: `["File size exceeds maximum allowed size of 50 MB"]`
  - Can be omitted, null, or empty

#### Forbidden Fields:

- `node`: MUST NOT be provided (read-only, set automatically from topic_id)
- `id`: MUST NOT be provided (read-only, auto-generated)
- `created_at`: MUST NOT be provided (read-only)
- `updated_at`: MUST NOT be provided (read-only)

#### Business Rules:

1. **One Metadata Per Topic**: Each topic can only have one metadata record. If metadata already exists for the topic, creation will fail with:

   ```json
   {
     "node": ["Metadata already exists for this topic."]
   }
   ```

2. **Topic Type Validation**: Metadata can only be created for topic nodes. The system validates this automatically based on the topic_id.

**Response (201 Created):**

```json
{
  "id": 1,
  "node": 1,
  "icon": "/media/topics/icons/icon.png",
  "logo": "/media/topics/logos/logo.png",
  "banner": "/media/topics/banners/banner.png",
  "quality_standards_file": "/media/topics/quality_standards/file.pdf",
  "created_at": "2024-01-01T00:00:00Z",
  "updated_at": "2024-01-01T00:00:00Z"
}
```

**Error Responses:**

- **400 Bad Request** - Validation errors:

  ```json
  {
    "icon": ["This field is required."]
  }
  ```

  ```json
  {
    "icon": ["Invalid file type. Allowed types: PNG, JPEG, JPG, SVG"]
  }
  ```

  ```json
  {
    "icon": ["File size exceeds maximum allowed size of 5 MB"]
  }
  ```

  ```json
  {
    "node": ["Metadata already exists for this topic."]
  }
  ```

- **404 Not Found** - Topic does not exist

---

### 3. Retrieve Topic Metadata

**GET** `/topics/{topic_id}/metadata/{id}/`

**Path Parameters:**

- `topic_id`: Integer (required) - Topic ID
- `id`: Integer (required) - Metadata ID

**Response (200 OK):** Same format as Create response

**Error Responses:**

- **404 Not Found** - Metadata or topic does not exist

---

### 4. Update Topic Metadata (Full)

**PUT** `/topics/{topic_id}/metadata/{id}/`

**Path Parameters:**

- `topic_id`: Integer (required) - Topic ID
- `id`: Integer (required) - Metadata ID

**Request Body:** Same as Create (all files required)

**Validation Rules:** Same as Create

**Response (200 OK):** Same format as Create response

**Error Responses:**

- **400 Bad Request** - Validation errors
- **404 Not Found** - Metadata or topic does not exist

---

### 5. Partial Update Topic Metadata

**PATCH** `/topics/{topic_id}/metadata/{id}/`

**Path Parameters:**

- `topic_id`: Integer (required) - Topic ID
- `id`: Integer (required) - Metadata ID

**Request Body:** Only include fields to update

```
quality_standards_file: [File]
```

**Validation Rules:**

- Same as Create for any provided fields
- Only provided fields are validated
- File fields can be omitted (keeps existing file)

**Response (200 OK):** Same format as Create response

**Error Responses:**

- **400 Bad Request** - Validation errors
- **404 Not Found** - Metadata or topic does not exist

---

### 6. Delete Topic Metadata

**DELETE** `/topics/{topic_id}/metadata/{id}/`

**Path Parameters:**

- `topic_id`: Integer (required) - Topic ID
- `id`: Integer (required) - Metadata ID

**Response (405 Method Not Allowed):**

```json
{
  "detail": "Deletion of metadata is not allowed. Update fields to null/empty instead."
}
```

**Note:** Metadata deletion is not allowed. To remove data, update fields to null/empty instead.

---

## Frontend Validation Implementation Guide

### Topic Creation/Update Validation Checklist

Before sending a POST/PUT/PATCH request to `/topics/`:

- [ ] **name_en validation:**

  - [ ] Field is present and not empty
  - [ ] Length is 255 characters or less
  - [ ] Check uniqueness (call GET `/topics/` to verify no existing topic has the same name_en)
  - [ ] Field is a string

- [ ] **name_ar validation:**

  - [ ] Field is present and not empty
  - [ ] Length is 255 characters or less
  - [ ] Check uniqueness (call GET `/topics/` to verify no existing topic has the same name_ar)
  - [ ] Field is a string

- [ ] **description_en validation:**

  - [ ] Field is optional (can be omitted, null, or empty string)
  - [ ] If provided, field is a string

- [ ] **description_ar validation:**

  - [ ] Field is optional (can be omitted, null, or empty string)
  - [ ] If provided, field is a string

- [ ] **metadata validation:**

  - [ ] Field is optional (can be omitted)
  - [ ] If provided, must be valid JSON object
  - [ ] Can be empty object `{}`

- [ ] **parent validation:**

  - [ ] Field MUST NOT be included in request (even as null)
  - [ ] If included, will cause validation error

- [ ] **type validation:**
  - [ ] Field MUST NOT be included in request (read-only)

### Topic Metadata Creation/Update Validation Checklist

Before sending a POST/PUT/PATCH request to `/topics/{topic_id}/metadata/`:

- [ ] **icon validation:**

  - [ ] File is provided (required)
  - [ ] File extension is one of: `.png`, `.jpg`, `.jpeg`, `.svg`
  - [ ] File MIME type is one of: `image/png`, `image/jpeg`, `image/jpg`, `image/svg+xml`
  - [ ] File size is 5 MB (5,242,880 bytes) or less
  - [ ] File is a valid image file (can be verified by checking file headers)

- [ ] **logo validation:**

  - [ ] File is provided (required)
  - [ ] File extension is one of: `.png`, `.jpg`, `.jpeg`, `.svg`
  - [ ] File MIME type is one of: `image/png`, `image/jpeg`, `image/jpg`, `image/svg+xml`
  - [ ] File size is 5 MB (5,242,880 bytes) or less
  - [ ] File is a valid image file

- [ ] **banner validation:**

  - [ ] File is provided (required)
  - [ ] File extension is one of: `.png`, `.jpg`, `.jpeg`, `.svg`
  - [ ] File MIME type is one of: `image/png`, `image/jpeg`, `image/jpg`, `image/svg+xml`
  - [ ] File size is 5 MB (5,242,880 bytes) or less
  - [ ] File is a valid image file

- [ ] **quality_standards_file validation:**

  - [ ] File is optional (can be omitted)
  - [ ] If provided:
    - [ ] File extension is `.pdf`
    - [ ] File MIME type is `application/pdf`
    - [ ] File size is 50 MB (52,428,800 bytes) or less
    - [ ] File is a valid PDF file

- [ ] **Uniqueness check:**
  - [ ] Before creating metadata, check if topic already has metadata by calling GET `/topics/{topic_id}/metadata/`
  - [ ] If metadata exists, use PUT/PATCH instead of POST

### File Size Conversion Reference

- 1 KB = 1,024 bytes
- 1 MB = 1,024 KB = 1,048,576 bytes
- 5 MB = 5,242,880 bytes
- 50 MB = 52,428,800 bytes

### Example Frontend Validation Code Structure

```javascript
// Topic validation function
function validateTopic(data, isUpdate = false) {
  const errors = {};

  // name_en validation
  if (!data.name_en || data.name_en.trim() === "") {
    errors.name_en = "English name is required";
  } else if (data.name_en.length > 255) {
    errors.name_en = "English name must be 255 characters or less";
  }

  // name_ar validation
  if (!data.name_ar || data.name_ar.trim() === "") {
    errors.name_ar = "Arabic name is required";
  } else if (data.name_ar.length > 255) {
    errors.name_ar = "Arabic name must be 255 characters or less";
  }

  // Ensure parent is not included
  if ("parent" in data) {
    errors.parent = "Parent field must not be included for topics";
  }

  // Ensure type is not included
  if ("type" in data) {
    errors.type = "Type field must not be included (read-only)";
  }

  // Check uniqueness (requires async call to API)
  // This should be done separately before submission

  return errors;
}

// File validation function
function validateFile(file, options) {
  const { maxSizeMB, allowedTypes, fieldName } = options;
  const errors = [];

  if (!file) {
    return [`${fieldName} is required`];
  }

  // Check file size
  const maxSizeBytes = maxSizeMB * 1024 * 1024;
  if (file.size > maxSizeBytes) {
    errors.push(`File size exceeds maximum allowed size of ${maxSizeMB} MB`);
  }

  // Check file type
  const fileExtension = file.name.split(".").pop().toUpperCase();
  if (!allowedTypes.includes(fileExtension)) {
    errors.push(`Invalid file type. Allowed types: ${allowedTypes.join(", ")}`);
  }

  // Check MIME type
  const allowedMimeTypes = {
    PNG: "image/png",
    JPEG: "image/jpeg",
    JPG: "image/jpeg",
    SVG: "image/svg+xml",
    PDF: "application/pdf",
  };

  const expectedMimeType = allowedMimeTypes[fileExtension];
  if (expectedMimeType && file.type !== expectedMimeType) {
    errors.push(`File MIME type must be ${expectedMimeType}`);
  }

  return errors;
}

// Topic metadata validation
function validateTopicMetadata(data) {
  const errors = {};

  // Icon validation
  if (!data.icon) {
    errors.icon = ["Icon is required"];
  } else {
    const iconErrors = validateFile(data.icon, {
      maxSizeMB: 5,
      allowedTypes: ["PNG", "JPEG", "JPG", "SVG"],
      fieldName: "icon",
    });
    if (iconErrors.length > 0) {
      errors.icon = iconErrors;
    }
  }

  // Logo validation
  if (!data.logo) {
    errors.logo = ["Logo is required"];
  } else {
    const logoErrors = validateFile(data.logo, {
      maxSizeMB: 5,
      allowedTypes: ["PNG", "JPEG", "JPG", "SVG"],
      fieldName: "logo",
    });
    if (logoErrors.length > 0) {
      errors.logo = logoErrors;
    }
  }

  // Banner validation
  if (!data.banner) {
    errors.banner = ["Banner is required"];
  } else {
    const bannerErrors = validateFile(data.banner, {
      maxSizeMB: 5,
      allowedTypes: ["PNG", "JPEG", "JPG", "SVG"],
      fieldName: "banner",
    });
    if (bannerErrors.length > 0) {
      errors.banner = bannerErrors;
    }
  }

  // Quality standards file validation (optional)
  if (data.quality_standards_file) {
    const pdfErrors = validateFile(data.quality_standards_file, {
      maxSizeMB: 50,
      allowedTypes: ["PDF"],
      fieldName: "quality_standards_file",
    });
    if (pdfErrors.length > 0) {
      errors.quality_standards_file = pdfErrors;
    }
  }

  return errors;
}
```

---

## Common Error Response Format

All validation errors follow this format:

```json
{
  "field_name": ["Error message 1", "Error message 2"]
}
```

For file validation errors:

```json
{
  "icon": ["Invalid file type. Allowed types: PNG, JPEG, JPG, SVG"]
}
```

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. File URLs are relative paths from the media root
3. The `metadata` field on topics is a free-form JSON object with no schema validation
4. File validation checks both file extension and MIME type
5. SVG files are accepted but pose security risks - consider additional sanitization on the frontend
6. Name uniqueness is case-sensitive
7. Topics are always top-level nodes (no parent)
