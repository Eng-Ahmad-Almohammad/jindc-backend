## Citizen Profile API Documentation

This document describes the **citizen profile** endpoints for LOCAL provider users (public users).  
Use this as a reference for frontend validation and integration.

All responses are wrapped by middleware in the standard format (see `IDENTITY_API_DOCUMENTATION.md`).

---

## 1. Get Current Citizen Profile

> This is a specialization of the general `/profile/` endpoint for LOCAL provider users.  
> See also: `IDENTITY_API_DOCUMENTATION.md` → **User Profile Endpoints**.

**GET** `/api/v1/auth/profile/`

**Authentication:** Required (JWT Token)

**Headers:**

```text
Authorization: Bearer <jwt_token>
```

When the active identity in the JWT is a **LOCAL** provider account, the endpoint returns a **basic profile** using `UserSerializer`:

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "email": "citizen@example.com",
    "full_name": "Ahmed Ali",
    "phone_number": "+962791234567",
    "phone_country_code": 962,
    "phone_national_number": "791234567",
    "identity_number": "1234567890",
    "birthdate": "1990-01-01",
    "is_active": true,
    "is_researcher": false,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Field Descriptions:**

- `id`: UUID (read-only) – User's unique identifier  
- `email`: String (nullable, read-only) – User's email address  
- `full_name`: String (read-only) – User's full name  
- `phone_number`: String (nullable, read-only) – User's phone number (E.164 format, e.g. `+962791234567`)  
- `phone_country_code`: Integer (nullable, read-only) – Country calling code extracted from `phone_number` (e.g. `962` for Jordan)  
- `phone_national_number`: String (nullable, read-only) – National number part of `phone_number` without the country code (e.g. `"791234567"`)  
- `identity_number`: String (nullable, read-only) – User's identity/national ID number  
- `birthdate`: Date (read-only, `YYYY-MM-DD`) – User's date of birth  
- `is_active`: Boolean (read-only) – Whether the user account is active  
- `is_researcher`: Boolean (read-only) – Whether the user has a verified researcher capability (e.g. granted via researcher application)  
- `created_at`: ISO 8601 datetime (read-only) – Account creation timestamp  
- `updated_at`: ISO 8601 datetime (read-only) – Last update timestamp  

**Error Responses:**

- **401 Unauthorized** – Not authenticated or invalid/expired token  
  (see standard error formats in `IDENTITY_API_DOCUMENTATION.md`)

---

## 2. Update Citizen Profile (Phone Number Only)

**PATCH/PUT** `/api/v1/auth/profile/update/`

**Authentication:** Required (JWT Token)

**Audience:**  
Only available for users who have an active **LOCAL** `IdentityProviderAccount`.  
Employee / Keycloak-only users will receive **403 Forbidden**.

**Purpose:**  
Allow a citizen (LOCAL user) to update **only** their `phone_number`.  
No other fields can be changed via this endpoint.

### 2.1 Request

**Headers:**

```text
Authorization: Bearer <jwt_token>
Content-Type: application/json
```

**Request Body (JSON):**

```json
{
  "phone_number": "+962791234567"
}
```

> **Note:** Both `PATCH` and `PUT` behave the same here – they only consider `phone_number`.

### 2.2 Validation Rules

#### Required Fields

- `phone_number` (String)
  - Must be provided
  - Must be in international E.164 format (e.g. `+962791234567`)
  - Maximum length: 20 characters
  - Error codes:
    - `required`: `"This field is required."`
    - `invalid`: `"Invalid phone number format. Use international format like +123456789."`
    - `max_length`: `"Ensure this field has no more than 20 characters."`

#### Business Rules

1. **LOCAL Provider Requirement**  
   - The authenticated user must have at least one active `IdentityProviderAccount` with:
     - `provider = "LOCAL"`
     - `is_active = true`
   - If this condition is not met, the request fails with **403 Forbidden**.

2. **Immutable Fields**  
   - Only `phone_number` is updated.  
   - All other profile attributes (email, full_name, identity_number, birthdate, etc.) are **read-only** via this endpoint.

3. **Phone Number Normalization**  
   - The backend stores phone numbers in normalized E.164 format using the same validator as registration.

### 2.3 Responses

#### 2.3.1 Success (200 OK)

```json
{
  "success": true,
  "data": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "email": "citizen@example.com",
    "full_name": "Ahmed Ali",
    "phone_number": "+962791234567",
    "phone_country_code": 962,
    "phone_national_number": "791234567",
    "identity_number": "1234567890",
    "birthdate": "1990-01-01",
    "is_active": true,
    "is_researcher": false,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-02T12:34:56Z"
  }
}
```

