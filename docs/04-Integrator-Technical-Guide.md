# Babblib: Integrator Technical Guide

## For System Integrators and Implementation Partners

This guide provides technical specifications for integrating Babblib with enterprise systems, including ERP, CRM, TMS, WMS, and custom applications.

---

## Integration Architecture

### High-Level Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                      CLIENT SYSTEMS                                  │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐            │
│  │   ERP    │  │   CRM    │  │   TMS    │  │  Custom  │            │
│  │  (SAP)   │  │(Salesf.) │  │ (BlueY.) │  │   App    │            │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘            │
└───────┼─────────────┼─────────────┼─────────────┼──────────────────┘
        │             │             │             │
        └─────────────┴──────┬──────┴─────────────┘
                             │
                    ┌────────┴────────┐
                    │  BABBLIB API    │
                    │  Gateway        │
                    └────────┬────────┘
                             │
        ┌────────────────────┼────────────────────┐
        │                    │                    │
   ┌────┴────┐         ┌────┴────┐         ┌────┴────┐
   │Blockchain│         │Document │         │  Verae  │
   │  Ledger  │         │Storage  │         │Timestamp│
   │          │         │ (IPFS)  │         │ Service │
   └─────────┘         └─────────┘         └─────────┘
```

### Integration Patterns

#### Pattern 1: Direct API Integration
**Best for**: Custom applications, modern tech stacks

```python
import babblib

client = babblib.Client(
    api_key="your_api_key",
    environment="production"
)

# Create equipment record
equipment = client.equipment.create(
    serial_number="SRV-001",
    asset_tag="AT-12345",
    equipment_type="Server",
    customer_id="acme_corp"
)

# Equipment is automatically timestamped by Verae
print(equipment.vera_timestamp)  # 2024-01-17T14:30:45.123456Z
```

#### Pattern 2: Message Queue Integration
**Best for**: High-volume, asynchronous processing

```python
# Producer (Your System)
import boto3

sqs = boto3.client('sqs')
queue_url = 'https://sqs.region.amazonaws.com/account/babblib-inbound'

message = {
    'event_type': 'equipment_registered',
    'payload': equipment_data,
    'callback_queue': 'your-callback-queue'
}

sqs.send_message(
    QueueUrl=queue_url,
    MessageBody=json.dumps(message)
)

# Consumer (Babblib processes and sends receipt to callback)
```

#### Pattern 3: Webhook Integration
**Best for**: Real-time notifications

```python
# Your webhook endpoint
from flask import Flask, request

app = Flask(__name__)

@app.route('/webhook/babblib', methods=['POST'])
def handle_babblib_event():
    event = request.json
    
    if event['type'] == 'timestamp_received':
        # Store in your database
        db.execute(
            "INSERT INTO timestamps (receipt_id, timestamp) VALUES (?, ?)",
            (event['receipt_id'], event['vera_timestamp'])
        )
    
    return {'status': 'ok'}
```

#### Pattern 4: File-Based Integration
**Best for**: Legacy systems, batch processing

```
Your System          Babblib SFTP          Babblib
    │                    │                    │
    │──equipment.csv───>│                    │
    │                    │──parse & process──>│
    │                    │                    │
    │<──receipts.csv────│<──timestamps───────│
```

---

## API Reference

### Authentication

All API requests require authentication via API key:

```http
GET /api/v1/equipment
Authorization: Bearer YOUR_API_KEY
X-Company-ID: your-company-id
```

### Core Endpoints

#### Equipment Management

**Register Equipment**
```http
POST /api/v1/equipment
Content-Type: application/json

{
  "serial_number": "SRV-2024-001",
  "asset_tag": "DC-001",
  "equipment_type": "Server",
  "manufacturer": "Dell",
  "model": "PowerEdge R740",
  "customer_id": "acme_corp",
  "expected_drive_count": 4,
  "data_destruction_required": true,
  "physical_destruction_required": false
}

Response:
{
  "equipment_id": "eq_abc123",
  "status": "registered",
  "vera_timestamp": "2024-01-17T14:30:45.123456Z",
  "receipt_id": "recv-def456",
  "blockchain_tx": "tx_ghi789"
}
```

**Query Equipment History**
```http
GET /api/v1/equipment/SRV-2024-001/history

