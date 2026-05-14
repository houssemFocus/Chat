"""
File storage management module.
Handles saving, retrieving, and deleting user files on the file system.
Includes AES-256-GCM encryption for secure document storage at rest.
"""

import os
import shutil
import secrets
from typing import Optional, Tuple
from pathlib import Path

# Import encryption service
from file_encryption import (
    get_encryption_service,
    encrypt_file_content,
    decrypt_file_content,
    is_file_encrypted
)

# Base directory for user files
BASE_STORAGE_DIR = os.path.join(os.path.dirname(__file__), 'user_files')

# Enable encryption by default
ENCRYPTION_ENABLED = True


class FileStorage:
    """Manages file storage on the file system."""
    
    @staticmethod
    def _ensure_directory(directory: str) -> None:
        """Ensure a directory exists, create if it doesn't."""
        Path(directory).mkdir(parents=True, exist_ok=True)
    
    @staticmethod
    def _get_user_directory(user_id: int) -> str:
        """Get the base directory for a user's files."""
        return os.path.join(BASE_STORAGE_DIR, str(user_id))
    
    @staticmethod
    def _get_conversation_directory(user_id: int, conversation_id: str) -> str:
        """Get the directory for a specific conversation's files."""
        return os.path.join(BASE_STORAGE_DIR, str(user_id), 'conversations', conversation_id, 'files')
    
    @staticmethod
    def _get_general_files_directory(user_id: int) -> str:
        """Get the directory for general user files (not tied to a conversation)."""
        return os.path.join(BASE_STORAGE_DIR, str(user_id), 'general_files')
    
    @staticmethod
    def _generate_safe_filename(original_filename: str) -> str:
        """Generate a safe, unique filename while preserving the extension."""
        # Get file extension
        name, ext = os.path.splitext(original_filename)
        # Generate random prefix
        random_prefix = secrets.token_hex(8)
        # Create safe filename
        safe_name = f"{random_prefix}_{name}{ext}"
        # Remove any potentially dangerous characters
        safe_name = "".join(c for c in safe_name if c.isalnum() or c in ('_', '.', '-'))
        return safe_name
    
    @staticmethod
    def save_file(user_id: int, file_content: bytes, original_filename: str,
                  conversation_id: str = None, encrypt: bool = True) -> Tuple[str, str, bool]:
        """
        Save a file to the file system with optional AES-256-GCM encryption.

        Args:
            user_id: ID of the user
            file_content: Binary content of the file
            original_filename: Original name of the file
            conversation_id: Optional conversation ID to organize files
            encrypt: Whether to encrypt the file (default: True)

        Returns:
            Tuple of (safe_filename, full_file_path, is_encrypted)
        """
        # Generate safe filename
        safe_filename = FileStorage._generate_safe_filename(original_filename)

        # Determine storage directory
        if conversation_id:
            storage_dir = FileStorage._get_conversation_directory(user_id, conversation_id)
        else:
            storage_dir = FileStorage._get_general_files_directory(user_id)

        # Ensure directory exists
        FileStorage._ensure_directory(storage_dir)

        # Full file path
        file_path = os.path.join(storage_dir, safe_filename)

        # Encrypt file content if encryption is enabled
        is_encrypted = False
        content_to_save = file_content

        if encrypt and ENCRYPTION_ENABLED:
            try:
                content_to_save = encrypt_file_content(file_content)
                is_encrypted = True
                print(f"[FileStorage] 🔐 Encrypted file: {original_filename} ({len(file_content)} -> {len(content_to_save)} bytes)")
            except Exception as e:
                print(f"[FileStorage] ⚠️ Encryption failed, saving unencrypted: {str(e)}")
                content_to_save = file_content
                is_encrypted = False

        # Save file
        with open(file_path, 'wb') as f:
            f.write(content_to_save)

        return safe_filename, file_path, is_encrypted
    
    @staticmethod
    def get_file(file_path: str, decrypt: bool = True) -> Optional[bytes]:
        """
        Retrieve a file's content from the file system with automatic decryption.

        Args:
            file_path: Full path to the file
            decrypt: Whether to decrypt the file if encrypted (default: True)

        Returns:
            File content as bytes (decrypted if applicable), or None if file doesn't exist
        """
        try:
            if os.path.exists(file_path):
                with open(file_path, 'rb') as f:
                    content = f.read()

                # Check if file is encrypted and decrypt if needed
                if decrypt and is_file_encrypted(content):
                    try:
                        content = decrypt_file_content(content)
                        print(f"[FileStorage] 🔓 Decrypted file: {file_path}")
                    except Exception as e:
                        print(f"[FileStorage] ⚠️ Decryption failed: {str(e)}")
                        return None

                return content
            return None
        except Exception as e:
            print(f"Error reading file {file_path}: {str(e)}")
            return None

    @staticmethod
    def get_file_raw(file_path: str) -> Optional[bytes]:
        """
        Retrieve raw file content without decryption (for checking encryption status).

        Args:
            file_path: Full path to the file

        Returns:
            Raw file content as bytes, or None if file doesn't exist
        """
        try:
            if os.path.exists(file_path):
                with open(file_path, 'rb') as f:
                    return f.read()
            return None
        except Exception as e:
            print(f"Error reading file {file_path}: {str(e)}")
            return None

    @staticmethod
    def is_file_encrypted(file_path: str) -> bool:
        """
        Check if a file is encrypted.

        Args:
            file_path: Full path to the file

        Returns:
            True if file is encrypted, False otherwise
        """
        try:
            content = FileStorage.get_file_raw(file_path)
            if content:
                return is_file_encrypted(content)
            return False
        except Exception:
            return False

    @staticmethod
    def get_encryption_info() -> dict:
        """Get information about the encryption configuration."""
        return get_encryption_service().get_encryption_info()
    
    @staticmethod
    def delete_file(file_path: str) -> bool:
        """
        Delete a file from the file system.
        
        Args:
            file_path: Full path to the file
        
        Returns:
            True if file was deleted, False otherwise
        """
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                return True
            return False
        except Exception as e:
            print(f"Error deleting file {file_path}: {str(e)}")
            return False
    
    @staticmethod
    def delete_conversation_files(user_id: int, conversation_id: str) -> bool:
        """
        Delete all files associated with a conversation.
        
        Args:
            user_id: ID of the user
            conversation_id: ID of the conversation
        
        Returns:
            True if directory was deleted, False otherwise
        """
        try:
            conversation_dir = FileStorage._get_conversation_directory(user_id, conversation_id)
            if os.path.exists(conversation_dir):
                shutil.rmtree(conversation_dir)
                return True
            return False
        except Exception as e:
            print(f"Error deleting conversation files: {str(e)}")
            return False

