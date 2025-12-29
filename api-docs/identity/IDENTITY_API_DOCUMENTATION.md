# Identity & Authentication API Documentation

This document describes all authentication and identity-related endpoints and their validation rules. Use this as a reference for frontend validation implementation.

## Base URL

All endpoints are under `/api/v1/auth/` (exact base path may vary based on your Django URL configuration).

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

This API uses **JWT (JSON Web Tokens)** for authentication. The system supports:

- **Access Token**: Short-lived token (1 hour) used for API requests
- **Refresh Token**: Long-lived token (7 days) used to obtain new access tokens
- **Access Context**: Determines whether user is operating as CITIZEN or EMPLOYEE

### Token Structure

Tokens contain custom claims:

- `user_id`: User's database ID (UUID)
- `access_context`: Either "CITIZEN" or "EMPLOYEE" (determined by identity provider)
- `identity_id`: UUID of the IdentityProviderAccount used for authentication

### Authentication Header

All authenticated requests must include:

```
Authorization: Bearer <access_token>
```

---

## Authentication Endpoints

### 1. Login

**POST** `/login/`

**Authentication:** Not required (public endpoint)

Authenticate user with email and password. Returns access and refresh tokens.

**Request Body:**

```json
{
  "email": "user@example.com",
  "password": "password123"
}
```

**Validation Rules:**

#### Required Fields:

- `email` (String)

  - Must be provided
  - Must be a valid email address
  - Must match an active user's email
  - Case-sensitive
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Invalid email format."

- `password` (String)
  - Must be provided
  - Must match the user's password
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Invalid password."

#### Business Rules:

1. **User Must Be Active**: Only active users can log in. Inactive users will receive authentication error.
2. **Identity Account Creation**: If user doesn't have a LOCAL identity account, one is automatically created with:
   - `provider`: "LOCAL"
   - `allows_citizen_context`: `true`
   - `allows_employee_context`: `true` (may change when Active Directory is implemented)
   - `is_active`: `true`
3. **Access Context Determination**:
   - If identity allows employee context → `access_context = "EMPLOYEE"`
   - Else if identity allows citizen context → `access_context = "CITIZEN"`
   - Employee context takes priority if both are enabled

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "access": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
    "refresh": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."
  }
}
```

**Field Descriptions:**

- `access`: String - JWT access token (valid for 1 hour)
- `refresh`: String - JWT refresh token (valid for 7 days)

**Token Payload (decoded):**

Access Token:

```json
{
  "token_type": "access",
  "exp": 1234567890,
  "iat": 1234567890,
  "jti": "abc123",
  "user_id": "550e8400-e29b-41d4-a716-446655440000",
  "access_context": "EMPLOYEE",
  "identity_id": "660e8400-e29b-41d4-a716-446655440001"
}
```

Refresh Token:

```json
{
  "token_type": "refresh",
  "exp": 1234567890,
  "iat": 1234567890,
  "jti": "xyz789",
  "user_id": "550e8400-e29b-41d4-a716-446655440000",
  "access_context": "EMPLOYEE",
  "identity_id": "660e8400-e29b-41d4-a716-446655440001"
}
```

**Error Responses:**

- **401 Unauthorized** - Invalid credentials:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": null,
          "code": "no_active_account",
          "detail": "No active account found with the given credentials",
          "type": "client_error"
        }
      ]
    }
  }
  ```

