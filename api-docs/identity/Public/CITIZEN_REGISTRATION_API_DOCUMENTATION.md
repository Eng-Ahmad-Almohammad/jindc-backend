# Citizen Registration API Documentation

This document describes the citizen registration endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/auth/register/` (exact base path may vary based on your Django URL configuration).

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

### 1. Register Citizen

**POST** `/register/`

**Authentication:** Not required (public endpoint)

Register a new citizen user account. After successful registration, an OTP code is sent to the user's email for verification. The user must verify their email before they can log in.

**Request Body (JSON):**

```json
{
  "email": "citizen@example.com",
  "password": "securepassword123",
  "full_name": "Ahmed Ali",
  "phone_number": "+962791234567",
  "birthdate": "1990-01-01",
  "accept_policy": true,
  "captcha_token": "P0_eyJ0eXAiOiJKV1QiLCJhbGc...",
  "identity_number": "123456789"
}
```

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
  - Minimum length: 8 characters
  - Must meet Django password validation requirements (not too common, not entirely numeric, etc.)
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

- `captcha_token` (String)
  - Must be provided
  - hCaptcha verification token from frontend
  - Must be valid and verified against hCaptcha service
  - Error codes:
    - `required`: "This field is required."
    - `captcha_invalid`: "Captcha verification failed."
    - `captcha_unavailable`: "Captcha verification is unavailable."
    - `captcha_unreachable`: "Captcha verification failed."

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
          "attr": "captcha_token",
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

### 2. Verify Registration OTP

**POST** `/register/verify/`

**Authentication:** Not required (public endpoint)

Verify the OTP code sent to the user's email during registration. Once verified, the user's account is activated and they can log in.

**Request Body (JSON):**

```json
{
  "email": "citizen@example.com",
  "code": "123456"
}
```

**Validation Rules:**

#### Required Fields

- `email` (String)
  - Must be provided
  - Must be a valid email format
  - Must belong to an existing, active, unverified user
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Enter a valid email address."

- `code` (String)
  - Must be provided
  - Maximum length: 10 characters
  - Must match the OTP code sent to the user's email
  - Error codes:
    - `required`: "This field is required."
    - `max_length`: "Ensure this field has no more than 10 characters."

#### Business Rules

1. **User Status**: User must exist, be active (`is_active=True`), and unverified (`is_verified=False`)
2. **OTP Validation**: The code must match an unverified, non-expired OTP for the user
3. **Attempt Limiting**: OTP has a maximum number of verification attempts (default: 5)
4. **Account Activation**: Upon successful verification, `is_verified` is set to `True`
5. **No Tokens**: Tokens are NOT returned - user must log in separately after verification

**Response (200 OK) - Successful Verification:**

```json
{
  "success": true,
  "data": {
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
}
```

**Response (200 OK) - Invalid Code (but request was valid):**

```json
{
  "success": true,
  "data": {
    "success": false,
    "message": "Invalid or expired verification code."
  }
}
```

**Error Responses:**

- **404 Not Found** - User not found or already verified:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": null,
          "code": "not_found",
          "detail": "User not found or already verified.",
          "type": "client_error"
        }
      ]
    }
  }
  ```

- **400 Bad Request** - Validation errors:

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
          "attr": "code",
          "code": "required",
          "detail": "This field is required.",
          "type": "validation_error"
        }
      ]
    }
  }
  ```

**Notes:**

- OTP codes expire after the time specified in `OTP_EXPIRES_IN_MINUTES` setting (default: 10 minutes)
- Each OTP has a maximum number of verification attempts (default: 5 attempts)
- Once an OTP is verified, it cannot be used again
- After successful verification, user must log in to receive JWT tokens
- If verification fails, user can request a new OTP using the resend endpoint

---

### 3. Resend Registration OTP

**POST** `/register/resend-otp/`

**Authentication:** Not required (public endpoint)

Resend a new OTP code to the user's email. This endpoint will only send a new OTP if there is no valid (unexpired, unverified) OTP already sent.

**Request Body (JSON):**

```json
{
  "email": "citizen@example.com"
}
```

**Validation Rules:**

#### Required Fields

- `email` (String)
  - Must be provided
  - Must be a valid email format
  - Must belong to an existing, active, unverified user
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Enter a valid email address."

#### Business Rules

1. **User Status**: User must exist, be active (`is_active=True`), and unverified (`is_verified=False`)
2. **Valid OTP Check**: If a valid (unexpired, unverified, not exceeded attempts) OTP already exists, a new one will NOT be sent
3. **New OTP Generation**: Only sends a new OTP if no valid OTP exists
4. **OTP Expiration**: New OTP expires after the time specified in `OTP_EXPIRES_IN_MINUTES` setting (default: 10 minutes)

**Response (200 OK) - OTP Sent Successfully:**

```json
{
  "success": true,
  "data": {
    "success": true,
    "message": "OTP sent successfully to your email."
  }
}
```

**Response (200 OK) - Valid OTP Already Exists:**

```json
{
  "success": true,
  "data": {
    "success": false,
    "message": "A valid OTP code has already been sent. Please check your email or wait for it to expire before requesting a new one."
  }
}
```

**Response (200 OK) - Failed to Send:**

```json
{
  "success": true,
  "data": {
    "success": false,
    "message": "Failed to send OTP. Please try again later."
  }
}
```

**Error Responses:**

- **404 Not Found** - User not found or already verified:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": null,
          "code": "not_found",
          "detail": "User not found or already verified.",
          "type": "client_error"
        }
      ]
    }
  }
  ```