Response:
{
  "serial_number": "SRV-2024-001",
  "timeline": [
    {
      "event": "registered",
      "timestamp": "2024-01-17T14:30:45Z",
      "actor": "acme_corp",
      "receipt_id": "recv-001"
    },
    {
      "event": "shipment_created",
      "timestamp": "2024-01-18T09:15:22Z",
      "actor": "acme_corp",
      "receipt_id": "recv-002"
    }
  ]
}
```

#### Shipment Management

**Create Shipment**
```http
POST /api/v1/shipments

{
  "shipment_id": "SHIP-001",
  "tracking_number": "1Z999AA1234567890",
  "from_company": "acme_corp",
  "to_company": "vera_itad",
  "carrier": "UPS",
  "equipment_serials": ["SRV-2024-001"],
  "value_declared": 5000.00,
  "customs_required": true
}
```

**Update Shipment Status**
```http
PATCH /api/v1/shipments/SHIP-001

{
  "status": "in_transit",
  "location": {
    "city": "Chicago",
    "country": "US",
    "timestamp": "2024-01-19T08:30:00Z"
  }
}
```

#### Drive and Data Destruction

**Record Drive Extraction**
```http
POST /api/v1/equipment/SRV-2024-001/drives

{
  "drive_id": "DRV-001",
  "serial_number": "WD-ABC123",
  "manufacturer": "Western Digital",
  "capacity_gb": 1000,
  "interface": "SATA",
  "form_factor": "3.5\""
}
```

**Start Data Destruction**
```http
POST /api/v1/drives/DRV-001/destruction

{
  "method": "NIST_800_88",
  "started_by": "technician_001"
}
```

**Complete Data Destruction**
```http
PUT /api/v1/drives/DRV-001/destruction

{
  "status": "complete",
  "verification_hash": "sha256:abc123...",
  "certificate_data": "base64_encoded_certificate"
}
```

#### Document Management

**Upload Document**
```http
POST /api/v1/documents
Content-Type: multipart/form-data

file: [binary data]
metadata: {
  "document_type": "destruction_certificate",
  "related_to": "DRV-001",
  "uploaded_by": "vera_itad",
  "encrypt": true
}

Response:
{
  "ipfs_hash": "QmXyz123...",
  "encrypted": true,
  "timestamp": "2024-01-20T16:45:00Z"
}
```

**Retrieve Document**
```http
GET /api/v1/documents/QmXyz123...

Response: [binary document data]
```

#### Timestamp Verification

**Verify Receipt**
```http
POST /api/v1/verify

{
  "receipt_id": "recv-def456"
}

Response:
{
  "valid": true,
  "vera_timestamp": "2024-01-17T14:30:45.123456Z",
  "event_hash": "sha256:abc123...",
  "signature_valid": true,
  "merkle_root": "sha256:def456..."
}
```

---

## ERP Integration Guides

### SAP Integration

#### Required Components
- SAP PI/PO or CPI (integration middleware)
- Babblib SAP Connector (IDoc/RFC)
- Custom ABAP reports (optional)

#### Data Flow

**Equipment Master → Babblib**
```abap
" ABAP Example
DATA: lt_equipment TYPE TABLE OF babblib_equipment.

SELECT * FROM equipment_master
  INTO TABLE lt_equipment
  WHERE status = 'DECOMMISSIONING'.

CALL FUNCTION 'BABBLIB_CREATE_EQUIPMENT'
  TABLES
    equipment = lt_equipment
  EXCEPTIONS
    connection_error = 1
    validation_error = 2.
```

**Babblib → SAP Updates**
```
Babblib Event          SAP Transaction    SAP Table
─────────────────────────────────────────────────────────
equipment_registered   Create Equipment   EQUI
customs_accepted       Update PO          EKKO,EKPO
drive_extracted        Create Sub-asset   ANLA
data_destruction_      Create Certificate Custom Z table
  completed
```

#### IDoc Configuration

**BABBLIB_EQUIPMENT (Outbound)**
```
EDI_DC40        Control Record
  IDOCTYP: BABBLIB_EQUIPMENT01
  MESTYP: BABBLIB_EQUIP
  
