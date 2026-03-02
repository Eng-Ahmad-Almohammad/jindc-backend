# RSA Encryption Setup Guide

This guide explains how to set up RSA encryption for sensitive fields (passwords, OTP codes) in the authentication endpoints.

## Overview

The system supports RSA encryption for sensitive fields to add an extra layer of security. When enabled, the frontend encrypts sensitive data (passwords, OTP codes) using a public RSA key before sending it to the backend. The backend decrypts it using the corresponding private key.

## Features

- **Automatic Detection**: The system automatically detects if data is encrypted (by `ENC:` prefix) and decrypts it
- **Backward Compatible**: If encryption is not configured or data is not encrypted, plaintext is accepted
- **Secure**: Uses RSA-OAEP padding with SHA-256 for secure encryption

## Setup Steps

### 1. Generate RSA Key Pair

Generate a 2048-bit RSA key pair:

```bash
# Generate private key
openssl genrsa -out rsa_private_key.pem 2048

# Generate public key (for frontend)
openssl rsa -in rsa_private_key.pem -pubout -out rsa_public_key.pem
```

### 2. Store Private Key Securely

**IMPORTANT**: The private key must be kept secure and never committed to version control.

**Option A: Store in secure location (recommended for production)**
```bash
# Store in a secure directory with restricted permissions
chmod 600 rsa_private_key.pem
# Move to secure location (e.g., /etc/ssl/private/ or similar)
```

**Option B: Use environment variable (for development)**
```bash
# Base64 encode the private key
cat rsa_private_key.pem | base64 -w 0 > rsa_private_key_base64.txt
# Store in environment variable or secrets manager
```

### 3. Configure Backend

Add the private key path to your `.env` file:

```bash
RSA_PRIVATE_KEY_PATH=/path/to/rsa_private_key.pem
```

Or use an absolute path in your settings.

### 4. Configure Frontend

The frontend needs the **public key** (`rsa_public_key.pem`) to encrypt data before sending.

**Example JavaScript encryption (using Web Crypto API or a library like `node-forge`):**

```javascript
// Load public key
const publicKeyPem = `-----BEGIN PUBLIC KEY-----
...your public key here...
-----END PUBLIC KEY-----`;

// Encrypt password
async function encryptPassword(password) {
  const publicKey = await crypto.subtle.importKey(
    'spki',
    pemToArrayBuffer(publicKeyPem),
    {
      name: 'RSA-OAEP',
      hash: 'SHA-256',
    },
    false,
    ['encrypt']
  );

  const encrypted = await crypto.subtle.encrypt(
    {
      name: 'RSA-OAEP',
    },
    publicKey,
    new TextEncoder().encode(password)
  );

  // Base64 encode and add ENC: prefix
  const base64 = btoa(String.fromCharCode(...new Uint8Array(encrypted)));
  return `ENC:${base64}`;
}
```

## Endpoints That Support Encryption

The following endpoints automatically decrypt encrypted fields:

1. **POST `/api/v1/auth/register/`**
   - `password` field

2. **POST `/api/v1/auth/login/`**
   - `password` field

3. **POST `/api/v1/auth/verify-otp/`**
   - `code` field (OTP code)

4. **POST `/api/v1/auth/resend-otp/`**
   - No sensitive fields (email is not encrypted)

## Encryption Format

Encrypted data must be:
- Base64-encoded RSA-OAEP encrypted data
- Optionally prefixed with `ENC:` (recommended for clarity)

Example:
```
ENC:base64_encoded_encrypted_data_here
```

## Security Considerations

1. **Key Management**:
   - Store private key securely (use secrets manager in production)
   - Rotate keys periodically
   - Never commit keys to version control

2. **HTTPS Still Required**:
   - RSA encryption is an **additional** layer, not a replacement for HTTPS
   - Always use HTTPS in production

3. **Performance**:
   - RSA encryption adds minimal overhead
   - Consider caching decrypted values if needed

4. **Key Size**:
   - 2048-bit keys are recommended (minimum for production)
   - 4096-bit keys provide better security but slower performance

## Disabling Encryption

If `RSA_PRIVATE_KEY_PATH` is not set or the key file is not found:
- The system will accept plaintext data
- No errors will be raised
- Logs will indicate encryption is disabled

## Troubleshooting

### Error: "RSA encryption not configured"
- Ensure `RSA_PRIVATE_KEY_PATH` is set in your `.env` file
- Verify the path is correct and the file exists
- Check file permissions (should be readable by the Django process)

### Error: "Failed to decrypt data"
- Verify the frontend is using the correct public key
- Ensure the encryption format matches (RSA-OAEP with SHA-256)
- Check that the data is base64-encoded correctly

### Encryption not working
- Check logs for warnings about missing key file
- Verify the private key format (must be PEM format)
- Ensure the key is not password-protected

## Testing

To test encryption:

1. Generate test keys
2. Configure backend with private key
3. Use frontend with public key to encrypt test data
4. Send encrypted data to endpoints
5. Verify decryption works correctly

## Production Checklist

- [ ] RSA key pair generated (2048-bit or higher)
- [ ] Private key stored securely (not in code repository)
- [ ] Public key distributed to frontend
- [ ] `RSA_PRIVATE_KEY_PATH` configured in production environment
- [ ] Key file permissions set correctly (600)
- [ ] HTTPS enabled
- [ ] Key rotation plan in place