- **400 Bad Request** - Missing fields:

  ```json
  {
    "success": false,
    "error": {
      "type": "validation_error",
      "errors": [
        {
          "attr": "username",
          "code": "required",
          "detail": "This field is required.",
          "type": "validation_error"
        }
      ]
    }
  }
  ```

  ```json
  {
    "success": false,
    "error": {
      "type": "validation_error",
      "errors": [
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

**Notes:**

- Tokens are signed with the server's SECRET_KEY - any modification invalidates them
- Access tokens expire after 1 hour
- Refresh tokens expire after 7 days
- Store tokens securely (preferably in httpOnly cookies or secure storage)
- Never expose tokens in URLs or logs

---

### 2. Refresh Token

**POST** `/refresh/`

**Authentication:** Not required (uses refresh token in request body)

Obtain a new access token using a refresh token. Optionally returns a new refresh token if rotation is enabled.

**Request Body:**

```json
{
  "refresh": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

**Validation Rules:**

#### Required Fields:

- `refresh` (String)
  - Must be provided
  - Must be a valid, non-expired refresh token
  - Must not be blacklisted (if blacklist is enabled)
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Token is invalid or expired."
    - `blacklisted`: "Token is blacklisted."

#### Business Rules:

1. **Token Rotation**: When `ROTATE_REFRESH_TOKENS` is enabled (default: `true`):

   - A new refresh token is generated
   - The old refresh token is blacklisted (if `BLACKLIST_AFTER_ROTATION` is enabled)
   - Both new access and refresh tokens are returned

2. **Custom Claims Preservation**: Custom claims (`access_context`, `identity_id`) are automatically preserved in new tokens

3. **Token Blacklist**: If blacklist is enabled, old refresh tokens cannot be reused after rotation

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "access": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "refresh": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
  }
}
```

**Note:** If token rotation is disabled, the `refresh` field in the response will be the same as the input refresh token.

**Error Responses:**

- **401 Unauthorized** - Invalid or expired refresh token:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": "detail",
          "code": "token_not_valid",
          "detail": "Given token not valid for any token type",
          "type": "client_error"
        },
        {
          "attr": "code",
          "code": "token_not_valid",
          "detail": "token_not_valid",
          "type": "client_error"
        },
        {
          "attr": "messages.0.token_class",
          "code": "token_not_valid",
          "detail": "RefreshToken",
          "type": "client_error"
        },
        {
          "attr": "messages.0.token_type",
          "code": "token_not_valid",
          "detail": "refresh",
          "type": "client_error"
        },
        {
          "attr": "messages.0.message",
          "code": "token_not_valid",
          "detail": "Token is invalid or expired",
          "type": "client_error"
        }
      ]
    }
  }
  ```

- **401 Unauthorized** - Blacklisted token:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": "detail",
          "code": "token_blacklisted",
          "detail": "Token is blacklisted",
          "type": "client_error"
        }
      ]
    }
  }
  ```

- **400 Bad Request** - Missing refresh token:

  ```json
  {
    "success": false,
    "error": {
      "type": "validation_error",
      "errors": [
        {
          "attr": "refresh",
          "code": "required",
          "detail": "This field is required.",
          "type": "validation_error"
        }
      ]
    }
  }
  ```

**Notes:**

- Always use the new refresh token returned in the response (if rotation is enabled)
- Discard the old refresh token after successful refresh
- If refresh fails, user must log in again

---

### 3. Logout

**POST** `/logout/`

**Authentication:** Required (JWT Token)

**Headers:**

```
Authorization: Bearer <access_token>
```

Blacklist the refresh token to invalidate the user's session. After logout, the refresh token cannot be used to obtain new access tokens.

**Request Body:**

```json
{
  "refresh": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

**Validation Rules:**

#### Required Fields:

- `refresh` (String)
  - Must be provided
  - Must be a valid refresh token
  - Error codes:
    - `required`: "Refresh token is required."
    - `invalid`: "Invalid refresh token."

#### Business Rules:

1. **Token Blacklisting**: The refresh token is added to the blacklist and cannot be used again
2. **Access Token**: The current access token remains valid until it expires (cannot be blacklisted directly)
3. **Session Invalidation**: After logout, the user must log in again to obtain new tokens

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "detail": "Successfully logged out."
  }
}
```

**Error Responses:**

- **400 Bad Request** - Missing refresh token:

  ```json
  {
    "success": false,
    "error": {
      "type": "validation_error",
      "errors": [
        {
          "attr": "refresh",
          "code": "required",
          "detail": "Refresh token is required.",
          "type": "validation_error"
        }
      ]
    }
  }
  ```

- **400 Bad Request** - Invalid refresh token:

  ```json
  {
    "success": false,
    "error": {
      "type": "validation_error",
      "errors": [
        {
          "attr": "refresh",
          "code": "invalid",
          "detail": "Invalid refresh token.",
          "type": "validation_error"
        }
      ]
    }
  }
  ```

- **401 Unauthorized** - Not authenticated:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": null,
          "code": "not_authenticated",
          "detail": "Authentication credentials were not provided.",
          "type": "client_error"
        }
      ]
    }
  }
  ```