E1BPEQUIPMENT   Equipment Segment
  EQUNR: Equipment number
  EQART: Equipment type
  HERST: Manufacturer
  TYPBZ: Model
  SERGE: Serial number
```

### Oracle Integration

#### Oracle Integration Cloud (OIC)

**Connection Setup**
```json
{
  "connectionType": "REST",
  "connectionName": "Babblib_API",
  "baseUrl": "https://api.babblib.io/v1",
  "securityPolicy": "OAuth2",
  "credentials": {
    "clientId": "{{BABBLIB_CLIENT_ID}}",
    "clientSecret": "{{BABBLIB_CLIENT_SECRET}}"
  }
}
```

**Integration Flow**
```
Oracle ERP (Equipment Out) 
  → Oracle OIC Mapper
    → Babblib API (Register)
      → Babblib (Process + Timestamp)
        → Oracle OIC (Callback)
          → Oracle ERP (Update with Receipt)
```

### NetSuite Integration

#### SuiteScript Example

```javascript
/**
 * @NApiVersion 2.x
 * @NScriptType Restlet
 */
define(['N/http', 'N/log'], function(http, log) {
    function post(context) {
        // Register equipment in Babblib
        var response = http.post({
            url: 'https://api.babblib.io/v1/equipment',
            headers: {
                'Authorization': 'Bearer ' + getApiKey(),
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                serial_number: context.serialNumber,
                asset_tag: context.assetTag,
                equipment_type: context.type,
                customer_id: getCompanyId()
            })
        });
        
        var result = JSON.parse(response.body);
        
        // Store Babblib receipt in NetSuite custom field
        record.submitFields({
            type: 'customrecord_equipment',
            id: context.id,
            values: {
                'custrecord_babblib_receipt': result.receipt_id,
                'custrecord_babblib_timestamp': result.vera_timestamp
            }
        });
        
        return result;
    }
    
    return { post: post };
});
```

---

## Data Mapping

### Standard Field Mappings

| Babblib Field | SAP | Oracle | NetSuite | Description |
|---------------|-----|--------|----------|-------------|
| `serial_number` | EQUI-SERGE | CSI_ITEM_INSTANCE.SERIAL_NUMBER | serialnumber | Unique equipment ID |
| `asset_tag` | EQUI-ANLNR | FA_ADDITIONS_B.ASSET_NUMBER | assettag | Internal asset number |
| `equipment_type` | EQUI-EQART | CSI_ITEM_INSTANCES.ITEM_TYPE | custrecord_type | Category |
| `customer_id` | EQUI-KUNNR | HZ_PARTIES.PARTY_NUMBER | entity | Owning company |
| `status` | EQUI-STAT | CSI_TRANSACTIONS.STATUS | status | Current state |

### Custom Field Mapping

For fields not in standard schema:

```json
{
  "mappings": {
    "babblib_field": "custom_destruction_method",
    "source_system": "SAP",
    "source_field": "ZDEST_METHOD",
    "data_type": "string",
    "transform": "uppercase",
    "validation": "in:NIST_800_88,DoD_5220,quick_erase"
  }
}
```

---

## Error Handling

### Retry Logic

```python
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=10)
)
def create_equipment_with_retry(equipment_data):
    return babblib_client.equipment.create(equipment_data)
```

### Error Codes

| Code | Meaning | Action |
|------|---------|--------|
| 400 | Bad Request | Check request format |
| 401 | Unauthorized | Verify API key |
| 403 | Forbidden | Check permissions |
| 404 | Not Found | Verify resource exists |
| 409 | Conflict | Resource already exists |
| 429 | Rate Limited | Implement backoff |
| 500 | Server Error | Retry with backoff |
| 503 | Service Unavailable | Check status page |

### Webhook Error Handling

```python
@app.route('/webhook/babblib', methods=['POST'])
def handle_webhook():
    try:
        event = request.json
        
        # Verify signature
        if not verify_signature(request):
            return {'error': 'Invalid signature'}, 401
        
        # Process event
        process_event(event)
        
        return {'status': 'ok'}
        
    except Exception as e:
        # Log error but return 200 to prevent retries
        logger.error(f"Webhook error: {e}")
        return {'status': 'error_logged'}, 200
