"""
Secure File Encryption Service
==============================
Implements AES-256-GCM encryption for document storage at rest.
Uses industry best practices recommended by NIST and OWASP:
- AES-256-GCM: Authenticated encryption (confidentiality + integrity)
- PBKDF2: Key derivation with 600,000 iterations (OWASP 2023 recommendation)
- Per-file unique IV/nonce: Each file gets a unique initialization vector
- Secure key storage: Master key derived from environment variable
"""

import os
import secrets
import hashlib
import base64
from typing import Tuple, Optional
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.backends import default_backend

# Constants
NONCE_SIZE = 12  # 96 bits - recommended for AES-GCM
SALT_SIZE = 16   # 128 bits for PBKDF2 salt
KEY_SIZE = 32    # 256 bits for AES-256
PBKDF2_ITERATIONS = 600000  # OWASP 2023 recommendation for PBKDF2-SHA256

# Encryption header to identify encrypted files
ENCRYPTION_HEADER = b'CHATAPP_ENC_V1'


class FileEncryptionService:
    """
    Secure file encryption service using AES-256-GCM.
    
    Security features:
    - AES-256-GCM provides authenticated encryption
    - PBKDF2 with 600k iterations for key derivation
    - Unique nonce per file prevents replay attacks
    - File integrity verification built into GCM
    """
    
    _instance = None
    _master_key: Optional[bytes] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if self._master_key is None:
            self._initialize_master_key()
    
    def _initialize_master_key(self):
        """Initialize or load the master encryption key."""
        # Try to load from environment variable
        master_secret = os.environ.get('FILE_ENCRYPTION_KEY')
        
        if not master_secret:
            # Generate a new master key and store it
            # In production, this should be stored in a secure key vault
            key_file = os.path.join(os.path.dirname(__file__), '.encryption_key')
            
            if os.path.exists(key_file):
                with open(key_file, 'rb') as f:
                    self._master_key = f.read()
            else:
                # Generate new 256-bit key
                self._master_key = secrets.token_bytes(KEY_SIZE)
                # Save with restrictive permissions
                with open(key_file, 'wb') as f:
                    f.write(self._master_key)
                os.chmod(key_file, 0o600)
                print(f"[Encryption] Generated new master encryption key")
        else:
            # Derive key from environment secret using PBKDF2
            # Use a fixed salt for the master key (stored separately)
            master_salt = b'chatapp_master_key_salt_v1'
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=KEY_SIZE,
                salt=master_salt,
                iterations=PBKDF2_ITERATIONS,
                backend=default_backend()
            )
            self._master_key = kdf.derive(master_secret.encode('utf-8'))
    
    def _derive_file_key(self, salt: bytes) -> bytes:
        """Derive a unique encryption key for a file using PBKDF2."""
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=KEY_SIZE,
            salt=salt,
            iterations=PBKDF2_ITERATIONS,
            backend=default_backend()
        )
        return kdf.derive(self._master_key)
    
    def encrypt_file(self, plaintext: bytes) -> bytes:
        """
        Encrypt file content using AES-256-GCM.
        
        Format: HEADER(14) | SALT(16) | NONCE(12) | CIPHERTEXT+TAG
        
        Args:
            plaintext: Raw file bytes to encrypt
            
        Returns:
            Encrypted bytes with header, salt, nonce, and ciphertext
        """
        # Generate unique salt and nonce for this file
        salt = secrets.token_bytes(SALT_SIZE)
        nonce = secrets.token_bytes(NONCE_SIZE)
        
        # Derive file-specific key
        file_key = self._derive_file_key(salt)
        
        # Encrypt using AES-256-GCM
        aesgcm = AESGCM(file_key)
        ciphertext = aesgcm.encrypt(nonce, plaintext, None)
        
        # Combine: header + salt + nonce + ciphertext (includes auth tag)
        encrypted_data = ENCRYPTION_HEADER + salt + nonce + ciphertext
        
        return encrypted_data
    
    def decrypt_file(self, encrypted_data: bytes) -> bytes:
        """
        Decrypt file content encrypted with AES-256-GCM.
        
        Args:
            encrypted_data: Encrypted bytes with header, salt, nonce, ciphertext
            
        Returns:
            Decrypted file bytes
            
        Raises:
            ValueError: If file is not encrypted or authentication fails
        """
        if isinstance(encrypted_data, memoryview):
            encrypted_data = bytes(encrypted_data)
            
        # Verify header
        header_len = len(ENCRYPTION_HEADER)
        if len(encrypted_data) < header_len + SALT_SIZE + NONCE_SIZE + 16:
            raise ValueError("Invalid encrypted file: too short")
        
        if encrypted_data[:header_len] != ENCRYPTION_HEADER:
            raise ValueError("Invalid encrypted file: missing header")
        
        # Extract components
        offset = header_len
        salt = encrypted_data[offset:offset + SALT_SIZE]
        offset += SALT_SIZE
        nonce = encrypted_data[offset:offset + NONCE_SIZE]
        offset += NONCE_SIZE
        ciphertext = encrypted_data[offset:]
        
        # Derive file key
        file_key = self._derive_file_key(salt)
        
        # Decrypt and verify
        aesgcm = AESGCM(file_key)
        plaintext = aesgcm.decrypt(nonce, ciphertext, None)

        return plaintext

    def is_encrypted(self, data: bytes) -> bool:
        """Check if data is encrypted with our encryption header."""
        if isinstance(data, memoryview):
            data = bytes(data)
        return data[:len(ENCRYPTION_HEADER)] == ENCRYPTION_HEADER if len(data) >= len(ENCRYPTION_HEADER) else False

    def get_encryption_info(self) -> dict:
        """Get encryption configuration info (for display purposes)."""
        return {
            "algorithm": "AES-256-GCM",
            "key_derivation": "PBKDF2-SHA256",
            "iterations": PBKDF2_ITERATIONS,
            "key_size_bits": KEY_SIZE * 8,
            "nonce_size_bits": NONCE_SIZE * 8,
            "authenticated": True,
            "version": "1"
        }


# Singleton instance
_encryption_service: Optional[FileEncryptionService] = None


def get_encryption_service() -> FileEncryptionService:
    """Get the singleton encryption service instance."""
    global _encryption_service
    if _encryption_service is None:
        _encryption_service = FileEncryptionService()
    return _encryption_service


def encrypt_file_content(content: bytes) -> bytes:
    """Convenience function to encrypt file content."""
    return get_encryption_service().encrypt_file(content)


def decrypt_file_content(encrypted_content: bytes) -> bytes:
    """Convenience function to decrypt file content."""
    return get_encryption_service().decrypt_file(encrypted_content)


def is_file_encrypted(data: bytes) -> bool:
    """Convenience function to check if file is encrypted."""
    return get_encryption_service().is_encrypted(data)

