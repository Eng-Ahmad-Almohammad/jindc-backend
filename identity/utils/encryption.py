"""RSA encryption utilities for sensitive fields."""

import base64
import logging
from pathlib import Path
from typing import Optional

from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from django.conf import settings

logger = logging.getLogger(__name__)

# Encryption prefix to identify encrypted data
ENCRYPTION_PREFIX = "ENC:"


class RSAEncryption:
    """RSA encryption/decryption utility for sensitive fields."""

    _private_key = None

    @classmethod
    def _load_private_key(cls: "RSAEncryption") -> Optional[rsa.RSAPrivateKey]:
        """Load RSA private key from file.

        Returns:
            RSAPrivateKey instance or None if key file not found or invalid.
        """
        if cls._private_key is not None:
            return cls._private_key

        private_key_path = getattr(settings, "RSA_PRIVATE_KEY_PATH", None)
        if not private_key_path:
            logger.warning("RSA_PRIVATE_KEY_PATH not configured - encryption disabled")
            return None

        key_path = Path(private_key_path)
        if not key_path.exists():
            logger.warning(
                "RSA private key file not found at %s - encryption disabled",
                private_key_path,
            )
            return None

        try:
            with open(key_path, "rb") as f:
                private_key = serialization.load_pem_private_key(
                    f.read(),
                    password=None,  # No password protection on key file
                    backend=default_backend(),
                )
            cls._private_key = private_key
            logger.info("RSA private key loaded successfully from %s", private_key_path)
            return private_key
        except Exception as e:
            logger.error(
                "Failed to load RSA private key from %s: %s",
                private_key_path,
                str(e),
            )
            return None

    @classmethod
    def decrypt(cls: "RSAEncryption", encrypted_data: str) -> str:
        """Decrypt RSA-encrypted data.

        Args:
            encrypted_data: Base64-encoded encrypted string, optionally prefixed with ENC:

        Returns:
            Decrypted plaintext string

        Raises:
            ValueError: If decryption fails or encryption is not configured
        """
        # Remove prefix if present
        if encrypted_data.startswith(ENCRYPTION_PREFIX):
            encrypted_data = encrypted_data[len(ENCRYPTION_PREFIX) :]  # noqa: E203

        private_key = cls._load_private_key()
        if not private_key:
            raise ValueError(
                "RSA encryption not configured. RSA_PRIVATE_KEY_PATH must be set.",
            )

        try:
            # Decode base64
            encrypted_bytes = base64.b64decode(encrypted_data)

            # Decrypt using RSA-OAEP padding
            decrypted_bytes = private_key.decrypt(
                encrypted_bytes,
                padding.OAEP(
                    mgf=padding.MGF1(algorithm=padding.hashes.SHA256()),
                    algorithm=padding.hashes.SHA256(),
                    label=None,
                ),
            )

            return decrypted_bytes.decode("utf-8")
        except Exception as e:
            logger.error("RSA decryption failed: %s", str(e))
            raise ValueError(f"Failed to decrypt data: {str(e)}") from e

    @classmethod
    def is_encrypted(cls: "RSAEncryption", data: str) -> bool:
        """Check if data appears to be encrypted.

        Args:
            data: String to check

        Returns:
            True if data starts with ENC: prefix or appears to be base64-encoded
        """
        if data.startswith(ENCRYPTION_PREFIX):
            return True

        # Check if it looks like base64 (optional heuristic)
        try:
            base64.b64decode(data)
            return len(data) > 50  # Encrypted data is typically longer
        except Exception:
            return False

    @classmethod
    def decrypt_if_encrypted(cls: "RSAEncryption", data: str) -> str:
        """Decrypt data if it's encrypted, otherwise return as-is.

        Args:
            data: Potentially encrypted string

        Returns:
            Decrypted string if encrypted, original string otherwise
        """
        if not data:
            return data

        if cls.is_encrypted(data):
            print("data is encrypted")
            try:
                return cls.decrypt(data)
            except Exception as e:
                logger.warning(
                    "Failed to decrypt data, treating as plaintext: %s",
                    str(e),
                )
                return data

        return data
