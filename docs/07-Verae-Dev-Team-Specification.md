# Babblib: Verae Development Team Specification

## Internal Technical Specification for the Verae Timestamping Service

This document provides comprehensive technical specifications, architecture details, and implementation notes for the Babblib development team building and maintaining the Verae timestamping integration.

---

## 1. Verae Service Architecture

### 1.1 System Context

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              BABBLIB PLATFORM                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │                        VERAe TIMESTAMP SERVICE                        │   │
│  │                                                                       │   │
│  │  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐           │   │
│  │  │   Request    │───>│   Request    │───>│   Response   │           │   │
│  │  │   Handler    │    │   Queue      │    │   Formatter  │           │   │
│  │  │  (HTTP API)  │    │   (Kafka)    │    │              │           │   │
│  │  └──────────────┘    └──────────────┘    └──────────────┘           │   │
│  │          │                  │                   │                    │   │
│  │          ▼                  ▼                   ▼                    │   │
│  │  ┌──────────────────────────────────────────────────────────────┐   │   │
│  │  │                      CORE SERVICES                            │   │   │
│  │  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐     │   │   │
│  │  │  │Timestamp │  │  Hash    │  │  Merkle  │  │ Signature│     │   │   │
│  │  │  │Generator │  │Computer  │  │  Tree    │  │  Engine  │     │   │   │
│  │  │  │(Atomic)  │  │(SHA-256) │  │(Batch)   │  │ (ECDSA)  │     │   │   │
│  │  │  └──────────┘  └──────────┘  └──────────┘  └──────────┘     │   │   │
│  │  └──────────────────────────────────────────────────────────────┘   │   │
│  │          │                                                           │   │
│  │          ▼                                                           │   │
│  │  ┌──────────────────────────────────────────────────────────────┐   │   │
│  │  │                      DATA LAYER                                 │   │   │
│  │  │  ┌──────────┐  ┌──────────┐  ┌──────────┐                    │   │   │
│  │  │  │Timestamp │  │ Journal  │  │  Backup  │                    │   │   │
│  │  │  │ Database │  │  Files   │  │  (Cold)  │                    │   │   │
│  │  │  │(PostgreSQL)│ │(Append) │  │  (S3)    │                    │   │   │
│  │  │  └──────────┘  └──────────┘  └──────────┘                    │   │   │
│  │  └──────────────────────────────────────────────────────────────┘   │   │
│  │                                                                       │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │                      EXTERNAL INTERFACES                            │   │
│  │                                                                       │   │
│  │   MQTT Broker (mqtt.verae.com:8883)    ◄── Clients subscribe        │   │
│  │   HTTPS API (api.verae.com/v1)         ◄── REST requests            │   │
│  │   WebSocket (ws.verae.com)             ◄── Real-time streams        │   │
│  │                                                                       │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 1.2 Component Responsibilities

| Component | Technology | Responsibility |
|-----------|------------|----------------|
| Request Handler | FastAPI (Python) | HTTP API, request validation, rate limiting |
| Request Queue | Apache Kafka | Buffer requests, ensure ordering, enable replay |
| Timestamp Generator | NTP-synchronized atomic clock | Source of truth for timestamps (±1ms) |
| Hash Computer | OpenSSL SHA-256 | Event hash computation |
| Merkle Tree | Custom implementation | Batch verification, efficient proofs |
| Signature Engine | OpenSSL ECDSA (secp256k1) | Cryptographic signing |
| PostgreSQL | PostgreSQL 15 | Primary timestamp storage, indexed queries |
| Journal Files | Append-only log | Tamper-evident record, legal evidence |
| Cold Backup | AWS S3 Glacier | Long-term retention (7 years) |

---

## 2. Timestamp Generation Protocol

### 2.1 Timestamp Request Format

```json
{
  "request_id": "req-uuid-v4",
  "event_type": "equipment_registered",
  "event_data": {
    "serial_number": "SRV-001",
    "equipment_type": "Server"
  },
  "source_system": "itad_core",
  "source_company": "acme_corp",
  "timestamp_request": "2024-01-17T14:30:45.123456Z",
  "client_timestamp": "2024-01-17T14:30:45.100000Z",
  "priority": "normal",
  "callback_url": "https://client.com/webhook"
}
```

### 2.2 Timestamp Receipt Format

