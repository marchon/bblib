# ITAD (IT Asset Disposition) Recovery System - Complete

## Overview

A comprehensive **cross-border ITAD tracking solution** built on blockchain with Theory of Constraints, featuring customs processing, equipment lifecycle management, drive-level tracking, data destruction certification, and ERP format conversion.

## 🏗️ System Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         ITAD TRACKING SYSTEM                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  DATA CENTER (Customer)          CUSTOMS          ITAD FACILITY             │
│  ┌──────────────────┐           ┌────────┐       ┌──────────────────┐      │
│  │ Equipment        │ ────────▶ │ Clear  │ ────▶ │ Receive & Grade  │      │
│  │ Decommissioning  │ Documents │ Accept │       │ (A/B/C/F)        │      │
│  │                  │           │ Reject │       └────────┬─────────┘      │
│  └──────────────────┘           │ Hold   │                │                │
│                                 └────────┘                ▼                │
│                                                   ┌──────────────────┐      │
│                                                   │ Drive Extraction │      │
│                                                   │ (by Drive ID)    │      │
│                                                   └────────┬─────────┘      │
│                                                            │                │
│                              ┌─────────────────────────────┼─────────────┐ │
│                              │                             │             │ │
│                              ▼                             ▼             ▼ │
│                    ┌─────────────────┐         ┌──────────────────┐        │
│                    │ Data Destruction│         │Physical Destr.   │        │
│                    │ (Multi-hour)    │         │                  │        │
│                    │ • Start time    │         │ • Shredding      │        │
│                    │ • End time      │         │ • Certified      │        │
│                    │ • Certification │         │                  │        │
│                    └────────┬────────┘         └────────┬─────────┘        │
│                             │                           │                  │
│                             ▼                           ▼                  │
│                    ┌──────────────────────────────────────────┐            │
│                    │  Re-integration Queue (A/B grade)        │            │
│                    │  • Clean drives                          │            │
│                    │  • Test equipment                        │            │
│                    │  • Add to inventory                      │            │
│                    └────────┬──────────────────────────────────┘            │
│                             │                                              │
│              ┌──────────────┴──────────────┐                               │
│              ▼                              ▼                               │
│    ┌──────────────────┐         ┌──────────────────┐                       │
│    │ Wholesale Sales  │         │ Retail Sales     │                       │
│    │ (Bulk buyers)    │         │ (Individual)     │                       │
│    └──────────────────┘         └──────────────────┘                       │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

## 📦 Key Components

### 1. Core Data Models (`itad_core.py`)

#### EquipmentItem
```python
@dataclass
class EquipmentItem:
    serial_number: str              # Primary identifier
    asset_tag: str                  # Customer asset tag
    equipment_type: str             # Server, Laptop, Desktop, Storage
    manufacturer: str
    model: str
    grade: EquipmentGrade           # A, B, C, F
    status: EquipmentStatus         # Lifecycle state
    drives: List[DriveInfo]         # Individual drives
    data_destruction_required: bool
    physical_destruction_required: bool
```

#### DriveInfo
```python
@dataclass
class DriveInfo:
    drive_id: str                   # Label on drive (e.g., "WD-12345-ABC")
    serial_number: str              # Drive serial number
    capacity_gb: int
    status: DriveStatus
    destruction_start_time: str     # Multi-hour tracking
    destruction_end_time: str
    destruction_duration_hours: float
    certification_hash: str         # Verification
```

### 2. Customs Processing

```python
class CustomsDecision(Enum):
    ACCEPT = "accept"
    REJECT = "reject"
    HOLD = "hold"
    REQUEST_DOCUMENTS = "request_documents"
```

**Features:**
- Online document accessibility
- Accept/Reject/Hold decisions
- Additional document requests
- Random delays (simulates processing time)
- Complete audit trail

### 3. Document Storage (IPFS-like)

