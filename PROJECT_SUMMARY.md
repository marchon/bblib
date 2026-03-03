# Babblib Project Summary

Complete implementation of PKI-based encrypted data access with multiple architectures and access control models.

## 📁 Project Structure

```
babblib/
│
├── Original Demo
│   ├── babbletest.py                    # Original concept demo (simulated encryption)
│   └── Babblib-Description.pdf          # Original project specification
│
├── Core Encryption (Real Crypto)
│   ├── crypto_engine.py                 # AES-256-GCM + RSA-OAEP encryption
│   └── cert_generator.py                # CA and client certificate generation
│
├── Access Control Models
│   ├── access_control_models.py         # RBAC + ABAC + ReBAC implementation
│   └── ACCESS_CONTROL_INTEGRATION.md    # Integration guide
│
├── Architecture 1: Pre-Generated Envelopes
│   ├── test_client.py                   # Command-line mTLS test client
│   └── README.md                        # Main documentation
│
├── Architecture 2: Validation Server (Policy-Based)
│   ├── validation_server.py             # Dynamic attribute-based access
│   └── flask/
│       ├── validation_app.py            # Flask server with validation
│       └── templates/
│           └── validation_index.html    # Web UI
│
├── Architecture 3: Dynamic Envelope
│   └── dynamic_envelope_server.py       # On-demand envelope generation
│
├── Architecture 4: Hierarchical Encryption
│   ├── hierarchical_encryption.py       # Nested JSON block encryption
│   └── HIERARCHICAL_ENCRYPTION.md       # Documentation
│
└── Configuration
    ├── ARCHITECTURE_COMPARISON.md       # Compare all approaches
    ├── PROJECT_SUMMARY.md               # This file
    └── certs/                           # Generated certificates
        ├── ca.crt/key                   # Certificate Authority
        ├── server.crt/key               # Server certificate
        └── user{1,2,3}.crt/key/pem      # Client certificates
```

## 🚀 Quick Start

### 1. Generate Certificates

```bash
python3 cert_generator.py
```

Creates:
- `certs/ca.crt` - Trust anchor
- `certs/server.crt` - For HTTPS/mTLS
- `certs/user{1,2,3}.pem` - For browser import

### 2. Run Crypto Demo

```bash
python3 crypto_engine.py
```

Tests real AES-256-GCM + RSA-OAEP encryption.

### 3. Run Access Control Demo

```bash
python3 access_control_models.py
```

Demonstrates RBAC + ABAC + ReBAC with hybrid evaluation.

### 4. Run Hierarchical Encryption Demo

```bash
python3 hierarchical_encryption.py
```

Shows selective disclosure of JSON tree branches.

### 5. Run Flask Server

```bash
cd flask
python3 app.py              # Original pre-generated envelopes
python3 validation_app.py   # Policy-based validation server
```

Visit: `https://localhost:5443`

## 🏗️ Architectures Implemented

### 1. Pre-Generated Envelopes
**Files:** `crypto_engine.py`, `flask/app.py`

- Encrypt data with random DEK
- Create per-user RSA-encrypted envelopes
- Users get data + their envelope
- ✅ Fast access, works offline
- ❌ Must know users in advance

```python
encryptor = SecureDataEncryptor()
data_block = encryptor.encrypt_for_users(data, [user1_cert, user2_cert])
```

### 2. Validation Server (Policy-Based)
**Files:** `validation_server.py`, `flask/validation_app.py`

- Encrypt with policy, not specific users
- DEK encrypted with server master key
- Users prove attributes to get session keys
- ✅ Dynamic users, fine-grained policies
- ❌ Requires online server

```python
policy = AccessPolicy(min_clearance='secret', allowed_departments=['Engineering'])
data_id = encryptor.encrypt(data, policy)
# Anyone satisfying policy can request access
```

### 3. Dynamic Envelope
**Files:** `dynamic_envelope_server.py`

- Store encrypted data + master-encrypted DEK
- Generate envelopes on-demand
- Real-time permission checking
- ✅ Most flexible, integrates with IdP
- ❌ More complex infrastructure

```python
server = DynamicEnvelopeServer()
data_id = server.store_data(data, policy)
# Envelope generated when user requests
```

### 4. Hierarchical Encryption
**Files:** `hierarchical_encryption.py`

- Each JSON layer encrypted separately
- Parent blocks encrypt child references
- Users only see accessible branches
- ✅ Selective disclosure, hidden structure
- ❌ More complex key management

```python
store = HierarchicalEncryptionStore()
child = store.create_block(content, metadata)
parent = store.create_block(content, children=[child])
# User without parent key can't see children
```

## 🔐 Access Control Models

### RBAC (Role-Based)
```python
rbac = RBACManager()
rbac.assign_role('bob', 'editor')
rbac.check_permission('bob', Permission.WRITE)
```

### ABAC (Attribute-Based)
```python
abac = ABACManager()
abac.authorize(user_id, data_id, 'read', environment)
# Checks: clearance, department, time, location, device
```

### ReBAC (Relationship-Based)
```python
rebac = ReBACManager()
rebac.share('alice', 'doc123', 'bob', 'editor')
rebac.authorize('bob', 'doc123', 'write')
```

