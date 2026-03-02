#!/bin/bash
# RSA Encryption Test Script
# Usage: ./encrypt_test.sh <public_key_file> <data_to_encrypt>

if [ $# -lt 2 ]; then
    echo "Usage: $0 <public_key_file> <data_to_encrypt>"
    echo "Example: $0 rsa_public_key.pem 'mypassword123'"
    exit 1
fi

PUBLIC_KEY_FILE="$1"
DATA="$2"

# Check if public key file exists
if [ ! -f "$PUBLIC_KEY_FILE" ]; then
    echo "Error: Public key file '$PUBLIC_KEY_FILE' not found"
    exit 1
fi

# Encrypt using Python (matches backend OAEP padding exactly)
ENCRYPTED=$(python3 <<EOF
import base64
import sys
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.backends import default_backend

# Load public key
with open("$PUBLIC_KEY_FILE", "rb") as f:
    public_key = serialization.load_pem_public_key(
        f.read(),
        backend=default_backend()
    )

# Encrypt data
data = "$DATA".encode('utf-8')
encrypted = public_key.encrypt(
    data,
    padding.OAEP(
        mgf=padding.MGF1(algorithm=padding.hashes.SHA256()),
        algorithm=padding.hashes.SHA256(),
        label=None
    )
)

# Base64 encode and add ENC: prefix
base64_encoded = base64.b64encode(encrypted).decode('utf-8')
print(f"ENC:{base64_encoded}")
EOF
)

echo "Original: $DATA"
echo "Encrypted: $ENCRYPTED"
echo ""
echo "Use this encrypted value in your API requests:"
echo "$ENCRYPTED"
