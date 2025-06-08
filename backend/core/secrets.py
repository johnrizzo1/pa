"""
Secrets management for the AI Assistant.
Provides secure storage and retrieval of sensitive information.
"""

import base64
import json
import os
from pathlib import Path
from typing import Any, Dict, Optional, Union
import uuid

import structlog
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from backend.core.config import settings

# Setup logging
logger = structlog.get_logger(__name__)


class SecretsManager:
    """
    Secrets management service.
    Provides secure storage and retrieval of sensitive information.
    
    In a production environment, this would integrate with HashiCorp Vault
    or a similar secrets management service. For now, we implement a local
    file-based solution with encryption.
    """
    
    def __init__(self, secrets_dir: Optional[str] = None, master_key: Optional[str] = None):
        """
        Initialize the secrets manager.
        
        Args:
            secrets_dir: Directory to store encrypted secrets
            master_key: Master encryption key (defaults to SECRET_KEY from settings)
        """
        self.logger = logger
        self.secrets_dir = Path(secrets_dir or os.path.join(os.getcwd(), ".secrets"))
        self.master_key = master_key or settings.SECRET_KEY
        
        # Ensure secrets directory exists
        os.makedirs(self.secrets_dir, exist_ok=True)
        
        # Initialize encryption key
        self._init_encryption_key()
    
    def _init_encryption_key(self):
        """Initialize the encryption key from the master key."""
        # Use PBKDF2 to derive a key from the master key
        salt = b'ai_assistant_salt'  # In production, this should be stored securely
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(self.master_key.encode()))
        self.cipher = Fernet(key)
    
    def store_secret(self, name: str, value: Union[str, Dict[str, Any]]) -> bool:
        """
        Store a secret securely.
        
        Args:
            name: Name of the secret
            value: Secret value (string or dictionary)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Convert value to JSON if it's a dictionary
            if isinstance(value, dict):
                value = json.dumps(value)
            
            # Encrypt the value
            encrypted_value = self.cipher.encrypt(value.encode())
            
            # Write to file
            secret_path = self.secrets_dir / f"{name}.enc"
            with open(secret_path, "wb") as f:
                f.write(encrypted_value)
            
            self.logger.info("Secret stored successfully", name=name)
            return True
        
        except Exception as e:
            self.logger.error("Failed to store secret", name=name, error=str(e))
            return False
    
    def get_secret(self, name: str) -> Optional[Union[str, Dict[str, Any]]]:
        """
        Retrieve a secret.
        
        Args:
            name: Name of the secret
            
        Returns:
            Secret value or None if not found
        """
        try:
            # Read from file
            secret_path = self.secrets_dir / f"{name}.enc"
            if not secret_path.exists():
                self.logger.warning("Secret not found", name=name)
                return None
            
            with open(secret_path, "rb") as f:
                encrypted_value = f.read()
            
            # Decrypt the value
            decrypted_value = self.cipher.decrypt(encrypted_value).decode()
            
            # Try to parse as JSON
            try:
                return json.loads(decrypted_value)
            except json.JSONDecodeError:
                # Return as string if not valid JSON
                return decrypted_value
        
        except Exception as e:
            self.logger.error("Failed to retrieve secret", name=name, error=str(e))
            return None
    
    def delete_secret(self, name: str) -> bool:
        """
        Delete a secret.
        
        Args:
            name: Name of the secret
            
        Returns:
            True if successful, False otherwise
        """
        try:
            secret_path = self.secrets_dir / f"{name}.enc"
            if not secret_path.exists():
                self.logger.warning("Secret not found for deletion", name=name)
                return False
            
            os.remove(secret_path)
            self.logger.info("Secret deleted successfully", name=name)
            return True
        
        except Exception as e:
            self.logger.error("Failed to delete secret", name=name, error=str(e))
            return False
    
    def list_secrets(self) -> list:
        """
        List all stored secrets.
        
        Returns:
            List of secret names
        """
        try:
            return [f.stem for f in self.secrets_dir.glob("*.enc")]
        except Exception as e:
            self.logger.error("Failed to list secrets", error=str(e))
            return []
    
    def rotate_encryption_key(self, new_master_key: str) -> bool:
        """
        Rotate the encryption key.
        
        Args:
            new_master_key: New master encryption key
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Store the old cipher
            old_cipher = self.cipher
            
            # Update master key and initialize new cipher
            self.master_key = new_master_key
            self._init_encryption_key()
            
            # Re-encrypt all secrets with the new key
            for secret_name in self.list_secrets():
                secret_path = self.secrets_dir / f"{secret_name}.enc"
                
                # Read with old key
                with open(secret_path, "rb") as f:
                    encrypted_value = f.read()
                
                # Decrypt with old key
                decrypted_value = old_cipher.decrypt(encrypted_value)
                
                # Encrypt with new key
                new_encrypted_value = self.cipher.encrypt(decrypted_value)
                
                # Write back
                with open(secret_path, "wb") as f:
                    f.write(new_encrypted_value)
            
            self.logger.info("Encryption key rotated successfully")
            return True
        
        except Exception as e:
            self.logger.error("Failed to rotate encryption key", error=str(e))
            # Restore old cipher if rotation fails
            self.cipher = old_cipher
            return False


class VaultIntegration:
    """
    HashiCorp Vault integration.
    This is a placeholder for future integration with HashiCorp Vault.
    """
    
    def __init__(self, vault_url: str, token: str):
        """
        Initialize the Vault integration.
        
        Args:
            vault_url: URL of the Vault server
            token: Authentication token
        """
        self.vault_url = vault_url
        self.token = token
        self.logger = logger
    
    def get_secret(self, path: str) -> Optional[Dict[str, Any]]:
        """
        Get a secret from Vault.
        
        Args:
            path: Path to the secret
            
        Returns:
            Secret data or None if not found
        """
        # This is a placeholder for actual Vault API calls
        self.logger.info("Getting secret from Vault", path=path)
        return None
    
    def store_secret(self, path: str, data: Dict[str, Any]) -> bool:
        """
        Store a secret in Vault.
        
        Args:
            path: Path to store the secret
            data: Secret data
            
        Returns:
            True if successful, False otherwise
        """
        # This is a placeholder for actual Vault API calls
        self.logger.info("Storing secret in Vault", path=path)
        return True


# Create global instance
secrets_manager = SecretsManager()


def get_secrets_manager() -> SecretsManager:
    """Get the secrets manager instance."""
    return secrets_manager