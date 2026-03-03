#!/usr/bin/env python3
"""
Babblib Dynamic Envelope Server

Alternative architecture to the Validation Server:

Instead of pre-encrypting with policies and storing DEKs, this approach:
1. Encrypts data once with a random DEK
2. Stores the DEK encrypted with a master key
3. When a user requests access, validates their certificate/permissions
4. On-the-fly generates an envelope (DEK encrypted with user's public key)
5. User decrypts envelope with private key, then decrypts data

Advantages:
- No need to know users in advance
- Users can be added/removed without re-encrypting data
- Fine-grained access control based on real-time permission checks
- Can integrate with existing identity providers (LDAP, OAuth, etc.)

Architecture:
```
┌─────────────────┐
│   Data Owner    │
│                 │
│  1. Encrypt     │────> Store encrypted data + master-encrypted DEK
│     with DEK    │
│  2. Define      │────> Store access policy
│     policy      │
└─────────────────┘
         │
         │ User requests access
         ▼
┌─────────────────┐     ┌─────────────────┐
│  Access Server  │────>│  Validate cert  │
│                 │     │  Check policy   │
│  3. Validate    │     │                 │
│     permissions │<────│  Approve/Deny   │
│  4. Generate    │
│     envelope    │────> DEK encrypted with user's public key
│     (on-the-fly)│
└─────────────────┘
         │
         │ Envelope + Encrypted Data
         ▼
┌─────────────────┐
│     User        │
│  5. Decrypt     │
│     envelope    │────> Get DEK
│  6. Decrypt     │────> Get data
│     data        │
└─────────────────┘
"""

import os
import sys
import json
import base64
import secrets
import hashlib
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass, asdict
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crypto_engine import SecureDataDecryptor, EncryptedDataBlock


@dataclass
class AccessPolicy:
    """Policy defining who can access the data"""
    min_clearance: str = 'public'
    allowed_departments: Optional[List[str]] = None
    required_roles: Optional[List[str]] = None
    custom_check: Optional[Callable] = None  # Custom validation function
    
    def to_dict(self) -> dict:
        return {
            'min_clearance': self.min_clearance,
            'allowed_departments': self.allowed_departments,
            'required_roles': self.required_roles
        }
    
    def check(self, user_attrs: dict) -> bool:
        """Check if user attributes satisfy this policy"""
        # Check clearance
        clearance_levels = ['public', 'confidential', 'secret', 'topsecret']
        user_level = clearance_levels.index(user_attrs.get('clearance_level', 'public'))
        required_level = clearance_levels.index(self.min_clearance)
        
        if user_level < required_level:
            return False
        
        # Check department
        if self.allowed_departments:
            if user_attrs.get('department') not in self.allowed_departments:
                return False
        
        # Check roles
        if self.required_roles:
            user_roles = set(user_attrs.get('roles', []))
            if not any(role in user_roles for role in self.required_roles):
                return False
        
        # Custom check
        if self.custom_check and not self.custom_check(user_attrs):
            return False
        
        return True


@dataclass
class EncryptedDataEntry:
    """Stored encrypted data with policy"""
    data_id: str
    encrypted_data: bytes
    nonce: bytes
    encrypted_dek: bytes  # DEK encrypted with master key
    policy: AccessPolicy
    created_at: datetime
    access_log: List[dict] = None
    
    def __post_init__(self):
        if self.access_log is None:
            self.access_log = []


@dataclass
class UserSession:
    """User session after successful authentication"""
    session_id: str
    user_id: str
    certificate_fingerprint: str
    attributes: dict
    created_at: datetime
    expires_at: datetime


