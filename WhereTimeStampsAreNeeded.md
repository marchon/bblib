# Where Timestamps Are Needed - Verae Integration Guide

## Overview

**Verae** is the formal 3rd party timestamping service for the entire Babblib ecosystem. Every significant event across all systems must be timestamped by Verae, with receipts returned via MQTT and appended to `timestamp_journal.log`.

**Timestamp Format**: ISO 8601 UTC (RFC 3339)  
**Example**: `2024-01-17T14:30:45.123456Z`  
**Receipt Includes**: `vera_timestamp`, `receipt_id`, `sequence_number`, `merkle_root`, `signature`

---

## Timestamp Journal Format

```
# timestamp_journal.log
# Format: seq|local_ts|vera_ts|receipt_id|request_id|event_hash|event_type|source_system|source_company|merkle_root

1|2024-01-17T14:30:45.123456Z|2024-01-17T14:30:45.234567Z|recv-a1b2|req-x9y8|hash-abc123...|equipment_registered|itad_core|acme_corp|merkle-def456...
2|2024-01-17T14:30:46.234567Z|2024-01-17T14:30:46.345678Z|recv-b2c3|req-y8z7|hash-def456...|shipment_created|itad_core|acme_corp|merkle-ghi789...
3|2024-01-17T14:30:47.345678Z|2024-01-17T14:30:47.456789Z|recv-c3d4|req-z7a6|hash-ghi789...|customs_accepted|itad_core|customs_pro|merkle-jkl012...
```

---

## System 1: ITAD (IT Asset Disposition) - Most Comprehensive

### Equipment Lifecycle Events

| # | Event | Description | Data Logged | MQTT Topic |
|---|-------|-------------|-------------|------------|
| 1 | **equipment_registered** | Equipment entered into system | serial_number, asset_tag, equipment_type, manufacturer, model, customer_id, expected_drive_count, destruction_requirements | `verae/requests/timestamp` |
| 2 | **equipment_status_changed** | Status transition | serial_number, from_status, to_status, trigger_event, timestamp | `verae/requests/timestamp` |
| 3 | **equipment_received** | Physical receipt at facility | serial_number, received_at, received_by, condition_notes, photo_hashes | `verae/requests/timestamp` |
| 4 | **equipment_graded** | Condition assessment | serial_number, old_grade, new_grade, equipment_type, manufacturer, model, implied_disposition, grading_notes | `verae/requests/timestamp` |

### Document Events

| # | Event | Description | Data Logged | MQTT Topic |
|---|-------|-------------|-------------|------------|
| 5 | **document_attached** | Document uploaded | serial_number, document_type, ipfs_hash, uploaded_by, encrypted, size_bytes, document_hash | `verae/requests/timestamp` |
| 6 | **document_accessed** | Document retrieved | document_hash, ipfs_hash, accessed_by, access_reason, access_timestamp | `verae/requests/timestamp` |
| 7 | **document_verified** | Integrity check | document_hash, verification_result, verified_by, verification_method | `verae/requests/timestamp` |

### Shipment Events

| # | Event | Description | Data Logged | MQTT Topic |
|---|-------|-------------|-------------|------------|
| 8 | **shipment_created** | Shipment initialized | shipment_id, tracking_number, from_company, to_company, carrier, equipment_count, equipment_serials, shipped_at, estimated_arrival | `verae/requests/timestamp` |
| 9 | **shipment_status_updated** | Status change | shipment_id, old_status, new_status, location, status_timestamp | `verae/requests/timestamp` |
| 10 | **shipment_in_transit** | Transit update | shipment_id, current_location, next_location, carrier_update_time, gps_coordinates | `verae/requests/timestamp` |
| 11 | **shipment_arrived** | Arrival at destination | shipment_id, arrived_at, received_by, facility_location | `verae/requests/timestamp` |

### Customs Events

