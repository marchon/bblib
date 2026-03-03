# Hierarchical Encryption for Nested JSON

This document explains the hierarchical encryption system that allows different users to see different portions of a JSON/document tree based on their authorization.

## Core Concept

```
┌─────────────────────────────────────────────────────────────────┐
│                    HIERARCHICAL ENCRYPTION                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Traditional Approach (Single Key):                              │
│  ┌─────────────────┐                                            │
│  │  JSON Document  │ ← One key encrypts everything              │
│  │  ├── Secret A   │    User either sees ALL or NOTHING         │
│  │  ├── Secret B   │                                            │
│  │  └── Secret C   │                                            │
│  └─────────────────┘                                            │
│                                                                  │
│  Hierarchical Approach (Multi-Key):                             │
│  ┌─────────────────┐                                            │
│  │  Root Block     │ ← DEK-Root                                 │
│  │  ├── Child A    │ ← DEK-A (encrypted ref in root)            │
│  │  │   └── GrandA │ ← DEK-GrandA (encrypted ref in A)          │
│  │  └── Child B    │ ← DEK-B (encrypted ref in root)            │
│  └─────────────────┘                                            │
│                                                                  │
│  User gets keys for blocks they're authorized for               │
│  Can't see/decrypt unauthorized branches                        │
└─────────────────────────────────────────────────────────────────┘
```

## How It Works

### 1. Block Structure

Each block contains:
```python
{
    "block_id": "unique_identifier",
    "metadata": {           # Unencrypted (for indexing/search)
        "title": "Block Name",
        "classification": "secret"
    },
    "encrypted_payload": "...",  # Actual content, encrypted with block's DEK
    "nonce": "...",              # AES nonce
    "encrypted_children": [       # References to child blocks
        {
            "block_id": "child_1",
            "encrypted_dek": "...",  # Child's DEK, encrypted with parent's DEK
            "access_policy_id": "policy_1"
        }
    ]
}
```

### 2. Encryption Process

```python
# 1. Create deepest blocks first (leaves)
leaf_dek = generate_dek()
leaf_content = encrypt(json_data, leaf_dek)

# 2. Create parent block
parent_dek = generate_dek()
parent_content = {...}

# 3. Encrypt child DEK with parent DEK
encrypted_child_dek = encrypt(leaf_dek, parent_dek)
parent_block.children.append(encrypted_child_dek)

# 4. Encrypt parent content
parent_block.encrypted_payload = encrypt(parent_content, parent_dek)
```

### 3. Decryption Process

```python
# User requests access to root
root_dek = request_key(user_id, "root")
if not root_dek:
    return "Access Denied"

# Decrypt root
root_content = decrypt(root_block.encrypted_payload, root_dek)

# Try to decrypt children (only authorized ones)
for child_ref in root_block.encrypted_children:
    try:
        # Decrypt child's DEK using parent's DEK
        child_dek = decrypt(child_ref.encrypted_dek, root_dek)
        
        # Now can access child block
        child_content = decrypt(child_block.encrypted_payload, child_dek)
        
        # Recursively access grandchildren...
    except:
        # Can't decrypt this child reference
        # Child is INVISIBLE to this user
        continue
```

### 4. Security Properties

| Property | Description |
|----------|-------------|
| **Selective Disclosure** | Users see only what they're authorized for |
| **Hidden Structure** | Can't see existence of unauthorized branches |
| **Granular Keys** | Each block has its own DEK |
| **Forward Secrecy** | Compromising one key doesn't expose everything |
| **No Metadata Leakage** | Block structure itself is encrypted |

## Comparison with Flat Encryption

| Feature | Flat Encryption | Hierarchical Encryption |
|---------|----------------|------------------------|
| **Visibility** | All-or-nothing | Partial views |
| **Structure Leakage** | Structure visible | Structure hidden |
| **Key Management** | Single key | Multiple keys |
| **Access Control** | At document level | At any level |
| **Performance** | One decryption | Multiple decryptions |
| **Use Case** | Simple docs | Complex hierarchies |

## Code Example

### Creating Hierarchical Data