- **400 Bad Request** - Validation errors:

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
  - [ ] Captcha token is obtained from hCaptcha widget
  - [ ] Token is included in request
  - [ ] Token is valid (verified by backend)

- [ ] **Identity number validation (optional):**
  - [ ] If provided, maximum length: 255 characters

### OTP Verification Validation Checklist

Before sending a POST request to `/register/verify/`:

- [ ] **Email validation:**
  - [ ] Field is present and not empty
  - [ ] Field is a valid email format
  - [ ] Email matches the one used during registration

- [ ] **OTP code validation:**
  - [ ] Field is present and not empty
  - [ ] Field is a string
  - [ ] Maximum length: 10 characters
  - [ ] Code is numeric (6 digits typically)

- [ ] **Error handling:**
  - [ ] Handle 404 errors (user not found or already verified)
  - [ ] Handle invalid/expired OTP codes
  - [ ] Display appropriate error messages to user
  - [ ] Provide option to resend OTP if code is invalid

### Resend OTP Validation Checklist

Before sending a POST request to `/register/resend-otp/`:

- [ ] **Email validation:**
  - [ ] Field is present and not empty
  - [ ] Field is a valid email format
  - [ ] Email matches the one used during registration

- [ ] **Error handling:**
  - [ ] Handle 404 errors (user not found or already verified)
  - [ ] Handle case where valid OTP already exists
  - [ ] Display appropriate messages to user
  - [ ] Inform user to check email or wait for expiration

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
- `captcha_unavailable`: "Captcha verification is unavailable."
- `captcha_unreachable`: "Captcha verification failed."

#### OTP Verification Errors

- `not_found`: "User not found or already verified."
- `invalid`: "Invalid or expired verification code."

---

## Security Considerations

1. **Password Security:**
   - Passwords are hashed using Django's password hashing
   - Never send passwords in GET requests or URLs
   - Implement password strength requirements on frontend
   - Minimum 8 characters required

2. **OTP Security:**
   - OTP codes are hashed before storage
   - OTP codes expire after a configurable time (default: 10 minutes)
   - Maximum verification attempts per OTP (default: 5 attempts)
   - Only one valid OTP can exist at a time per user

3. **Email Verification:**
   - Users cannot log in until email is verified
   - Verification is required for security and account activation
   - OTP codes are sent via email only

4. **Captcha Protection:**
   - hCaptcha is used to prevent automated registrations
   - Captcha token must be verified before registration
   - Captcha verification happens server-side

5. **Rate Limiting:**
   - Resend OTP endpoint prevents multiple OTPs if a valid one exists
   - OTP attempts are limited to prevent brute force attacks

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

---

## Registration Flow

1. **User Registration:**
   - User submits registration form with all required fields
   - Backend creates user account with `is_verified=False`
   - OTP code is generated and sent to user's email
   - User receives success message indicating verification is required

2. **Email Verification:**
   - User checks email for OTP code
   - User submits OTP code via verification endpoint
   - Backend verifies code and sets `is_verified=True`
   - User receives success message

3. **Login:**
   - User can now log in using email and password
   - Backend returns JWT tokens (access and refresh)
   - User can access protected endpoints

4. **Resend OTP (if needed):**
   - If OTP expires or user didn't receive it
   - User can request a new OTP
   - New OTP is only sent if no valid OTP exists
   - User verifies with new OTP code