class DynamicEnvelopeServer:
    """
    Server that generates envelopes on-demand for authorized users.
    
    Flow:
    1. Data owner encrypts data with random DEK
    2. DEK is encrypted with server's master public key
    3. Encrypted data + master-encrypted DEK + policy are stored
    4. User requests access with their certificate
    5. Server validates certificate, checks policy
    6. If authorized, server decrypts DEK with master key,
       re-encrypts with user's public key, returns envelope
    7. User decrypts envelope with private key to get DEK
    8. User decrypts data with DEK
    """
    
    def __init__(self, master_key_path: Optional[str] = None):
        # Generate or load master key pair
        if master_key_path and os.path.exists(master_key_path):
            self.master_private_key = self._load_key(master_key_path)
        else:
            self.master_private_key = rsa.generate_private_key(
                public_exponent=65537,
                key_size=2048
            )
        
        self.master_public_key = self.master_private_key.public_key()
        self.data_store: Dict[str, EncryptedDataEntry] = {}
        self.sessions: Dict[str, UserSession] = {}
        self.user_directory: Dict[str, dict] = {}  # cert fingerprint -> user attrs
        self.access_history: List[dict] = []
    
    def _load_key(self, path: str) -> rsa.RSAPrivateKey:
        with open(path, 'rb') as f:
            return serialization.load_pem_private_key(f.read(), password=None)
    
    def store_data(self, data: bytes, policy: AccessPolicy) -> str:
        """
        Store encrypted data with access policy.
        
        The data is encrypted with a random DEK, and the DEK is encrypted
        with the server's master key.
        """
        # Generate DEK
        dek = AESGCM.generate_key(bit_length=256)
        
        # Encrypt data with DEK
        aesgcm = AESGCM(dek)
        nonce = os.urandom(12)
        encrypted_data = aesgcm.encrypt(nonce, data, None)
        
        # Encrypt DEK with master public key
        encrypted_dek = self.master_public_key.encrypt(
            dek,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )
        
        # Store
        data_id = secrets.token_urlsafe(16)
        entry = EncryptedDataEntry(
            data_id=data_id,
            encrypted_data=encrypted_data,
            nonce=nonce,
            encrypted_dek=encrypted_dek,
            policy=policy,
            created_at=datetime.utcnow()
        )
        self.data_store[data_id] = entry
        
        return data_id
    
    def register_user(self, cert_fingerprint: str, attributes: dict) -> None:
        """Register a user with their attributes"""
        self.user_directory[cert_fingerprint] = {
            'attributes': attributes,
            'registered_at': datetime.utcnow().isoformat()
        }
    
    def authenticate_user(self, cert_pem: str) -> Optional[UserSession]:
        """
        Authenticate a user by their certificate.
        
        Returns a session if the certificate is valid and user is registered.
        """
        try:
            cert = x509.load_pem_x509_certificate(cert_pem.encode())
            fingerprint = cert.fingerprint(hashes.SHA256()).hex()
            
            # Check if user is registered
            if fingerprint not in self.user_directory:
                return None
            
            # Create session
            session = UserSession(
                session_id=secrets.token_urlsafe(16),
                user_id=self.user_directory[fingerprint]['attributes'].get('user_id', 'unknown'),
                certificate_fingerprint=fingerprint,
                attributes=self.user_directory[fingerprint]['attributes'],
                created_at=datetime.utcnow(),
                expires_at=datetime.utcnow() + timedelta(hours=8)
            )
            
            self.sessions[session.session_id] = session
            return session
            
        except Exception as e:
            print(f"[Auth Error] {e}")
            return None
    
    def request_envelope(self, session_id: str, data_id: str, 
                        user_public_key: rsa.RSAPublicKey) -> Optional[bytes]:
        """
        Request an envelope for accessing encrypted data.
        
        1. Validate session
        2. Check policy
        3. Decrypt DEK with master key
        4. Re-encrypt DEK with user's public key
        5. Return envelope
        """
        # Validate session
        session = self.sessions.get(session_id)
        if not session or session.expires_at < datetime.utcnow():
            return None
        
        # Get encrypted data
        entry = self.data_store.get(data_id)
        if not entry:
            return None
        
        # Check policy
        if not entry.policy.check(session.attributes):
            # Log denied access
            entry.access_log.append({
                'user_id': session.user_id,
                'timestamp': datetime.utcnow().isoformat(),
                'granted': False,
                'reason': 'policy_check_failed'
            })
            return None
        
        # Decrypt DEK with master key
        try:
            dek = self.master_private_key.decrypt(
                entry.encrypted_dek,
                padding.OAEP(
                    mgf=padding.MGF1(algorithm=hashes.SHA256()),
                    algorithm=hashes.SHA256(),
                    label=None
                )
            )
        except Exception as e:
            print(f"[Envelope Error] Failed to decrypt DEK: {e}")
            return None
        
        # Re-encrypt DEK with user's public key
        envelope = user_public_key.encrypt(
            dek,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )
        
        # Log access
        entry.access_log.append({
            'user_id': session.user_id,
            'timestamp': datetime.utcnow().isoformat(),
            'granted': True
        })
        
        return envelope
    
    def get_encrypted_data(self, data_id: str) -> Optional[EncryptedDataEntry]:
        """Get encrypted data entry (public info only)"""
        return self.data_store.get(data_id)
    
    def list_accessible_data(self, session_id: str) -> List[str]:
        """List all data IDs accessible by the session user"""
        session = self.sessions.get(session_id)
        if not session:
            return []
        
        accessible = []
        for data_id, entry in self.data_store.items():
            if entry.policy.check(session.attributes):
                accessible.append(data_id)
        
        return accessible


