# Babblib Architecture Comparison

This document compares three different approaches to PKI-based encrypted data access.

---

## Architecture 1: Pre-Generated Envelopes (Original)

**File:** `crypto_engine.py`, `flask/app.py`

### How It Works
1. Data is encrypted with a random AES key (DEK)
2. The DEK is encrypted separately for **each authorized user** using their public key
3. The encrypted data + all envelopes are stored together
4. When a user requests data, they receive the data plus their specific envelope
5. User decrypts the envelope with their private key to get the DEK
6. User decrypts the data with the DEK

```
Encrypt: Data → AES(DEK) → {User1: RSA(DEK), User2: RSA(DEK), ...}
Store:   EncryptedData + Envelopes
Access:  User gets Data + TheirEnvelope → Decrypt → Data
```

### Pros
- Simple and fast access (no server-side crypto during access)
- Works offline once data is downloaded
- Envelopes can be cached

### Cons
- Must know all authorized users **in advance**
- Data size grows with number of users (O(n) envelopes)
- Adding new users requires re-encryption or data owner intervention

### Best For
- Small, fixed groups of users
- Offline data sharing
- High-read scenarios where access speed is critical

---

## Architecture 2: Validation Server with Policy-Based Encryption

**File:** `validation_server.py`, `flask/validation_app.py`

### How It Works
1. Data is encrypted with a random DEK
2. The DEK is encrypted with the server's master key and stored
3. An **access policy** is defined (e.g., "Engineering + Secret clearance")
4. Users register their certificates with attributes
5. When a user requests access, the server validates their certificate
6. Server checks if user's attributes satisfy the policy
7. If yes, server decrypts DEK with master key, re-encrypts with user's public key
8. User receives the envelope and decrypts as before

```
Encrypt:  Data → AES(DEK) → MasterEncrypt(DEK) + Policy
Store:    EncryptedData + EncryptedDEK + Policy
Access:   User requests access → Server validates → 
          Server decrypts DEK → Re-encrypts for user → 
          User decrypts envelope → Decrypts data
```

### Pros
- **Don't need to know users in advance** - just define policies
- Users can be added/removed without changing encrypted data
- Flexible attribute-based access control
- Centralized audit logging

### Cons
- Requires online access to validation server
- Server holds master key (high-value target)
- Access generation requires server-side crypto (slower)
- Single point of failure/compromise

### Best For
- Large organizations with dynamic user bases
- Need for fine-grained, policy-based access
- When user attributes change frequently
- Centralized audit requirements

---

## Architecture 3: Dynamic Envelope Generation

**File:** `dynamic_envelope_server.py`

