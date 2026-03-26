# Citizen Registration API Documentation

This document describes the citizen registration endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

Registration endpoints are under `/api/v1/auth/register/`. Unified OTP endpoints are under `/api/v1/auth/` (exact base path may vary based on your Django URL configuration).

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

## Registration Endpoints

### 0. Generate CAPTCHA (Text)

**POST** `/captcha/`

**Authentication:** Not required (public endpoint)

This endpoint generates a traditional text CAPTCHA for the registration form.

#### Request (no body required)

```bash
curl -X POST http://<host>/api/v1/auth/captcha/
```

#### Response (200 OK)

```json
{
  "success": true,
  "data": {
    "captcha_key": "0342ba14-c97e-4cff-9976-29f36b205e7c",
    "captcha_image": "<base64 encoded PNG>",
    "image_type": "image/png",
    "image_decode": "base64"
  }
}
```

#### Frontend usage

- Decode `captcha_image` (base64 PNG) and render it to the user.
- Send the user-typed answer back during registration as `captcha_value`.
- Send the returned `captcha_key` back during registration as `captcha_key`.

### 1. Register Citizen

**POST** `/register/`

**Authentication:** Not required (public endpoint)

Register a new citizen user account. After successful registration, an OTP code is sent to the user's email for verification. The user must verify their email before they can log in.

**Request Body (JSON):**

```json
{
  "email": "citizen@example.com",
  "password": "ENC:base64_encoded_encrypted_password",  // Can be encrypted with RSA-OAEP
  "full_name": "Ahmed Ali",
  "phone_number": "+962791234567",
  "birthdate": "1990-01-01",
  "accept_policy": true,
  "captcha_key": "<captcha-key-from-captcha-endpoint>",
  "captcha_value": "<captcha-typed-answer>",
  "identity_number": "123456789"
}
```

> **Note**: The `password` field can be sent as plaintext or RSA-encrypted with `ENC:` prefix. If RSA encryption is configured on the backend, encrypted passwords are recommended for enhanced security.

**Validation Rules:**

#### Required Fields

- `email` (String)
  - Must be provided
  - Must be a valid email format
  - Must be unique (not already registered)
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Enter a valid email address."
    - `unique`: "A user with this email already exists."

- `password` (String)
  - Must be provided
  - Minimum length: 8 characters (after decryption if encrypted)
  - Must meet Django password validation requirements (not too common, not entirely numeric, etc.)
  - **Encryption Support**: Can be RSA-encrypted with `ENC:` prefix (recommended for production)
    - Format: `ENC:base64_encoded_encrypted_data`
    - Uses RSA-OAEP padding with SHA-256 (matches backend decryption)
    - If encryption is not configured on backend, plaintext passwords are accepted
  - Error codes:
    - `required`: "This field is required."
    - `min_length`: "Ensure this field has at least 8 characters."
    - `password_too_short`: "This password is too short. It must contain at least 8 characters."
    - `password_too_common`: "This password is too common."
    - `password_entirely_numeric`: "This password is entirely numeric."

- `full_name` (String)
  - Must be provided
  - Maximum length: 255 characters
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 255 characters."

- `phone_number` (String)
  - Must be provided
  - Must be in international format (E.164 format, e.g., `+962791234567`)
  - Maximum length: 20 characters
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Invalid phone number format. Use international format like +123456789."
    - `max_length`: "Ensure this field has no more than 20 characters."

- `birthdate` (Date, format: `YYYY-MM-DD`)
  - Must be provided
  - User must be at least 18 years old
  - Cannot be in the future
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Date has wrong format. Use one of these formats instead: YYYY-MM-DD."
    - `age_restriction`: "You must be at least 18 years old to register."
    - `invalid_date`: "Birthdate cannot be in the future."

- `accept_policy` (Boolean)
  - Must be provided
  - Must be `true`
  - Error codes:
    - `required`: "This field is required."
    - `policy_not_accepted`: "You must accept the registration policy to register."

#### Required Fields (continued)

- `captcha_key` (String)
  - Must be provided
  - Generated by calling `POST /api/v1/auth/captcha/`
  - Error codes:
    - `required`: "This field is required."
    - `captcha_invalid`: "Captcha verification failed."
