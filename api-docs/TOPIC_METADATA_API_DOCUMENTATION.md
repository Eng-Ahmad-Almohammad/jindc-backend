# Topic Metadata API Documentation

This document describes all topic metadata-related endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/content/` (exact base path may vary based on your Django URL configuration).

---

## Overview

Topic Metadata provides additional visual and document resources for topics. Each topic can have exactly one metadata record containing:

- Visual assets: icon, logo, and banner images
- Documentation: quality standards PDF file

**Important Notes:**

- Each topic can only have **one** metadata record
- Metadata **cannot be deleted** - use update to set fields to null/empty
- All endpoints are nested under topics: `/topics/{topic_id}/metadata/`

---

## Topic Metadata Endpoints

### 1. List Topic Metadata

**GET** `/topics/{topic_id}/metadata/`

**Path Parameters:**

- `topic_id`: Integer (required) - The ID of the topic whose metadata you want to retrieve

**Query Parameters:** None

**Response (200 OK):**

```json
[
  {
    "id": 1,
    "node": 1,
    "icon": "home",
    "logo": "/media/topics/logos/logo.png",
    "banner": "/media/topics/banners/banner.png",
    "quality_standards_file": "/media/topics/quality_standards/file.pdf",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
]
```

**Response When No Metadata Exists (200 OK):**

```json
[]
```

**Field Descriptions:**

- `id`: Integer (read-only, auto-generated) - Unique identifier for the metadata record
- `node`: Integer (read-only, set automatically from topic_id) - The topic ID this metadata belongs to
- `icon`: String (required) - Lucide icon name (e.g., "home", "user", "settings")
- `logo`: String (required) - URL path to the logo image file
- `banner`: String (required) - URL path to the banner image file
- `quality_standards_file`: String (optional, can be null) - URL path to the quality standards PDF file
- `created_at`: ISO 8601 datetime (read-only) - Timestamp when metadata was created
- `updated_at`: ISO 8601 datetime (read-only) - Timestamp when metadata was last updated

**Error Responses:**

- **404 Not Found** - Topic does not exist or topic_id is invalid
  ```json
  {
    "detail": "Not found."
  }
  ```

---

### 2. Create Topic Metadata

**POST** `/topics/{topic_id}/metadata/`

**Path Parameters:**

- `topic_id`: Integer (required) - The ID of the topic to create metadata for

**Request Body (multipart/form-data):**

```
Content-Type: multipart/form-data

icon: "home" (required, string - Lucide icon name)
logo: [File] (required)
banner: [File] (required)
quality_standards_file: [File] (optional)
```

**Validation Rules:**

#### Required Fields:

- `icon` (String - Lucide Icon Name)

  - **Type**: String (not a file)
  - **Max Length**: 100 characters
  - **Format**: Must contain only lowercase letters, numbers, hyphens, and underscores
  - **Examples**: `"home"`, `"user"`, `"settings"`, `"file-text"`, `"arrow-right"`
  - **Validation Rules**:
    - Must be provided and cannot be empty
    - Must match pattern: `^[a-z0-9_-]+$` (case-insensitive, but stored as provided)
    - Cannot exceed 100 characters
  - **Validation Errors**:
    - If missing: `["Icon name is required."]`
    - If invalid format: `["Icon name must contain only lowercase letters, numbers, hyphens, and underscores."]`
    - If too long: `["Icon name must be 100 characters or less."]`
  - **Note**: This is the name of a Lucide icon. The frontend should use this name to render the icon from the Lucide icon library.

- `logo` (Image File)

  - **File Types Allowed**: PNG, JPEG, JPG, SVG
  - **Max File Size**: 5 MB (5,242,880 bytes)
  - **MIME Types Accepted**:
    - `image/png`
    - `image/jpeg`
    - `image/jpg`
    - `image/svg+xml`
  - **Validation Errors**: Same as icon
  - **Security Note**: SVG files can contain JavaScript and pose XSS security risks. Consider sanitizing SVG uploads or serving with strict CSP headers.

- `banner` (Image File)

  - **File Types Allowed**: PNG, JPEG, JPG, SVG
  - **Max File Size**: 5 MB (5,242,880 bytes)
  - **MIME Types Accepted**:
    - `image/png`
    - `image/jpeg`
    - `image/jpg`
    - `image/svg+xml`
  - **Validation Errors**: Same as icon
  - **Security Note**: SVG files can contain JavaScript and pose XSS security risks. Consider sanitizing SVG uploads or serving with strict CSP headers.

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

2. **Topic Type Validation**: Metadata can only be created for topic nodes. The system validates this automatically based on the topic_id. If the topic_id refers to a non-topic node (section or folder), validation will fail with:

   ```json
   {
     "node": ["Metadata can only be created for topic nodes."]
   }
   ```

**Response (201 Created):**

```json
{
  "id": 1,
  "node": 1,
  "icon": "home",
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
    "icon": ["Icon name is required."]
  }
  ```

  ```json
  {
    "icon": [
      "Icon name must contain only lowercase letters, numbers, hyphens, and underscores."
    ]
  }
  ```

  ```json
  {
    "icon": ["Icon name must be 100 characters or less."]
  }
  ```

  ```json
  {
    "node": ["Metadata already exists for this topic."]
  }
  ```

  ```json
  {
    "node": ["Metadata can only be created for topic nodes."]
  }
  ```

- **404 Not Found** - Topic does not exist

  ```json
  {
    "detail": "Not found."
  }
  ```

---

### 3. Retrieve Topic Metadata

**GET** `/topics/{topic_id}/metadata/{id}/`

**Path Parameters:**

- `topic_id`: Integer (required) - The ID of the topic
- `id`: Integer (required) - The ID of the metadata record

**Response (200 OK):**

```json
{
  "id": 1,
  "node": 1,
  "icon": "home",
  "logo": "/media/topics/logos/logo.png",
  "banner": "/media/topics/banners/banner.png",
  "quality_standards_file": "/media/topics/quality_standards/file.pdf",
  "created_at": "2024-01-01T00:00:00Z",
  "updated_at": "2024-01-01T00:00:00Z"
}
```

**Error Responses:**

- **404 Not Found** - Metadata or topic does not exist

  ```json
  {
    "detail": "Not found."
  }
  ```

---

### 4. Update Topic Metadata (Full)

**PUT** `/topics/{topic_id}/metadata/{id}/`

**Path Parameters:**

- `topic_id`: Integer (required) - The ID of the topic
- `id`: Integer (required) - The ID of the metadata record

**Request Body (multipart/form-data):**

Same as Create - all fields must be provided:

```
icon: "home" (required, string - Lucide icon name)
logo: [File] (required)
banner: [File] (required)
quality_standards_file: [File] (optional)
```

**Validation Rules:** Same as Create

**Response (200 OK):** Same format as Retrieve

**Error Responses:**

- **400 Bad Request** - Validation errors (same as Create)
- **404 Not Found** - Metadata or topic does not exist

---

### 5. Partial Update Topic Metadata

**PATCH** `/topics/{topic_id}/metadata/{id}/`

**Path Parameters:**

- `topic_id`: Integer (required) - The ID of the topic
- `id`: Integer (required) - The ID of the metadata record

**Request Body (multipart/form-data or application/json):**

Only include fields to update:

```
icon: "settings" (optional - string, only if updating)
logo: [File] (optional - only if updating)
banner: [File] (optional - only if updating)
quality_standards_file: [File] (optional - can be set to null/empty to remove)
```

**Validation Rules:**

- Same as Create for any provided fields
- Only provided fields are validated
- String fields (icon) and file fields can be omitted (keeps existing values)
- To remove `quality_standards_file`, you can send an empty value or null

**Response (200 OK):** Same format as Retrieve

**Error Responses:**

- **400 Bad Request** - Validation errors (same as Create)
- **404 Not Found** - Metadata or topic does not exist

**Example Usage:**

To update only the icon:

```javascript
// Option 1: Using multipart/form-data
const formData = new FormData();
formData.append("icon", "settings");
// Leave other fields empty - they will remain unchanged

// Option 2: Using JSON (if your API supports it for PATCH)
const data = {
  icon: "settings",
};
```

---

### 6. Delete Topic Metadata

**DELETE** `/topics/{topic_id}/metadata/{id}/`

**Path Parameters:**

- `topic_id`: Integer (required) - The ID of the topic
- `id`: Integer (required) - The ID of the metadata record

**Response (405 Method Not Allowed):**

```json
{
  "detail": "Deletion of metadata is not allowed. Update fields to null/empty instead."
}
```

**Note:** Metadata deletion is not allowed by design. To remove data, use PATCH to update fields to null/empty instead.

**Workaround for Removing Metadata:**

If you need to effectively "remove" metadata, you can:

1. Update all file fields to empty values using PATCH
2. However, note that `icon`, `logo`, and `banner` are required fields in the model, so they cannot be set to null
3. Only `quality_standards_file` can be removed by setting it to null/empty

---

## Frontend Validation Implementation Guide

### Topic Metadata Creation/Update Validation Checklist

Before sending a POST/PUT/PATCH request to `/topics/{topic_id}/metadata/`:

#### Pre-Request Checks:

- [ ] **Topic Existence Check:**

  - [ ] Verify topic exists by calling `GET /topics/{topic_id}/`
  - [ ] Verify topic type is "topic" (not "section" or "folder")
  - [ ] If topic doesn't exist, show error before attempting to create metadata

- [ ] **Metadata Uniqueness Check:**
  - [ ] Before creating metadata (POST), check if topic already has metadata by calling `GET /topics/{topic_id}/metadata/`
  - [ ] If metadata exists (array is not empty), use PUT/PATCH instead of POST
  - [ ] If metadata doesn't exist, proceed with POST

#### File Validation:

- [ ] **icon validation:**

  - [ ] Icon name is provided (required for POST/PUT)
  - [ ] Icon name is a non-empty string
  - [ ] Icon name length is 100 characters or less
  - [ ] Icon name contains only lowercase letters, numbers, hyphens, and underscores
  - [ ] Icon name matches pattern: `^[a-z0-9_-]+$` (case-insensitive)
  - [ ] Icon name is a valid Lucide icon name (frontend should validate against Lucide icon library)

- [ ] **logo validation:**

  - [ ] File is provided (required for POST/PUT)
  - [ ] File extension is one of: `.png`, `.jpg`, `.jpeg`, `.svg` (case-insensitive)
  - [ ] File MIME type is one of: `image/png`, `image/jpeg`, `image/jpg`, `image/svg+xml`
  - [ ] File size is 5 MB (5,242,880 bytes) or less
  - [ ] File is a valid image file
  - [ ] For SVG files, consider additional security checks (sanitization)

- [ ] **banner validation:**

  - [ ] File is provided (required for POST/PUT)
  - [ ] File extension is one of: `.png`, `.jpg`, `.jpeg`, `.svg` (case-insensitive)
  - [ ] File MIME type is one of: `image/png`, `image/jpeg`, `image/jpg`, `image/svg+xml`
  - [ ] File size is 5 MB (5,242,880 bytes) or less
  - [ ] File is a valid image file
  - [ ] For SVG files, consider additional security checks (sanitization)

- [ ] **quality_standards_file validation:**

  - [ ] File is optional (can be omitted)
  - [ ] If provided:
    - [ ] File extension is `.pdf` (case-insensitive)
    - [ ] File MIME type is `application/pdf`
    - [ ] File size is 50 MB (52,428,800 bytes) or less
    - [ ] File is a valid PDF file (can be verified by checking PDF magic bytes: `%PDF`)

### File Size Conversion Reference

- 1 KB = 1,024 bytes
- 1 MB = 1,024 KB = 1,048,576 bytes
- 5 MB = 5,242,880 bytes
- 50 MB = 52,428,800 bytes

### MIME Type Validation

Always validate both file extension AND MIME type. Browsers may report incorrect MIME types, so consider:

1. **Primary validation**: Check file extension
2. **Secondary validation**: Check MIME type if available
3. **Tertiary validation**: For critical files, check file headers/magic bytes

**File Magic Bytes (first few bytes):**

- PNG: `89 50 4E 47 0D 0A 1A 0A` (hex) or `\x89PNG\r\n\x1a\n` (string)
- JPEG: `FF D8 FF` (hex) or `\xff\xd8\xff` (string)
- SVG: Starts with `<svg` or `<?xml` (text-based, check content)
- PDF: `%PDF-` (first 5 bytes)

### Example Frontend Validation Code

```javascript
// File validation function
function validateFile(file, options) {
  const { maxSizeMB, allowedTypes, allowedMimeTypes, fieldName } = options;
  const errors = [];

  if (!file) {
    return [`${fieldName} is required`];
  }

  // Check file size
  const maxSizeBytes = maxSizeMB * 1024 * 1024;
  if (file.size > maxSizeBytes) {
    errors.push(`File size exceeds maximum allowed size of ${maxSizeMB} MB`);
  }

  // Check file extension
  const fileExtension = file.name.split(".").pop().toUpperCase();
  if (!allowedTypes.includes(fileExtension)) {
    errors.push(`Invalid file type. Allowed types: ${allowedTypes.join(", ")}`);
  }

  // Check MIME type
  if (allowedMimeTypes && file.type) {
    const expectedMimeTypes = Array.isArray(allowedMimeTypes[fileExtension])
      ? allowedMimeTypes[fileExtension]
      : [allowedMimeTypes[fileExtension]];

    if (!expectedMimeTypes.includes(file.type)) {
      errors.push(
        `File MIME type must be one of: ${expectedMimeTypes.join(", ")}`
      );
    }
  }

  return errors;
}

// Icon name validation function
function validateIconName(iconName) {
  const errors = [];

  if (!iconName || typeof iconName !== "string" || !iconName.trim()) {
    errors.push("Icon name is required");
    return errors;
  }

  const trimmedName = iconName.trim();

  // Check length
  if (trimmedName.length > 100) {
    errors.push("Icon name must be 100 characters or less");
  }

  // Check format: only lowercase letters, numbers, hyphens, and underscores
  if (!/^[a-z0-9_-]+$/i.test(trimmedName)) {
    errors.push(
      "Icon name must contain only lowercase letters, numbers, hyphens, and underscores"
    );
  }

  // Optional: Validate against Lucide icon library
  // You can import the Lucide icons list and check if the name exists
  // import * as icons from 'lucide-react';
  // if (!icons[iconName]) {
  //   errors.push(`Icon "${iconName}" is not a valid Lucide icon`);
  // }

  return errors;
}

// Topic metadata validation function
function validateTopicMetadata(data, isUpdate = false) {
  const errors = {};

  // Icon validation (required for create, optional for partial update)
  if (!isUpdate || data.icon !== undefined) {
    if (!data.icon) {
      errors.icon = ["Icon name is required"];
    } else {
      const iconErrors = validateIconName(data.icon);
      if (iconErrors.length > 0) {
        errors.icon = iconErrors;
      }
    }
  }

  // Logo validation (required for create, optional for partial update)
  if (!isUpdate || data.logo) {
    if (!data.logo) {
      errors.logo = ["Logo is required"];
    } else {
      const logoErrors = validateFile(data.logo, {
        maxSizeMB: 5,
        allowedTypes: ["PNG", "JPEG", "JPG", "SVG"],
        allowedMimeTypes: {
          PNG: "image/png",
          JPEG: ["image/jpeg", "image/jpg"],
          JPG: ["image/jpeg", "image/jpg"],
          SVG: "image/svg+xml",
        },
        fieldName: "logo",
      });
      if (logoErrors.length > 0) {
        errors.logo = logoErrors;
      }
    }
  }

  // Banner validation (required for create, optional for partial update)
  if (!isUpdate || data.banner) {
    if (!data.banner) {
      errors.banner = ["Banner is required"];
    } else {
      const bannerErrors = validateFile(data.banner, {
        maxSizeMB: 5,
        allowedTypes: ["PNG", "JPEG", "JPG", "SVG"],
        allowedMimeTypes: {
          PNG: "image/png",
          JPEG: ["image/jpeg", "image/jpg"],
          JPG: ["image/jpeg", "image/jpg"],
          SVG: "image/svg+xml",
        },
        fieldName: "banner",
      });
      if (bannerErrors.length > 0) {
        errors.banner = bannerErrors;
      }
    }
  }

  // Quality standards file validation (always optional)
  if (data.quality_standards_file) {
    const pdfErrors = validateFile(data.quality_standards_file, {
      maxSizeMB: 50,
      allowedTypes: ["PDF"],
      allowedMimeTypes: {
        PDF: "application/pdf",
      },
      fieldName: "quality_standards_file",
    });
    if (pdfErrors.length > 0) {
      errors.quality_standards_file = pdfErrors;
    }
  }

  return errors;
}

// Example: Create metadata
async function createTopicMetadata(topicId, files) {
  // 1. Check if topic exists
  const topicResponse = await fetch(`/api/v1/content/topics/${topicId}/`);
  if (!topicResponse.ok) {
    throw new Error("Topic does not exist");
  }

  const topic = await topicResponse.json();
  if (topic.type !== "topic") {
    throw new Error("Metadata can only be created for topics");
  }

  // 2. Check if metadata already exists
  const metadataResponse = await fetch(
    `/api/v1/content/topics/${topicId}/metadata/`
  );
  const existingMetadata = await metadataResponse.json();
  if (existingMetadata.length > 0) {
    throw new Error("Metadata already exists. Use update instead.");
  }

  // 3. Validate files
  const validationErrors = validateTopicMetadata(files, false);
  if (Object.keys(validationErrors).length > 0) {
    throw new Error(JSON.stringify(validationErrors));
  }

  // 4. Create FormData
  const formData = new FormData();
  formData.append("icon", data.icon); // String, not a file
  formData.append("logo", files.logo);
  formData.append("banner", files.banner);
  if (files.quality_standards_file) {
    formData.append("quality_standards_file", files.quality_standards_file);
  }

  // 5. Send request
  const response = await fetch(`/api/v1/content/topics/${topicId}/metadata/`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(JSON.stringify(errorData));
  }

  return await response.json();
}

// Example: Update metadata (partial)
async function updateTopicMetadata(topicId, metadataId, files) {
  // 1. Validate only provided files
  const validationErrors = validateTopicMetadata(files, true);
  if (Object.keys(validationErrors).length > 0) {
    throw new Error(JSON.stringify(validationErrors));
  }

  // 2. Create FormData with only provided fields
  const formData = new FormData();
  if (data.icon !== undefined) {
    formData.append("icon", data.icon); // String, not a file
  }
  if (files.logo) {
    formData.append("logo", files.logo);
  }
  if (files.banner) {
    formData.append("banner", files.banner);
  }
  if (files.quality_standards_file !== undefined) {
    if (files.quality_standards_file === null) {
      // To remove file, send empty string
      formData.append("quality_standards_file", "");
    } else {
      formData.append("quality_standards_file", files.quality_standards_file);
    }
  }

  // 3. Send request
  const response = await fetch(
    `/api/v1/content/topics/${topicId}/metadata/${metadataId}/`,
    {
      method: "PATCH",
      body: formData,
    }
  );

  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(JSON.stringify(errorData));
  }

  return await response.json();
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

For business rule errors:

```json
{
  "node": ["Metadata already exists for this topic."]
}
```

---

## Important Notes

1. **Content-Type Header**: Always use `multipart/form-data` for POST/PUT/PATCH requests (even when only sending string fields like icon)
2. **Icon Field**: The `icon` field is now a string (Lucide icon name), not a file upload. Send it as a string in the form data
3. **File URLs**: Returned file URLs for logo, banner, and quality_standards_file are relative paths from the media root. Prepend your base media URL to construct full URLs
4. **File Validation**: The backend validates both file extension and MIME type, plus actual file content (magic bytes) for file uploads
5. **Icon Validation**: The backend validates icon names to ensure they match the expected format (lowercase letters, numbers, hyphens, underscores). Frontend should also validate against the Lucide icon library
6. **Metadata Uniqueness**: Always check if metadata exists before creating. Use `GET /topics/{topic_id}/metadata/` to check
7. **Deletion Not Allowed**: Metadata cannot be deleted. Use PATCH to update fields to null/empty
8. **Required Fields**: `icon` (string), `logo` (file), and `banner` (file) are always required and cannot be set to null
9. **Optional Field**: Only `quality_standards_file` can be omitted or set to null
10. **Topic Validation**: Metadata can only be created for topics. The system automatically validates this
11. **File Size Limits**:
    - Images (logo, banner): 5 MB each
    - PDF (quality_standards_file): 50 MB
12. **Partial Updates**: When using PATCH, only include fields you want to update. Omitted fields remain unchanged
13. **Lucide Icons**: The icon field stores the name of a Lucide icon. Frontend should use this name to render the icon from the Lucide React library (or equivalent)

---

## Integration Checklist

Use this checklist when integrating Topic Metadata endpoints:

- [ ] Understand that metadata is nested under topics (`/topics/{id}/metadata/`)
- [ ] Implement file upload handling with `multipart/form-data` for logo, banner, and quality_standards_file
- [ ] Implement icon name input (string field, not file upload) with Lucide icon picker/selector
- [ ] Add client-side file validation (size, type, MIME type) for file uploads
- [ ] Add client-side icon name validation (format, length, and optionally validate against Lucide icon library)
- [ ] Implement uniqueness check before creating metadata
- [ ] Handle the 405 error for DELETE requests gracefully
- [ ] Provide UI for updating metadata (not deleting)
- [ ] Show appropriate error messages for validation failures
- [ ] Handle file preview/display using returned URLs for logo and banner
- [ ] Render icons using Lucide icon library based on the icon name string
- [ ] Implement proper loading states for file uploads
- [ ] Add progress indicators for large file uploads (especially 50MB PDFs)
- [ ] Test with various file types and sizes
- [ ] Test edge cases (missing files, invalid types, oversized files, invalid icon names)