### How It Works
1. Data is encrypted with a random DEK (same as #2)
2. DEK is encrypted with server's master key
3. Access policy is stored with the data
4. User authenticates with client certificate
5. Server maintains a user directory with permissions
6. When user requests data, server checks permissions in real-time
7. If authorized, server generates envelope on-the-fly
8. User decrypts envelope and data as before

```
Similar to Architecture 2, but:
- Simpler session management
- Real-time permission checking
- Can integrate with external identity providers
```

### Pros
- **Most flexible** - integrates with existing identity systems
- Real-time access control decisions
- Can revoke access instantly
- Can add users without re-encryption

### Cons
- Same as Architecture 2 (online requirement, master key risk)
- More complex server infrastructure
- Requires maintaining user directory

### Best For
- Enterprise environments with existing identity infrastructure
- Need for real-time access revocation
- Complex, changing organizational structures

---

## Comparison Table

| Feature | Pre-Generated Envelopes | Validation Server | Dynamic Envelope |
|---------|------------------------|-------------------|------------------|
| **Know users in advance?** | Required | Not required | Not required |
| **Add new users** | Re-encrypt | Automatic | Automatic |
| **Remove user access** | Remove envelope | Policy change | Policy/Directory update |
| **Offline access** | Yes | No | No |
| **Server availability** | Not required | Required | Required |
| **Access speed** | Fast | Slower | Slower |
| **Scalability** | Limited by envelope count | Good | Good |
| **Master key risk** | None | High | High |
| **Policy complexity** | Simple | Rich | Rich |
| **Audit logging** | Client-side | Server-side | Server-side |

---

## Security Considerations

### All Architectures

**Key Management:**
- Client private keys must be protected (browser cert store, HSM, etc.)
- Certificate lifecycle management (renewal, revocation)

**Data at Rest:**
- All architectures use AES-256-GCM for data encryption
- DEK protection varies by architecture

**Data in Transit:**
- mTLS recommended for all server communications

### Architecture-Specific

**Pre-Generated Envelopes:**
- Risk: If data block is stolen, attacker has all envelopes
- Mitigation: Strong client key protection

**Validation/Dynamic Servers:**
- Risk: Master key compromise = all data exposed
- Mitigation: HSM for master key, strict access controls
- Risk: Server impersonation
- Mitigation: Certificate pinning, mTLS

---

## Quick Start Guide

### Choose Architecture 1 If:
```python
# You know exactly who needs access
authorized_users = ['alice@example.com', 'bob@example.com']
data_block = encryptor.encrypt_for_users(data, authorized_users)
```

### Choose Architecture 2 If:
```python
# You know the requirements, not the specific users
policy = AccessPolicy(
    min_clearance='secret',
    allowed_departments=['Engineering'],
    required_roles=['developer']
)
data_id = encryptor.encrypt(data, policy)
# Anyone with matching attributes can request access
```

### Choose Architecture 3 If:
```python
# You have complex, changing access requirements
# and need real-time permission checking
server.register_user(cert_fingerprint, {
    'department': 'Engineering',
    'manager': 'Alice',
    'project': 'Project X',
    'custom_check': lambda attrs: attrs['budget_approved']
})
```

---

## Hybrid Approaches

You can combine architectures:

### Multi-Tier Access
```
Tier 1 (Fast): Pre-generated envelopes for frequent users
Tier 2 (Policy): Validation server for department-level access
Tier 3 (Dynamic): Real-time approval for exceptional access
```

### Escrow Model
```
Data encrypted with Pre-Generated Envelopes
+ Master key held in escrow (Validation Server)
+ Emergency access through validation server
```

---

## Production Recommendations

### High Security (Government, Finance)
- Use **Pre-Generated Envelopes** for classified data
- Strict user vetting and known recipient lists
- Offline data distribution when possible

### Enterprise (Corporate Data)
- Use **Validation Server** for most data
- Integrate with Active Directory/LDAP
- HSM for master key protection

### Cloud SaaS
- Use **Dynamic Envelope** with external IdP
- OAuth/OpenID Connect for user auth
- Short-lived session tokens

### IoT / Edge
- Use **Pre-Generated Envelopes** 
- Device certificates provisioned at manufacture
- Offline operation capability

---

## Implementation Checklist

### Pre-Generated Envelopes
- [ ] Certificate distribution mechanism
- [ ] Envelope rotation when users added/removed
- [ ] Client-side decryption implementation
- [ ] Backup/recovery for lost client keys

### Validation Server
- [ ] Master key HSM integration
- [ ] Attribute directory integration
- [ ] Session management and timeouts
- [ ] Audit logging system
- [ ] Rate limiting on access requests

### Dynamic Envelope
- [ ] Identity provider integration
- [ ] Real-time permission updates
- [ ] Session revocation mechanism
- [ ] Load balancing for envelope generation
- [ ] Monitoring and alerting

---

## Code Examples

### All Three Architectures Side-by-Side

```python
# === ARCHITECTURE 1: Pre-Generated Envelopes ===
from crypto_engine import SecureDataEncryptor

encryptor = SecureDataEncryptor()

# Must know users in advance
user_certs = [alice_cert, bob_cert, charlie_cert]
data_block = encryptor.encrypt_for_users(secret_data, user_certs)

# Store data_block
# Later: User gets data_block, extracts their envelope, decrypts

# === ARCHITECTURE 2: Validation Server ===
from validation_server import ValidationServer, PolicyBasedEncryptor, AccessPolicy

server = ValidationServer('ca.crt', 'ca.key')
encryptor = PolicyBasedEncryptor(server)

# Define policy, not users
policy = AccessPolicy(
    min_clearance='secret',
    allowed_departments=['Engineering']
)
data_id = encryptor.encrypt(secret_data, policy)

# Later: User requests access, server validates, issues session key

# === ARCHITECTURE 3: Dynamic Envelope ===
from dynamic_envelope_server import DynamicEnvelopeServer, AccessPolicy

server = DynamicEnvelopeServer()

# Store with policy
data_id = server.store_data(secret_data, AccessPolicy(
    min_clearance='confidential',
    required_roles=['manager']
))

# Later: User authenticates, requests envelope on-demand
client = DynamicEnvelopeClient(server)
client.authenticate(cert_pem, private_key)
data = client.access_data(data_id)
```
