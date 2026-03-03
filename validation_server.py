#!/usr/bin/env python3
"""
Babblib Validation Server - Dynamic Attribute-Based Access Control

This implements a certificate validation server that:
1. Accepts client certificates from unknown users
2. Validates the certificate against a CA
3. Looks up user attributes in a directory/attribute store
4. Issues attribute credentials or session decryption keys

This allows users to be unknown at encryption time - access is determined
at decryption time based on their verified attributes.
"""

import os
import sys
import json
import base64
import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set
from dataclasses import dataclass, asdict
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding, ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

# Add parent to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crypto_engine import SecureDataEncryptor, EncryptedDataBlock


@dataclass
class UserAttributes:
    """Attributes associated with a user certificate"""
    user_id: str
    email: str
    department: str
    clearance_level: str  # 'public', 'confidential', 'secret', 'topsecret'
    roles: List[str]
    cert_fingerprint: str
    issued_at: datetime
    expires_at: datetime
    
    def to_dict(self) -> dict:
        return {
            'user_id': self.user_id,
            'email': self.email,
            'department': self.department,
            'clearance_level': self.clearance_level,
            'roles': self.roles,
            'cert_fingerprint': self.cert_fingerprint,
            'issued_at': self.issued_at.isoformat(),
            'expires_at': self.expires_at.isoformat()
        }
    
    def satisfies_policy(self, policy: 'AccessPolicy') -> bool:
        """Check if this user's attributes satisfy an access policy"""
        # Check clearance level
        clearance_levels = ['public', 'confidential', 'secret', 'topsecret']
        user_level_idx = clearance_levels.index(self.clearance_level)
        required_level_idx = clearance_levels.index(policy.min_clearance)
        
        if user_level_idx < required_level_idx:
            return False
        
        # Check department (if specified)
        if policy.allowed_departments and self.department not in policy.allowed_departments:
            return False
        
        # Check roles (must have at least one required role)
        if policy.required_roles and not any(r in self.roles for r in policy.required_roles):
            return False
        
        return True


