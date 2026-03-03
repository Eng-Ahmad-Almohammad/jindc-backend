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

### Keycloak-Only Mode (Current Implementation)

This backend is currently configured for **Keycloak-only employee authentication**:

- Users authenticate via **Keycloak (OpenID Connect)** using a browser redirect flow.
- After successful Keycloak login, the backend issues its own SimpleJWT tokens and stores them in **HTTP-only cookies**:
  - `access_token`
  - `refresh_token`
- API authentication supports:
  - `Authorization: Bearer <access_token>` (optional)
  - OR cookie-based auth (`access_token` cookie) via middleware/auth class

### Token Structure

Tokens contain custom claims:

- `user_id`: User's database ID (UUID)
- `access_context`: Either "CITIZEN" or "EMPLOYEE" (determined by identity provider)
- `identity_id`: UUID of the IdentityProviderAccount used for authentication

### Authentication Header

All authenticated requests must include:

```text
Authorization: Bearer <access_token>
```

**Cookie alternative (recommended for frontend):**

- The backend also accepts `access_token` from an HTTP-only cookie.
- Frontend must send requests with `credentials: 'include'`.

---

## Authentication Endpoints

### 1. Keycloak Login (OIDC Redirect)

**GET** `/accounts/oidc/keycloak/login/`

**Authentication:** Not required (public endpoint)

This endpoint is **browser-based** (not JSON). It redirects the user to Keycloak for authentication.

**Response:**

- **302 Redirect** to Keycloak authorization endpoint.

### 2. Keycloak Callback (OIDC)

**GET** `/accounts/oidc/keycloak/login/callback/`

**Authentication:** Not required (public endpoint)

This is called by Keycloak after login (do not call manually). allauth exchanges the authorization code and logs the user into the Django session.

### 3. Keycloak Token Finalization (JWT in URL)

**GET** `/keycloak/callback/`

**Authentication:** Requires Django session created by allauth callback.

This endpoint:

- Finds/creates a `KEYCLOAK` `IdentityProviderAccount`
- Retrieves Keycloak refresh token from database/session
- Issues SimpleJWT tokens with claims (`access_context`, `identity_id`, `keycloak_refresh_token`)
- Redirects to frontend with tokens in URL query parameters: `?access_token=...&refresh_token=...`
- Frontend reads tokens from URL and sets HTTP-only cookies (same-origin, no cross-origin issues)

---

### 2. Refresh Token

**POST** `/refresh/`

**Authentication:** Not required (uses refresh token cookie)

Obtain a new access token using a refresh token. Optionally returns a new refresh token if rotation is enabled.

**Request Cookie (recommended):**

- `refresh_token` (HTTP-only cookie)

**Request Body (optional):**

```json
{
  "refresh": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

**Validation Rules:**

#### Required Fields (Logout)

- `refresh` (String)
  - Must be provided
  - Must be a valid, non-expired refresh token
  - Must not be blacklisted (if blacklist is enabled)
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Token is invalid or expired."
    - `blacklisted`: "Token is blacklisted."

#### Business Rules (Logout)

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
    "detail": "refreshed"
  }
}
```

**Note:** In Keycloak-only cookie mode, refreshed tokens are returned via updated cookies (not JSON fields).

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

- If refresh rotation is enabled, the backend updates the `refresh_token` cookie
- Discard the old refresh token after successful refresh
- If refresh fails, user must log in again

---

### 3. Logout

**POST** `/keycloak/logout/`

**Authentication:** Not required

Blacklists the JWT refresh token so it cannot be used again. Frontend must clear cookies after receiving success response.

**Request Body (JSON):**