| # | Event | Description | Data Logged | MQTT Topic |
|---|-------|-------------|-------------|------------|
| 12 | **customs_documents_requested** | Additional docs needed | shipment_id, requested_documents, requested_by, deadline, notes | `verae/requests/timestamp` |
| 13 | **customs_document_uploaded** | Response to request | shipment_id, document_type, ipfs_hash, uploaded_by, response_to_request_id | `verae/requests/timestamp` |
| 14 | **customs_accepted** | Shipment cleared | shipment_id, decision, cleared_at, cleared_by, duty_amount, equipment_count | `verae/requests/timestamp` |
| 15 | **customs_rejected** | Shipment rejected | shipment_id, decision, rejected_at, rejected_by, reason, return_instructions | `verae/requests/timestamp` |
| 16 | **customs_hold** | Shipment held | shipment_id, decision, hold_at, hold_reason, expected_resolution_time | `verae/requests/timestamp` |

### Drive Events

| # | Event | Description | Data Logged | MQTT Topic |
|---|-------|-------------|-------------|------------|
| 17 | **drive_extracted** | Drive removed from equipment | equipment_serial, drive_id, drive_serial, manufacturer, model, capacity_gb, interface, form_factor, extraction_sequence, total_expected, extracted_by | `verae/requests/timestamp` |
| 18 | **drive_status_changed** | Drive state transition | drive_id, drive_serial, from_status, to_status, equipment_serial | `verae/requests/timestamp` |
| 19 | **drive_inspected** | Physical inspection | drive_id, drive_serial, inspection_result, damage_notes, photo_hashes, inspected_by | `verae/requests/timestamp` |

### Data Destruction Events

| # | Event | Description | Data Logged | MQTT Topic |
|---|-------|-------------|-------------|------------|
| 20 | **data_destruction_queued** | Drive queued for destruction | drive_id, drive_serial, equipment_serial, method, queue_position, estimated_start_time | `verae/requests/timestamp` |
| 21 | **data_destruction_started** | Destruction begins | drive_id, drive_serial, equipment_serial, method, capacity_gb, estimated_duration_hours, started_at, started_by | `verae/requests/timestamp` |
| 22 | **data_destruction_progress** | Progress update (optional) | drive_id, percent_complete, elapsed_hours, remaining_hours, current_pass | `verae/requests/timestamp` |
| 23 | **data_destruction_completed** | Destruction finished | drive_id, drive_serial, method, started_at, completed_at, actual_duration_hours, verification_hash, certificate_ipfs_hash | `verae/requests/timestamp` |
| 24 | **data_destruction_certified** | Official certification | drive_id, drive_serial, certification_hash, certificate_ipfs_hash, certified_by, certified_at | `verae/requests/timestamp` |
| 25 | **destruction_certificate_generated** | Certificate created | drive_id, certificate_ipfs_hash, certificate_content_hash, generated_by | `verae/requests/timestamp` |

### Physical Destruction Events

| # | Event | Description | Data Logged | MQTT Topic |
|---|-------|-------------|-------------|------------|
| 26 | **physical_destruction_queued** | Queued for physical destruction | drive_id, drive_serial, destruction_method, queue_position | `verae/requests/timestamp` |
| 27 | **physical_destruction_started** | Physical destruction begins | drive_id, drive_serial, destruction_method, witnessed_by, started_at | `verae/requests/timestamp` |
| 28 | **physical_destruction_completed** | Physical destruction done | drive_id, drive_serial, destruction_method, witnessed_by, destruction_time, physical_state, data_previously_destroyed | `verae/requests/timestamp` |
| 29 | **physical_destruction_witnessed** | Witness confirmation | drive_id, witness_id, witness_signature, witness_timestamp, photo_hashes | `verae/requests/timestamp` |

### Inventory & Resale Events

| # | Event | Description | Data Logged | MQTT Topic |
|---|-------|-------------|-------------|------------|
| 30 | **equipment_added_to_inventory** | Ready for sale | serial_number, grade, equipment_type, manufacturer, model, wholesale_price, retail_price, data_destruction_completed, drives_count, added_at | `verae/requests/timestamp` |
| 31 | **equipment_listed_for_sale** | Listed on marketplace | serial_number, listing_type (wholesale/retail), listing_price, marketplace, listing_date | `verae/requests/timestamp` |
| 32 | **equipment_price_updated** | Price change | serial_number, old_price, new_price, price_change_reason, updated_at | `verae/requests/timestamp` |
| 33 | **equipment_sold** | Sale completed | serial_number, buyer, sale_price, sale_type (wholesale/retail), original_wholesale_price, original_retail_price, margin, grade, equipment_type, sold_at | `verae/requests/timestamp` |
| 34 | **equipment_shipped_to_buyer** | Shipped to buyer | serial_number, buyer, tracking_number, carrier, shipped_at, estimated_delivery | `verae/requests/timestamp` |
| 35 | **equipment_delivery_confirmed** | Buyer confirmed receipt | serial_number, buyer, delivered_at, delivery_confirmed_by, condition_accepted | `verae/requests/timestamp` |