- **401 Unauthorized** - Invalid or expired access token:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": "detail",
          "code": "token_not_valid",
          "detail": "Given token not valid for any token type",
          "type": "client_error"
        },
        {
          "attr": "code",
          "code": "token_not_valid",
          "detail": "token_not_valid",
          "type": "client_error"
        },
        {
          "attr": "messages.0.token_class",
          "code": "token_not_valid",
          "detail": "AccessToken",
          "type": "client_error"
        },
        {
          "attr": "messages.0.token_type",
          "code": "token_not_valid",
          "detail": "access",
          "type": "client_error"
        },
        {
          "attr": "messages.0.message",
          "code": "token_not_valid",
          "detail": "Token is expired",
          "type": "client_error"
        }
      ]
    }
  }
  ```

**Notes:**

- Only the refresh token is blacklisted; the access token remains valid until expiration
- After logout, the refresh token cannot be used to obtain new access tokens
- User must log in again to obtain new tokens
- Blacklisted tokens are stored in the database and checked on each refresh attempt

---

## User Profile Endpoints

### 4. Get Current User Profile

### 3. Get Current User Profile

**GET** `/profile/`

**Authentication:** Required (JWT Token)

**Headers:**

```
Authorization: Bearer <jwt_token>
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "email": "user@example.com",
    "full_name": "Ahmed Ali",
    "phone_number": "+962791234567",
    "identity_number": "1234567890",
    "is_active": true,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Field Descriptions:**

- `id`: UUID (read-only) - User's unique identifier
- `email`: String (nullable, read-only) - User's email address (may be null for AD-only users)
- `full_name`: String (read-only) - User's full name
- `phone_number`: String (nullable, read-only) - User's phone number
- `identity_number`: String (nullable, read-only) - User's identity/national ID number
- `is_active`: Boolean (read-only) - Whether the user account is active
- `created_at`: ISO 8601 datetime (read-only) - Account creation timestamp
- `updated_at`: ISO 8601 datetime (read-only) - Last update timestamp

**Error Responses:**

- **401 Unauthorized** - Not authenticated:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": null,
          "code": "not_authenticated",
          "detail": "Authentication credentials were not provided.",
          "type": "client_error"
        }
      ]
    }
  }
  ```

- **401 Unauthorized** - Invalid or expired token:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": "detail",
          "code": "token_not_valid",
          "detail": "Given token not valid for any token type",
          "type": "client_error"
        },
        {
          "attr": "code",
          "code": "token_not_valid",
          "detail": "token_not_valid",
          "type": "client_error"
        },
        {
          "attr": "messages.0.token_class",
          "code": "token_not_valid",
          "detail": "AccessToken",
          "type": "client_error"
        },
        {
          "attr": "messages.0.token_type",
          "code": "token_not_valid",
          "detail": "access",
          "type": "client_error"
        },
        {
          "attr": "messages.0.message",
          "code": "token_not_valid",
          "detail": "Token is expired",
          "type": "client_error"
        }
      ]
    }
  }
  ```

**Notes:**

- Returns information for the user identified by the access token
- Email may be null for users who only authenticate via Active Directory
- All fields are read-only in this endpoint (use admin interface for updates)

---

### 5. Get Current User's Identity Accounts

**GET** `/identities/`

**Authentication:** Required (JWT Token)

**Headers:**

```
Authorization: Bearer <jwt_token>
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "id": "660e8400-e29b-41d4-a716-446655440001",
      "provider": "LOCAL",
      "external_user_id": "",
      "allows_citizen_context": true,
      "allows_employee_context": true,
      "is_active": true,
      "created_at": "2024-01-01T00:00:00Z"
    },
    {
      "id": "770e8400-e29b-41d4-a716-446655440002",
      "provider": "GOV_IDP",
      "external_user_id": "external_user_123",
      "allows_citizen_context": true,
      "allows_employee_context": false,
      "is_active": true,
      "created_at": "2024-01-15T00:00:00Z"
    }
  ]
}
```