```json
{
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

**Validation Rules:**

#### Required Fields

- `refresh_token` (String)
  - Must be provided in request body
  - Must be a valid JWT refresh token
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Invalid refresh token."

#### Business Rules

1. **Token Blacklisting**: The refresh token is added to the blacklist and cannot be used again
2. **Access Token**: The current access token remains valid until it expires (cannot be blacklisted directly)
3. **Session Invalidation**: After logout, the user must log in again to obtain new tokens
4. **Frontend Responsibility**: Frontend must clear cookies after successful logout

**Response (200 OK):**

```json
{
  "success": true,
  "message": "Logged out successfully"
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
          "attr": "refresh_token",
          "code": "required",
          "detail": "This field is required.",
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
          "attr": "refresh_token",
          "code": "invalid",
          "detail": "Invalid refresh token.",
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

### 4. SSO Logout (Keycloak + Local)

**POST** `/keycloak/sso-logout/`

**Authentication:** Required (Access Token)

Performs Keycloak back-channel logout using the Keycloak refresh token retrieved from the database, then clears Django session. Frontend must clear cookies after receiving success response.

**Authentication:**

- Access token must be provided via:
  - `Authorization: Bearer <access_token>` header, OR
  - `access_token` cookie (HTTP-only)
- User must be authenticated (logged in)

**Request Body (JSON):**

```json
{
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

**Validation Rules:**

#### Required Fields (SSO Logout)

- `refresh_token` (String)
  - Must be provided in request body
  - Must be a valid JWT refresh token
  - Used to blacklist the JWT refresh token after logout
  - Error codes:
    - `required`: "This field is required."
    - `invalid`: "Invalid refresh token."

#### Business Rules (SSO Logout)

1. **Authentication Required**: User must be authenticated (access token required)
2. **Database Lookup**: Backend retrieves Keycloak refresh token from `SocialToken` in database using the authenticated user
3. **Keycloak Back-Channel Logout**: Uses the retrieved Keycloak refresh token to perform back-channel logout
4. **JWT Blacklisting**: Blacklists the JWT refresh token provided in request body
5. **Session Clearing**: Clears Django session
6. **Frontend Responsibility**: Frontend must clear cookies after successful logout

**Response (200 OK):**

```json
{
  "success": true,
  "message": "Logged out successfully from Keycloak"
}
```

**Error Responses:**

- **400 Bad Request** - Missing or invalid refresh token:

  ```json
  {
    "success": false,
    "error": {
      "type": "validation_error",
      "errors": [
        {
          "attr": "refresh_token",
          "code": "required",
          "detail": "This field is required.",
          "type": "validation_error"
        }
      ]
    }
  }
  ```

- **400 Bad Request** - Keycloak refresh token not found in database:

  ```json
  {
    "success": false,
    "error": {
      "type": "client_error",
      "errors": [
        {
          "attr": null,
          "code": "not_found",
          "detail": "Keycloak refresh token not found in database",
          "type": "client_error"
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

---

## User Profile Endpoints

### 4. Get Current User Profile

**GET** `/profile/`

**Authentication:** Required (JWT Token)

**Headers:**

```text
Authorization: Bearer <jwt_token>
```

This endpoint behaves differently depending on the active identity provider in the JWT:

- **LOCAL provider (citizen/public users)**  
  - Returns **basic user profile only** (no permissions/roles tree)  
  - Uses `UserSerializer` internally

- **Non-LOCAL providers (employee / Keycloak, etc.)**  
  - Returns **detailed profile with permissions and roles**  
  - Uses `UserPermissionDetailSerializer` internally (see Users API docs)

#### 4.1 LOCAL Provider Response (Citizen/Public Profile)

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
    "birthdate": "1990-01-01",
    "is_active": true,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  }
}
```

**Field Descriptions (LOCAL provider):**

- `id`: UUID (read-only) - User's unique identifier
- `email`: String (nullable, read-only) - User's email address
- `full_name`: String (read-only) - User's full name
- `phone_number`: String (nullable, read-only) - User's phone number (E.164 format)
- `identity_number`: String (nullable, read-only) - User's identity/national ID number
- `birthdate`: Date (read-only, `YYYY-MM-DD`) - User's date of birth
- `is_active`: Boolean (read-only) - Whether the user account is active
- `created_at`: ISO 8601 datetime (read-only) - Account creation timestamp
- `updated_at`: ISO 8601 datetime (read-only) - Last update timestamp

#### 4.2 Employee/Non-LOCAL Provider Response

For non-LOCAL providers (e.g., employee/Keycloak), the endpoint returns a **detailed profile** that includes:

- Basic user information
- Assigned roles
- Effective permissions

The exact structure is defined by `UserPermissionDetailSerializer` and documented in  
`api-docs/identity/user-management/USERS_API_DOCUMENTATION.md` under the **Retrieve User** section.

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

```text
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

#### Authentication Errors

- `not_authenticated`: "Authentication credentials were not provided."
- `token_not_valid`: "Given token not valid for any token type"
- `token_blacklisted`: "Token is blacklisted"
- `no_active_account`: "No active account found with the given credentials"

#### Validation Errors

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
- **GET** `/capabilities/` - Get user's public capabilities

- **POST** `/change-password/` - Change user password
- **POST** `/reset-password/` - Request password reset
- **POST** `/verify-email/` - Verify email address
- **GET** `/capabilities/` - Get user's public capabilities