The `data` payload is the same shape as **Get Current Citizen Profile** and reflects the updated `phone_number`.

#### 2.3.2 Forbidden (403) – Non-LOCAL User

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "permission_denied",
        "detail": "Only users with LOCAL provider accounts can update their profile."
      }
    ]
  }
}
```

#### 2.3.3 Validation Error (400) – Invalid Phone Number

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "phone_number",
        "code": "invalid",
        "detail": "Invalid phone number format. Use international format like +123456789."
      }
    ]
  }
}
```

#### 2.3.4 Unauthorized (401) – Missing or Invalid Token

Same as standard authentication errors described in `IDENTITY_API_DOCUMENTATION.md`.

---

## 3. Change Citizen Password (LOCAL Users Only)

**POST** `/api/v1/auth/profile/change-password/`

**Authentication:** Required (JWT Token)

**Audience:**  
Only available for users who have an active **LOCAL** `IdentityProviderAccount`.  
Employee / Keycloak-only users will receive **403 Forbidden**.

**Purpose:**  
Allow a citizen (LOCAL user) to change their account password by providing the current password and a new password.

> **Security Note:** Passwords can be sent RSA-encrypted with the `ENC:` prefix.  
> The backend will decrypt them using the configured RSA private key before validation.

### 3.1 Request

**Headers:**

```text
Authorization: Bearer <jwt_token>
Content-Type: application/json
```

**Request Body (JSON):**

```json
{
  "old_password": "ENC:base64_encoded_encrypted_old_password",
  "new_password": "ENC:base64_encoded_encrypted_new_password"
}
```

### 3.2 Validation Rules

#### Required Fields

- `old_password` (String)
  - Must be provided
  - Represents the **current account password**
  - Can be RSA-encrypted with the `ENC:` prefix

- `new_password` (String)
  - Must be provided
  - Minimum length: 8 characters
  - Can be RSA-encrypted with the `ENC:` prefix
  - Must satisfy Django password validators (complexity, common-password checks, etc.)
  - Must **not** be the same as the current password

#### Business Rules

1. **LOCAL Provider Requirement**  
   - The authenticated user must have at least one active `IdentityProviderAccount` with:
     - `provider = "LOCAL"`
     - `is_active = true`
   - If this condition is not met, the request fails with **403 Forbidden**.

2. **Old Password Verification**  
   - The backend decrypts `old_password` if it is prefixed with `ENC:` using the configured RSA private key.
   - The decrypted `old_password` must match the user's current password.
   - If the old password is incorrect, the request fails with **400 Bad Request**.

3. **New Password Validation & Reuse Prevention**  
   - The backend decrypts `new_password` if needed and runs Django's password validators.
   - If validation fails, the request fails with **400 Bad Request** and appropriate validation errors.
   - If `new_password` is the same as the current password, the request fails with **400 Bad Request**.

4. **Confirmation Email**  
   - On success, the backend sends a **password changed** confirmation email to the user.
   - This helps detect suspicious password changes.

### 3.3 Responses

#### 3.3.1 Success (200 OK)

```json
{
  "success": true,
  "data": {
    "message": "Password has been changed successfully."
  }
}
```

#### 3.3.2 Forbidden (403) – Non-LOCAL User

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "permission_denied",
        "detail": "Password change is only available for users with a LOCAL provider account."
      }
    ]
  }
}
```

#### 3.3.3 Validation Error (400) – Invalid Old Password or New Password

Example (invalid old password):

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "old_password",
        "code": "invalid",
        "detail": "Invalid old password."
      }
    ]
  }
}
```