```python
class DocumentStorage:
    def store_document(content, document_type, uploaded_by, encrypt=False) -> str:
        # Returns hash like "Qmabc123..."
        
    def retrieve_document(cid, requested_by) -> Dict:
        # Retrieve by hash
```

**Features:**
- Content-addressed storage
- SHA-256 based hashing
- Encryption support
- Access logging
- Integrity verification

### 4. ERP Format Converter

```python
class ERPFormatConverter:
    def to_central_vocabulary(data, source_company) -> dict:
        # Convert company format to canonical form
        
    def from_central_vocabulary(central_data, target_company) -> dict:
        # Convert canonical form to company format
        
    def convert(data, source_company, target_company) -> dict:
        # Direct conversion
```

**Central Vocabulary:**
| Canonical Field | Acme Corp | TechSupplier |
|-----------------|-----------|--------------|
| serial_number | sn | serial |
| asset_tag | tag | asset_id |
| equipment_type | category | device_type |
| manufacturer | make | vendor |
| data_destruction_required | destroy_data | wipe_required |

### 5. Random Delays (TOC Bottleneck Simulation)

```python
delay_config = {
    'customs_processing': (1, 5),      # 1-5 seconds
    'grading': (2, 8),                  # 2-8 seconds
    'drive_extraction': (1, 3),         # 1-3 seconds
    'data_destruction': (5, 15),        # 5-15 seconds (simulates hours)
    'physical_destruction': (3, 10),    # 3-10 seconds
    'disassembly': (4, 12),             # 4-12 seconds
}
```

## 🔄 Equipment Lifecycle States

```
REQUESTED → DOCUMENTS_SENT → IN_TRANSIT → CUSTOMS_HOLD → CUSTOMS_ACCEPTED
    ↓
RECEIVED_AT_FACILITY → INVENTORY_CHECKED_IN → AWAITING_GRADING
    ↓
GRADING_IN_PROGRESS → GRADING_COMPLETE
    ↓
DRIVE_EXTRACTION_QUEUED → DRIVES_EXTRACTED
    ↓
┌─────────────────────────────────────────────────────────────┐
│  Data Destruction          │  Physical Destruction          │
│  QUEUED → IN_PROGRESS →    │  QUEUED → IN_PROGRESS →        │
│  COMPLETE → CERTIFIED      │  COMPLETE                      │
└─────────────────────────────────────────────────────────────┘
    ↓
REINTEGRATION_QUEUED → REINTEGRATION_IN_PROGRESS → INVENTORY_READY
    ↓
LISTED_FOR_SALE → SOLD → SHIPPED_TO_BUYER

OR (Grade F):
DISASSEMBLY_QUEUED → DISASSEMBLY_IN_PROGRESS → PARTS_INVENTORY → RECYCLED
```

## 📋 Equipment Grades

| Grade | Description | Typical Disposition |
|-------|-------------|---------------------|
| **A** | Like new, fully functional | Resale (Retail) |
| **B** | Minor cosmetic issues, fully functional | Resale (Wholesale) |
| **C** | Functional with defects | Discount resale or parts |
| **F** | Scrap, parts only | Disassembly/Recycling |

## 🔐 Data Destruction Workflow

```python
@DataDestructionJob
class DataDestructionJob:
    job_id: str
    drive_id: str                    # Label on physical drive
    method: str                      # NIST_800_88, DoD_5220_22M
    status: str                      # queued → in_progress → complete → certified
    
    # Multi-hour tracking
    queued_at: str
    started_at: str
    completed_at: str
    estimated_duration_hours: float
    actual_duration_hours: float
    
    # Certification
    verification_hash: str
    certificate_ipfs_hash: str       # Retrievable by hash
```

## 📄 Document Management

### Supported Document Types
- `commercial_invoice`
- `packing_list`
- `export_license`
- `decommissioning_certificate`
- `destruction_certificate`
- `customs_declaration`
- `bill_of_lading`
- `data_destruction_certificate`

