#!/usr/bin/env python3
"""
Babblib Crypto Engine - Real Encryption Implementation

This module implements envelope encryption for attribute-based access control.
Data is encrypted with AES-256-GCM, and the AES key is then encrypted with
each authorized user's RSA public key.
"""

import os
import json
import base64
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


@dataclass
class EncryptedEnvelope:
    """Represents an encrypted envelope for a specific user"""
    key_id: str  # Certificate subject or thumbprint
    encrypted_key: str  # Base64 encoded RSA-encrypted AES key
    
    def to_dict(self) -> dict:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: dict) -> 'EncryptedEnvelope':
        return cls(**data)


@dataclass
class EncryptedDataBlock:
    """
    A block of encrypted data with multiple access envelopes.
    Similar to Babblib's BlockWithRestrictedEncryptedAttributes but with real crypto.
    """
    encrypted_data: str  # Base64 encoded AES-GCM encrypted data
    nonce: str  # Base64 encoded nonce
    envelopes: Dict[str, str]  # Map of key_id -> encrypted AES key
    padding_entries: List[str]  # Fake entries to obfuscate structure
    
    def to_dict(self) -> dict:
        return {
            'encrypted_data': self.encrypted_data,
            'nonce': self.nonce,
            'envelopes': self.envelopes,
            'padding_entries': self.padding_entries
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'EncryptedDataBlock':
        return cls(
            encrypted_data=data['encrypted_data'],
            nonce=data['nonce'],
            envelopes=data['envelopes'],
            padding_entries=data.get('padding_entries', [])
        )


class SecureDataEncryptor:
    """
    Handles encryption of data for multiple recipients using envelope encryption.
    """
    
    def __init__(self, padding_size: int = 10):
        self.padding_size = padding_size
    
    def encrypt_for_users(
        self, 
        data: bytes, 
        user_certificates: List[x509.Certificate]
    ) -> EncryptedDataBlock:
        """
        Encrypt data so only users with matching private keys can decrypt.
        
        Args:
            data: The plaintext data to encrypt
            user_certificates: List of X.509 certificates for authorized users
            
        Returns:
            EncryptedDataBlock containing encrypted data and access envelopes
        """
        # 1. Generate random AES-256 key (Data Encryption Key)
        dek = AESGCM.generate_key(bit_length=256)
        aesgcm = AESGCM(dek)
        
        # 2. Encrypt the actual data with AES-GCM
        nonce = os.urandom(12)
        encrypted_data = aesgcm.encrypt(nonce, data, None)
        
        # 3. Create encrypted envelopes for each authorized user
        envelopes = {}
        for cert in user_certificates:
            public_key = cert.public_key()
            
            # Encrypt the DEK with user's RSA public key
            encrypted_dek = public_key.encrypt(
                dek,
                padding.OAEP(
                    mgf=padding.MGF1(algorithm=hashes.SHA256()),
                    algorithm=hashes.SHA256(),
                    label=None
                )
            )
            
            # Use certificate fingerprint as key ID
            key_id = self._get_cert_fingerprint(cert)
            envelopes[key_id] = base64.b64encode(encrypted_dek).decode('utf-8')
        
        # 4. Add padding entries to obfuscate the structure
        # This simulates having more data than actually exists
        padding_entries = [
            base64.b64encode(os.urandom(256)).decode('utf-8')
            for _ in range(self.padding_size)
        ]
        
        return EncryptedDataBlock(
            encrypted_data=base64.b64encode(encrypted_data).decode('utf-8'),
            nonce=base64.b64encode(nonce).decode('utf-8'),
            envelopes=envelopes,
            padding_entries=padding_entries
        )
    
    def _get_cert_fingerprint(self, cert: x509.Certificate) -> str:
        """Get SHA-256 fingerprint of certificate"""
        return cert.fingerprint(hashes.SHA256()).hex()


class SecureDataDecryptor:
    """
    Handles decryption of data using private keys from browser certificates.
    """
    
    def decrypt_with_private_key(
        self,
        data_block: EncryptedDataBlock,
        private_key: rsa.RSAPrivateKey,
        certificate: x509.Certificate
    ) -> Optional[bytes]:
        """
        Decrypt data using the private key from a browser certificate.
        
        Args:
            data_block: The encrypted data block
            private_key: The RSA private key from the browser certificate
            certificate: The X.509 certificate (to identify the correct envelope)
            
        Returns:
            Decrypted plaintext data, or None if access is denied
        """
        # Find the envelope for this certificate
        key_id = certificate.fingerprint(hashes.SHA256()).hex()
        
        if key_id not in data_block.envelopes:
            return None  # Access denied - no envelope for this user
        
        # Decrypt the Data Encryption Key
        encrypted_dek = base64.b64decode(data_block.envelopes[key_id])
        
        try:
            dek = private_key.decrypt(
                encrypted_dek,
                padding.OAEP(
                    mgf=padding.MGF1(algorithm=hashes.SHA256()),
                    algorithm=hashes.SHA256(),
                    label=None
                )
            )
        except Exception:
            return None  # Decryption failed
        
        # Decrypt the actual data
        aesgcm = AESGCM(dek)
        encrypted_data = base64.b64decode(data_block.encrypted_data)
        nonce = base64.b64decode(data_block.nonce)
        
        try:
            plaintext = aesgcm.decrypt(nonce, encrypted_data, None)
            return plaintext
        except Exception:
            return None  # Decryption failed (tampered data)


def load_certificate(cert_path: str) -> x509.Certificate:
    """Load a PEM-encoded X.509 certificate from file"""
    with open(cert_path, 'rb') as f:
        return x509.load_pem_x509_certificate(f.read())


def load_private_key(key_path: str, password: Optional[str] = None) -> rsa.RSAPrivateKey:
    """Load a PEM-encoded private key from file"""
    with open(key_path, 'rb') as f:
        key_data = f.read()
    
    if password:
        password = password.encode('utf-8')
    
    key = serialization.load_pem_private_key(key_data, password=password)
    if not isinstance(key, rsa.RSAPrivateKey):
        raise ValueError("Only RSA keys are supported")
    return key


# Example usage and demonstration
if __name__ == '__main__':
    print("=" * 60)
    print("Babblib Crypto Engine - Test")
    print("=" * 60)
    
    # Generate test keys and certificates
    from cert_generator import generate_test_certificates
    
    print("\n[1] Generating test certificates...")
    certs = generate_test_certificates()
    
    # Create encryptor
    encryptor = SecureDataEncryptor(padding_size=5)
    
    # Test data
    test_data = b"Secret message: Age=51, Gender=SISMALE, State=NH"
    print(f"\n[2] Original data: {test_data.decode()}")
    
    # Encrypt for users 1 and 2, but NOT 3
    print("\n[3] Encrypting for User1 and User2 (NOT User3)...")
    authorized_certs = [certs['user1']['cert'], certs['user2']['cert']]
    data_block = encryptor.encrypt_for_users(test_data, authorized_certs)
    
    print(f"    - Encrypted data size: {len(data_block.encrypted_data)} bytes")
    print(f"    - Number of envelopes: {len(data_block.envelopes)}")
    print(f"    - Padding entries: {len(data_block.padding_entries)}")
    
    # Decrypt with User1 (should work)
    decryptor = SecureDataDecryptor()
    
    print("\n[4] Decrypting with User1...")
    result = decryptor.decrypt_with_private_key(
        data_block,
        certs['user1']['key'],
        certs['user1']['cert']
    )
    if result:
        print(f"    ✓ SUCCESS: {result.decode()}")
    else:
        print("    ✗ FAILED")
    
    # Decrypt with User2 (should work)
    print("\n[5] Decrypting with User2...")
    result = decryptor.decrypt_with_private_key(
        data_block,
        certs['user2']['key'],
        certs['user2']['cert']
    )
    if result:
        print(f"    ✓ SUCCESS: {result.decode()}")
    else:
        print("    ✗ FAILED")
    
    # Decrypt with User3 (should fail - no envelope)
    print("\n[6] Decrypting with User3 (unauthorized)...")
    result = decryptor.decrypt_with_private_key(
        data_block,
        certs['user3']['key'],
        certs['user3']['cert']
    )
    if result:
        print(f"    ✗ UNEXPECTED SUCCESS: {result.decode()}")
    else:
        print("    ✓ CORRECTLY DENIED ACCESS")
    
    print("\n" + "=" * 60)
    print("Test complete!")
    print("=" * 60)