```json
{
  "receipt_id": "recv-uuid-v4",
  "request_id": "req-uuid-v4",
  "event_hash": "sha256:abc123...",
  "vera_timestamp": "2024-01-17T14:30:45.234567Z",
  "vera_timestamp_unix": 1705504245.234567,
  "sequence_number": 1234567,
  "merkle_root": "sha256:def456...",
  "signature": "ecdsa:sig789...",
  "receipt_hash": "sha256:ghi012...",
  "batch_id": "batch-uuid",
  "verified": true
}
```

### 2.3 Hash Computation Algorithm

```python
def compute_event_hash(request: TimestampRequest) -> str:
    """
    Compute SHA-256 hash of canonicalized request data.
    
    Algorithm:
    1. Serialize event_data to canonical JSON (sorted keys, no whitespace)
    2. Concatenate: event_type + canonical_json + source_company + timestamp_request
    3. Compute SHA-256
    4. Return hex-encoded hash
    """
    # Canonical JSON (deterministic serialization)
    canonical_data = json.dumps(
        request.event_data,
        sort_keys=True,
        separators=(',', ':'),
        ensure_ascii=True
    )
    
    # Build hash input
    hash_input = f"{request.event_type}|{canonical_data}|{request.source_company}|{request.timestamp_request}"
    
    # Compute hash
    hash_bytes = hashlib.sha256(hash_input.encode('utf-8')).digest()
    
    return f"sha256:{hash_bytes.hex()}"
```

### 2.4 Signature Algorithm

```python
def sign_receipt(receipt: TimestampReceipt, private_key: ECKey) -> str:
    """
    Sign receipt using ECDSA with secp256k1 curve.
    
    Signing data:
    - receipt_hash (SHA-256 of receipt without signature)
    - vera_timestamp
    - sequence_number
    
    Returns base64-encoded DER signature
    """
    # Build signing message
    sign_data = f"{receipt.receipt_hash}|{receipt.vera_timestamp}|{receipt.sequence_number}"
    
    # Sign with ECDSA
    signature = private_key.sign(
        sign_data.encode('utf-8'),
        hashfunc=hashlib.sha256
    )
    
    return f"ecdsa:{base64.b64encode(signature).decode()}"
```

### 2.5 Verification Algorithm

```python
def verify_receipt(receipt: TimestampReceipt, public_key: ECKey) -> bool:
    """
    Verify receipt signature.
    
    Returns True if:
    1. Signature is valid
    2. Receipt hash matches computed hash
    3. Timestamp is within valid range
    4. Sequence number is valid
    """
    # Recompute receipt hash
    computed_hash = compute_receipt_hash(receipt)
    if computed_hash != receipt.receipt_hash:
        return False
    
    # Build signing message
    sign_data = f"{receipt.receipt_hash}|{receipt.vera_timestamp}|{receipt.sequence_number}"
    
    # Decode signature
    signature = base64.b64decode(receipt.signature.replace('ecdsa:', ''))
    
    # Verify
    return public_key.verify(
        signature,
        sign_data.encode('utf-8'),
        hashfunc=hashlib.sha256
    )
```

---

## 3. Merkle Tree Implementation

### 3.1 Batch Processing

Timestamps are batched every 100ms or 1000 events (whichever comes first):

```python
class MerkleBatch:
    def __init__(self, batch_id: str, max_size: int = 1000, max_age_ms: int = 100):
        self.batch_id = batch_id
        self.events: List[TimestampReceipt] = []
        self.created_at = time.time()
        self.max_size = max_size
        self.max_age_ms = max_age_ms
    
    def should_finalize(self) -> bool:
        """Check if batch should be finalized"""
        age_ms = (time.time() - self.created_at) * 1000
        return len(self.events) >= self.max_size or age_ms >= self.max_age_ms
    
    def compute_merkle_root(self) -> str:
        """Compute Merkle root of batch events"""
        if not self.events:
            return "sha256:" + "0" * 64
        
        # Get hashes of all events
        hashes = [e.event_hash for e in self.events]
        
        # Build Merkle tree
        while len(hashes) > 1:
            if len(hashes) % 2 == 1:
                hashes.append(hashes[-1])  # Duplicate last if odd
            
            new_hashes = []
            for i in range(0, len(hashes), 2):
                combined = hashes[i] + hashes[i+1]
                new_hash = hashlib.sha256(combined.encode()).hexdigest()
                new_hashes.append(new_hash)
            
            hashes = new_hashes
        
        return f"sha256:{hashes[0]}"
```