### Storage
- Content-addressed (IPFS-style)
- SHA-256 hashes
- Encryption support
- Public retrieval by hash
- Access audit logging

## 📊 Hourly Workflow Reports

```python
def get_hourly_overview(self) -> Dict:
    return {
        'timestamp': datetime.now().isoformat(),
        'total_equipment': 156,
        'by_status': {
            'customs_hold': 12,
            'grading_in_progress': 8,
            'drives_extracted': 45,
            'data_destruction_queued': 23,
            'inventory_ready': 68
        },
        'by_grade': {
            'A': 34,
            'B': 56,
            'C': 28,
            'F': 38
        },
        'data_destruction_queue': 23,
        'physical_destruction_queue': 8,
        'customs_hold': 12
    }
```

## 🔍 Serial Number History Query

```python
def get_equipment_history(serial_number: str) -> Dict:
    return {
        'serial_number': 'SRV-2024-001',
        'current_status': 'inventory_ready',
        'timeline': [
            {'timestamp': '2024-01-15T10:30:00Z', 'event': 'received_at_facility'},
            {'timestamp': '2024-01-15T14:20:00Z', 'event': 'grading_completed', 'grade': 'B'},
            {'timestamp': '2024-01-16T09:15:00Z', 'event': 'drives_extracted', 'count': 8},
            {'timestamp': '2024-01-16T18:30:00Z', 'event': 'data_destruction_complete'},
            {'timestamp': '2024-01-17T11:00:00Z', 'event': 'inventory_ready'}
        ],
        'documents': [
            {'type': 'commercial_invoice', 'ipfs_hash': 'Qmabc123...'},
            {'type': 'destruction_certificate', 'ipfs_hash': 'Qmdef456...'}
        ],
        'drives': [...]
    }
```

## 🌍 Cross-Border Features

### Customs Processing
1. **Document Upload**: Company uploads customs documents
2. **Review**: Customs reviews and decides
3. **Decision Options**:
   - **Accept**: Shipment clears
   - **Reject**: Shipment returned
   - **Hold**: Awaiting further inspection
   - **Request Documents**: Additional docs needed

### Online Documentation
- Documents accessible via hash
- Encrypted transmission option
- Multiple format support
- Version control

## 🏭 ITAD Facility Processing

### Drive Extraction
- Track by Drive ID (label on drive)
- Record serial numbers
- Photograph drives
- Associate with parent equipment

### Destruction Tracking
**Data Destruction:**
- Queue management
- Multi-hour process tracking
- Progress updates
- Certification generation
- Hash-based verification

**Physical Destruction:**
- Shredding confirmation
- Witness documentation
- Photo/video evidence
- Certificate of destruction

### Reintegration (Grade A/B)
- Clean and test
- Replace failed components
- Update firmware
- Add to inventory
- Set pricing

### Inventory Management
- **Wholesale**: Bulk sales to brokers
- **Retail**: Individual sales to end users
- **Parts**: Component-level sales
- **Scrap**: Recycle non-salable materials

## 🔗 Blockchain Integration

### Block Structure
```python
@dataclass
class ITADBlock:
    block_id: str
    timestamp: str
    prev_hash: str
    block_hash: str
    transactions: List[ITADTransaction]
    
class ITADTransaction:
    serial_number: str
    event_type: str           # status_change, document_attached, etc.
    from_status: str
    to_status: str
    timestamp: str
    actor: str                # Company that made change
    document_hashes: List[str]
```

### Query by Serial Number
1. Client queries blockchain
2. Returns all transactions for serial number
3. Hashes reference documents in IPFS
4. Complete history reconstructed

## 🔄 ERP Format Conversion Flow