class DynamicEnvelopeClient:
    """Client for the dynamic envelope server"""
    
    def __init__(self, server: DynamicEnvelopeServer):
        self.server = server
        self.session: Optional[UserSession] = None
        self.private_key: Optional[rsa.RSAPrivateKey] = None
        self.certificate: Optional[x509.Certificate] = None
    
    def authenticate(self, cert_pem: str, private_key: rsa.RSAPrivateKey) -> bool:
        """Authenticate with the server using client certificate"""
        self.private_key = private_key
        self.certificate = x509.load_pem_x509_certificate(cert_pem.encode())
        
        self.session = self.server.authenticate_user(cert_pem)
        return self.session is not None
    
    def access_data(self, data_id: str) -> Optional[bytes]:
        """
        Access and decrypt data:
        1. Request envelope from server
        2. Decrypt envelope with private key to get DEK
        3. Fetch encrypted data
        4. Decrypt data with DEK
        """
        if not self.session or not self.private_key:
            return None
        
        # Request envelope
        envelope = self.server.request_envelope(
            self.session.session_id,
            data_id,
            self.certificate.public_key()
        )
        
        if not envelope:
            return None
        
        # Decrypt envelope to get DEK
        try:
            dek = self.private_key.decrypt(
                envelope,
                padding.OAEP(
                    mgf=padding.MGF1(algorithm=hashes.SHA256()),
                    algorithm=hashes.SHA256(),
                    label=None
                )
            )
        except Exception as e:
            print(f"[Client] Failed to decrypt envelope: {e}")
            return None
        
        # Get encrypted data
        entry = self.server.get_encrypted_data(data_id)
        if not entry:
            return None
        
        # Decrypt data
        aesgcm = AESGCM(dek)
        try:
            plaintext = aesgcm.decrypt(entry.nonce, entry.encrypted_data, None)
            return plaintext
        except Exception as e:
            print(f"[Client] Failed to decrypt data: {e}")
            return None


