# Authentication & Authorization Architecture

**Last Updated:** December 2025  
**Purpose:** This document explains the authentication and authorization system design. Read this if you need to understand how users authenticate, how permissions work, or why certain design decisions were made.

---

## Table of Contents

1. [The Core Problem](#the-core-problem)
2. [Our Solution in One Sentence](#our-solution-in-one-sentence)
3. [Key Concepts](#key-concepts)
4. [Database Models](#database-models)
5. [How Authentication Works](#how-authentication-works)
6. [How Authorization Works](#how-authorization-works)
7. [Why We Made These Decisions](#why-we-made-these-decisions)
8. [Common Scenarios](#common-scenarios)

---

## The Core Problem

We needed to build a system where:

1. **One person can be both an employee AND a citizen**

   - Example: Ahmed works for the government (employee) but also needs to submit services as a citizen
   - We cannot create duplicate user accounts - this breaks audit trails and creates confusion

2. **Different authentication methods for different roles**

   - Citizens authenticate via: Government IDP (OAuth) or Local registration
   - Employees authenticate via: Active Directory (LDAP)
   - Same person might use different methods at different times

3. **Strict separation of capabilities**

   - Employee permissions (content management, approvals) should NOT work when logged in as citizen
   - Citizen capabilities (service submission) should NOT work when logged in as employee
   - Super Admin should NOT be able to modify citizen capabilities

4. **Future-proof for SSO and new providers**
   - System should easily support new authentication providers
   - Should not require code changes when adding new providers

---

## Our Solution in One Sentence

**One canonical User per person, multiple IdentityProviderAccounts for authentication methods, access context determined at login and enforced via JWT claims, with strict separation between citizen capabilities (rule-based) and employee capabilities (RBAC).**

---

## Key Concepts

### 1. User (The Person)

**What it is:** The canonical representation of a human being in the system.

**Key points:**

- One User record = One person
- All business logic references User, never IdentityProviderAccount
- User has roles and permissions (for employee capabilities)
- User has public capabilities (for citizen capabilities)

**Example:**

```
Ahmed Ali → User(id="abc-123", full_name="Ahmed Ali", email="ahmed@example.com")
```

### 2. IdentityProviderAccount (How They Log In)

**What it is:** Represents an authentication method linked to a User.

**Key points:**

- One User can have multiple IdentityProviderAccounts
- Each account represents a different way to authenticate
- Each account has context eligibility flags (`allows_citizen_context`, `allows_employee_context`)
- Context is determined when user logs in via this identity

**Example:**

```
Ahmed's User has:
├── IdentityAccount #1: ACTIVE_DIRECTORY
│   └── allows_employee_context = True
│   └── allows_citizen_context = False
│
└── IdentityAccount #2: GOV_IDP
    └── allows_citizen_context = True
    └── allows_employee_context = False
```

### 3. Access Context (Critical!)

**What it is:** The "mode" the user is operating in right now.

**Two contexts:**

- **CITIZEN**: User is acting as a citizen (can submit services, access public data)
- **EMPLOYEE**: User is acting as an employee (can manage content, approve requests)

**Key points:**

- Context is determined at login based on which IdentityProviderAccount was used
- Context is stored in JWT token claims (cannot be modified by user)
- Context is enforced on every request via middleware
- User can only use capabilities that match their current context

**Example:**

```
Ahmed logs in via ACTIVE_DIRECTORY → Context = EMPLOYEE
→ Can create content nodes ✅
→ Cannot submit citizen services ❌

Ahmed logs in via GOV_IDP → Context = CITIZEN
→ Can submit citizen services ✅
→ Cannot create content nodes ❌
```

### 4. Public Capabilities (Citizen Powers)

**What it is:** Special powers for public users, stored separately from User model.

**Key points:**

- Examples: RESEARCHER capability
- NOT managed by Super Admin (workflow-based only)
- Stored in `PublicCapability` model
- Checked via business rules, not RBAC

**Why separate table?**

- Prevents Super Admin from arbitrarily granting citizen powers
- Enforces business rules and workflows
- Clear separation from employee permissions

### 5. Roles & Permissions (Employee Powers)

**What it is:** Traditional RBAC system for employees.

**Key points:**

- Roles: Groups of permissions (e.g., "Content Manager", "Approver")
- Permissions: Specific actions (e.g., "content.create", "content.approve")
- Managed by Super Admin
- Only applies in EMPLOYEE context

---

## Database Models

### User Model

```python
class User(AbstractBaseUser, PermissionsMixin, BaseModel):
    """
    The canonical person in the system.

    - One User = One person
    - Has email, full_name, phone_number
    - Has roles/permissions (for employee capabilities)
    - Referenced by all business logic
    """
    email = EmailField(unique=True, null=True)
    full_name = CharField(max_length=255)
    # ... other fields
```

**Why this design?**

- Single source of truth for a person
- All business data (service applications, content changes) references User
- Enables unified audit trail

### IdentityProviderAccount Model

```python
class IdentityProviderAccount(BaseModel):
    """
    Authentication method linked to a User.

    - One User can have multiple identities
    - Each identity = one way to log in
    - Context eligibility flags determine what context this identity provides
    """
    user = ForeignKey(User)
    provider = CharField(choices=["LOCAL", "GOV_IDP", "ACTIVE_DIRECTORY"])
    external_user_id = CharField()  # ID from the provider
    allows_citizen_context = BooleanField()
    allows_employee_context = BooleanField()
    is_active = BooleanField()
```

**Why this design?**

- Separates "who you are" (User) from "how you log in" (Identity)
- Supports multiple authentication methods per person
- Flexible: can add new providers without changing User model

**Context Determination Logic:**

```python
def get_context(self) -> str:
    """Determine access context for this identity."""
    if self.allows_employee_context:
        return "EMPLOYEE"  # Employee context takes priority
    elif self.allows_citizen_context:
        return "CITIZEN"
    else:
        raise ValueError("Identity allows no context")
```

### PublicCapability Model

```python
class PublicCapability(BaseModel):
    """
    Citizen capabilities - NOT manageable by Super Admin.

    - Stored separately from User
    - Managed via workflows/business rules only
    - Examples: RESEARCHER capability
    """
    user = ForeignKey(User)
    capability_code = CharField(choices=["RESEARCHER"])
    verified = BooleanField()  # Workflow verification status
```

**Why this design?**

- Prevents Super Admin from arbitrarily granting citizen powers
- Enforces business rules and legal requirements
- Clear separation from employee permissions

### Role & Permission Models

```python
class Role(BaseModel):
    """Employee roles - managed by Super Admin."""
    name = CharField(unique=True)
    is_protected = BooleanField()  # System roles can't be deleted

class Permission(BaseModel):
    """Employee permissions - specific actions."""
    code = CharField(unique=True)  # e.g., "content.create"

class UserRole(BaseModel):
    """Links Users to Roles."""
    user = ForeignKey(User)
    role = ForeignKey(Role)

class RolePermission(BaseModel):
    """Links Roles to Permissions."""
    role = ForeignKey(Role)
    permission = ForeignKey(Permission)
```

**Why this design?**

- Traditional RBAC for employees
- Flexible: can create custom roles and permissions
- Only applies in EMPLOYEE context

---

## How Authentication Works

### Step-by-Step Flow

1. **User attempts to log in**

   ```
   POST /api/v1/auth/login/
   {
     "provider": "ACTIVE_DIRECTORY",
     "username": "ahmed.ali@government.jo",
     "password": "..."
   }
   ```

2. **Authentication backend verifies credentials**

   ```python
   # ActiveDirectoryBackend.authenticate()
   - Verify credentials with AD
   - Get or create User
   - Get or create IdentityProviderAccount
   - Return User with identity attached
   ```

3. **JWT token is generated with context in claims**

   ```python
   # CustomTokenObtainPairSerializer
   token = {
     'user_id': 'abc-123',
     'identity_id': 'xyz-456',
     'access_context': 'EMPLOYEE',  # From identity.allows_employee_context
     'exp': ...,
   }
   ```

4. **Token is returned to client**

   ```
   {
     "access": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
     "refresh": "..."
   }
   ```

5. **Client uses token in subsequent requests**

   ```
   Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
   ```

6. **Middleware extracts context from JWT**
   ```python
   # AccessContextMiddleware
   - Validate JWT signature (prevents tampering)
   - Extract access_context from claims
   - Attach to request: request.access_context = "EMPLOYEE"
   ```

### Why JWT?

- **No database lookup**: Context is in token, no DB query needed
- **Tamper-proof**: Signature validation prevents claim modification
- **Stateless**: Works across multiple servers
- **Performance**: Fast, no session storage needed

---

## How Authorization Works

### Employee Capabilities (RBAC)

```python
# Check if user has permission AND is in employee context
if request.access_context == "EMPLOYEE":
    if user.has_perm("content.create"):
        # Allow
    else:
        # Deny
else:
    # Deny - wrong context
```

**Flow:**

1. Check `request.access_context == "EMPLOYEE"`
2. Check `user.has_perm("permission.code")` (via UserRole → Role → RolePermission)
3. If both true → Allow

### Citizen Capabilities (Rule-Based)

```python
# Check if user has capability AND is in citizen context
if request.access_context == "CITIZEN":
    if PublicCapability.objects.filter(
        user=user,
        capability_code="RESEARCHER",
        verified=True
    ).exists():
        # Allow researcher actions
    else:
        # Regular citizen actions only
else:
    # Deny - wrong context
```

**Flow:**

1. Check `request.access_context == "CITIZEN"`
2. Check `PublicCapability` table for specific capability
3. If both true → Allow

### Why This Separation?

- **Citizen capabilities**: Legal/business entitlements, not admin-configurable
- **Employee capabilities**: Administrative permissions, managed by Super Admin
- **Prevents privilege leakage**: Employee permissions don't work in citizen context

---

## Why We Made These Decisions

### 1. Why One User Table Instead of Two?

**Decision:** One `User` table for both employees and citizens.

**Why:**

- Employees ARE citizens in real life
- Avoids duplicate accounts and split audit trails
- Unified business logic (service applications reference User, not role)
- Easier to merge accounts if needed

**Alternative considered:** Separate `EmployeeUser` and `CitizenUser` tables  
**Why rejected:** Creates duplicate data, makes it impossible to track one person's full activity

### 2. Why IdentityProviderAccount Separate from User?

**Decision:** Separate table for authentication methods.

**Why:**

- One person can authenticate multiple ways
- Adding new providers doesn't require User model changes
- Clear separation: User = who, Identity = how
- Supports future SSO requirements

**Example:**

```
Ahmed has:
- AD identity (for work)
- Gov IDP identity (for citizen services)
- Local identity (backup)
All linked to same User record
```

### 3. Why Context-Based Access Instead of Role on Identity?

**Decision:** Context determined by identity eligibility flags, not stored role field.

**Why:**

- More flexible: one identity could theoretically allow both contexts
- Provider-specific: AD always = employee, Gov IDP always = citizen
- Future-proof: can add identities that allow both contexts if needed

**How it works:**

- At login, check `identity.allows_employee_context` and `identity.allows_citizen_context`
- Determine context (employee takes priority)
- Store in JWT claim
- Enforce on every request

### 4. Why PublicCapability Separate Table?

**Decision:** Citizen capabilities in separate table, not in User model.

**Why:**

- Prevents Super Admin from modifying citizen capabilities
- Enforces business rules and workflows
- Clear separation from employee permissions
- Can have multiple capabilities per user (future expansion)

**Security:**

- No admin interface for PublicCapability
- Only created via workflows/business logic
- Super Admin cannot grant researcher status arbitrarily

### 5. Why JWT Instead of Sessions?

**Decision:** JWT tokens with context in claims.

**Why:**

- Performance: No database lookup for context
- Security: Signature prevents claim tampering
- Stateless: Works across multiple servers
- Scalable: No session storage needed

**How security works:**

- Token is signed with SECRET_KEY
- Any modification invalidates signature
- Server validates signature on every request
- User cannot modify claims without invalidating token

---

## Common Scenarios

### Scenario 1: Employee Submits Service as Citizen

**Setup:**

- Ahmed is an employee (has AD identity)
- Ahmed also has Gov IDP identity (citizen)

**Flow:**

1. Ahmed logs in via Gov IDP → Context = CITIZEN
2. Ahmed submits service application → ✅ Allowed (citizen context)
3. Ahmed tries to create content node → ❌ Denied (wrong context)

**Key point:** Same User, different context = different capabilities

### Scenario 2: Employee Manages Content

**Setup:**

- Ahmed is an employee with "Content Manager" role

**Flow:**

1. Ahmed logs in via AD → Context = EMPLOYEE
2. Ahmed creates content node → ✅ Allowed (has permission + correct context)
3. Ahmed submits service application → ❌ Denied (wrong context)

**Key point:** Employee permissions only work in employee context

### Scenario 3: Researcher Submits Special Service

**Setup:**

- Ahmed is a citizen with RESEARCHER capability

**Flow:**

1. Ahmed logs in via Gov IDP → Context = CITIZEN
2. System checks PublicCapability → RESEARCHER found, verified=True
3. Ahmed submits researcher-only service → ✅ Allowed

**Key point:** Researcher capability is rule-based, not permission-based

### Scenario 4: Super Admin Tries to Grant Researcher Status

**Setup:**

- Super Admin wants to grant researcher status to user

**Flow:**

1. Super Admin goes to Django Admin
2. Tries to create PublicCapability → ❌ No admin interface (or read-only)
3. Must use workflow/business logic to grant capability

**Key point:** Super Admin cannot arbitrarily modify citizen capabilities

---

## Key Takeaways

1. **One User = One Person**

   - All business logic references User
   - Multiple identities per user are just authentication methods

2. **Context is King**

   - Context determines what you can do
   - Context is in JWT (cannot be modified)
   - Context is enforced on every request

3. **Strict Separation**

   - Citizen capabilities: Rule-based, workflow-managed
   - Employee capabilities: RBAC, Super Admin managed
   - Never mix contexts

4. **Future-Proof**
   - Adding new auth providers: Just create new IdentityProviderAccount
   - Adding new capabilities: Add to PublicCapability or Permission
   - No User model changes needed

---

## Questions You Might Have

### Q: Can a user have both citizen and employee identities?

**A:** Yes! That's the whole point. One User can have:

- AD identity (employee context)
- Gov IDP identity (citizen context)
- Local identity (citizen context)

### Q: What if an identity allows both contexts?

**A:** Currently, identities are provider-specific:

- AD → employee only
- Gov IDP → citizen only
- Local → citizen only

If you need an identity that allows both, the `get_context()` method would need logic to determine which context to use (or user choice).

### Q: How do you prevent privilege leakage?

**A:** Context enforcement:

- JWT contains context claim (cannot be modified)
- Middleware validates context on every request
- Permission checks also verify context matches

### Q: What happens if a user loses their identity account?

**A:** They can use another identity account linked to the same User. All their data (service applications, etc.) is still there because it references User, not Identity.

### Q: Can Super Admin see citizen capabilities?

**A:** Yes, they can see them (read-only or via separate interface), but they cannot modify them. Only workflows/business logic can grant/revoke citizen capabilities.

---

## Implementation Notes

### JWT Token Structure

```json
{
  "user_id": "abc-123",
  "identity_id": "xyz-456",
  "access_context": "EMPLOYEE",
  "exp": 1234567890,
  "iat": 1234567890
}
```

### Middleware Flow

```
Request → JWT Validation → Extract Context → Attach to Request → View
```

### Permission Check Pattern

```python
# In views
if request.access_context != "EMPLOYEE":
    raise PermissionDenied("Employee context required")

if not user.has_perm("content.create"):
    raise PermissionDenied("Permission required")
```

---

## Future Considerations

1. **Token Refresh**: Preserve context in refresh token
2. **Token Blacklist**: If you need token revocation
3. **Context Switching**: If you want users to switch contexts without re-login
4. **Multi-Factor Auth**: Can be added to IdentityProviderAccount
5. **SSO Integration**: New providers just need new IdentityProviderAccount records

---

**Remember:** This architecture prioritizes security, auditability, and separation of concerns. Every design decision was made to prevent privilege leakage and maintain clear boundaries between citizen and employee capabilities.