@dataclass
class AccessPolicy:
    """Policy that defines who can access encrypted data"""
    min_clearance: str = 'public'
    allowed_departments: Optional[List[str]] = None
    required_roles: Optional[List[str]] = None
    data_id: str = ''
    
    def to_dict(self) -> dict:
        return {
            'min_clearance': self.min_clearance,
            'allowed_departments': self.allowed_departments,
            'required_roles': self.required_roles,
            'data_id': self.data_id
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'AccessPolicy':
        return cls(
            min_clearance=data.get('min_clearance', 'public'),
            allowed_departments=data.get('allowed_departments'),
            required_roles=data.get('required_roles'),
            data_id=data.get('data_id', '')
        )
    
    def to_expression(self) -> str:
        """Convert to human-readable policy expression"""
        parts = [f"Clearance >= {self.min_clearance}"]
        if self.allowed_departments:
            parts.append(f"Department in {self.allowed_departments}")
        if self.required_roles:
            parts.append(f"Role in {self.required_roles}")
        return " AND ".join(parts)


@dataclass
class SessionKey:
    """Temporary session key for data access"""
    key_id: str
    encrypted_dek: bytes  # DEK encrypted with user's public key
    policy: AccessPolicy
    expires_at: datetime
    
    def to_dict(self) -> dict:
        return {
            'key_id': self.key_id,
            'encrypted_dek': base64.b64encode(self.encrypted_dek).decode(),
            'policy': self.policy.to_dict(),
            'expires_at': self.expires_at.isoformat()
        }


class MockAttributeDirectory:
    """
    Mock attribute directory - in production this would be LDAP/Active Directory/Database
    
    This simulates a directory where users register their certificates
    and administrators assign attributes.
    """
    
    def __init__(self):
        self.users: Dict[str, UserAttributes] = {}  # by cert fingerprint
        self.pending_registrations: Dict[str, dict] = {}  # pending approval
    
    def register_certificate(self, certificate: x509.Certificate, 
                           user_info: dict) -> str:
        """
        Register a new certificate with the directory.
        Returns a registration ID for approval.
        """
        fingerprint = certificate.fingerprint(hashes.SHA256()).hex()
        reg_id = secrets.token_urlsafe(16)
        
        # Extract info from certificate
        subject = certificate.subject
        email = self._get_attr(subject, x509.NameOID.EMAIL_ADDRESS) or \
                self._get_attr(subject, x509.NameOID.COMMON_NAME) + "@example.com"
        
        self.pending_registrations[reg_id] = {
            'fingerprint': fingerprint,
            'email': email,
            'cert_pem': certificate.public_bytes(serialization.Encoding.PEM).decode(),
            'registered_at': datetime.utcnow().isoformat(),
            'user_info': user_info
        }
        
        return reg_id
    
    def approve_registration(self, reg_id: str, attributes: dict) -> UserAttributes:
        """Approve a pending registration and assign attributes"""
        if reg_id not in self.pending_registrations:
            raise ValueError("Registration not found")
        
        pending = self.pending_registrations.pop(reg_id)
        
        user_attrs = UserAttributes(
            user_id=attributes.get('user_id', secrets.token_hex(8)),
            email=pending['email'],
            department=attributes.get('department', 'Unassigned'),
            clearance_level=attributes.get('clearance_level', 'public'),
            roles=attributes.get('roles', ['viewer']),
            cert_fingerprint=pending['fingerprint'],
            issued_at=datetime.utcnow(),
            expires_at=datetime.utcnow() + timedelta(days=365)
        )
        
        self.users[pending['fingerprint']] = user_attrs
        return user_attrs
    
    def get_user_by_fingerprint(self, fingerprint: str) -> Optional[UserAttributes]:
        """Look up user by certificate fingerprint"""
        return self.users.get(fingerprint)
    
    def get_user_by_cert(self, certificate: x509.Certificate) -> Optional[UserAttributes]:
        """Look up user by certificate"""
        fingerprint = certificate.fingerprint(hashes.SHA256()).hex()
        return self.get_user_by_fingerprint(fingerprint)
    
    def _get_attr(self, name: x509.Name, oid: x509.NameOID) -> Optional[str]:
        """Helper to get attribute from certificate subject"""
        try:
            return name.get_attributes_for_oid(oid)[0].value
        except IndexError:
            return None


class ValidationServer:
    """
    Central validation server that:
    1. Validates client certificates
    2. Looks up user attributes
    3. Issues session keys for authorized access
    """
    
    def __init__(self, ca_cert_path: str, private_key_path: str):
        self.ca_cert = self._load_ca(ca_cert_path)
        self.private_key = self._load_private_key(private_key_path)
        self.directory = MockAttributeDirectory()
        self.session_keys: Dict[str, SessionKey] = {}
        self.encrypted_data_store: Dict[str, EncryptedPolicyData] = {}
    
    def _load_ca(self, path: str) -> x509.Certificate:
        with open(path, 'rb') as f:
            return x509.load_pem_x509_certificate(f.read())
    
    def _load_private_key(self, path: str) -> rsa.RSAPrivateKey:
        with open(path, 'rb') as f:
            return serialization.load_pem_private_key(f.read(), password=None)
    
    def validate_client_certificate(self, cert_pem: str) -> Optional[x509.Certificate]:
        """
        Validate a client certificate:
        1. Check it's a valid PEM certificate
        2. Verify it's signed by our CA
        3. Check it hasn't expired
        """
        try:
            cert = x509.load_pem_x509_certificate(cert_pem.encode())
            
            # Check expiration
            now = datetime.utcnow()
            if cert.not_valid_before > now or cert.not_valid_after < now:
                print(f"[ValidationServer] Certificate expired or not yet valid")
                return None
            
            # Verify signature with CA
            try:
                self.ca_cert.public_key().verify(
                    cert.signature,
                    cert.tbs_certificate_bytes,
                    padding.PKCS1v15(),
                    cert.signature_hash_algorithm
                )
            except Exception as e:
                print(f"[ValidationServer] Certificate signature verification failed: {e}")
                return None
            
            return cert
            
        except Exception as e:
            print(f"[ValidationServer] Certificate parsing failed: {e}")
            return None
    
    def request_access(self, cert_pem: str, data_id: str) -> Optional[SessionKey]:
        """
        User requests access to encrypted data.
        
        1. Validate their certificate
        2. Look up their attributes
        3. Check if they satisfy the data's policy
        4. If authorized, issue a session key (encrypted DEK)
        """
        # Step 1: Validate certificate
        cert = self.validate_client_certificate(cert_pem)
        if not cert:
            print(f"[ValidationServer] Certificate validation failed")
            return None
        
        # Step 2: Look up user attributes
        user_attrs = self.directory.get_user_by_cert(cert)
        if not user_attrs:
            print(f"[ValidationServer] User not registered in directory")
            return None
        
        # Step 3: Get the policy for this data
        if data_id not in self.encrypted_data_store:
            print(f"[ValidationServer] Data not found: {data_id}")
            return None
        
        policy_data = self.encrypted_data_store[data_id]
        
        # Step 4: Check policy satisfaction
        if not user_attrs.satisfies_policy(policy_data.policy):
            print(f"[ValidationServer] User does not satisfy policy")
            print(f"  User: {user_attrs.clearance_level}, {user_attrs.department}, {user_attrs.roles}")
            print(f"  Policy: {policy_data.policy.to_expression()}")
            return None
        
        # Step 5: Issue session key (encrypt DEK with user's public key)
        encrypted_dek = cert.public_key().encrypt(
            policy_data.dek,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )
        
        session_key = SessionKey(
            key_id=secrets.token_urlsafe(16),
            encrypted_dek=encrypted_dek,
            policy=policy_data.policy,
            expires_at=datetime.utcnow() + timedelta(hours=1)
        )
        
        self.session_keys[session_key.key_id] = session_key
        
        print(f"[ValidationServer] Access granted to {user_attrs.user_id} for {data_id}")
        return session_key
    
    def encrypt_data_with_policy(self, data: bytes, policy: AccessPolicy) -> str:
        """
        Encrypt data with an access policy (not specific users).
        
        Returns a data_id that can be used to request access.
        """
        # Generate DEK
        dek = AESGCM.generate_key(bit_length=256)
        
        # Encrypt data with DEK
        aesgcm = AESGCM(dek)
        nonce = os.urandom(12)
        encrypted_data = aesgcm.encrypt(nonce, data, None)
        
        # Store encrypted data with policy
        data_id = secrets.token_urlsafe(16)
        self.encrypted_data_store[data_id] = EncryptedPolicyData(
            data_id=data_id,
            encrypted_data=encrypted_data,
            nonce=nonce,
            dek=dek,
            policy=policy
        )
        
        print(f"[ValidationServer] Encrypted data with policy: {policy.to_expression()}")
        return data_id
    
    def get_encrypted_data(self, data_id: str) -> Optional['EncryptedPolicyData']:
        """Get encrypted data by ID (anyone can fetch this, but only authorized users can decrypt)"""
        return self.encrypted_data_store.get(data_id)


@dataclass
class EncryptedPolicyData:
    """Encrypted data with associated access policy"""
    data_id: str
    encrypted_data: bytes
    nonce: bytes
    dek: bytes  # The data encryption key (stored server-side temporarily)
    policy: AccessPolicy
    
    def to_public_dict(self) -> dict:
        """Return public info (no DEK!)"""
        return {
            'data_id': self.data_id,
            'encrypted_data': base64.b64encode(self.encrypted_data).decode(),
            'nonce': base64.b64encode(self.nonce).decode(),
            'policy': self.policy.to_dict()
        }


class PolicyBasedEncryptor:
    """
    Client-side encryptor that works with the validation server.
    
    Instead of encrypting for specific users, encrypt for a policy.
    Users prove their attributes to the validation server to get decryption keys.
    """
    
    def __init__(self, validation_server: ValidationServer):
        self.server = validation_server
    
    def encrypt(self, data: bytes, policy: AccessPolicy) -> str:
        """Encrypt data with a policy, return data_id"""
        return self.server.encrypt_data_with_policy(data, policy)


class PolicyBasedDecryptor:
    """
    Client-side decryptor that works with the validation server.
    """
    
    def __init__(self, validation_server: ValidationServer):
        self.server = validation_server
    
    def decrypt(self, data_id: str, cert_pem: str, private_key: rsa.RSAPrivateKey) -> Optional[bytes]:
        """
        Decrypt data by:
        1. Requesting access from validation server
        2. Getting session key (encrypted DEK)
        3. Decrypting DEK with private key
        4. Decrypting data with DEK
        """
        # Step 1: Request access
        session_key = self.server.request_access(cert_pem, data_id)
        if not session_key:
            return None
        
        # Step 2: Get encrypted data
        encrypted_data = self.server.get_encrypted_data(data_id)
        if not encrypted_data:
            return None
        
        # Step 3: Decrypt DEK with private key
        try:
            dek = private_key.decrypt(
                session_key.encrypted_dek,
                padding.OAEP(
                    mgf=padding.MGF1(algorithm=hashes.SHA256()),
                    algorithm=hashes.SHA256(),
                    label=None
                )
            )
        except Exception as e:
            print(f"[Decryptor] Failed to decrypt DEK: {e}")
            return None
        
        # Step 4: Decrypt data
        aesgcm = AESGCM(dek)
        try:
            plaintext = aesgcm.decrypt(
                encrypted_data.nonce,
                encrypted_data.encrypted_data,
                None
            )
            return plaintext
        except Exception as e:
            print(f"[Decryptor] Failed to decrypt data: {e}")
            return None


def demo():
    """Demonstrate the validation server architecture"""
    print("=" * 70)
    print("Babblib Validation Server - Dynamic Attribute-Based Access Control Demo")
    print("=" * 70)
    print()
    
    # Setup
    from cert_generator import generate_test_certificates, load_certificate, load_private_key
    import os
    
    # Generate certificates if needed
    if not os.path.exists('certs/user1.crt'):
        print("[Setup] Generating test certificates...")
        generate_test_certificates()
    
    # Create validation server
    print("[Setup] Creating validation server...")
    server = ValidationServer('certs/ca.crt', 'certs/ca.key')
    
    # Load user certificates
    user1_cert = load_certificate('certs/user1.crt')
    user2_cert = load_certificate('certs/user2.crt')
    user3_cert = load_certificate('certs/user3.crt')
    
    user1_key = load_private_key('certs/user1.key')
    user2_key = load_private_key('certs/user2.key')
    user3_key = load_private_key('certs/user3.key')
    
    # Register users with different attributes
    print("\n[1] Registering users with attributes...")
    
    # User 1: Engineering, Secret clearance
    reg1 = server.directory.register_certificate(user1_cert, {'name': 'User One'})
    attrs1 = server.directory.approve_registration(reg1, {
        'user_id': 'user1',
        'department': 'Engineering',
        'clearance_level': 'secret',
        'roles': ['developer', 'admin']
    })
    print(f"  ✓ User1: {attrs1.department}, {attrs1.clearance_level}, {attrs1.roles}")
    
    # User 2: Sales, Confidential clearance
    reg2 = server.directory.register_certificate(user2_cert, {'name': 'User Two'})
    attrs2 = server.directory.approve_registration(reg2, {
        'user_id': 'user2',
        'department': 'Sales',
        'clearance_level': 'confidential',
        'roles': ['sales_rep']
    })
    print(f"  ✓ User2: {attrs2.department}, {attrs2.clearance_level}, {attrs2.roles}")
    
    # User 3: Engineering, Public clearance
    reg3 = server.directory.register_certificate(user3_cert, {'name': 'User Three'})
    attrs3 = server.directory.approve_registration(reg3, {
        'user_id': 'user3',
        'department': 'Engineering',
        'clearance_level': 'public',
        'roles': ['intern']
    })
    print(f"  ✓ User3: {attrs3.department}, {attrs3.clearance_level}, {attrs3.roles}")
    
    # Encrypt data with policy
    print("\n[2] Encrypting data with access policy...")
    policy = AccessPolicy(
        min_clearance='secret',
        allowed_departments=['Engineering'],
        required_roles=['developer'],
        data_id='secret-project-data'
    )
    print(f"  Policy: {policy.to_expression()}")
    
    encryptor = PolicyBasedEncryptor(server)
    secret_data = b"Secret Project: Nuclear Reactor Design v2.0 - Top Secret"
    data_id = encryptor.encrypt(secret_data, policy)
    print(f"  ✓ Data encrypted, ID: {data_id[:16]}...")
    
    # Try decryption as different users
    decryptor = PolicyBasedDecryptor(server)
    
    print("\n[3] Attempting decryption as different users...")
    
    # User 1: Should succeed (Engineering, Secret, Developer)
    print("\n  User 1 (Engineering, Secret, Developer):")
    cert1_pem = user1_cert.public_bytes(serialization.Encoding.PEM).decode()
    result1 = decryptor.decrypt(data_id, cert1_pem, user1_key)
    if result1:
        print(f"    ✓ SUCCESS: {result1.decode()}")
    else:
        print(f"    ✗ ACCESS DENIED")
    
    # User 2: Should fail (Sales, not Engineering)
    print("\n  User 2 (Sales, Confidential, Sales Rep):")
    cert2_pem = user2_cert.public_bytes(serialization.Encoding.PEM).decode()
    result2 = decryptor.decrypt(data_id, cert2_pem, user2_key)
    if result2:
        print(f"    ✓ SUCCESS: {result2.decode()}")
    else:
        print(f"    ✗ ACCESS DENIED (wrong department, insufficient clearance)")
    
    # User 3: Should fail (Public clearance, not Secret)
    print("\n  User 3 (Engineering, Public, Intern):")
    cert3_pem = user3_cert.public_bytes(serialization.Encoding.PEM).decode()
    result3 = decryptor.decrypt(data_id, cert3_pem, user3_key)
    if result3:
        print(f"    ✓ SUCCESS: {result3.decode()}")
    else:
        print(f"    ✗ ACCESS DENIED (insufficient clearance, wrong role)")
    
    # Test with less restrictive policy
    print("\n[4] Testing with less restrictive policy...")
    policy2 = AccessPolicy(
        min_clearance='public',
        data_id='public-announcement'
    )
    print(f"  Policy: {policy2.to_expression()}")
    
    public_data = b"Company picnic next Friday - All welcome!"
    data_id2 = encryptor.encrypt(public_data, policy2)
    
    print("\n  User 3 (Public clearance):")
    result4 = decryptor.decrypt(data_id2, cert3_pem, user3_key)
    if result4:
        print(f"    ✓ SUCCESS: {result4.decode()}")
    else:
        print(f"    ✗ ACCESS DENIED")
    
    print("\n" + "=" * 70)
    print("Demo complete!")
    print("=" * 70)


if __name__ == '__main__':
    demo()