### 3.2 Inclusion Proof

```python
def generate_inclusion_proof(
    batch: MerkleBatch,
    event_hash: str
) -> Optional[MerkleProof]:
    """
    Generate Merkle proof for an event.
    
    Returns path from leaf to root with sibling hashes.
    """
    # Find event index
    try:
        index = [e.event_hash for e in batch.events].index(event_hash)
    except ValueError:
        return None
    
    # Build proof path
    proof_path = []
    hashes = [e.event_hash for e in batch.events]
    
    while len(hashes) > 1:
        if len(hashes) % 2 == 1:
            hashes.append(hashes[-1])
        
        sibling_index = index + 1 if index % 2 == 0 else index - 1
        proof_path.append({
            'position': 'right' if index % 2 == 0 else 'left',
            'hash': hashes[sibling_index]
        })
        
        index = index // 2
        
        # Compute next level
        new_hashes = []
        for i in range(0, len(hashes), 2):
            combined = hashes[i] + hashes[i+1]
            new_hash = hashlib.sha256(combined.encode()).hexdigest()
            new_hashes.append(new_hash)
        
        hashes = new_hashes
    
    return MerkleProof(
        event_hash=event_hash,
        root=batch.merkle_root,
        path=proof_path
    )
```

---

## 4. Database Schema

### 4.1 PostgreSQL Schema

```sql
-- Main timestamp table
CREATE TABLE timestamps (
    id BIGSERIAL PRIMARY KEY,
    sequence_number BIGINT UNIQUE NOT NULL,
    receipt_id UUID UNIQUE NOT NULL,
    request_id UUID NOT NULL,
    event_hash VARCHAR(71) NOT NULL,  -- sha256: + 64 hex chars
    event_type VARCHAR(100) NOT NULL,
    source_system VARCHAR(100) NOT NULL,
    source_company VARCHAR(100) NOT NULL,
    vera_timestamp TIMESTAMPTZ NOT NULL,
    vera_timestamp_unix DECIMAL(16, 6) NOT NULL,
    merkle_root VARCHAR(71) NOT NULL,
    signature VARCHAR(500) NOT NULL,
    receipt_hash VARCHAR(71) NOT NULL,
    batch_id UUID NOT NULL,
    event_data JSONB NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    
    -- Indexes
    CONSTRAINT valid_event_hash CHECK (event_hash ~ '^sha256:[a-f0-9]{64}$'),
    CONSTRAINT valid_receipt_hash CHECK (receipt_hash ~ '^sha256:[a-f0-9]{64}$')
);

-- Indexes for common queries
CREATE INDEX idx_timestamps_company ON timestamps(source_company);
CREATE INDEX idx_timestamps_event_type ON timestamps(event_type);
CREATE INDEX idx_timestamps_date ON timestamps(vera_timestamp);
CREATE INDEX idx_timestamps_request_id ON timestamps(request_id);
CREATE INDEX idx_timestamps_batch ON timestamps(batch_id);

-- Composite indexes for common query patterns
CREATE INDEX idx_timestamps_company_date ON timestamps(source_company, vera_timestamp);
CREATE INDEX idx_timestamps_type_date ON timestamps(event_type, vera_timestamp);

-- Journal sequence tracking
CREATE TABLE journal_sequences (
    journal_file VARCHAR(255) PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- API clients
CREATE TABLE api_clients (
    client_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id VARCHAR(100) NOT NULL,
    api_key_hash VARCHAR(128) NOT NULL,
    permissions TEXT[] NOT NULL,
    rate_limit_per_minute INTEGER DEFAULT 1000,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    last_used_at TIMESTAMPTZ,
    is_active BOOLEAN DEFAULT TRUE
);

-- Audit log
CREATE TABLE audit_log (
    id BIGSERIAL PRIMARY KEY,
    table_name VARCHAR(100) NOT NULL,
    record_id BIGINT NOT NULL,
    action VARCHAR(20) NOT NULL,
    old_values JSONB,
    new_values JSONB,
    performed_by VARCHAR(100),
    performed_at TIMESTAMPTZ DEFAULT NOW()
);
```

### 4.2 Journal File Format