**Field Descriptions:**

- `id`: UUID (read-only) - Identity account's unique identifier
- `provider`: String (read-only) - Identity provider type
  - `"LOCAL"`: Local email/password authentication
  - `"GOV_IDP"`: Government Identity Provider (OAuth)
  - `"ACTIVE_DIRECTORY"`: Active Directory (LDAP)
- `external_user_id`: String (read-only) - User identifier from the external provider (may be empty for LOCAL)
- `allows_citizen_context`: Boolean (read-only) - Whether this identity allows citizen context
- `allows_employee_context`: Boolean (read-only) - Whether this identity allows employee context
- `is_active`: Boolean (read-only) - Whether this identity account is active
- `created_at`: ISO 8601 datetime (read-only) - Account creation timestamp

**Provider-Specific Behavior:**

- **LOCAL**:
  - `external_user_id` is typically empty
  - Usually allows both citizen and employee contexts (configurable)
- **GOV_IDP**:
  - `external_user_id` contains the ID from the government IDP
  - Usually allows only citizen context
- **ACTIVE_DIRECTORY**:
  - `external_user_id` contains the AD username or ID
  - Usually allows only employee context

**Error Responses:**

- **401 Unauthorized** - Not authenticated:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": null,
          "code": "not_authenticated",
          "detail": "Authentication credentials were not provided.",
          "type": "client_error"
        }
      ]
    }
  }
  ```

- **401 Unauthorized** - Invalid or expired token:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": "detail",
          "code": "token_not_valid",
          "detail": "Given token not valid for any token type",
          "type": "client_error"
        },
        {
          "attr": "code",
          "code": "token_not_valid",
          "detail": "token_not_valid",
          "type": "client_error"
        },
        {
          "attr": "messages.0.token_class",
          "code": "token_not_valid",
          "detail": "AccessToken",
          "type": "client_error"
        },
        {
          "attr": "messages.0.token_type",
          "code": "token_not_valid",
          "detail": "access",
          "type": "client_error"
        },
        {
          "attr": "messages.0.message",
          "code": "token_not_valid",
          "detail": "Token is expired",
          "type": "client_error"
        }
      ]
    }
  }
  ```

**Notes:**

- Only active identity accounts are returned
- A user can have multiple identity accounts (e.g., LOCAL + GOV_IDP)
- The identity account used for login determines the `access_context` in the token
- Users can switch contexts by logging in with different identity accounts

---

## Access Context

### Understanding Access Context

The `access_context` claim in JWT tokens determines what capabilities the user has:

- **CITIZEN**: User is acting as a citizen

  - Can access public services
  - Can submit citizen service applications
  - Cannot access employee-only features

- **EMPLOYEE**: User is acting as an employee
  - Can access employee features (content management, approvals, etc.)
  - Cannot submit citizen services (unless they also have citizen context via another identity)

### How Access Context is Determined

1. User logs in with credentials
2. System authenticates and identifies the `IdentityProviderAccount` used
3. System checks the identity's `allows_citizen_context` and `allows_employee_context` flags
4. Access context is determined:
   - If `allows_employee_context` is `true` → `access_context = "EMPLOYEE"`
   - Else if `allows_citizen_context` is `true` → `access_context = "CITIZEN"`
   - Employee context takes priority if both are enabled
5. Context is embedded in the JWT token as a claim

### Using Access Context

The access context is automatically extracted by middleware and attached to the request:

```python
# In your views/middleware
if request.access_context == "EMPLOYEE":
    # Employee-only logic
elif request.access_context == "CITIZEN":
    # Citizen-only logic
```

**Note:** Access context is read-only and cannot be modified by the client. It's determined at login time and stored in the token.

---

## Frontend Validation Implementation Guide

### Login Validation Checklist

Before sending a POST request to `/login/`:

- [ ] **username/email validation:**

  - [ ] Field is present and not empty
  - [ ] Field is a valid email format (contains `@` and valid domain)
  - [ ] Field is a string

- [ ] **password validation:**

  - [ ] Field is present and not empty
  - [ ] Field is a string