```python
from hierarchical_encryption import HierarchicalEncryptionStore

store = HierarchicalEncryptionStore()

# Create leaf blocks (deepest level)
secret_formula = store.create_block(
    content={'formula': 'E=mc^2'},
    metadata={'title': 'Secret Formula', 'classification': 'secret'},
    access_policy_id='top_secret'
)

secret_code = store.create_block(
    content={'code': 'launch_nukes()'},
    metadata={'title': 'Launch Code', 'classification': 'secret'},
    access_policy_id='top_secret'
)

# Create parent with children
research_block = store.create_block(
    content={'project': 'Manhattan'},
    metadata={'title': 'Research Data', 'classification': 'secret'},
    children=[secret_formula, secret_code],  # References encrypted with parent's key
    access_policy_id='secret_clearance'
)

# Create root
root_block = store.create_block(
    content={'department': 'Physics'},
    metadata={'title': 'Department Files', 'classification': 'confidential'},
    children=[research_block],
    access_policy_id='department_access'
)
```

### User Access Session

```python
from hierarchical_encryption import HierarchicalDecryptionSession
from access_control_models import HybridAccessControl

# Setup access control
ac = HybridAccessControl()
# ... configure users and policies ...

# Create user session
session = HierarchicalDecryptionSession('scientist_alice', ac)

# Attempt to decrypt from root
result = session.decrypt_block(store, root_block_id)

# Result only contains accessible branches
print(json.dumps(result, indent=2))
```

### Expected Output for Different Users

**Scientist with Full Access:**
```json
{
  "block_id": "root",
  "metadata": {"title": "Department Files"},
  "content": {"department": "Physics"},
  "children": {
    "research": {
      "metadata": {"title": "Research Data"},
      "content": {"project": "Manhattan"},
      "children": {
        "formula": {
          "metadata": {"title": "Secret Formula"},
          "content": {"formula": "E=mc^2"}
        },
        "code": {
          "metadata": {"title": "Launch Code"},
          "content": {"code": "launch_nukes()"}
        }
      }
    }
  }
}
```

**Assistant with Limited Access:**
```json
{
  "block_id": "root",
  "metadata": {"title": "Department Files"},
  "content": {"department": "Physics"},
  "children": {}
  // No children visible - can't decrypt the references!
}
```

## Use Cases

### 1. Corporate Document Hierarchy

```
Company Structure
├── Board Minutes (Top Secret)
│   └── M&A Strategy
├── Financial Reports (Confidential)
│   ├── Q1 Results
│   └── Q2 Projections
└── HR Data (Internal)
    ├── Employee Records
    └── Salary Bands

Different users see different branches based on clearance
```

### 2. Medical Records

```
Patient Record
├── Demographics (All staff)
├── Vital Signs (Nurses+)
├── Diagnoses (Doctors+)
├── Lab Results (Specialists+)
└── Mental Health (Psychiatrists only)

Nurse sees: Demographics + Vital Signs
Doctor sees: All except Mental Health
Psychiatrist sees: Everything
```

### 3. Classified Government Documents

```
Intelligence Report
├── Unclassified Summary
├── Confidential Details
├── Secret Sources
└── Top Secret Methods

Press gets: Unclassified Summary
Congress gets: + Confidential Details
Intelligence Committee gets: + Secret Sources
President gets: Everything
```

### 4. Software Source Code

```
Project Repository
├── README.md (Public)
├── src/
│   ├── api/ (Engineers)
│   ├── core/ (Senior Engineers)
│   └── crypto/ (Security Team)
└── secrets/
    └── keys/ (DevOps only)

Junior Engineer: README + api/
Senior Engineer: + core/
Security Team: + crypto/
DevOps: Everything
```

## Integration with Access Control Models

```python
from hierarchical_encryption import HierarchicalEncryptionStore
from access_control_models import HybridAccessControl

store = HierarchicalEncryptionStore()
ac = HybridAccessControl()

# When creating a block, specify who can access
block_id = store.create_block(
    content=sensitive_data,
    metadata={'classification': 'secret'},
    access_policy_id='engineering_secret'
)

# Setup policy
resource = ResourceAttributes(
    data_id=block_id,
    classification='secret',
    department='Engineering',
    ...
)
ac.setup_resource(block_id, resource)

# Share with specific users
ac.rebac.share('owner', block_id, 'engineer_bob', 'viewer')

# During access, check authorization
session = HierarchicalDecryptionSession(user_id, ac)
result = session.decrypt_block(store, block_id)
# Only succeeds if user has ReBAC relationship AND satisfies ABAC policies
```