### Scrap & Recycling Events

| # | Event | Description | Data Logged | MQTT Topic |
|---|-------|-------------|-------------|------------|
| 36 | **equipment_disassembly_queued** | Queued for disassembly | serial_number, grade_F_reason, expected_parts, queue_position | `verae/requests/timestamp` |
| 37 | **equipment_disassembly_started** | Disassembly begins | serial_number, started_by, started_at, disassembly_method | `verae/requests/timestamp` |
| 38 | **equipment_disassembly_completed** | Disassembly done | serial_number, parts_recovered, recyclable_materials, disposal_requirements, completed_at | `verae/requests/timestamp` |
| 39 | **parts_added_to_inventory** | Parts from disassembly | part_type, part_id, from_equipment_serial, condition, added_at | `verae/requests/timestamp` |
| 40 | **equipment_recycled** | Sent to recycler | serial_number, recycler, recycled_at, materials_recovered, environmental_certification | `verae/requests/timestamp` |

---

## System 2: Multi-Company ERP (Supply Chain)

### Transaction Events

| # | Event | Description | Data Logged | MQTT Topic |
|---|-------|-------------|-------------|------------|
| 41 | **purchase_order_created** | PO issued | po_number, amount, currency, buyer, supplier, items, created_at | `verae/requests/timestamp` |
| 42 | **purchase_order_acknowledged** | PO accepted/rejected | po_number, status, acknowledged_by, acknowledgement_time | `verae/requests/timestamp` |
| 43 | **purchase_order_modified** | PO changed | po_number, old_values, new_values, modified_by, modification_reason | `verae/requests/timestamp` |
| 44 | **purchase_order_cancelled** | PO cancelled | po_number, cancelled_by, cancellation_reason, cancellation_time | `verae/requests/timestamp` |

### Letter of Credit Events

| # | Event | Description | Data Logged | MQTT Topic |
|---|-------|-------------|-------------|------------|
| 45 | **lc_requested** | LC application | lc_request_id, amount, currency, applicant, beneficiary, requested_at | `verae/requests/timestamp` |
| 46 | **lc_issued** | LC approved | lc_number, amount, issuing_bank, advising_bank, expiry_date, issued_at | `verae/requests/timestamp` |
| 47 | **lc_amended** | LC modified | lc_number, amendments, amended_by, amended_at | `verae/requests/timestamp` |
| 48 | **lc_utilized** | LC drawn upon | lc_number, amount_drawn, invoice_reference, utilized_at | `verae/requests/timestamp` |
| 49 | **lc_expired** | LC expired | lc_number, expiry_date, expired_at | `verae/requests/timestamp` |

### Payment Events

| # | Event | Description | Data Logged | MQTT Topic |
|---|-------|-------------|-------------|------------|
| 50 | **payment_instruction_sent** | Payment authorized | instruction_id, amount, currency, payer, payee, invoice_reference, instructed_at | `verae/requests/timestamp` |
| 51 | **payment_processed** | Bank processed payment | confirmation_id, amount, execution_date, swift_reference, processed_at | `verae/requests/timestamp` |
| 52 | **payment_received** | Payment credited | confirmation_id, amount, received_at, credited_to_account | `verae/requests/timestamp` |
| 53 | **payment_disputed** | Payment contested | confirmation_id, dispute_reason, disputed_by, disputed_at | `verae/requests/timestamp` |

### Invoice Events

| # | Event | Description | Data Logged | MQTT Topic |
|---|-------|-------------|-------------|------------|
| 54 | **invoice_issued** | Invoice created | invoice_number, amount, currency, issuer, recipient, due_date, issued_at | `verae/requests/timestamp` |
| 55 | **invoice_paid** | Invoice settled | invoice_number, amount_paid, payment_confirmation_id, paid_at | `verae/requests/timestamp` |
| 56 | **invoice_disputed** | Invoice contested | invoice_number, dispute_reason, disputed_amount, disputed_at | `verae/requests/timestamp` |