### Hybrid (All Three)
```python
ac = HybridAccessControl()
result = ac.authorize(user_id, data_id, 'read')
# Tries ReBAC → ABAC → RBAC in order
```

## 📊 Comparison Matrix

| Feature | Pre-Gen | Validation | Dynamic | Hierarchical |
|---------|---------|------------|---------|--------------|
| Know users advance? | Required | Not required | Not required | Configurable |
| Offline access | ✅ | ❌ | ❌ | ✅ |
| Granularity | Document | Document | Document | Field/Block |
| Hidden structure | ❌ | ❌ | ❌ | ✅ |
| Complexity | Low | Medium | Medium | High |
| Best for | Small groups | Large orgs | Enterprise | Complex docs |

## 🎯 Use Cases

### Corporate Documents
```
Company Structure
├── Board Minutes (CEO only)
├── Financial Reports (CFO + Auditors)
└── HR Data (HR Department)

→ Use: Hierarchical Encryption + ABAC
```

### Healthcare Records
```
Patient Record
├── Demographics (All staff)
├── Vital Signs (Nurses+)
├── Diagnoses (Doctors+)
└── Mental Health (Psychiatrists only)

→ Use: Hierarchical Encryption + RBAC
```

### Collaborative Editing
```
Project Alpha
├── Design Specs (Design team)
├── Source Code (Engineers)
└── Launch Plans (PMs + Executives)

→ Use: ReBAC for sharing + ABAC for policies
```

### Classified Intelligence
```
Intelligence Report
├── Unclassified Summary (Press)
├── Confidential Details (Congress)
├── Secret Sources (Intelligence Committee)
└── Top Secret Methods (President)

→ Use: Validation Server with clearance policies
```

## 🔧 Integration Examples

### Basic Encryption
```python
from crypto_engine import SecureDataEncryptor, SecureDataDecryptor

# Encrypt
encryptor = SecureDataEncryptor()
data_block = encryptor.encrypt_for_users(plaintext, authorized_certs)

# Decrypt
decryptor = SecureDataDecryptor()
result = decryptor.decrypt_with_private_key(data_block, private_key, cert)
```

### With Access Control
```python
from validation_server import ValidationServer, PolicyBasedEncryptor
from access_control_models import HybridAccessControl

# Setup
server = ValidationServer('ca.crt', 'ca.key')
encryptor = PolicyBasedEncryptor(server)
ac = HybridAccessControl()

# Encrypt with policy
data_id = encryptor.encrypt(secret_data, policy)

# Access check + decrypt
result = ac.authorize(user_id, data_id, 'read')
if result['allowed']:
    session_key = server.request_access(cert_pem, data_id)
```

### Hierarchical Documents
```python
from hierarchical_encryption import (
    HierarchicalEncryptionStore,
    HierarchicalDecryptionSession
)

# Create tree
store = HierarchicalEncryptionStore()
leaf = store.create_block(content={'secret': 'formula'})
parent = store.create_block(content={'project': 'X'}, children=[leaf])

# Decrypt
session = HierarchicalDecryptionSession(user_id, access_control)
tree = session.decrypt_block(store, parent)
```

## 🛡️ Security Features

- **AES-256-GCM** for symmetric encryption
- **RSA-OAEP-SHA256** for asymmetric encryption
- **mTLS** for client authentication
- **Envelopes** protect DEKs
- **Hierarchical** encryption hides structure
- **ABAC** provides fine-grained context-aware policies
- **Audit logging** tracks all access attempts

## 📈 Performance

| Operation | Time Complexity |
|-----------|----------------|
| Encrypt (flat) | O(1) |
| Encrypt (hierarchical) | O(n) - n = tree depth |
| Decrypt | O(k) - k = accessible branches |
| Access check (RBAC) | O(1) |
| Access check (ABAC) | O(p) - p = policies |
| Key generation | ~1ms per envelope |

## 🔮 Future Enhancements

1. **Post-Quantum Cryptography** - Replace RSA with Kyber/Dilithium
2. **Searchable Encryption** - Search without decrypting
3. **Multi-Party Computation** - Require multiple parties to decrypt
4. **Blockchain Anchoring** - Immutable audit logs
5. **Hardware Security Modules** - Protect master keys
6. **Client-Side WebCrypto** - Browser-based decryption
7. **Attribute-Based Encryption** - CP-ABE/ KP-ABE integration

## 📚 Documentation

- `README.md` - Main project overview
- `ARCHITECTURE_COMPARISON.md` - Detailed architecture comparison
- `ACCESS_CONTROL_INTEGRATION.md` - Access control integration guide
- `HIERARCHICAL_ENCRYPTION.md` - Nested encryption documentation
- `certs/README.txt` - Certificate usage instructions

## 🧪 Testing

Run all demos:
```bash
# Certificate generation
python3 cert_generator.py

# Core encryption
python3 crypto_engine.py

# Access control models
python3 access_control_models.py

# Hierarchical encryption
python3 hierarchical_encryption.py

# Validation server
python3 validation_server.py

# Dynamic envelope
python3 dynamic_envelope_server.py

# Command-line client (with server running)
python3 test_client.py --user user1
```

## 📄 License

Educational/Demonstration purposes.

## 🙏 Credits

Based on the original Babblib concept for PKI-based attribute restriction.
Extended with real cryptography, multiple architectures, and comprehensive access control models.