- `captcha_value` (String)
  - Must be provided
  - Typed letters/numbers from the CAPTCHA image
  - Error codes:
    - `required`: "This field is required."
    - `captcha_invalid`: "Captcha verification failed."

#### Optional Fields

- `identity_number` (String)
  - Maximum length: 255 characters
  - Can be null or blank
  - Error codes:
    - `max_length`: "Ensure this field has no more than 255 characters."

#### Business Rules

1. **User Creation**: A new `User` is created with `is_active=True` and `is_verified=False`
2. **Identity Provider**: A `LOCAL` `IdentityProviderAccount` is created with `allows_citizen_context=True` and `allows_employee_context=False`
3. **OTP Generation**: An OTP code is automatically generated and sent to the user's email
4. **Email Verification Required**: User cannot log in until they verify their email using the OTP code
5. **Policy Acceptance**: The `accept_policy` field is stored as `True` in the user record

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "message": "Registration successful. Please verify your email using the OTP code sent to you.",
    "requires_verification": true
  }
}
```

**Error Responses:**

- **400 Bad Request** - Validation errors:

  ```json
  {
    "success": false,
    "error": {
      "type": "validation_error",
      "errors": [
        {
          "attr": "email",
          "code": "unique",
          "detail": "A user with this email already exists.",
          "type": "validation_error"
        },
        {
          "attr": "birthdate",
          "code": "age_restriction",
          "detail": "You must be at least 18 years old to register.",
          "type": "validation_error"
        }
      ]
    }
  }
  ```

- **400 Bad Request** - Missing required fields:

  ```json
  {
    "success": false,
    "error": {
      "type": "validation_error",
      "errors": [
        {
          "attr": "email",
          "code": "required",
          "detail": "This field is required.",
          "type": "validation_error"
        },
        {
          "attr": "password",
          "code": "required",
          "detail": "This field is required.",
          "type": "validation_error"
        }
      ]
    }
  }
  ```

- **400 Bad Request** - Invalid captcha:

  ```json
  {
    "success": false,
    "error": {
      "type": "validation_error",
      "errors": [
        {
          "attr": "captcha_value",
          "code": "captcha_invalid",
          "detail": "Captcha verification failed.",
          "type": "validation_error"
        }
      ]
    }
  }
  ```

**Notes:**

- After successful registration, check the user's email for the OTP code
- The OTP code expires after the time specified in `OTP_EXPIRES_IN_MINUTES` setting (default: 10 minutes)
- User must verify their email before attempting to log in
- Tokens are NOT returned from registration - user must log in after verification

---

### 2. Verify OTP (Unified Endpoint)

**POST** `/verify-otp/`

**Authentication:** Not required (public endpoint)

Verify OTP code for registration, login, or password reset. This is a unified endpoint that handles all OTP verification purposes.

**Request Body (JSON):**

```json
{
  "email": "citizen@example.com",
  "code": "ENC:base64_encoded_encrypted_otp",  // Can be encrypted with RSA-OAEP
  "purpose": "REGISTRATION"  // REGISTRATION, LOGIN, or PASSWORD_RESET
}
```

> **Note**: The `code` field can be sent as plaintext or RSA-encrypted with `ENC:` prefix. If RSA encryption is configured on the backend, encrypted OTP codes are recommended for enhanced security.

**Validation Rules:**

#### Required Fields

- `email` (String)
  - Must be provided
  - Must be a valid email format
  - Must belong to an existing, active user (verification status depends on purpose)
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Enter a valid email address."

- `code` (String)
  - Must be provided
  - Maximum length: 500 characters (to accommodate encrypted data)
  - After decryption (if encrypted), must be maximum 10 characters
  - Must match the OTP code sent to the user's email
  - **Encryption Support**: Can be RSA-encrypted with `ENC:` prefix (recommended for production)
    - Format: `ENC:base64_encoded_encrypted_data`
    - Uses RSA-OAEP padding with SHA-256 (matches backend decryption)
    - If encryption is not configured on backend, plaintext OTP codes are accepted
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 500 characters."
    - `invalid`: "Invalid OTP code format." (if decrypted value exceeds 10 characters)

- `purpose` (String)
  - Must be provided
  - Must be one of: `REGISTRATION`, `LOGIN`, or `PASSWORD_RESET`
  - Determines which OTP verification flow to use
  - Error codes:
    - `required`: "This field is required."
    - `invalid_choice`: "Invalid choice. Must be one of: REGISTRATION, LOGIN, PASSWORD_RESET."

#### Business Rules

**For REGISTRATION purpose:**

1. **User Status**: User must exist, be active (`is_active=True`), and unverified (`is_verified=False`)
2. **OTP Validation**: The code must match an unverified, non-expired OTP with `REGISTRATION` purpose for the user
3. **Attempt Limiting**: OTP has a maximum number of verification attempts (default: 5)
4. **Account Activation**: Upon successful verification, `is_verified` is set to `True`
5. **No Tokens**: Tokens are NOT returned - user must log in separately after verification

**For LOGIN purpose:**

1. **User Status**: User must exist, be active (`is_active=True`), verified (`is_verified=True`), and have a LOCAL identity provider account
2. **OTP Validation**: The code must match an unverified, non-expired OTP with `LOGIN` purpose for the user
3. **Attempt Limiting**: OTP has a maximum number of verification attempts (default: 5)
4. **Token Generation**: Upon successful verification, JWT access and refresh tokens are returned
5. **Identity Requirement**: User must have an active LOCAL `IdentityProviderAccount` to use email/password login

**For PASSWORD_RESET purpose:**

1. **User Status**: User must exist, be active (`is_active=True`), and verified (`is_verified=True`)
2. **Provider Requirement**: User must have an active `LOCAL` `IdentityProviderAccount` (email/password login only)
3. **OTP Validation**: The code must match an unverified, non-expired OTP with `PASSWORD_RESET` purpose for the user
4. **Attempt Limiting**: OTP has a maximum number of verification attempts (default: 5)
5. **Reset Token Generation**: Upon successful verification, a single-use, time-limited password reset token is generated and returned

**Response (200 OK) - Successful Registration Verification:**

```json
{
  "success": true,
  "message": "Account verified and activated successfully.",
  "user": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "email": "citizen@example.com",
    "full_name": "Ahmed Ali",
    "is_active": true,
    "is_verified": true
  }
}
```

**Response (200 OK) - Successful Login Verification:**

```json
{
  "access": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

**Response (400 Bad Request) - Invalid Code:**

```json
{
  "detail": "Invalid or expired verification code."
}
```

**Error Responses:**

- **404 Not Found** - User not found (varies by purpose):
  - For REGISTRATION: User not found or already verified
  - For LOGIN: User not found or not verified

  ```json
  {
    "error": "User not found or already verified."
  }
  ```

  or

  ```json
  {
    "detail": "User not found or not verified."
  }
  ```

- **400 Bad Request** - Invalid OTP code or validation errors:

  ```json
  {
    "detail": "Invalid or expired verification code."
  }
  ```

  or

  ```json
  {
    "error": {
      "type": "validation_error",
      "errors": [
        {
          "attr": "email",
          "code": "required",
          "detail": "This field is required.",
          "type": "validation_error"
        },
        {
          "attr": "code",
          "code": "required",
          "detail": "This field is required.",
          "type": "validation_error"
        },
        {
          "attr": "purpose",
          "code": "required",
          "detail": "This field is required.",
          "type": "validation_error"
        }
      ]
    }
  }
  ```

- **400 Bad Request** - Login not available (for LOGIN purpose):

  ```json
  {
    "detail": "Email/password login is not available for this account."
  }
  ```

- **501 Not Implemented** - PASSWORD_RESET purpose:

  ```json
  {
    "detail": "OTP verification for PASSWORD_RESET is not yet implemented."
  }
  ```

**Notes:**

- OTP codes expire after the time specified in `OTP_EXPIRES_IN_MINUTES` setting (default: 10 minutes)
- Each OTP has a maximum number of verification attempts (default: 5 attempts)
- Once an OTP is verified, it cannot be used again
- **For REGISTRATION**: After successful verification, user must log in separately to receive JWT tokens
- **For LOGIN**: Upon successful verification, JWT tokens are returned immediately
- If verification fails, user can request a new OTP using the unified `/resend-otp/` endpoint with the appropriate `purpose`
- This endpoint replaces the old `/register/verify/` and `/login/verify/` endpoints

---

### 3. Resend OTP (Unified Endpoint)

**POST** `/resend-otp/`

**Authentication:** Not required (public endpoint)

Resend OTP code for registration, login, or password reset. This is a unified endpoint that handles all OTP resend purposes.

**Request Body (JSON):**

```json
{
  "email": "user@example.com",
  "purpose": "REGISTRATION"  // REGISTRATION, LOGIN, or PASSWORD_RESET
}
```

**Validation Rules:**

#### Required Fields

- `email` (String)
  - Must be provided
  - Must be a valid email format
  - Must belong to an existing, active user (verification status depends on purpose)
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Enter a valid email address."

- `purpose` (String)
  - Must be provided
  - Must be one of: `REGISTRATION`, `LOGIN`, or `PASSWORD_RESET`
  - Determines which OTP resend flow to use
  - Error codes:
    - `required`: "This field is required."
    - `invalid_choice`: "Invalid choice. Must be one of: REGISTRATION, LOGIN, PASSWORD_RESET."

#### Business Rules

**For REGISTRATION purpose:**

1. **User Status**: User must exist, be active (`is_active=True`), and unverified (`is_verified=False`)
2. **Valid OTP Check**: If a valid (unexpired, unverified, not exceeded attempts) OTP already exists, a new one will NOT be sent
3. **New OTP Generation**: Only sends a new OTP if no valid OTP exists
4. **OTP Expiration**: New OTP expires after the time specified in `OTP_EXPIRES_IN_MINUTES` setting (default: 10 minutes)

**For LOGIN purpose:**

1. **User Status**: User must exist, be active (`is_active=True`), verified (`is_verified=True`), and have a LOCAL identity provider account
2. **Valid OTP Check**: If a valid (unexpired, unverified, not exceeded attempts) OTP already exists, a new one will NOT be sent
3. **New OTP Generation**: Only sends a new OTP if no valid OTP exists
4. **OTP Expiration**: New OTP expires after the time specified in `OTP_EXPIRES_IN_MINUTES` setting (default: 10 minutes)
5. **Identity Requirement**: User must have an active LOCAL `IdentityProviderAccount` to use email/password login

**For PASSWORD_RESET purpose:**

1. **User Status**: User must exist, be active (`is_active=True`), verified (`is_verified=True`), and have a LOCAL identity provider account
2. **Valid OTP Check**: If a valid (unexpired, unverified, not exceeded attempts) OTP already exists, a new one will NOT be sent
3. **New OTP Generation**: Only sends a new OTP if no valid OTP exists
4. **OTP Expiration**: New OTP expires after the time specified in `OTP_EXPIRES_IN_MINUTES` setting (default: 10 minutes)
5. **Email Existence Privacy**: If the email is not registered or not eligible for password reset, the endpoint still returns `200` with a generic success message (does not leak whether email exists)

**Response (200 OK) - OTP Sent Successfully:**

```json
{
  "success": true,
  "message": "OTP sent successfully to your email."
}
```

**Response (400 Bad Request) - Valid OTP Already Exists:**

```json
{
  "success": false,
  "message": "A valid OTP code has already been sent. Please check your email or wait for it to expire before requesting a new one."
}
```

**Response (400 Bad Request) - Failed to Send:**

```json
{
  "success": false,
  "message": "Failed to send OTP. Please try again later."
}
```

**Error Responses:**

- **404 Not Found** - User not found (varies by purpose):
  - For REGISTRATION: User not found or already verified
  - For LOGIN: User not found or not verified

  ```json
  {
    "error": "User not found or already verified."
  }
  ```

  or

  ```json
  {
    "error": "User not found or not verified."
  }
  ```

- **400 Bad Request** - Login not available (for LOGIN purpose):

  ```json
  {
    "error": "Email/password login is not available for this account."
  }
  ```

- **400 Bad Request** - Validation errors:

  ```json
  {
    "error": {
      "type": "validation_error",
      "errors": [
        {
          "attr": "email",
          "code": "required",
          "detail": "This field is required.",
          "type": "validation_error"
        },
        {
          "attr": "purpose",
          "code": "required",
          "detail": "This field is required.",
          "type": "validation_error"
        }
      ]
    }
  }
  ```

**Notes:**

- This endpoint prevents sending multiple OTPs if a valid one already exists
- User should check their email for the OTP code
- If a valid OTP exists, wait for it to expire before requesting a new one
- OTP codes are sent via email only
- The OTP expiration time is configurable via `OTP_EXPIRES_IN_MINUTES` environment variable (default: 10 minutes)
- This unified endpoint replaces separate resend endpoints for different purposes

---

## Login Endpoints (Citizen Email + Password + OTP)

Citizen login uses a **two-step** flow:

1. **Step 1**: Email + password to request a login OTP  
2. **Step 2**: Submit OTP via `/verify-otp/` with `purpose: "LOGIN"`

These endpoints live under `/api/v1/auth/`.

### 4. Login – Step 1: Request Login OTP

**POST** `/login/`

**Authentication:** Not required (public endpoint)

This endpoint validates the citizen's email and password, enforces a temporary lockout on repeated failures, and sends a login OTP code to the user's email. It does **not** return JWT tokens directly; tokens are issued only after OTP verification.

**Request Body (JSON):**

```json
{
  "email": "citizen@example.com",
  "password": "ENC:base64_encoded_encrypted_password"  // Can be encrypted with RSA-OAEP
}
```

> **Note**: The `password` field can be sent as plaintext or RSA-encrypted with `ENC:` prefix. If RSA encryption is configured on the backend, encrypted passwords are recommended for enhanced security.

**Validation Rules:**

#### Required Fields

- `email` (String)  
  - Must be provided  
  - Must be a valid email format  
  - Must belong to an existing, active, verified user  

- `password` (String)  
  - Must be provided  
  - Must match the stored password for the user
  - **Encryption Support**: Can be RSA-encrypted with `ENC:` prefix (recommended for production)
    - Format: `ENC:base64_encoded_encrypted_data`
    - Uses RSA-OAEP padding with SHA-256 (matches backend decryption)
    - If encryption is not configured on backend, plaintext passwords are accepted  

#### Business Rules

1. **User Status**:  
   - User must exist, be active (`is_active=True`), and verified (`is_verified=True`)  
   - User must have an active `LOCAL` `IdentityProviderAccount` (email/password login only)

2. **Lockout Behavior** (brute-force protection):  
   - After **N** failed attempts (configured via `LOGIN_MAX_FAILED_ATTEMPTS`, default: 5), the user is blocked for **T** seconds (configured via `LOGIN_LOCKOUT_SECONDS`, default: 900s / 15 minutes)  
   - While locked, all login attempts return **429 Too Many Requests** with `retry_after_seconds`  
   - A successful login (correct email + password) resets the failure counter and lockout

3. **OTP Generation**:  
   - On successful authentication, an OTP with `LOGIN` purpose is generated and sent to the user's email  
   - User must then call `/verify-otp/` with `purpose: "LOGIN"` to obtain JWT tokens

**Response (200 OK) – OTP Required:**

```json
{
  "success": true,
  "data": {
    "message": "Authentication successful. Please check your email for the verification code.",
    "requires_otp": true,
    "email": "citizen@example.com"
  }
}
```

**Response (401 Unauthorized) – Invalid Credentials:**

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "invalid_credentials",
        "detail": "Invalid email or password."
      }
    ]
  }
}
```

**Response (429 Too Many Requests) – Temporarily Blocked:**

```json
{
  "success": false,
  "error": {
    "type": "client_error",
    "errors": [
      {
        "attr": null,
        "code": "login_temporarily_blocked",
        "detail": "Too many failed login attempts. Please try again later."
      }
    ]
  },
  "retry_after_seconds": 900
}
```

> **Note:** The actual `retry_after_seconds` value comes from the `LOGIN_LOCKOUT_SECONDS` setting.

### 5. Login – Step 2: Verify Login OTP

**POST** `/verify-otp/` with `purpose: "LOGIN"`

- See [**2. Verify OTP (Unified Endpoint)**](#2-verify-otp-unified-endpoint)  
- For login, use:

```json
{
  "email": "citizen@example.com",
  "code": "123456",
  "purpose": "LOGIN"
}
```

On success, the endpoint returns JWT `access` and `refresh` tokens.

### 6. Login – Resend Login OTP

**POST** `/resend-otp/` with `purpose: "LOGIN"`

- See [**3. Resend OTP (Unified Endpoint)**](#3-resend-otp-unified-endpoint)  
- For login, use:

```json
{
  "email": "citizen@example.com",
  "purpose": "LOGIN"
}
```

---

### 7. Forgot Password – Step 1: Request Password Reset OTP

**POST** `/resend-otp/` with `purpose: "PASSWORD_RESET"`

**Authentication:** Not required (public endpoint)

This endpoint initiates the forgot password flow. It sends a password reset OTP to the user's email **only if**:

- The user exists and is active (`is_active=True`)
- The user is verified (`is_verified=True`)
- The user has an active `LOCAL` `IdentityProviderAccount` (email/password login)

If the email is **not registered** or the user is **not eligible**, the endpoint still returns `200` with a generic success message and does **not** send an OTP (to avoid leaking user existence).

**Request Body (JSON):**

```json
{
  "email": "citizen@example.com",
  "purpose": "PASSWORD_RESET"
}
```

**Response (200 OK) – Generic Success (email may or may not exist):**

```json
{
  "success": true,
  "message": "OTP sent successfully to your email."
}
```

> **Note:** Frontend should always show a generic message like "If this email is registered, you will receive a password reset code" and should not attempt to infer whether the email exists.

---

### 8. Forgot Password – Step 2: Verify Password Reset OTP

**POST** `/verify-otp/` with `purpose: "PASSWORD_RESET"`

**Authentication:** Not required (public endpoint)

This step verifies the password reset OTP and, on success, returns a **password reset token** that will be used in the next step to set a new password.

**Request Body (JSON):**

```json
{
  "email": "citizen@example.com",
  "code": "ENC:base64_encoded_encrypted_otp",
  "purpose": "PASSWORD_RESET"
}
```

> **Note:** The `code` field can be sent as plaintext or RSA-encrypted with `ENC:` prefix. If RSA encryption is configured on the backend, encrypted OTP codes are recommended for enhanced security.

**Response (200 OK) – OTP Verified, Reset Token Issued:**

```json
{
  "success": true,
  "message": "Password reset OTP verified successfully.",
  "reset_token": "<reset-token>"
}
```

**Response (400 Bad Request) – Invalid or Expired OTP:**

```json
{
  "detail": "Invalid or expired verification code."
}
```

---

### 9. Forgot Password – Step 3: Reset Password

**POST** `/reset-password/`

**Authentication:** Not required (public endpoint)

This endpoint completes the forgot password flow by setting a new password using the reset token.

**Request Body (JSON):**

```json
{
  "token": "<reset-token-from-previous-step>",
  "new_password": "ENC:base64_encoded_encrypted_password"
}
```

> **Note:** The `new_password` field can be sent as plaintext or RSA-encrypted with `ENC:` prefix. If RSA encryption is configured on the backend, encrypted passwords are recommended for enhanced security.

**Validation Rules:**

#### Required Fields

- `token` (String)  
  - Must be provided  
  - Must be a valid, non-expired, unused password reset token  

- `new_password` (String)  
  - Must be provided  
  - Minimum length: 8 characters (after decryption if encrypted)  
  - Must meet Django password validation requirements (not too common, not entirely numeric, etc.)  
  - Must **not be the same** as the user's current password  

**Business Rules:**

1. **Token Validation:**
   - Token must be valid, not expired, and not used  
   - Token is linked to a specific user; it cannot be used to reset another user's password  

2. **User Status:**
   - User must still be active (`is_active=True`)  

3. **Password Reuse Prevention:**
   - New password must not match the current password  

4. **One Active Token per User:**
   - When a new password reset token is generated, any previous unused, unexpired tokens for that user are invalidated

**Response (200 OK) – Successful Password Reset:**

```json
{
  "success": true,
  "message": "Password has been reset successfully."
}
```

**Response (400 Bad Request) – Invalid or Expired Token:**

```json
{
  "detail": "Invalid or expired password reset token."
}
```

**Response (400 Bad Request) – New Password Same as Old:**

```json
{
  "detail": "New password cannot be the same as the current password."
}
```

---

## Frontend Validation Implementation Guide

### Registration Validation Checklist

Before sending a POST request to `/register/`:

- [ ] **Email validation:**
  - [ ] Field is present and not empty
  - [ ] Field is a valid email format (contains `@` and valid domain)
  - [ ] Field is a string
  - [ ] Email is not already registered (check uniqueness)

- [ ] **Password validation:**
  - [ ] Field is present and not empty
  - [ ] Field is a string
  - [ ] Minimum length: 8 characters
  - [ ] Password is not too common
  - [ ] Password is not entirely numeric

- [ ] **Full name validation:**
  - [ ] Field is present and not empty
  - [ ] Field is a string
  - [ ] Maximum length: 255 characters

- [ ] **Phone number validation:**
  - [ ] Field is present and not empty
  - [ ] Field is a string
  - [ ] Format: International format starting with `+` (e.g., `+962791234567`)
  - [ ] Maximum length: 20 characters

- [ ] **Birthdate validation:**
  - [ ] Field is present and not empty
  - [ ] Format: `YYYY-MM-DD`
  - [ ] User is at least 18 years old
  - [ ] Date is not in the future

- [ ] **Policy acceptance validation:**
  - [ ] Field is present
  - [ ] Value is `true`

- [ ] **Captcha validation:**
  - [ ] Field is present and not empty
  - [ ] `captcha_key` is obtained by calling `POST /api/v1/auth/captcha/`
  - [ ] `captcha_key` is included in request
  - [ ] `captcha_value` contains the typed letters/numbers from the CAPTCHA image
  - [ ] Captcha is valid (verified by backend)

- [ ] **Identity number validation (optional):**
  - [ ] If provided, maximum length: 255 characters

### OTP Verification Validation Checklist

Before sending a POST request to `/verify-otp/`:

- [ ] **Email validation:**
  - [ ] Field is present and not empty
  - [ ] Field is a valid email format
  - [ ] Email matches the one used during registration/login

- [ ] **OTP code validation:**
  - [ ] Field is present and not empty
  - [ ] Field is a string
  - [ ] Maximum length: 500 characters (if encrypted) or 10 characters (if plaintext)
  - [ ] Code is numeric (6 digits typically) after decryption
  - [ ] If using RSA encryption, ensure code is properly encrypted with `ENC:` prefix

- [ ] **Purpose validation:**
  - [ ] Field is present and not empty
  - [ ] Value is one of: `REGISTRATION`, `LOGIN`, or `PASSWORD_RESET`
  - [ ] Purpose matches the OTP that was sent (e.g., use `REGISTRATION` for registration OTP, `LOGIN` for login OTP)

- [ ] **Error handling:**
  - [ ] Handle 404 errors (user not found or wrong verification status)
  - [ ] Handle invalid/expired OTP codes
  - [ ] Handle 400 errors for login not available (user doesn't have LOCAL provider)
  - [ ] Display appropriate error messages to user
  - [ ] Provide option to resend OTP if code is invalid (use unified `/resend-otp/` endpoint with matching `purpose`)

- [ ] **Response handling:**
  - [ ] For REGISTRATION purpose: Handle user info response (no tokens)
  - [ ] For LOGIN purpose: Handle JWT tokens response (access and refresh tokens)
  - [ ] Store tokens securely if LOGIN purpose succeeds

---

## Common Error Response Format

All validation errors follow the DRF Standardized Errors format wrapped by middleware:

```json
{
  "success": false,
  "error": {
    "type": "validation_error" | "client_error" | "server_error",
    "errors": [
      {
        "attr": "field_name",
        "code": "error_code",
        "detail": "Error message",
        "type": "validation_error"
      }
    ]
  }
}
```

### Common Error Codes

#### Registration Errors

- `required`: "This field is required."
- `invalid`: "Invalid value."
- `unique`: "A user with this email already exists."
- `age_restriction`: "You must be at least 18 years old to register."
- `invalid_date`: "Birthdate cannot be in the future."
- `policy_not_accepted`: "You must accept the registration policy to register."
- `captcha_invalid`: "Captcha verification failed."

#### OTP Verification Errors

- `not_found`: "User not found or already verified." (for REGISTRATION) or "User not found or not verified." (for LOGIN)
- `invalid`: "Invalid or expired verification code."
- `required`: "This field is required." (for email, code, or purpose)
- `invalid_choice`: "Invalid choice. Must be one of: REGISTRATION, LOGIN, PASSWORD_RESET." (for purpose field)

---

## Security Considerations

1. **Password Security:**
   - Passwords are hashed using Django's password hashing
   - Never send passwords in GET requests or URLs
   - Implement password strength requirements on frontend
   - Minimum 8 characters required
   - **RSA Encryption**: Passwords can be encrypted using RSA-OAEP before transmission (recommended for production)
     - Frontend encrypts with public key, backend decrypts with private key
     - Adds an extra layer of security beyond HTTPS
     - See [RSA Encryption Setup Guide](../../identity/utils/RSA_SETUP.md) for implementation details

2. **OTP Security:**
   - OTP codes are hashed before storage
   - OTP codes expire after a configurable time (default: 10 minutes)
   - Maximum verification attempts per OTP (default: 5 attempts)
   - Only one valid OTP can exist at a time per user
   - **RSA Encryption**: OTP codes can be encrypted using RSA-OAEP before transmission (recommended for production)
     - Frontend encrypts with public key, backend decrypts with private key
     - Prevents OTP interception even if HTTPS is compromised

3. **Email Verification:**
   - Users cannot log in until email is verified
   - Verification is required for security and account activation
   - OTP codes are sent via email only

4. **Captcha Protection:**
   - A traditional text CAPTCHA is used to prevent automated registrations
   - `captcha_key` + typed `captcha_value` must be verified before registration
   - Captcha verification happens server-side

5. **Rate Limiting:**
   - Unified resend OTP endpoint prevents multiple OTPs if a valid one exists
   - OTP attempts are limited to prevent brute force attacks

6. **RSA Encryption (Field-Level):**
   - **Supported Fields**: `password` (registration/login), `code` (OTP verification)
   - **Encryption Format**: `ENC:base64_encoded_encrypted_data`
   - **Algorithm**: RSA-OAEP with SHA-256
   - **Key Management**:
     - Backend uses private key (configured via `RSA_PRIVATE_KEY_PATH`)
     - Frontend uses public key (distributed securely)
     - Private key must never be exposed or committed to version control
   - **Backward Compatibility**: If encryption is not configured, plaintext is accepted
   - **Implementation**: See [RSA Encryption Setup Guide](../../identity/utils/RSA_SETUP.md) for setup instructions

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. User IDs are UUIDs (not integers)
3. Email addresses are case-sensitive for authentication
4. Phone numbers must be in E.164 international format
5. Birthdate must be in `YYYY-MM-DD` format
6. OTP codes are numeric (typically 6 digits)
7. OTP expiration time is configurable via `OTP_EXPIRES_IN_MINUTES` environment variable
8. Tokens are NOT returned from registration or verification endpoints - user must log in separately
9. All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`
10. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error
11. **RSA Encryption**: Sensitive fields (`password`, `code`) support RSA-OAEP encryption with `ENC:` prefix
    - Encryption is optional but recommended for production
    - Backend automatically detects and decrypts encrypted fields
    - If encryption is not configured, plaintext is accepted (backward compatible)
    - See [RSA Encryption Setup Guide](../../identity/utils/RSA_SETUP.md) for implementation details

---

## Registration Flow

1. **User Registration:**
   - User submits registration form with all required fields
   - Backend creates user account with `is_verified=False`
   - OTP code is generated and sent to user's email
   - User receives success message indicating verification is required

2. **Email Verification (Registration):**
   - User checks email for OTP code
   - User submits OTP code via unified `/verify-otp/` endpoint with `purpose: "REGISTRATION"`
   - Backend verifies code and sets `is_verified=True`
   - User receives success message with user info (no tokens)

3. **Login (Two-Step Process):**
   - **Step 1**: User submits email and password to `/login/`
   - Backend validates credentials and sends OTP code to user's email
   - User receives response indicating OTP is required
   - **Step 2**: User submits OTP code via unified `/verify-otp/` endpoint with `purpose: "LOGIN"`
   - Backend verifies OTP and returns JWT tokens (access and refresh)
   - User can now access protected endpoints

4. **Resend OTP (if needed):**
   - If OTP expires or user didn't receive it
   - User can request a new OTP using the unified `/resend-otp/` endpoint with appropriate `purpose` (`REGISTRATION` or `LOGIN`)
   - New OTP is only sent if no valid OTP exists
   - User verifies with new OTP code using `/verify-otp/` endpoint