Example (new password same as current):

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "new_password",
        "code": "invalid",
        "detail": "New password cannot be the same as the current password."
      }
    ]
  }
}
```

> Other password validation errors (e.g., too common, too short, too similar) follow the same standardized error format, with `attr = "new_password"`.

#### 3.3.4 Unauthorized (401) – Missing or Invalid Token

Same as standard authentication errors described in `IDENTITY_API_DOCUMENTATION.md`.

---

## 4. Delete Citizen Account (LOCAL Users Only)

**DELETE** `/api/v1/auth/profile/delete/`

**Authentication:** Required (JWT Token)

**Audience:**  
Only available for users who have an active **LOCAL** `IdentityProviderAccount`.  
Employee / Keycloak-only users will receive **403 Forbidden**.

**Purpose:**  
Allow a citizen (LOCAL user) to permanently delete their account after confirming their current password.

> **Important:** This is a **hard delete**. The user account and its related identity records are permanently removed.  
> The same email address can be used to register a new account later.

### 4.1 Request

**Headers:**

```text
Authorization: Bearer <jwt_token>
Content-Type: application/json
```

**Request Body (JSON):**

```json
{
  "password": "ENC:base64_encoded_encrypted_password"
}
```

### 4.2 Validation Rules

#### Required Fields

- `password` (String)
  - Must be provided
  - Represents the **current account password**
  - Can be sent as plain text over HTTPS in non-production environments, or
  - Can be RSA-encrypted with the `ENC:` prefix (recommended in production)

#### Business Rules

1. **LOCAL Provider Requirement**  
   - The authenticated user must have at least one active `IdentityProviderAccount` with:
     - `provider = "LOCAL"`
     - `is_active = true`
   - If this condition is not met, the request fails with **403 Forbidden**.

2. **Password Verification**  
   - The backend decrypts the password if it is prefixed with `ENC:` using the configured RSA private key.
   - The decrypted password must match the user's current password.
   - If the password is incorrect, the request fails with **400 Bad Request**.

3. **Account Deletion Behavior**  
   - On success, the user account is **permanently deleted**, along with:
     - All linked identity accounts (`IdentityProviderAccount`)
     - OTP records and password reset tokens
     - Notifications, notification preferences, and device tokens
   - Some historical/audit records in other apps may remain but will no longer reference this user.

### 4.3 Responses

#### 4.3.1 Success (200 OK)

```json
{
  "success": true,
  "data": {
    "message": "Account has been deleted successfully."
  }
}
```

> After a successful deletion, the frontend should:
>
> - Clear any stored tokens/cookies  
> - Redirect the user to a public landing page or login page  
> - Show a confirmation message that the account was deleted

#### 4.3.2 Forbidden (403) – Non-LOCAL User

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "permission_denied",
        "detail": "Only users with LOCAL provider accounts can delete their account."
      }
    ]
  }
}
```

#### 4.3.3 Validation Error (400) – Invalid Password

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "password",
        "code": "invalid",
        "detail": "Invalid password."
      }
    ]
  }
}
```

#### 4.3.4 Unauthorized (401) – Missing or Invalid Token

Same as standard authentication errors described in `IDENTITY_API_DOCUMENTATION.md`.

---

## 5. Frontend Validation Checklist (Citizen Profile)

### 5.1 Before Calling `/profile/`

- [ ] Access token is available  
- [ ] Token is not expired  
- [ ] `Authorization: Bearer <token>` header is set  
- [ ] Handle 401 responses by attempting token refresh (if applicable)  
- [ ] If refresh fails, redirect user to login

### 5.2 Before Calling `/profile/update/`

- [ ] **Authentication:**
  - [ ] Access token is available and valid
  - [ ] User is logged in as a LOCAL provider (citizen) account

- [ ] **Phone number validation:**
  - [ ] Field is present and not empty
  - [ ] Field is a string
  - [ ] Format: starts with `+` and contains country code + subscriber number (E.164)
  - [ ] Maximum length: 20 characters

- [ ] **Error handling:**
  - [ ] Handle 403 responses (non-LOCAL users): show a generic “profile update not allowed” message
  - [ ] Handle 400 responses (validation errors on `phone_number`)
  - [ ] Handle 401 responses (token missing/expired) by redirecting to login

### 5.3 Before Calling `/profile/delete/`

- [ ] **Authentication:**
  - [ ] Access token is available and valid
  - [ ] User is logged in as a LOCAL provider (citizen) account

- [ ] **Password input & confirmation:**
  - [ ] User is prompted to enter their **current password**
  - [ ] User is warned that account deletion is **permanent** and cannot be undone
  - [ ] Password is optionally RSA-encrypted on the frontend using the provided public key (`ENC:` prefix)

- [ ] **Error handling:**
  - [ ] Handle 403 responses (non-LOCAL users): show a generic “account deletion not allowed” message
  - [ ] Handle 400 responses (invalid password)
  - [ ] Handle 401 responses (token missing/expired) by redirecting to login

---

## 6. Notes

1. This profile API is designed for **citizen/LOCAL** users; employees should use the existing employee profile/permission endpoints.  
2. Only **phone number** can be updated via `/profile/update/`; other profile details are effectively read-only from the citizen side.  
3. Account deletion via `/profile/delete/` is a **hard delete**; the user must register again to use the system in the future.  
4. The same phone number validator is used across registration and profile update, ensuring consistent E.164 formatting.  
5. All responses are wrapped by middleware:
   - Success responses: `{ "success": true, "data": ... }`
   - Error responses: `{ "success": false, "error": ... }`  
6. Error payloads follow the DRF Standardized Errors format documented in `IDENTITY_API_DOCUMENTATION.md`.