```
Acme Corp ERP                    Central Vocabulary              ITAD ERP
┌─────────────────┐              ┌─────────────────┐             ┌─────────────────┐
│ sn: SRV-001     │ ───────────▶ │ serial_number   │ ──────────▶ │ serial_number   │
│ tag: DC-A-001   │   Convert    │ asset_tag       │   Convert   │ asset_tag       │
│ category: Srv   │              │ equipment_type  │             │ equipment_type  │
│ destroy_data: T │              │ data_destruct.. │             │ data_destruct.. │
└─────────────────┘              └─────────────────┘             └─────────────────┘
```

## 📱 Company Hourly Dashboard

Each company receives:
```json
{
  "timestamp": "2024-01-17T14:00:00Z",
  "company_id": "acme_corp",
  "equipment_summary": {
    "in_customs": 12,
    "in_grading": 8,
    "awaiting_destruction": 23,
    "in_inventory": 68,
    "sold": 45
  },
  "destruction_status": {
    "queued": 23,
    "in_progress": 5,
    "completed_today": 12
  },
  "financial_summary": {
    "wholesale_value": 45000.00,
    "retail_value": 78000.00,
    "recovered_value": 123000.00
  }
}
```

## 🚀 Usage Examples

### Register Equipment
```python
itad = ITADTrackingSystem()

equipment = EquipmentItem(
    serial_number="SRV-2024-001",
    asset_tag="DC-A-001",
    equipment_type="Server",
    manufacturer="Dell",
    model="PowerEdge R740",
    customer_id="acme_corp",
    status=EquipmentStatus.REQUESTED,
    expected_drive_count=8,
    data_destruction_required=True,
    physical_destruction_required=False
)

itad.register_equipment(equipment)
```

### Process Customs
```python
# Customs requests additional documents
itad.process_customs(
    shipment_id="SHIP-ITAD-001",
    decision=CustomsDecision.REQUEST_DOCUMENTS,
    notes="Please provide decommissioning certificate",
    requested_documents=["decommissioning_certificate", "export_license"]
)

# Customer uploads document
cid = itad.attach_document(
    serial_number="SHIP-ITAD-001",
    document_type="decommissioning_certificate",
    content=certificate_bytes,
    uploaded_by="acme_corp"
)

# Customs accepts
itad.process_customs(
    shipment_id="SHIP-ITAD-001",
    decision=CustomsDecision.ACCEPT,
    notes="Documents verified"
)
```

### Query History
```python
history = itad.get_equipment_history("SRV-2024-001")
print(f"Status: {history['current_status']}")
print(f"Timeline: {len(history['timeline'])} events")
print(f"Documents: {len(history['documents'])} attached")
```

## 📁 File Structure

```
babblib/
├── itad_core.py                   # Core ITAD system
├── channel_broker.py              # Erlang-style message broker with TOC
├── company_acme.py                # Acme Corp executable
├── company_tech.py                # TechSupplier executable
├── company_shipper.py             # GlobalShip executable
├── company_bank.py                # Pacific Finance executable
├── company_customs.py             # CustomsPro executable
├── erp_orchestrator.py            # Multi-company orchestrator
└── ITAD_SYSTEM_SUMMARY.md         # This document
```

## 🔐 Security Features

1. **Blockchain**: Immutable audit trail
2. **Hash-based storage**: Content-addressed documents
3. **Encryption**: Optional document encryption
4. **TOC monitoring**: Bottleneck detection
5. **Access control**: Company-specific visibility

## 📊 Performance

| Operation | Typical Time |
|-----------|--------------|
| Equipment Registration | <100ms |
| Customs Processing | 1-5s (simulated) |
| Drive Extraction | 1-3s (simulated) |
| Data Destruction | 5-15s (simulates hours) |
| History Query | <500ms |
| Hourly Report | <1s |

## 🎯 Next Steps

1. **Run the demo**: `python3 itad_core.py`
2. **Start companies**: `python3 company_acme.py --interactive`
3. **Orchestrate**: `python3 erp_orchestrator.py`
4. **Extend**: Add more ERP schemas, integrate real IPFS

## 📝 License

Educational/Demonstration purposes.