- [ ] **Token storage:**
  - [ ] Store access token securely
  - [ ] Store refresh token securely
  - [ ] Never expose tokens in URLs or logs

### Token Refresh Validation Checklist

Before sending a POST request to `/refresh/`:

- [ ] **refresh token validation:**

  - [ ] Field is present and not empty
  - [ ] Field is a string
  - [ ] Token has not expired (check expiration if possible)

- [ ] **Token update:**
  - [ ] Replace old access token with new one
  - [ ] Replace old refresh token with new one (if rotation is enabled)
  - [ ] Discard old refresh token after successful refresh

### Logout Validation Checklist

Before sending a POST request to `/logout/`:

- [ ] **refresh token validation:**

  - [ ] Field is present and not empty
  - [ ] Field is a string

- [ ] **Authentication:**

  - [ ] Access token is available
  - [ ] Token is not expired
  - [ ] Authorization header is set: `Authorization: Bearer <token>`

- [ ] **After logout:**
  - [ ] Discard both access and refresh tokens from storage
  - [ ] Redirect user to login page
  - [ ] Clear any cached user data

### Profile Endpoint Checklist

Before sending a GET request to `/profile/` or `/identities/`:

- [ ] **Authentication:**

  - [ ] Access token is available
  - [ ] Token is not expired
  - [ ] Authorization header is set: `Authorization: Bearer <token>`

- [ ] **Error handling:**
  - [ ] Handle 401 errors by attempting token refresh
  - [ ] Redirect to login if refresh fails
  - [ ] Display appropriate error messages to user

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

For multiple field errors:

```json
{
  "success": false,
  "error": {
    "type": "validation_error",
    "errors": [
      {
        "attr": "username",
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

### Common Error Codes

#### Authentication Errors:

- `not_authenticated`: "Authentication credentials were not provided."
- `token_not_valid`: "Given token not valid for any token type"
- `token_blacklisted`: "Token is blacklisted"
- `no_active_account`: "No active account found with the given credentials"

#### Validation Errors:

- `required`: "This field is required."
- `invalid`: "Invalid value."
- `blank`: "This field may not be blank."

---

## Security Considerations

1. **Token Security:**

   - Tokens are signed with server SECRET_KEY - any modification invalidates them
   - Never expose tokens in URLs, logs, or error messages
   - Use HTTPS in production to prevent token interception

2. **Token Expiration:**

   - Access tokens expire after 1 hour - implement automatic refresh
   - Refresh tokens expire after 7 days - require re-login
   - Expired tokens cannot be used

3. **Token Rotation:**

   - Refresh tokens are rotated on each refresh (security best practice)
   - Old refresh tokens are blacklisted and cannot be reused
   - Always use the new refresh token from the response

4. **Access Context:**

   - Context is determined at login and cannot be modified by client
   - Context is embedded in token claims (tamper-proof)
   - Middleware validates context on every request

5. **Password Security:**
   - Passwords are hashed using Django's password hashing
   - Never send passwords in GET requests or URLs
   - Implement password strength requirements on frontend

---

## Notes

1. All datetime fields are in ISO 8601 format (UTC)
2. User IDs are UUIDs (not integers)
3. Email addresses are case-sensitive for authentication
4. Access context is determined by the identity provider used for login
5. A user can have multiple identity accounts (e.g., LOCAL + GOV_IDP)
6. Tokens are stateless - no server-side session storage required
7. Token blacklist requires database storage (enabled by default)
8. Active Directory and Government IDP authentication are placeholders (not yet implemented)
9. All responses are wrapped by middleware:
   - Success responses: `{success: true, data: ...}`
   - Error responses: `{success: false, error: ...}`
10. Error format follows DRF Standardized Errors format with `type`, `errors` array containing `attr`, `code`, `detail`, and `type` for each error

---

## Future Endpoints (Not Yet Implemented)

The following endpoints may be added in the future:

- **POST** `/change-password/` - Change user password
- **POST** `/reset-password/` - Request password reset
- **POST** `/verify-email/` - Verify email address
- **GET** `/roles/` - Get user's roles and permissions
- **GET** `/capabilities/` - Get user's public capabilities