```

---

## Performance Optimization

### Batch Operations

For high-volume scenarios, use batch APIs:

```python
# Instead of 100 individual calls
equipment_list = [...]  # 100 items

# Use batch endpoint
response = client.equipment.create_batch(
    equipment_list,
    batch_size=50,  # Process in chunks
    parallel=True    # Parallel processing
)

# Returns when all items processed
# Receipts delivered via webhook
```

### Caching Strategy

```python
from functools import lru_cache
import redis

redis_client = redis.Redis()

@lru_cache(maxsize=1000)
def get_equipment_history(serial_number):
    # Check cache first
    cached = redis_client.get(f"history:{serial_number}")
    if cached:
        return json.loads(cached)
    
    # Fetch from API
    history = client.equipment.get_history(serial_number)
    
    # Cache for 5 minutes
    redis_client.setex(
        f"history:{serial_number}",
        300,
        json.dumps(history)
    )
    
    return history
```

---

## Testing

### Sandbox Environment

```python
# Use sandbox for testing
client = babblib.Client(
    api_key="sandbox_key",
    environment="sandbox",  # Not production
    base_url="https://sandbox-api.babblib.io"
)
```

### Test Data

```python
# Generate test fixtures
test_equipment = {
    "serial_number": f"TEST-{uuid4()}",
    "asset_tag": f"AT-TEST-{random.randint(1000,9999)}",
    "equipment_type": "TestServer",
    "customer_id": "test_customer",
    "test_mode": True  # Flagged in blockchain
}
```

### Integration Tests

```python
import pytest

@pytest.mark.integration
def test_equipment_registration():
    # Create equipment
    result = client.equipment.create(test_equipment)
    
    # Verify receipt
    assert result['receipt_id'] is not None
    assert result['vera_timestamp'] is not None
    
    # Verify on blockchain
    verification = client.verify(result['receipt_id'])
    assert verification['valid'] is True
    
    # Cleanup
    client.equipment.delete(result['equipment_id'])
```

---

## Security Best Practices

### API Key Management

❌ **Don't**:
- Hardcode API keys in source code
- Commit keys to version control
- Share keys between environments

✅ **Do**:
- Use environment variables
- Rotate keys quarterly
- Use separate keys per environment
- Implement key escrow

```python
# Good
import os
api_key = os.environ.get('BABBLIB_API_KEY')

# Better (with fallback for local dev)
from dotenv import load_dotenv
load_dotenv()
api_key = os.environ.get('BABBLIB_API_KEY')
if not api_key:
    raise ValueError("BABBLIB_API_KEY not set")
```

### Certificate Pinning

For high-security integrations:

```python
import ssl
import certifi

# Pin to Babblib's certificate
context = ssl.create_default_context(cafile=certifi.where())
context.load_verify_locations('babblib_cert.pem')

client = babblib.Client(
    api_key=api_key,
    ssl_context=context
)
```

---

## Deployment Checklist

### Pre-Deployment

- [ ] API keys generated for all environments
- [ ] Network firewall rules configured (IPs whitelisted)
- [ ] SSL certificates validated
- [ ] Rate limits understood and planned for
- [ ] Error handling implemented
- [ ] Retry logic configured
- [ ] Monitoring and alerting set up
- [ ] Rollback plan documented

### Post-Deployment

- [ ] Health checks passing
- [ ] Test transactions flowing
- [ ] Webhooks receiving
- [ ] Receipts verifying
- [ ] Audit logs accessible
- [ ] Performance metrics baseline established
- [ ] On-call runbook updated

---

## Support for Integrators

### Partner Portal
Access at: https://partners.babblib.io

**Resources**:
- API sandbox
- Test data generators
- Integration templates
- Certification program

### Technical Support

| Level | Contact | Response |
|-------|---------|----------|
| Standard | integrators@babblib.io | 24 hours |
| Premium | Dedicated Slack channel | 4 hours |
| Emergency | +1-800-BABBLIB ext 2 | 1 hour |

### Certification

Become a Babblib Certified Integrator:
1. Complete technical training
2. Build sample integration
3. Pass certification exam
4. Listed in partner directory
5. Referral commissions

---

*Document Version: 1.0*  
*API Version: v1*  
*Support: integrators@babblib.io*  
*Last Updated: 2024-02-25*