def demo():
    """Demonstrate the dynamic envelope architecture"""
    print("=" * 70)
    print("Babblib Dynamic Envelope Server Demo")
    print("=" * 70)
    print("\nArchitecture: On-demand envelope generation")
    print("- Data encrypted once with random DEK")
    print("- DEK stored encrypted with master key")
    print("- Envelopes generated dynamically for authorized users")
    print()
    
    # Setup
    from cert_generator import generate_test_certificates, load_certificate, load_private_key
    import os
    
    if not os.path.exists('certs/user1.crt'):
        print("[Setup] Generating certificates...")
        generate_test_certificates()
    
    print("[Setup] Creating server...")
    server = DynamicEnvelopeServer()
    
    # Load certificates
    user1_cert = load_certificate('certs/user1.crt')
    user2_cert = load_certificate('certs/user2.crt')
    user3_cert = load_certificate('certs/user3.crt')
    
    user1_key = load_private_key('certs/user1.key')
    user2_key = load_private_key('certs/user2.key')
    user3_key = load_private_key('certs/user3.key')
    
    user1_pem = user1_cert.public_bytes(serialization.Encoding.PEM).decode()
    user2_pem = user2_cert.public_bytes(serialization.Encoding.PEM).decode()
    user3_pem = user3_cert.public_bytes(serialization.Encoding.PEM).decode()
    
    # Register users
    print("\n[1] Registering users...")
    
    users = [
        ('user1', user1_cert, {'department': 'Engineering', 'clearance_level': 'secret', 'roles': ['developer']}),
        ('user2', user2_cert, {'department': 'Sales', 'clearance_level': 'confidential', 'roles': ['sales']}),
        ('user3', user3_cert, {'department': 'Engineering', 'clearance_level': 'public', 'roles': ['intern']}),
    ]
    
    for user_id, cert, attrs in users:
        fingerprint = cert.fingerprint(hashes.SHA256()).hex()
        attrs['user_id'] = user_id
        server.register_user(fingerprint, attrs)
        print(f"  ✓ Registered {user_id}: {attrs['department']}, {attrs['clearance_level']}")
    
    # Store encrypted data with policy
    print("\n[2] Storing encrypted data with access policies...")
    
    # Secret engineering data
    policy1 = AccessPolicy(
        min_clearance='secret',
        allowed_departments=['Engineering'],
        required_roles=['developer']
    )
    secret_data = b"Classified: New encryption algorithm design"
    data_id1 = server.store_data(secret_data, policy1)
    print(f"  ✓ Stored secret data: {data_id1[:16]}...")
    print(f"    Policy: {policy1.to_dict()}")
    
    # Confidential sales data
    policy2 = AccessPolicy(
        min_clearance='confidential',
        allowed_departments=['Sales', 'Engineering']
    )
    sales_data = b"Q4 Sales Projections - CONFIDENTIAL"
    data_id2 = server.store_data(sales_data, policy2)
    print(f"  ✓ Stored sales data: {data_id2[:16]}...")
    print(f"    Policy: {policy2.to_dict()}")
    
    # Public announcement
    policy3 = AccessPolicy(min_clearance='public')
    public_data = b"Company picnic this Friday - everyone welcome!"
    data_id3 = server.store_data(public_data, policy3)
    print(f"  ✓ Stored public data: {data_id3[:16]}...")
    print(f"    Policy: {policy3.to_dict()}")
    
    # Test access
    print("\n[3] Testing data access...")
    
    clients = [
        ('User 1 (Eng, Secret, Developer)', user1_pem, user1_key),
        ('User 2 (Sales, Confidential)', user2_pem, user2_key),
        ('User 3 (Eng, Public, Intern)', user3_pem, user3_key),
    ]
    
    data_items = [
        ('Secret Algorithm', data_id1),
        ('Sales Data', data_id2),
        ('Public Announcement', data_id3),
    ]
    
    for user_name, cert_pem, key in clients:
        print(f"\n  {user_name}:")
        
        client = DynamicEnvelopeClient(server)
        if not client.authenticate(cert_pem, key):
            print(f"    ✗ Authentication failed")
            continue
        
        for data_name, data_id in data_items:
            result = client.access_data(data_id)
            if result:
                print(f"    ✓ {data_name}: {result.decode()[:40]}...")
            else:
                print(f"    ✗ {data_name}: Access denied")
    
    # Show access logs
    print("\n[4] Access logs:")
    for data_id, entry in server.data_store.items():
        print(f"\n  Data: {data_id[:16]}...")
        for log in entry.access_log:
            status = "✓ GRANTED" if log['granted'] else "✗ DENIED"
            print(f"    {status} to {log['user_id']} at {log['timestamp']}")
    
    print("\n" + "=" * 70)
    print("Demo complete!")
    print("=" * 70)


if __name__ == '__main__':
    demo()
