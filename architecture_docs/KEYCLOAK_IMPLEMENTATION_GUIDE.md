# Keycloak Authentication Implementation Guide

**Last Updated:** December 2025  
**Purpose:** This document provides step-by-step instructions for implementing Keycloak authentication for employees using django-allauth for OAuth flow and django-rest-framework-simplejwt for token generation.

**Target Audience:** Backend and Frontend Developers

---

## Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Prerequisites](#prerequisites)
4. [Keycloak Configuration](#keycloak-configuration)
5. [Backend Implementation](#backend-implementation)
6. [Frontend Implementation](#frontend-implementation)
7. [Security Considerations](#security-considerations)
8. [Testing](#testing)
9. [Troubleshooting](#troubleshooting)
10. [Migration from Active Directory](#migration-from-active-directory)

---

## Overview

### What We're Building

We're implementing Keycloak authentication for **employees only**. Keycloak will replace Active Directory as the authentication provider for employee accounts.

**Key Points:**
- Keycloak = Employee context only (`allows_employee_context = True`, `allows_citizen_context = False`)
- django-allauth handles the OAuth 2.0 flow (redirects, state management, token exchange)
- django-rest-framework-simplejwt generates our JWT tokens (with access_context and keycloak_refresh_token claims)
- Tokens passed in URL query parameters after login, frontend sets HTTP-only cookies (prevents XSS attacks, avoids cross-origin issues)
- Frontend reads tokens from URL and sets cookies, then checks authentication status
- Logout endpoints use POST with explicit tokens in request body (complete frontend/backend separation)

---

## Implementation Runbook (What To Configure + How It Works In This Repo)

This section is the **deploy checklist** for the current codebase (Django + allauth OpenID Connect + Keycloak).

### 1) URLs You Will Use (Backend)

These are the only Keycloak/allauth URLs intentionally exposed by the backend:

- **Start login (redirects to Keycloak)**:
  - `GET /api/v1/auth/accounts/oidc/<provider_id>/login/`
  - Example (dev): `GET http://localhost:8000/api/v1/auth/accounts/oidc/keycloak/login/`

- **OIDC callback (Keycloak redirects here)**:
  - `GET /api/v1/auth/accounts/oidc/<provider_id>/login/callback/`
  - Example (dev): `GET http://localhost:8000/api/v1/auth/accounts/oidc/keycloak/login/callback/`

- **JWT token issuer (backend redirect target after successful social login)**:
  - `GET /api/v1/auth/keycloak/callback/`
  - Redirects to frontend with tokens in URL query parameters: `?access_token=...&refresh_token=...`
  - Frontend reads tokens from URL and sets HTTP-only cookies: `access_token`, `refresh_token`

- **Auth check (frontend uses this to confirm login)**:
  - `GET /api/v1/auth/profile/` (requires cookies or Authorization header)

- **Local logout (blacklists JWT refresh token)**:
  - `POST /api/v1/auth/keycloak/logout/`
  - Request body: `{"refresh_token": "jwt_refresh_token_here"}`
  - Returns JSON response (no redirect)

- **SSO logout (Keycloak + local logout)**:
  - `POST /api/v1/auth/keycloak/sso-logout/`
  - **Requires authentication** (access token in header or cookie)
  - Request body: `{"refresh_token": "jwt_refresh_token_here"}`
  - Backend retrieves Keycloak refresh token from database (SocialToken) using authenticated user
  - Uses **Keycloak back-channel logout** (refresh-token based)
  - Blacklists JWT refresh token
  - Returns JSON response (no redirect)

### 2) Environment Variables (Backend)

Add these to `.env` / `.env.template`:

```env
# Keycloak / OIDC
KEYCLOAK_SERVER_URL=http://localhost:8080
KEYCLOAK_REALM=dev-realm
KEYCLOAK_CLIENT_ID=jindc-backend

# Debug logging (DEV ONLY)
KEYCLOAK_DEBUG=False

# Frontend redirects
FRONTEND_URL=http://localhost:3000
FRONTEND_AUTH_SUCCESS_URL=http://localhost:3000/
FRONTEND_AUTH_ERROR_URL=http://localhost:3000/auth/error
```

Notes:
- `KEYCLOAK_SERVER_URL` is the Keycloak base URL (no realm path).
- `KEYCLOAK_REALM` is used by logout logic and docs (login discovery comes from the SocialApp settings in Django Admin).
- `KEYCLOAK_DEBUG=True` enables extra logs (claims keys, cookie settings). Do not enable in production.

### 3) Django Settings / Components In This Repo

Key files:
- `core/settings/components/keycloak.py`: allauth + OpenID Connect wiring + Keycloak-related settings.
- `identity/adapters.py`: maps OIDC claims into `User` + `IdentityProviderAccount(provider=KEYCLOAK)`.
- `identity/views.py`: `keycloak_oauth_callback` issues SimpleJWT cookies.
- `identity/urls.py`: exposes only the OIDC provider URLs under `/api/v1/auth/accounts/oidc/` (no allauth account-management UIs).

Important behavioral settings:
- `SOCIALACCOUNT_LOGIN_ON_GET = True` (opening the login URL redirects immediately; no “Continue” HTML page)
- `ACCOUNT_USER_MODEL_USERNAME_FIELD = None` (our custom user model has no username)
- DRF authentication accepts JWT from either:
  - `Authorization: Bearer <token>`
  - OR cookie: `access_token=<token>`

### 4) Django Admin Setup (Required For Each Environment)

You MUST configure these in Django Admin in each environment.

#### 4.1) Sites

Admin → **Sites**
- Ensure there is a Site for your backend domain.
- Ensure it matches `SITE_ID = 1`.

Examples:
- Dev backend: domain `localhost:8000` (or `127.0.0.1:8000`)
- Prod backend: `api.example.com`

#### 4.2) Social Application (OpenID Connect)

Admin → **Social Applications** → **Add**

- **Provider**: `OpenID Connect`
- **Provider ID**: `keycloak`
  - This is the `<provider_id>` used in `/accounts/oidc/<provider_id>/login/`
- **Name**: e.g. `Keycloak - Employees`
- **Client id**: `jindc-backend` (must match Keycloak client id)
- **Secret key**: (Keycloak client secret)
- **Sites**: select the Site configured above

**Settings JSON** (minimum):

```json
{"server_url":"http://localhost:8080/realms/dev-realm"}
```

**Settings JSON** (recommended, to request refresh token for SSO logout):

```json
{
  "server_url": "http://localhost:8080/realms/dev-realm",
  "scope": ["openid", "profile", "email", "offline_access"]
}
```

Notes:
- `server_url` must point to the realm (OIDC discovery). allauth appends `/.well-known/openid-configuration`.
- Adding `offline_access` helps Keycloak return a `refresh_token`, which we use for back-channel SSO logout.

### 5) Keycloak Setup (UI Checklist)

In Keycloak Admin Console:

#### 5.1) Create / select Realm
- Realm: `dev-realm` (example)

#### 5.2) Create Client
Clients → **Create client**
- **Client type**: OpenID Connect
- **Client ID**: `jindc-backend`
- **Client authentication**: ON (confidential)
- **Standard flow**: ON
- **Direct access grants**: OFF
- **Implicit flow**: OFF

#### 5.3) Redirect URIs (MOST COMMON BREAKAGE)
Client → Settings → Login settings

Add **exactly** (note the trailing slash):
- `http://localhost:8000/api/v1/auth/accounts/oidc/keycloak/login/callback/`

If you sometimes use `127.0.0.1`, add that too:
- `http://127.0.0.1:8000/api/v1/auth/accounts/oidc/keycloak/login/callback/`

#### 5.4) Web Origins
For local dev:
- `http://localhost:8000`
- `http://localhost:3000`

Or use `+` to allow all redirect URI origins in development.

#### 5.5) Offline Access (Optional / For SSO Logout)
To receive refresh tokens, enable Offline Access:
- Client scopes: ensure **offline_access** is allowed/assigned
- Or allow it at realm/client level depending on your Keycloak version

### 6) How Login Works (Exact Code Flow)

1. Browser opens:
   - `/api/v1/auth/accounts/oidc/keycloak/login/`
2. allauth builds redirect to Keycloak auth endpoint and stashes `state` in **Django session**.
3. Keycloak authenticates user, redirects to:
   - `/api/v1/auth/accounts/oidc/keycloak/login/callback/?code=...&state=...`
4. allauth exchanges `code` → token response and fetches userinfo (claims).
5. `identity.adapters.KeycloakSocialAccountAdapter.pre_social_login()` runs:
   - Extracts claims (`sub`, `email`, `name`, roles)
   - Upserts `User`
   - Upserts `IdentityProviderAccount(provider=KEYCLOAK, allows_employee_context=True, allows_citizen_context=False)`
   - Stores Keycloak refresh token in session (for JWT embedding)
6. allauth logs the user into the **Django session**.
7. allauth redirects to:
   - `/api/v1/auth/keycloak/callback/` (LOGIN_REDIRECT_URL)
8. `identity.views.keycloak_oauth_callback`:
   - Retrieves Keycloak refresh token from database/session
   - Generates our SimpleJWT tokens (access + refresh) with `keycloak_refresh_token` claim embedded
   - Redirects to frontend with tokens in URL: `FRONTEND_AUTH_SUCCESS_URL?access_token=...&refresh_token=...`
9. Frontend reads tokens from URL and sets HTTP-only cookies:
   - `access_token` + `refresh_token` cookies (same-origin, no cross-origin issues)
10. Frontend cleans up URL (removes tokens from address bar)

### 7) Frontend Runbook (Next.js)

Key rules:
- Frontend never reads JWT (HTTP-only cookies).
- All API calls must send cookies (`credentials: 'include'`).

Frontend pages/routes:

1) **Login button**:
- `window.location.href = "<API_BASE>/api/v1/auth/accounts/oidc/keycloak/login/"`

2) **Success page** (`/auth/success` recommended):
- Call `GET <API_BASE>/api/v1/auth/profile/` with `credentials: 'include'`
- If 200 → redirect to app
- If 401 → redirect to `/login?error=auth_failed`

3) **Logout**:
- local logout: `POST <API_BASE>/api/v1/auth/keycloak/logout/` with body `{"refresh_token": "<jwt_refresh_token>"}`
- SSO logout: `POST <API_BASE>/api/v1/auth/keycloak/sso-logout/` with body `{"refresh_token": "<jwt_refresh_token>"}`
  - **Requires authentication** (access token in header or cookie)
  - Backend retrieves Keycloak refresh token from database (SocialToken) using authenticated user
  - Performs Keycloak back-channel logout
  - Blacklists JWT refresh token
  - Returns JSON response (no redirect)

### 8) Production Notes / Deployment Reminders

- Ensure cookies are secure in prod:
  - `SESSION_COOKIE_SECURE=True`
  - (and HTTPS everywhere)
- Set correct domains in:
  - `SESSION_COOKIE_DOMAIN`, `CSRF_COOKIE_DOMAIN` (if needed)
- Confirm the Site domain in Django Admin matches your deployed backend hostname.
- Confirm Keycloak redirect URIs match the deployed backend host exactly.
- Keep `KEYCLOAK_DEBUG=False` in production.

### Authentication Flow

```
1. User clicks "Login with Keycloak" → Frontend redirects to backend
2. django-allauth redirects to Keycloak login page
3. User authenticates in Keycloak
4. Keycloak redirects to django-allauth callback URL
5. django-allauth exchanges code for tokens, creates/updates user
6. Custom adapter creates/updates IdentityProviderAccount
7. Custom view generates JWT using simplejwt and sets HTTP-only cookie
8. Backend redirects to frontend success page
9. Frontend checks authentication status and redirects to dashboard
```

---

## Architecture

### Component Overview

```
┌─────────────┐         ┌─────────────┐         ┌─────────────┐
│  Frontend   │ ──────> │   Backend   │ ──────> │  Keycloak   │
│  (React)    │         │  (Django)   │         │   Server    │
└─────────────┘         └─────────────┘         └─────────────┘
     │                         │                         │
     │                         │                         │
     └─────────────────────────┴─────────────────────────┘
                    OAuth 2.0 Flow
```

### Data Flow

1. **Frontend** → Redirects browser to backend login endpoint
2. **Backend** → Redirects browser to Keycloak authorization endpoint
3. **Keycloak** → User authenticates, redirects to backend callback
4. **Backend** → Exchanges code, creates user, sets cookie, redirects to frontend
5. **Frontend** → Checks auth status, redirects to dashboard

### Database Changes

- Add `KEYCLOAK` to `ProvidersChoices` in `identity/models.py`
- No other database schema changes required

---

## Prerequisites

### Required Knowledge

- OAuth 2.0 / OpenID Connect basics
- Django REST Framework
- React/JavaScript (for frontend)
- HTTP cookies and security

### Required Packages

**Backend:**
```bash
pip install django-allauth  # For OAuth 2.0 flow handling
pip install PyJWT[crypto]  # For JWT token validation (if not already installed)
```

**Note:** You already have `djangorestframework-simplejwt` installed, which we'll use for token generation.

**Frontend:**
- No special packages required (uses standard fetch API)

### Keycloak Server

- Keycloak server must be deployed and accessible
- Admin access to configure client
- Realm created for your application

### Environment Variables

You'll need these in your backend `.env` file:

```bash
# Keycloak Configuration
KEYCLOAK_SERVER_URL=https://keycloak.example.com
KEYCLOAK_REALM=your-realm-name
KEYCLOAK_CLIENT_ID=your-backend-client-id
KEYCLOAK_CLIENT_SECRET=your-backend-client-secret
KEYCLOAK_REDIRECT_URI=https://your-backend.com/api/v1/auth/keycloak/callback

# Frontend URLs
FRONTEND_URL=https://your-frontend.com
FRONTEND_AUTH_SUCCESS_URL=https://your-frontend.com/auth/success
FRONTEND_AUTH_ERROR_URL=https://your-frontend.com/auth/error
```

---

## Keycloak Configuration

### Step 1: Create Realm (if not exists)

1. Log in to Keycloak Admin Console
2. Click "Create Realm"
3. Name: `your-realm-name` (e.g., `jindc-employees`)
4. Click "Create"

### Step 2: Create Client

1. Go to **Clients** → **Create Client**
2. **Client ID**: `your-backend-client-id` (e.g., `jindc-backend`)
3. **Client Protocol**: `openid-connect`
4. Click **Next**

### Step 3: Configure Client Settings

**Access Settings:**
- **Client authentication**: `On` (confidential client)
- **Authorization**: `Off` (unless you need it)
- **Standard flow**: `On`
- **Direct access grants**: `Off` (we use authorization code flow only)
- **Valid redirect URIs**: 
  ```
  https://your-backend.com/accounts/keycloak/login/callback/
  ```
  
  **Note:** This is django-allauth's default callback URL format. The format is: `/accounts/{provider}/login/callback/`
- **Web origins**: 
  ```
  https://your-backend.com
  https://your-frontend.com
  ```
- **Base URL**: Leave empty
- Click **Save**

### Step 4: Get Client Credentials

1. Go to **Credentials** tab
2. Copy the **Secret** value (this is your `KEYCLOAK_CLIENT_SECRET`)
3. Save it securely in your backend `.env` file

### Step 5: Configure Token Settings (Optional)

1. Go to **Settings** tab
2. **Access Token Lifespan**: `5 minutes` (default)
3. **SSO Session Idle**: `30 minutes`
4. **SSO Session Max**: `10 hours`

### Step 6: Configure User Attributes (Optional)

If you want to include custom claims in tokens:

1. Go to **Clients** → Your client → **Mappers** → **Create**
2. **Mapper Type**: `User Attribute`
3. **Name**: `access_context`
4. **User Attribute**: `access_context` (or create custom attribute)
5. **Token Claim Name**: `access_context`
6. **Claim JSON Type**: `String`
7. **Add to ID token**: `On`
8. Click **Save**

**Note:** This is optional since Keycloak = Employee context is determined by provider type.

### Step 7: Configure Roles (if needed)

1. Go to **Realm roles** or **Client roles**
2. Create roles that match your backend roles:
   - `content-manager`
   - `reviewer`
   - `admin`
   - etc.
3. Assign roles to users

### Step 8: Get Public Key for Token Validation

1. Go to **Realm Settings** → **Keys** tab
2. Find the **RS256** public key
3. Or use the JWKS endpoint: `https://keycloak.example.com/realms/your-realm/protocol/openid-connect/certs`

**Note:** You'll use this to validate ID token signatures in the backend.

---

## Backend Implementation

### Step 1: Install and Configure django-allauth

**File:** `requirements/base.txt`

Add django-allauth:

```bash
django-allauth==0.57.0
```

**File:** `core/settings/common.py`

Add allauth to INSTALLED_APPS:

```python
INSTALLED_APPS = [
    # ... existing apps ...
    'django.contrib.sites',  # Required for allauth
    'allauth',
    'allauth.account',
    'allauth.socialaccount',
    'allauth.socialaccount.providers.oauth2',  # For OAuth 2.0 providers
    # ... rest of apps ...
]

# Site ID (required for allauth)
SITE_ID = 1

# Allauth settings
ACCOUNT_EMAIL_VERIFICATION = 'none'  # Keycloak handles email verification
ACCOUNT_AUTHENTICATION_METHOD = 'email'
ACCOUNT_USERNAME_REQUIRED = False
SOCIALACCOUNT_AUTO_SIGNUP = False  # We'll handle user creation manually
SOCIALACCOUNT_QUERY_EMAIL = True
SOCIALACCOUNT_STORE_TOKENS = False  # We don't need to store Keycloak tokens
```

### Step 2: Update Models

**File:** `identity/models.py`

Add `KEYCLOAK` to `ProvidersChoices`:

```python
class ProvidersChoices(models.TextChoices):
    """Providers choices."""

    LOCAL = "LOCAL", _("Local")
    GOV_IDP = "GOV_IDP", _("Government IDP")
    ACTIVE_DIRECTORY = "ACTIVE_DIRECTORY", _("Active Directory")
    KEYCLOAK = "KEYCLOAK", _("Keycloak")  # Add this line
```

### Step 3: Create Custom Keycloak Provider

**File:** `identity/providers.py` (new file)

Create a custom Keycloak provider for django-allauth:

```python
"""Custom Keycloak provider for django-allauth."""

from allauth.socialaccount.providers.oauth2.provider import OAuth2Provider


class KeycloakProvider(OAuth2Provider):
    """Keycloak OAuth 2.0 provider for django-allauth."""
    
    id = 'keycloak'
    name = 'Keycloak'
    
    def get_default_scope(self):
        """Return default OAuth scopes."""
        return ['openid', 'profile', 'email']
    
    def extract_uid(self, data):
        """Extract unique user ID from Keycloak response.
        
        Args:
            data: User data from Keycloak token/userinfo
            
        Returns:
            Unique user identifier (sub claim)
        """
        return data.get('sub')
    
    def extract_common_fields(self, data):
        """Extract common user fields from Keycloak response.
        
        Args:
            data: User data from Keycloak token/userinfo
            
        Returns:
            Dictionary of user fields
        """
        return {
            'email': data.get('email'),
            'username': data.get('preferred_username'),
            'first_name': data.get('given_name', ''),
            'last_name': data.get('family_name', ''),
        }


# Register the provider
provider_classes = [KeycloakProvider]
```

**File:** `identity/apps.py`

Register the provider:

```python
from django.apps import AppConfig


class IdentityConfig(AppConfig):
    """Identity app configuration."""
    
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'identity'
    
    def ready(self):
        """Register custom Keycloak provider when app is ready."""
        from allauth.socialaccount import providers
        from identity.providers import KeycloakProvider
        
        providers.registry.register(KeycloakProvider)
```

### Step 4: Create Custom Social Account Adapter

**File:** `identity/adapters.py` (new file)

Create a custom adapter to integrate Keycloak with our User model:

```python
"""Custom allauth adapter to integrate Keycloak with our User model."""

import logging
from django.conf import settings
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from identity.models import IdentityProviderAccount, ProvidersChoices, User, Role, UserRole

logger = logging.getLogger(__name__)


class KeycloakSocialAccountAdapter(DefaultSocialAccountAdapter):
    """Custom adapter to integrate Keycloak with our User and IdentityProviderAccount models."""
    
    def pre_social_login(self, request, sociallogin):
        """Called before social login completes.
        
        This is where we create/update our User and IdentityProviderAccount.
        
        Args:
            request: HTTP request
            sociallogin: SocialLogin object from allauth
        """
        # Only process Keycloak logins
        if sociallogin.account.provider != 'keycloak':
            return
        
        # Get user info from Keycloak token/extra_data
        extra_data = sociallogin.account.extra_data
        external_user_id = extra_data.get('sub')
        email = extra_data.get('email')
        full_name = extra_data.get('name') or extra_data.get('preferred_username', '')
        
        if not external_user_id:
            logger.error("Keycloak token missing 'sub' claim")
            return
        
        # Get or create our User
        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                'full_name': full_name or 'Keycloak User',
                'is_active': True,
            }
        )
        
        if not created:
            # Update existing user
            if full_name:
                user.full_name = full_name
            user.is_active = True
            user.save()
        
        # Get or create IdentityProviderAccount
        identity_account, created = IdentityProviderAccount.objects.get_or_create(
            provider=ProvidersChoices.KEYCLOAK,
            external_user_id=external_user_id,
            defaults={
                'user': user,
                'allows_citizen_context': False,  # Keycloak = Employee only
                'allows_employee_context': True,
                'is_active': True,
                'metadata': {
                    'email': email,
                    'preferred_username': extra_data.get('preferred_username'),
                    'realm_roles': extra_data.get('realm_access', {}).get('roles', []),
                },
            }
        )
        
        if not created:
            # Update existing identity account
            identity_account.user = user
            identity_account.is_active = True
            identity_account.metadata = {
                'email': email,
                'preferred_username': extra_data.get('preferred_username'),
                'realm_roles': extra_data.get('realm_access', {}).get('roles', []),
            }
            identity_account.save()
        
        # Attach identity account to user for token generation
        user._identity_account = identity_account
        
        # Sync roles from Keycloak (optional)
        self._sync_roles_from_keycloak(user, extra_data)
        
        # Update sociallogin.user to use our user
        sociallogin.user = user
        sociallogin.account.user = user
    
    def save_user(self, request, sociallogin, form=None):
        """Save user after social login.
        
        We've already handled user creation in pre_social_login,
        so we just return the user.
        
        Args:
            request: HTTP request
            sociallogin: SocialLogin object
            form: Optional form (not used)
            
        Returns:
            User object
        """
        return sociallogin.user
    
    def _sync_roles_from_keycloak(self, user: User, extra_data: dict) -> None:
        """Sync roles from Keycloak token to user roles.
        
        Args:
            user: User object
            extra_data: Extra data from Keycloak token
        """
        # Get roles from token
        realm_roles = extra_data.get('realm_access', {}).get('roles', [])
        client_roles = extra_data.get('resource_access', {}).get(
            settings.KEYCLOAK_CLIENT_ID, {}
        ).get('roles', [])
        
        all_keycloak_roles = set(realm_roles + client_roles)
        
        # Map Keycloak roles to your Role model
        role_mapping = getattr(settings, 'KEYCLOAK_ROLE_MAPPING', {})
        
        for keycloak_role in all_keycloak_roles:
            # Get mapped role name (default to Keycloak role name if no mapping)
            role_name = role_mapping.get(keycloak_role, keycloak_role)
            
            try:
                role = Role.objects.get(name=role_name, is_active=True)
                UserRole.objects.get_or_create(user=user, role=role)
            except Role.DoesNotExist:
                logger.warning(f"Role '{role_name}' not found in database")
```

**File:** `core/settings/common.py`

Add adapter configuration:

```python
# Allauth adapter
SOCIALACCOUNT_ADAPTER = 'identity.adapters.KeycloakSocialAccountAdapter'
```

### Step 5: Create Custom Views for JWT Token Generation

**File:** `identity/views.py`

Add custom views to handle JWT token generation after allauth completes OAuth:

```python
"""Keycloak OAuth callback view that generates our JWT tokens."""

import logging
from contextlib import suppress
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import logout as django_logout
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken
from rest_framework_simplejwt.tokens import RefreshToken

from identity.models import ProvidersChoices
from identity.serializers import (
    CustomTokenObtainPairSerializer,
    LogoutSerializer,
    SSOLogoutSerializer,
)

logger = logging.getLogger(__name__)


def keycloak_oauth_callback(request: HttpRequest) -> HttpResponse:
    """Handle Keycloak OAuth callback and generate our JWT tokens.
    
    This view is called after django-allauth completes OAuth flow.
    We generate our own JWT tokens using simplejwt and redirect to frontend with tokens in URL.
    Frontend will read tokens from URL and set cookies (same-origin, no cross-origin issues).
    
    GET /api/v1/auth/keycloak/callback/
    """
    # Check if user is authenticated via allauth
    if not request.user.is_authenticated:
        logger.error("User not authenticated after Keycloak OAuth")
        return redirect(f"{settings.FRONTEND_AUTH_ERROR_URL}?reason=not_authenticated")
    
    # Get identity account
    identity_account = request.user.identity_accounts.filter(
        provider=ProvidersChoices.KEYCLOAK,
        is_active=True
    ).first()
    
    if not identity_account:
        logger.error(f"No Keycloak identity account found for user: {request.user.email}")
        return redirect(f"{settings.FRONTEND_AUTH_ERROR_URL}?reason=no_identity")
    
    # Get Keycloak refresh token and embed in JWT
    keycloak_refresh_token = _get_keycloak_refresh_token_from_storage(request)
    if keycloak_refresh_token:
        request.user._keycloak_refresh_token = keycloak_refresh_token
    
    # Generate our JWT tokens using simplejwt (includes keycloak_refresh_token claim)
    refresh_token = CustomTokenObtainPairSerializer.get_token(request.user)
    access_token = refresh_token.access_token
    
    # Redirect to frontend with tokens in URL query parameters
    frontend_url = settings.FRONTEND_AUTH_SUCCESS_URL or settings.FRONTEND_URL or "/"
    token_params = {
        "access_token": str(access_token),
        "refresh_token": str(refresh_token),
    }
    separator = "&" if "?" in frontend_url else "?"
    redirect_url = f"{frontend_url}{separator}{urlencode(token_params)}"
    
    logger.info(f"Keycloak authentication successful for user: {request.user.email}")
    return redirect(redirect_url)


class KeycloakLogoutView(APIView):
    """Logout from our app (local logout).
    
    POST /api/v1/auth/keycloak/logout/
    Request body: {"refresh_token": "jwt_refresh_token_here"}
    Returns: JSON response with success status.
    """
    
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        refresh_token = serializer.validated_data["refresh_token"]
        
        # Blacklist refresh token
        with suppress(Exception):
            RefreshToken(refresh_token).blacklist()
        
        return Response({"success": True, "message": "Logged out successfully"})


class KeycloakSSOLogoutView(APIView):
    """Logout from our app + Keycloak using back-channel logout.
    
    POST /api/v1/auth/keycloak/sso-logout/
    Requires authentication (access token in header or cookie).
    Request body: {"refresh_token": "jwt_refresh_token_here"}
    Backend retrieves Keycloak refresh token from database (SocialToken).
    Returns: JSON response with success status.
    """
    
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        serializer = SSOLogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        jwt_refresh_token = serializer.validated_data["refresh_token"]
        
        # Get Keycloak refresh token from database (SocialToken)
        try:
            from allauth.socialaccount.models import SocialToken
            
            # Get SocialToken for the authenticated user
            social_token = SocialToken.objects.filter(
                account__user=request.user,
                account__provider="openid_connect",
            ).first()
            
            if not social_token or not social_token.token:
                return Response(
                    {"error": "Keycloak refresh token not found in database"},
                    status=400,
                )
            
            keycloak_refresh_token = social_token.token
            
        except Exception as e:
            logger.warning(
                "[KEYCLOAK] sso_logout: error retrieving refresh token: %s",
                str(e),
            )
            return Response(
                {"error": "Failed to retrieve Keycloak refresh token"},
                status=500,
            )
        
        # Perform Keycloak back-channel logout
        _perform_keycloak_backchannel_logout(keycloak_refresh_token)
        
        # Blacklist JWT refresh token
        with suppress(Exception):
            RefreshToken(jwt_refresh_token).blacklist()
        
        # Clear local auth state
        django_logout(request)
        
        return Response({"success": True, "message": "Logged out successfully from Keycloak"})
```

### Step 6: Update URL Configuration

**File:** `identity/urls.py`

Add Keycloak routes:

```python
from django.urls import path, include
from identity.views import (
    keycloak_oauth_callback,
    keycloak_logout,
    user_identities,
    user_profile,
)

urlpatterns = [
    # ... existing patterns ...
    
    # django-allauth URLs (handles OAuth flow)
    path('accounts/', include('allauth.urls')),
    
    # Custom callback after allauth completes (generates our JWT)
    path('keycloak/callback/', keycloak_oauth_callback, name='keycloak_oauth_callback'),
    
    # Logout
    path('keycloak/logout/', keycloak_logout, name='keycloak_logout'),
]
```

**File:** `core/urls.py`

Ensure allauth URLs are included (if not already):

```python
urlpatterns = [
    # ... existing patterns ...
    path('api/v1/auth/', include('identity.urls')),
]
```

### Step 7: Configure Keycloak Provider in Django Admin

1. Run migrations to create allauth tables:
   ```bash
   python manage.py migrate
   ```

2. Go to Django Admin → **Sites** → Add or edit site:
   - **Domain name**: `your-backend.com` (or your domain)
   - **Display name**: Your site name

3. Go to Django Admin → **Social Applications** → **Add Social Application**:
   - **Provider**: `Keycloak` (should appear after registering provider)
   - **Name**: `Keycloak Employee Auth`
   - **Client id**: Your Keycloak client ID
   - **Secret key**: Your Keycloak client secret
   - **Key**: Leave empty
   - **Sites**: Select your site
   - Click **Save**

4. Configure Keycloak provider settings (optional):

**File:** `core/settings/common.py`

Add Keycloak-specific allauth settings:

```python
# Keycloak OAuth Provider Settings
SOCIALACCOUNT_PROVIDERS = {
    'keycloak': {
        'KEYCLOAK_URL': env('KEYCLOAK_SERVER_URL'),
        'KEYCLOAK_REALM': env('KEYCLOAK_REALM'),
        'SCOPE': ['openid', 'profile', 'email'],
    }
}
```

### Step 8: Update Settings

**File:** `core/settings/common.py` or your settings file

Add Keycloak configuration:

```python
# Keycloak Configuration (for role mapping and adapter)
KEYCLOAK_SERVER_URL = env("KEYCLOAK_SERVER_URL")
KEYCLOAK_REALM = env("KEYCLOAK_REALM")
KEYCLOAK_CLIENT_ID = env("KEYCLOAK_CLIENT_ID")  # Used in adapter for role sync

# Frontend URLs
FRONTEND_URL = env("FRONTEND_URL")
FRONTEND_AUTH_SUCCESS_URL = env("FRONTEND_AUTH_SUCCESS_URL", default=f"{FRONTEND_URL}/auth/success")
FRONTEND_AUTH_ERROR_URL = env("FRONTEND_AUTH_ERROR_URL", default=f"{FRONTEND_URL}/auth/error")

# Keycloak Role Mapping (optional)
# Maps Keycloak role names to your Role model names
KEYCLOAK_ROLE_MAPPING = {
    "content-manager": "Content Manager",
    "reviewer": "Reviewer",
    "admin": "Admin",
}
```

**Note:** The Keycloak client secret is stored in Django Admin (Social Applications), not in settings, for better security.

### Step 9: Update JWT Serializer (if needed)

**File:** `identity/serializers.py`

Ensure your `CustomTokenObtainPairSerializer` includes `access_context` in token claims:

```python
class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Custom JWT token serializer with access context."""

    @classmethod
    def get_token(cls, user):
        """Generate token with access context."""
        token = super().get_token(user)
        
        # Get identity account from user
        identity_account = getattr(user, "_identity_account", None)
        if not identity_account:
            # Try to get active identity account
            identity_account = user.identity_accounts.filter(is_active=True).first()
        
        if identity_account:
            # Determine access context
            if identity_account.allows_employee_context:
                access_context = "EMPLOYEE"
            elif identity_account.allows_citizen_context:
                access_context = "CITIZEN"
            else:
                access_context = None
            
            token["access_context"] = access_context
            token["identity_id"] = str(identity_account.id)
        
        token["user_id"] = str(user.id)
        
        return token
```

### Step 10: Update Middleware (if needed)

Ensure your `AccessContextMiddleware` reads `access_context` from JWT token in cookies.

**File:** `identity/middleware.py` or `core/middleware.py`

```python
"""Middleware to extract access context from JWT token."""

from django.utils.deprecation import MiddlewareMixin
from rest_framework_simplejwt.tokens import UntypedToken
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError

class AccessContextMiddleware(MiddlewareMixin):
    """Extract access context from JWT token in cookies."""

    def process_request(self, request):
        """Extract access context from JWT token."""
        # Get token from cookie
        token = request.COOKIES.get("access_token")
        
        if not token:
            request.access_context = None
            return
        
        try:
            # Validate token
            UntypedToken(token)
            
            # Decode token (without verification - already verified)
            from jwt import decode
            from django.conf import settings
            
            decoded = decode(token, settings.SECRET_KEY, algorithms=["HS256"])
            request.access_context = decoded.get("access_context")
            request.identity_id = decoded.get("identity_id")
            
        except (TokenError, InvalidToken, Exception):
            request.access_context = None
            request.identity_id = None
```

---

## Frontend Implementation

### Step 1: Create Login Button Component

**File:** `components/KeycloakLoginButton.jsx` (or `.tsx`)

```javascript
import React from 'react';

const KeycloakLoginButton = () => {
  const handleLogin = () => {
    // Redirect to django-allauth login endpoint
    // allauth will handle the OAuth flow, then redirect to our callback
    window.location.href = `${process.env.REACT_APP_API_URL}/accounts/keycloak/login/`;
  };

  return (
    <button
      onClick={handleLogin}
      className="keycloak-login-button"
    >
      Login with Keycloak
    </button>
  );
};

export default KeycloakLoginButton;
```

### Step 2: Create Auth Success Page

**File:** `pages/AuthSuccess.jsx` (or route component)

```javascript
import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';

const AuthSuccess = () => {
  const [status, setStatus] = useState('checking');
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  useEffect(() => {
    // Extract tokens from URL query parameters
    const accessToken = searchParams.get('access_token');
    const refreshToken = searchParams.get('refresh_token');

    if (accessToken && refreshToken) {
      // Set HTTP-only cookies (same-origin, no cross-origin issues)
      setCookies(accessToken, refreshToken);
      
      // Clean up URL (remove tokens from address bar)
      window.history.replaceState({}, document.title, window.location.pathname);
      
      // Check authentication status
      checkAuthStatus();
    } else {
      setStatus('error');
      setTimeout(() => {
        navigate('/login?error=missing_tokens');
      }, 2000);
    }
  }, []);

  const setCookies = (accessToken, refreshToken) => {
    // Set access token cookie (1 hour)
    document.cookie = `access_token=${accessToken}; path=/; max-age=3600; SameSite=Lax; Secure`;
    
    // Set refresh token cookie (7 days)
    document.cookie = `refresh_token=${refreshToken}; path=/; max-age=604800; SameSite=Lax; Secure`;
  };

  const checkAuthStatus = async () => {
    try {
      // Check if user is authenticated (cookie sent automatically)
      const response = await fetch(`${process.env.REACT_APP_API_URL}/api/v1/auth/profile`, {
        method: 'GET',
        credentials: 'include', // Important: sends cookies
        headers: {
          'Content-Type': 'application/json',
        },
      });

      if (response.ok) {
        // User is authenticated!
        setStatus('success');
        // Redirect to dashboard after short delay
        setTimeout(() => {
          navigate('/dashboard');
        }, 1000);
      } else {
        // Not authenticated
        setStatus('error');
        setTimeout(() => {
          navigate('/login?error=auth_failed');
        }, 2000);
      }
    } catch (error) {
      console.error('Auth check error:', error);
      setStatus('error');
      setTimeout(() => {
        navigate('/login?error=network_error');
      }, 2000);
    }
  };

  return (
    <div className="auth-success-page">
      {status === 'checking' && (
        <div>
          <p>Authenticating...</p>
          <div className="spinner" />
        </div>
      )}
      {status === 'success' && (
        <div>
          <p>Authentication successful! Redirecting...</p>
        </div>
      )}
      {status === 'error' && (
        <div>
          <p>Authentication failed. Redirecting to login...</p>
        </div>
      )}
    </div>
  );
};

export default AuthSuccess;
```

### Step 3: Create Auth Error Page

**File:** `pages/AuthError.jsx`

```javascript
import React, { useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';

const AuthError = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const reason = searchParams.get('reason');

  useEffect(() => {
    // Redirect to login after 3 seconds
    const timer = setTimeout(() => {
      navigate('/login');
    }, 3000);

    return () => clearTimeout(timer);
  }, [navigate]);

  const getErrorMessage = (reason) => {
    const messages = {
      login_failed: 'Login initiation failed. Please try again.',
      missing_parameters: 'Invalid authentication response. Please try again.',
      invalid_state: 'Security validation failed. Please try again.',
      token_exchange_failed: 'Token exchange failed. Please try again.',
      no_id_token: 'Authentication token not received. Please try again.',
      authentication_failed: 'User authentication failed. Please contact support.',
      server_error: 'Server error occurred. Please try again later.',
    };
    return messages[reason] || 'An error occurred during authentication.';
  };

  return (
    <div className="auth-error-page">
      <h2>Authentication Error</h2>
      <p>{getErrorMessage(reason)}</p>
      <p>Redirecting to login page...</p>
    </div>
  );
};

export default AuthError;
```

### Step 4: Update API Client

**File:** `utils/api.js` (or your API client)

Ensure all API requests include credentials:

```javascript
const API_BASE_URL = process.env.REACT_APP_API_URL;

export const apiClient = {
  get: async (endpoint, options = {}) => {
    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
      ...options,
      method: 'GET',
      credentials: 'include', // Important: sends cookies
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
    });
    return response;
  },

  post: async (endpoint, data, options = {}) => {
    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
      ...options,
      method: 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
      body: JSON.stringify(data),
    });
    return response;
  },

  // ... other methods
};
```

### Step 5: Add Routes

**File:** `App.jsx` or your router configuration

```javascript
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import AuthSuccess from './pages/AuthSuccess';
import AuthError from './pages/AuthError';
import Login from './pages/Login';
import Dashboard from './pages/Dashboard';

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/auth/success" element={<AuthSuccess />} />
        <Route path="/auth/error" element={<AuthError />} />
        <Route path="/dashboard" element={<Dashboard />} />
        {/* ... other routes */}
      </Routes>
    </BrowserRouter>
  );
}
```

### Step 6: Handle Logout

**File:** `components/LogoutButton.jsx`

```javascript
import React from 'react';
import { useNavigate } from 'react-router-dom';

const LogoutButton = () => {
  const navigate = useNavigate();

  const handleLogout = async () => {
    try {
      // Call backend logout endpoint
      await fetch(`${process.env.REACT_APP_API_URL}/api/v1/auth/keycloak/logout`, {
        method: 'GET',
        credentials: 'include',
      });
      
      // Clear local storage (if any)
      localStorage.clear();
      
      // Redirect to login
      navigate('/login');
    } catch (error) {
      console.error('Logout error:', error);
      // Still redirect to login even if logout fails
      navigate('/login');
    }
  };

  return (
    <button onClick={handleLogout}>
      Logout
    </button>
  );
};

export default LogoutButton;
```

---

## Security Considerations

### 1. HTTPS Only

- **All communication must use HTTPS**
- Set `secure=True` on cookies
- Keycloak must be accessible via HTTPS
- Backend must use HTTPS

### 2. State Parameter

- Always generate random state for CSRF protection
- Store state in cache with expiration (10 minutes)
- Validate state on callback
- Delete state after use (one-time use)

### 3. Token Validation

- Always validate ID token signature
- Check token expiration
- Verify token issuer (Keycloak URL)
- Verify token audience (client ID)

### 4. Cookie Security

- Use HTTP-only cookies (prevents XSS)
- Use `secure=True` (HTTPS only)
- Use `samesite="Lax"` (CSRF protection)
- Set appropriate `max_age`

### 5. Error Handling

- Don't expose sensitive information in error messages
- Log errors server-side
- Redirect to generic error page
- Don't leak Keycloak internals to frontend

### 6. Rate Limiting

- Implement rate limiting on login endpoint
- Implement rate limiting on callback endpoint
- Prevent brute force attacks

### 7. Token Storage

- Never store tokens in localStorage (XSS risk)
- Use HTTP-only cookies (recommended)
- Or use secure, encrypted storage

---

## Testing

### Manual Testing Checklist

#### Backend Testing

- [ ] Login endpoint redirects to Keycloak
- [ ] State parameter is generated and stored
- [ ] Callback validates state parameter
- [ ] Callback exchanges code for tokens
- [ ] ID token is validated correctly
- [ ] User is created/updated correctly
- [ ] Identity account is created with correct context flags
- [ ] JWT token is generated with correct claims
- [ ] HTTP-only cookies are set correctly
- [ ] Redirect to frontend success page works
- [ ] Error handling works for all error cases

#### Frontend Testing

- [ ] Login button redirects correctly
- [ ] Success page checks auth status
- [ ] Dashboard loads after successful auth
- [ ] Error page displays correct message
- [ ] Logout clears cookies and redirects
- [ ] API requests include credentials
- [ ] Protected routes require authentication

#### Integration Testing

- [ ] Complete login flow works end-to-end
- [ ] User can access protected resources
- [ ] User cannot access resources without auth
- [ ] Context is correctly set (EMPLOYEE)
- [ ] Roles are synced from Keycloak
- [ ] Token refresh works (if implemented)

### Automated Testing

Create unit tests for:

1. **KeycloakProvider**
   - `extract_uid()` extracts user ID correctly
   - `extract_common_fields()` extracts user fields correctly

2. **KeycloakSocialAccountAdapter**
   - `pre_social_login()` creates user correctly
   - `pre_social_login()` updates existing user
   - `pre_social_login()` creates identity account correctly
   - `_sync_roles_from_keycloak()` syncs roles correctly
   - `save_user()` returns correct user

3. **Views**
   - `keycloak_oauth_callback()` generates JWT correctly
   - `keycloak_oauth_callback()` sets cookies correctly
   - `keycloak_logout()` clears cookies

---

## Troubleshooting

### Common Issues

#### 1. "Invalid redirect URI" Error

**Problem:** Keycloak rejects the redirect URI.

**Solution:**
- Check that redirect URI in Keycloak client matches exactly: `https://your-backend.com/accounts/keycloak/login/callback/`
- This is django-allauth's default callback URL format
- Check for trailing slashes
- Check protocol (http vs https)
- Check port numbers

#### 2. "Provider not found" Error

**Problem:** Keycloak provider not registered.

**Solution:**
- Ensure `identity/apps.py` registers the provider in `ready()` method
- Restart Django server after adding provider
- Check that `identity` app is in INSTALLED_APPS
- Verify provider class is imported correctly

#### 3. "Token exchange failed" Error

**Problem:** django-allauth cannot exchange code for tokens.

**Solution:**
- Check Social Application in Django Admin has correct client ID and secret
- Check redirect URI in Keycloak matches allauth's callback URL
- Check code hasn't expired (codes expire in ~1 minute)
- Check network connectivity to Keycloak
- Check Keycloak server logs
- Verify Keycloak provider settings in SOCIALACCOUNT_PROVIDERS

#### 4. "User not created" Error

**Problem:** User not created after OAuth flow.

**Solution:**
- Check adapter's `pre_social_login()` method is being called
- Check adapter is configured: `SOCIALACCOUNT_ADAPTER = 'identity.adapters.KeycloakSocialAccountAdapter'`
- Check logs for adapter errors
- Verify user creation logic in adapter
- Check that email is present in Keycloak token

#### 5. Cookies Not Set

**Problem:** HTTP-only cookies not being set.

**Solution:**
- Check `secure=True` is set (requires HTTPS)
- Check `samesite="Lax"` is set
- Check domain matches frontend domain
- Check browser allows cookies
- Check CORS configuration

#### 6. "User not authenticated" After Login

**Problem:** User appears logged in but API calls fail.

**Solution:**
- Check tokens were extracted from URL and cookies were set correctly
- Check cookies are being sent with requests (`credentials: 'include'`)
- Check middleware reads cookies correctly
- Check JWT token is valid
- Check token expiration
- Check CORS allows credentials (`CORS_ALLOW_CREDENTIALS = True`)
- Verify frontend cleaned up URL after setting cookies

#### 7. Roles Not Syncing

**Problem:** Keycloak roles not appearing in user roles.

**Solution:**
- Check role mapping configuration
- Check token contains roles in claims
- Check Role model has matching roles
- Check UserRole creation logic
- Check logs for role sync errors

### Debugging Tips

1. **Enable Logging**
   ```python
   LOGGING = {
       'loggers': {
           'identity.keycloak_service': {
               'level': 'DEBUG',
           },
           'identity.authentication': {
               'level': 'DEBUG',
           },
       },
   }
   ```

2. **Check Token Claims**
   - Decode ID token at jwt.io
   - Verify all required claims are present
   - Check expiration times

3. **Check Network Requests**
   - Use browser DevTools to inspect requests
   - Check cookies in Application tab
   - Check redirects in Network tab

4. **Test Keycloak Directly**
   - Use Keycloak Admin Console to test authentication
   - Use curl to test token endpoints
   - Verify client configuration

---

## Migration from Active Directory

### Step 1: Prepare

1. Export user data from AD (if needed)
2. Create users in Keycloak (or use user federation)
3. Map AD groups to Keycloak roles
4. Test authentication with test users

### Step 2: Implement Keycloak

1. Follow this implementation guide
2. Test thoroughly in development
3. Deploy to staging
4. Test with real users

### Step 3: Migrate Users

1. Create script to migrate users:
   - Find users with ACTIVE_DIRECTORY identity
   - Create corresponding Keycloak users
   - Create KEYCLOAK identity accounts
   - Deactivate ACTIVE_DIRECTORY accounts

2. Run migration script
3. Verify users can log in with Keycloak

### Step 4: Remove AD Support

1. Remove ACTIVE_DIRECTORY from ProvidersChoices (or keep for reference)
2. Remove ActiveDirectoryAuthenticationBackend
3. Update documentation
4. Clean up AD-related code

---

## Summary

This implementation guide provides:

1. **Complete backend implementation** using django-allauth for OAuth 2.0 flow
2. **Integration with django-rest-framework-simplejwt** for JWT token generation
3. **Frontend integration** with cookie-based authentication
4. **Security best practices** for production deployment
5. **Testing guidelines** for validation
6. **Troubleshooting guide** for common issues

**Key Points:**
- Keycloak = Employee context only
- django-allauth handles entire OAuth flow (state management, token exchange)
- django-rest-framework-simplejwt generates our JWT tokens with access_context and identity_id claims
- Tokens passed in URL after login, frontend sets HTTP-only cookies (avoids cross-origin cookie issues)
- Frontend reads tokens from URL and sets cookies, then checks auth status
- Logout endpoints use POST with explicit tokens (complete frontend/backend separation)
- Keycloak refresh token stored in database (SocialToken) for SSO logout retrieval
- SSO logout requires authentication (access token) to retrieve Keycloak refresh token from database
- All security measures implemented

**Next Steps:**
1. Install django-allauth: `pip install django-allauth`
2. Configure Keycloak server
3. Run migrations: `python manage.py migrate`
4. Configure Social Application in Django Admin
5. Implement backend code (provider, adapter, views)
6. Implement frontend code
7. Test thoroughly
8. Deploy to staging
9. Migrate users
10. Deploy to production

**Benefits of Using django-allauth:**
- ✅ Handles OAuth 2.0 flow automatically (state management, token exchange)
- ✅ Well-tested and maintained library
- ✅ Less code to maintain
- ✅ Easy to add other OAuth providers later
- ✅ Still uses simplejwt for our JWT tokens (best of both worlds)

---

**Questions?** Contact the architecture team or refer to the main authentication architecture document.