### Shipment Events

| # | Event | Description | Data Logged | MQTT Topic |
|---|-------|-------------|-------------|------------|
| 57 | **tracking_updated** | Location update | tracking_id, shipment_id, location, vessel_status, updated_at | `verae/requests/timestamp` |
| 58 | **customs_document_submitted** | Doc submitted | shipment_id, document_type, document_hash, submitted_at | `verae/requests/timestamp` |

---

## System 3: Distributed Channel Broker

### Channel Events

| # | Event | Description | Data Logged | MQTT Topic |
|---|-------|-------------|-------------|------------|
| 59 | **channel_created** | New channel | company_id, channel_hash, created_at | `verae/requests/timestamp` |
| 60 | **channel_subscribed** | Subscription added | subscriber_id, target_channel, subscribed_at | `verae/requests/timestamp` |
| 61 | **channel_message_published** | Message sent | message_id, channel_hash, sender_id, message_type, published_at | `verae/requests/timestamp` |
| 62 | **channel_message_delivered** | Message received | message_id, recipient_id, delivered_at, delivery_latency_ms | `verae/requests/timestamp` |
| 63 | **channel_bottleneck_detected** | TOC alert | company_id, throughput, buffer_size, detected_at | `verae/requests/timestamp` |
| 64 | **channel_throughput_updated** | Metrics update | company_id, new_throughput, old_throughput, updated_at | `verae/requests/timestamp` |

---

## System 4: Company Executables

### Company-Specific Events

| # | Event | Description | Data Logged | MQTT Topic |
|---|-------|-------------|-------------|------------|
| 65 | **company_process_started** | Executable started | company_id, process_id, started_at, version | `verae/requests/timestamp` |
| 66 | **company_process_shutdown** | Executable stopped | company_id, process_id, shutdown_at, uptime_seconds | `verae/requests/timestamp` |
| 67 | **company_command_executed** | User command | company_id, command, executed_by, executed_at, result | `verae/requests/timestamp` |
| 68 | **company_status_reported** | Status update | company_id, messages_processed, buffer_size, reported_at | `verae/requests/timestamp` |

---

## System 5: Hierarchical Encryption

### Encryption Events

| # | Event | Description | Data Logged | MQTT Topic |
|---|-------|-------------|-------------|------------|
| 69 | **block_created** | Block encrypted | block_id, creator_id, encrypted_for_count, created_at | `verae/requests/timestamp` |
| 70 | **block_accessed** | Block decrypted | block_id, accessor_id, success, accessed_at | `verae/requests/timestamp` |
| 71 | **block_shared** | Access granted | block_id, shared_by, shared_with, shared_at | `verae/requests/timestamp` |
| 72 | **block_revoked** | Access removed | block_id, revoked_by, revoked_from, revoked_at | `verae/requests/timestamp` |

---

## System 6: Access Control

### Authorization Events

| # | Event | Description | Data Logged | MQTT Topic |
|---|-------|-------------|-------------|------------|
| 73 | **access_granted** | Permission given | user_id, resource_id, permission, granted_by, granted_at | `verae/requests/timestamp` |
| 74 | **access_denied** | Permission refused | user_id, resource_id, attempted_permission, denied_at, reason | `verae/requests/timestamp` |
| 75 | **role_assigned** | Role given | user_id, role, assigned_by, assigned_at | `verae/requests/timestamp` |
| 76 | **policy_evaluated** | ABAC check | user_id, resource_id, policy_result, evaluation_time_ms, evaluated_at | `verae/requests/timestamp` |
| 77 | **relationship_created** | ReBAC link | subject_id, relation, object_id, created_by, created_at | `verae/requests/timestamp` |

---

## System 7: Core Cryptography

### Security Events