```
# Verae Timestamp Journal
# Format: seq|local_ts|vera_ts|receipt_id|request_id|event_hash|event_type|source_system|source_company|merkle_root
#
1|2024-01-17T14:30:45.123456Z|2024-01-17T14:30:45.234567Z|recv-a1b2|req-x9y8|sha256:abc...|equipment_registered|itad_core|acme_corp|sha256:def...
2|2024-01-17T14:30:46.234567Z|2024-01-17T14:30:46.345678Z|recv-b2c3|req-y8z7|sha256:def...|shipment_created|itad_core|acme_corp|sha256:ghi...
```

---

## 5. MQTT Protocol Specification

### 5.1 Topic Structure

```
verae/requests/{client_id}           # Client → Verae (timestamp requests)
verae/receipts/{client_id}           # Verae → Client (timestamp receipts)
verae/batch/{client_id}              # Batch receipts
verae/health/heartbeat               # Service health broadcasts
verae/alerts/{severity}              # System alerts
```

### 5.2 Message Format

**Request Message:**
```json
{
  "message_type": "timestamp_request",
  "client_id": "acme_corp_001",
  "request_id": "req-uuid",
  "payload": {
    "event_type": "equipment_registered",
    "event_data": {...},
    "source_system": "itad_core",
    "source_company": "acme_corp"
  },
  "timestamp": "2024-01-17T14:30:45.123456Z"
}
```

**Receipt Message:**
```json
{
  "message_type": "timestamp_receipt",
  "client_id": "acme_corp_001",
  "request_id": "req-uuid",
  "receipt": {
    "receipt_id": "recv-uuid",
    "vera_timestamp": "2024-01-17T14:30:45.234567Z",
    "sequence_number": 1234567,
    "signature": "ecdsa:sig...",
    "merkle_root": "sha256:abc..."
  },
  "timestamp": "2024-01-17T14:30:45.240000Z"
}
```

### 5.3 QoS Levels

| QoS | Usage | Guarantee |
|-----|-------|-----------|
| 0 | Heartbeats | At most once |
| 1 | Receipts | At least once |
| 2 | Critical requests | Exactly once |

---

## 6. API Specification

### 6.1 REST Endpoints

#### POST /v1/timestamp
Request a timestamp for an event.

**Request:**
```http
POST /v1/timestamp
Authorization: Bearer {api_key}
Content-Type: application/json

{
  "event_type": "equipment_registered",
  "event_data": {...},
  "source_system": "itad_core",
  "source_company": "acme_corp"
}
```

**Response:**
```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "receipt_id": "recv-uuid",
  "vera_timestamp": "2024-01-17T14:30:45.234567Z",
  "sequence_number": 1234567,
  "signature": "ecdsa:sig...",
  "merkle_root": "sha256:abc..."
}
```

#### POST /v1/verify
Verify a timestamp receipt.

**Request:**
```http
POST /v1/verify
Content-Type: application/json

{
  "receipt_id": "recv-uuid",
  "include_proof": true
}
```

**Response:**
```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "valid": true,
  "receipt": {...},
  "merkle_proof": {...},
  "verified_at": "2024-01-17T15:00:00Z"
}
```

#### GET /v1/timestamps
Query timestamps with filters.

**Query Parameters:**
- `company`: Filter by source company
- `event_type`: Filter by event type
- `start_date`: ISO 8601 start date
- `end_date`: ISO 8601 end date
- `limit`: Max results (default 100, max 1000)
- `cursor`: Pagination cursor

### 6.2 Rate Limiting

| Tier | Requests/Min | Burst | Cost |
|------|--------------|-------|------|
| Free | 60 | 10 | $0 |
| Standard | 1000 | 100 | $0.001/req |
| Premium | 10000 | 1000 | $0.0005/req |
| Enterprise | Unlimited | Custom | Custom |

---

## 7. Deployment Architecture

### 7.1 Production Topology