## Performance Considerations

### Decryption Chain

```
Root (DEK-Root)
  → Decrypt Child Ref 1 (using DEK-Root) → Get DEK-Child1
    → Decrypt Grandchild (using DEK-Child1) → Get DEK-Grandchild
  → Decrypt Child Ref 2 (using DEK-Root) → Get DEK-Child2
    → (No access? Skip entire branch)
```

**Optimization Strategies:**

1. **Key Caching**: Cache decrypted DEKs in session
2. **Lazy Loading**: Only decrypt visible branches
3. **Parallel Decryption**: Decrypt siblings in parallel
4. **Batched Requests**: Request multiple keys at once

```python
# Caching example
session.keys = {
    'root': dek_root,
    'child_1': dek_child1,  # Cached from previous access
    'child_2': None  # Failed - unauthorized
}
```

## Threat Model

### What This Protects Against

1. **Unauthorized Access**: Can't decrypt without proper keys
2. **Structure Analysis**: Can't see tree shape without keys
3. **Enumeration Attacks**: Can't list all child blocks
4. **Privilege Escalation**: Compromising one key doesn't expose siblings

### What This Doesn't Protect Against

1. **Traffic Analysis**: Block sizes may leak structure
2. **Side Channels**: Timing of decryption may reveal depth
3. **Collusion**: Multiple users sharing keys

### Mitigations

```python
# Add padding to hide block sizes
padded_content = content + os.urandom(random_padding_size)

# Add fake blocks to hide structure
fake_block = create_block(content=os.urandom(1024), ...)
parent.children.append(encrypt_fake_ref(fake_block))

# Rate limiting on key requests
if key_request_count > threshold:
    raise RateLimitException()
```

## API Reference

### HierarchicalEncryptionStore

```python
class HierarchicalEncryptionStore:
    def create_block(
        self,
        content: Union[dict, str, bytes],
        metadata: dict,
        parent_block_id: Optional[str] = None,
        access_policy_id: str = 'default',
        children: List[str] = None
    ) -> str:
        """Create a new encrypted block"""
        
    def get_block(self, block_id: str) -> Optional[EncryptedBlock]:
        """Get a block by ID"""
        
    def request_dek(
        self,
        block_id: str,
        user_id: str,
        access_control: HybridAccessControl
    ) -> Optional[bytes]:
        """Request DEK for a block (authorization check)"""
```

### HierarchicalDecryptionSession

```python
class HierarchicalDecryptionSession:
    def __init__(self, user_id: str, access_control: HybridAccessControl):
        """Create a decryption session for a user"""
        
    def request_key(self, store, block_id: str) -> Optional[bytes]:
        """Request and cache a key"""
        
    def decrypt_block(self, store, block_id: str) -> Optional[dict]:
        """Decrypt a block and its accessible children"""
        
    def get_access_summary(self) -> dict:
        """Get summary of accessible blocks"""
```

## Advanced Features

### 1. Selective Re-encryption

Change access without re-encrypting entire tree:

```python
# Revoke access to a subtree
parent.remove_child_ref(child_id)

# Grant access to new user
new_user_key = encrypt(child_dek, new_user_public_key)
```

### 2. Time-Bound Access

```python
from datetime import datetime, timedelta

# Create expiring reference
expiring_ref = EncryptedBlockRef(
    block_id=child_id,
    encrypted_dek=encrypted_dek,
    access_policy_id='temp_access',
    expires_at=datetime.now() + timedelta(hours=8)
)
```

### 3. Audit Logging

```python
# Track every key request
access_log.append({
    'user_id': user_id,
    'block_id': block_id,
    'granted': dek is not None,
    'timestamp': datetime.now(),
    'ip_address': request.ip
})
```

## Demo

Run the demo to see hierarchical encryption in action:

```bash
python hierarchical_encryption.py
```

This creates:
- A corporate document hierarchy
- 4 users with different access levels
- Demonstrates selective disclosure

Output shows each user sees only their authorized branches!

## Future Enhancements

1. **Blind Decryption**: Server helps decrypt without seeing content
2. **Searchable Encryption**: Search within encrypted blocks
3. **Multi-Party Computation**: Require multiple users to decrypt
4. **Quantum-Resistant**: Post-quantum cryptography for keys