| # | Event | Description | Data Logged | MQTT Topic |
|---|-------|-------------|-------------|------------|
| 78 | **key_generated** | New key pair | key_type, key_id, owner_id, public_key_hash, generated_at | `verae/requests/timestamp` |
| 79 | **certificate_issued** | Cert created | certificate_id, subject, issuer, serial_number, issued_at | `verae/requests/timestamp` |
| 80 | **certificate_revoked** | Cert revoked | certificate_id, revocation_reason, revoked_at | `verae/requests/timestamp` |
| 81 | **envelope_created** | DEK encrypted | envelope_id, encrypted_for, created_at | `verae/requests/timestamp` |
| 82 | **data_decrypted** | Decryption event | data_hash, decrypted_by, success, decrypted_at | `verae/requests/timestamp` |

---

## MQTT Channel Configuration

### Publish Topics (Send to Verae)

```
verae/requests/timestamp          # All timestamp requests
verae/requests/batch              # Batch timestamp requests (optional)
verae/health/heartbeat            # Service health check
```

### Subscribe Topics (Receive from Verae)

```
verae/receipts/{client_id}        # Timestamp receipts
verae/receipts/batch/{client_id}  # Batch receipts
verae/alerts/errors               # Error notifications
verae/alerts/warnings             # Warning notifications
```

---

## Timestamp Receipt Format

```json
{
  "receipt_id": "recv-a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "request_id": "req-x9y8z7a6-b5c4-d3e2-f1g0-h9i8j7k6l5m4",
  "event_hash": "sha256-abc123def456...",
  "vera_timestamp": "2024-01-17T14:30:45.234567Z",
  "vera_timestamp_unix": 1705504245.234567,
  "sequence_number": 1234567,
  "merkle_root": "merkle-abc123...",
  "signature": "ecdsa-sig-def456...",
  "receipt_hash": "sha256-ghi789..."
}
```

---

## Integration Code Examples

### Basic Timestamp Request

```python
from verae_timestamp_service import VeraeTimestampService

# Initialize Verae
verae = VeraeTimestampService(
    client_id="itad_system",
    journal_file="timestamp_journal.log"
)

# Request timestamp for any event
request_id = verae.request_timestamp(
    event_type="equipment_registered",
    event_data={
        'serial_number': 'SRV-001',
        'equipment_type': 'Server',
        'manufacturer': 'Dell'
    },
    source_system="itad_core",
    source_company="acme_corp"
)

# Receipt is automatically received via MQTT
# and appended to timestamp_journal.log
```

### With Callback

```python
def on_timestamp_received(receipt):
    print(f"Timestamp received: {receipt.vera_timestamp}")
    print(f"Receipt ID: {receipt.receipt_id}")
    print(f"Verified: {receipt.verify()}")

verae.register_receipt_callback(on_timestamp_received)
```

### Reading Journal

```python
# Read last 100 entries
entries = verae.read_journal(limit=100)

for entry in entries:
    print(f"{entry.journal_sequence}: {entry.event_type} at {entry.vera_timestamp}")
```

---

## Verification

### Verify Individual Receipt

```python
receipt = verae.get_receipt(request_id)
is_valid = receipt.verify()
# Verifies ECDSA signature and receipt hash
```

### Verify Against Journal

```bash
# Check journal integrity
grep "event_hash" timestamp_journal.log | sha256sum
```

---

## Statistics & Monitoring

### Verae Service Stats

```python
stats = verae.get_stats()
print(f"Total requests: {stats['total_requests']}")
print(f"Completed timestamps: {stats['completed_timestamps']}")
print(f"Pending requests: {stats['pending_requests']}")
print(f"Journal sequence: {stats['journal_sequence']}")
```

---

## Summary

**Total Timestamp Events Defined**: 82 events across 7 systems

| System | Event Count |
|--------|-------------|
| ITAD (Equipment Lifecycle) | 40 events |
| Multi-Company ERP | 18 events |
| Distributed Channels | 6 events |
| Company Executables | 4 events |
| Hierarchical Encryption | 4 events |
| Access Control | 5 events |
| Core Cryptography | 5 events |

**All events are:**
- ✅ Timestamped by Verae (3rd party formal timestamping)
- ✅ Receipt received via MQTT
- ✅ Appended to timestamp_journal.log
- ✅ Cryptographically signed
- ✅ Verifiable via Merkle proofs
- ✅ Tamper-evident

---

**For questions about Verae integration, see:**
- `verae_timestamp_service.py` - Service implementation
- `itad_with_verae.py` - ITAD integration example
- `timestamp_journal.log` - Journal file format