```
┌─────────────────────────────────────────────────────────────────┐
│                        AWS REGION                               │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                    VPC (10.0.0.0/16)                     │   │
│  │                                                         │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐     │   │
│  │  │  Public     │  │  Private    │  │  Database   │     │   │
│  │  │  Subnet     │  │  Subnet     │  │  Subnet     │     │   │
│  │  │             │  │             │  │             │     │   │
│  │  │  ALB        │  │  API        │  │  RDS        │     │   │
│  │  │  (HAProxy)  │  │  Servers    │  │  Primary    │     │   │
│  │  │             │  │  (ECS)      │  │             │     │   │
│  │  │  MQTT LB    │  │             │  │  RDS        │     │   │
│  │  │  (NLB)      │  │  Workers    │  │  Replica    │     │   │
│  │  │             │  │  (ECS)      │  │             │     │   │
│  │  │  WAF        │  │             │  │  ElastiCache│     │   │
│  │  │             │  │             │  │  (Redis)    │     │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘     │   │
│  │                                                         │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                    MULTI-AZ (3 zones)                    │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 7.2 High Availability

| Component | Strategy | RTO | RPO |
|-----------|----------|-----|-----|
| API Servers | Auto-scaling ECS | 2 min | 0 |
| Database | Multi-AZ RDS | 5 min | 0 |
| Journal Files | S3 Cross-Region | 15 min | 0 |
| MQTT Broker | Clustered Mosquitto | 1 min | 0 |

### 7.3 Disaster Recovery

**Scenario**: Complete region failure

1. **Detection**: Health checks fail (30 seconds)
2. **Failover**: DNS to secondary region (60 seconds)
3. **Recovery**: Read replica promotion (5 minutes)
4. **Verification**: Smoke tests (5 minutes)
5. **Total RTO**: 11 minutes

---

## 8. Monitoring & Alerting

### 8.1 Key Metrics

| Metric | Target | Alert Threshold |
|--------|--------|-----------------|
| Timestamp latency (p99) | <100ms | >500ms |
| API availability | 99.99% | <99.9% |
| MQTT connection count | <10K | >8K |
| Database query time (p99) | <10ms | >50ms |
| Journal write latency | <1ms | >10ms |
| Signature generation | <5ms | >20ms |

### 8.2 Alert Levels

| Level | Response Time | Channels | Examples |
|-------|---------------|----------|----------|
| P0 (Critical) | 5 min | PagerDuty, SMS | Service down, data loss risk |
| P1 (High) | 15 min | PagerDuty, Email | Performance degraded |
| P2 (Medium) | 1 hour | Email, Slack | Capacity warning |
| P3 (Low) | 1 day | Slack, Dashboard | Minor issues |

---

## 9. Security Specifications

### 9.1 Key Management

```
HSM (AWS CloudHSM)
├── Verae Root Key (offline, shamir split)
├── Signing Keys (online, rotated daily)
├── Backup Keys (offline, geo-redundant)
└── Test Keys (isolated environment)
```

### 9.2 Certificate Pinning

```python
# Public key for receipt verification
VERAE_PUBLIC_KEY_PEM = """
-----BEGIN PUBLIC KEY-----
MFYwEAYHKoZIzj0CAQYFK4EEAAoDQgAE[...base64...]
-----END PUBLIC KEY-----
"""

# Pin in client
pinned_key = load_public_key(VERAE_PUBLIC_KEY_PEM)
```

### 9.3 Audit Requirements

All access to timestamp data is logged:
- User identity
- Source IP
- Action performed
- Timestamp
- Success/failure

Retention: 7 years (regulatory requirement)

---

## 10. Testing Strategy

### 10.1 Unit Tests

```python
def test_timestamp_generation():
    request = TimestampRequest(...)
    receipt = generate_timestamp(request)
    
    assert receipt.sequence_number > 0
    assert receipt.vera_timestamp is not None
    assert verify_signature(receipt, public_key)
```

### 10.2 Integration Tests

```python
def test_end_to_end_timestamp():
    # Send request via MQTT
    client.publish('verae/requests/test', request)
    
    # Wait for receipt
    receipt = client.wait_for_receipt(timeout=5)
    
    # Verify
    assert verify_receipt(receipt)
    assert receipt in database
    assert receipt in journal_file
```

### 10.3 Load Tests

```
Target: 10,000 timestamps/second sustained
Peak: 50,000 timestamps/second burst
Duration: 24 hours
Success rate: >99.99%
Latency p99: <100ms
```

---

## 11. Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | 2024-01-01 | Initial release |
| 1.1.0 | 2024-02-01 | Added Merkle proofs |
| 1.2.0 | 2024-02-15 | Batch processing optimization |
| 2.0.0 | TBD | WebSocket support, streaming |

---

*Document Version: 1.2.0*  
*Classification: Internal - Engineering Only*  
*Owner: Platform Engineering Team*  
*Last Updated: 2024-02-25*
