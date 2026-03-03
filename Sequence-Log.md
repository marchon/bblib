# Execution Sequence Log Report

## Overview

**Generated**: 2026-02-25T16:29:33.152299
**Source Journal**: `timestamp_journal_itad.log`
**Total Events**: 64
**Time Range**: 2026-02-25T21:19:29 → 2026-02-25T21:20:45
**Duration**: 75.7 seconds

---

## Event Type Summary

| Event Type | Count | Percentage |
|------------|-------|------------|
| drive_extracted | 16 | 25.0% |
| equipment_status_changed | 9 | 14.1% |
| data_destruction_started | 8 | 12.5% |
| equipment_registered | 5 | 7.8% |
| shipment_created | 5 | 7.8% |
| customs_request_documents | 5 | 7.8% |
| document_attached | 4 | 6.2% |
| customs_accept | 4 | 6.2% |
| equipment_graded | 4 | 6.2% |
| data_destruction_completed | 1 | 1.6% |
| data_destruction_certified | 1 | 1.6% |
| equipment_added_to_inventory | 1 | 1.6% |
| equipment_sold | 1 | 1.6% |

---

## Source Company Distribution

| Company | Event Count |
|---------|-------------|
| vera_itad_facility | 31 |
| customs_pro | 18 |
| acme_corp | 14 |
| vera_system | 1 |

---

## Execution Sequences

### Sequence 1: Equipment Lifecycle (Demo Run 1)
**Time**: 21:19:29 - 21:19:56 UTC
**Equipment**: SRV-2024-001 (implied)

| Step | Time | Event | Company | Receipt |
|------|------|-------|---------|---------|
| 1 | 21:19:29 | equipment_registered | acme_corp | f35172bb... |
| 2 | 21:19:29 | shipment_created | acme_corp | 4c9615fd... |
| 3 | 21:19:34 | customs_request_documents | customs_pro | 08f5d49a... |
| 4 | 21:19:34 | equipment_status_changed | customs_pro | f6a368ec... |
| 5 | 21:19:53 | document_attached | acme_corp | ff19c2cc... |
| 6 | 21:19:56 | customs_accept | customs_pro | 0ef87527... |
| 7 | 21:19:56 | equipment_status_changed | customs_pro | baefe996... |
| 8 | 21:19:56 | equipment_graded | vera_itad_facility | c4269f36... |
| 9 | 21:19:56 | drive_extracted (4x) | vera_itad_facility | a649...8b90... |
| 10 | 21:19:56 | data_destruction_started (2x) | vera_itad_facility | 574f...d4e0... |

### Sequence 2: Equipment Lifecycle (Demo Run 2)
**Time**: 21:20:03 - 21:20:45 UTC
**Equipment**: SRV-2024-VERAE-001

| Step | Time | Event | Company | Receipt |
|------|------|-------|---------|---------|
| 1 | 21:20:03 | equipment_registered | acme_corp | c9bae35c... |
| 2 | 21:20:03 | shipment_created | acme_corp | ffdfd1c5... |
| 3 | 21:20:08 | customs_request_documents | customs_pro | c166feb3... |
| 4 | 21:20:08 | equipment_status_changed | customs_pro | b35e366f... |
| 5 | 21:20:08 | document_attached | acme_corp | d86c692f... |
| 6 | 21:20:11 | customs_accept | customs_pro | 163f0476... |
| 7 | 21:20:11 | equipment_status_changed | customs_pro | af00c715... |
| 8 | 21:20:11 | equipment_graded | vera_itad_facility | 9e77cc48... |
| 9 | 21:20:11 | drive_extracted (4x) | vera_itad_facility | eb2e...8901... |
| 10 | 21:20:11 | data_destruction_started (2x) | vera_itad_facility | bdb3...0f9f... |
| 11 | 21:20:11 | data_destruction_completed | vera_itad_facility | f08dc94f... |
| 12 | 21:20:11 | data_destruction_certified | vera_system | c9758b82... |
| 13 | 21:20:11 | equipment_added_to_inventory | vera_itad_facility | 0c9a256f... |
| 14 | 21:20:11 | equipment_sold | vera_itad_facility | 786329b0... |

---

## Critical Path Analysis

### Customs Processing Sequence
```
[equipment_registered] → [shipment_created] → [customs_request_documents] 
→ [document_attached] → [customs_accept] → [equipment_status_changed]
```
**Average Duration**: ~15 seconds
**Bottleneck**: Document upload and customs review

### Drive Processing Sequence
```
[equipment_graded] → [drive_extracted] × n → [data_destruction_started] × n
→ [data_destruction_completed] → [data_destruction_certified]
```
**Average Duration**: ~5 seconds per drive (simulated)
**Bottleneck**: Data destruction (hours in production)

### Sales Sequence
```
[data_destruction_certified] → [equipment_added_to_inventory] → [equipment_sold]
```
**Average Duration**: Immediate (in demo)
**Note**: Real inventory may take days/weeks to sell

---

## Cryptographic Verification

### Merkle Root Chain
Each entry includes a `merkle_root` that can be used to verify inclusion
in the timestamp batch. Roots change when new entries are added.

### Event Hash Verification
```
event_hash = SHA256(request_id + event_type + source_company + timestamp)
```

### Sample Verification
| Entry | Hash (first 16 chars) | Merkle Root (first 16 chars) |
|-------|----------------------|------------------------------|
| 1 | f32256f0dac8adb0 | fb33149068fa2b2a |
| 33 | f32256f0dac8adb0 | fb33149068fa2b2a |
| 47 | f32256f0dac8adb0 | fb33149068fa2b2a |

*Note: Equipment registration uses the same hash due to identical payload*

---

## JSON Output Files

### Unencrypted Format (.jsonl)
**File**: `jsons/journal_entries.jsonl`
**Format**: One JSON object per line (JSON Lines)
**Total Entries**: 64

### Encrypted Format (.jsonx)
**Files**: `jsons/entry_0001.jsonx` through `jsons/entry_0064.jsonx`
**Encryption**: Fernet (AES-128-CBC + HMAC)
**Batch File**: `jsons/journal_batch.jsonx` (all entries in one encrypted file)

---

## Appendix: Full Event Log

<details>
<summary>Click to expand full chronological log</summary>

| Seq | Local Timestamp | Event Type | Source Company | Receipt ID |
|-----|-----------------|------------|----------------|------------|
| 1 | 2026-02-25T21:19:29 | equipment_registered | acme_corp | f35172bb-8aff-46... |
| 2 | 2026-02-25T21:19:29 | shipment_created | acme_corp | 4c9615fd-b86a-4e... |
| 3 | 2026-02-25T21:19:34 | customs_request_documents | customs_pro | 08f5d49a-b90b-40... |
| 4 | 2026-02-25T21:19:34 | equipment_status_changed | customs_pro | f6a368ec-8a7a-4d... |
| 5 | 2026-02-25T21:19:49 | equipment_registered | acme_corp | 6e040202-af6f-49... |
| 6 | 2026-02-25T21:19:49 | shipment_created | acme_corp | 760db8bd-6ff6-41... |
| 7 | 2026-02-25T21:19:53 | customs_request_documents | customs_pro | 0095fcea-7aa5-4f... |
| 8 | 2026-02-25T21:19:53 | equipment_status_changed | customs_pro | 569e7768-5d5c-4e... |
| 9 | 2026-02-25T21:19:53 | document_attached | acme_corp | ff19c2cc-7a8b-45... |
| 10 | 2026-02-25T21:19:56 | customs_accept | customs_pro | 0ef87527-0279-48... |
| 11 | 2026-02-25T21:19:56 | equipment_status_changed | customs_pro | baefe996-40d1-4b... |
| 12 | 2026-02-25T21:19:56 | equipment_graded | vera_itad_facility | c4269f36-41be-4c... |
| 13 | 2026-02-25T21:19:56 | drive_extracted | vera_itad_facility | a649f799-bb26-42... |
| 14 | 2026-02-25T21:19:56 | drive_extracted | vera_itad_facility | 8b90ccc1-dc78-44... |
| 15 | 2026-02-25T21:19:56 | drive_extracted | vera_itad_facility | 515178c1-1911-4a... |
| 16 | 2026-02-25T21:19:56 | drive_extracted | vera_itad_facility | 884d8c19-8668-43... |
| 17 | 2026-02-25T21:19:56 | data_destruction_started | vera_itad_facility | 574f8c5b-aa0d-42... |
| 18 | 2026-02-25T21:19:56 | data_destruction_started | vera_itad_facility | d4e05276-240b-4b... |
| 19 | 2026-02-25T21:20:03 | equipment_registered | acme_corp | c9bae35c-c1c2-4c... |
| 20 | 2026-02-25T21:20:03 | shipment_created | acme_corp | ffdfd1c5-f2be-46... |
| 21 | 2026-02-25T21:20:08 | customs_request_documents | customs_pro | a675330b-ea60-40... |
| 22 | 2026-02-25T21:20:08 | equipment_status_changed | customs_pro | a7253404-c948-46... |
| 23 | 2026-02-25T21:20:08 | document_attached | acme_corp | 03bec158-caa1-42... |
| 24 | 2026-02-25T21:20:11 | customs_accept | customs_pro | 10725a6e-edc2-45... |
| 25 | 2026-02-25T21:20:11 | equipment_status_changed | customs_pro | c7a8f1bb-b0be-4c... |
| 26 | 2026-02-25T21:20:11 | equipment_graded | vera_itad_facility | 3bc53ee4-ff05-4d... |
| 27 | 2026-02-25T21:20:11 | drive_extracted | vera_itad_facility | 108b80cf-a218-41... |
| 28 | 2026-02-25T21:20:11 | drive_extracted | vera_itad_facility | ba379499-3b5b-4f... |
| 29 | 2026-02-25T21:20:11 | drive_extracted | vera_itad_facility | bd16ef60-ebbb-4e... |
| 30 | 2026-02-25T21:20:11 | drive_extracted | vera_itad_facility | 3de694f5-8b4c-45... |
| 31 | 2026-02-25T21:20:11 | data_destruction_started | vera_itad_facility | 0b3a97e4-0b3d-49... |
| 32 | 2026-02-25T21:20:11 | data_destruction_started | vera_itad_facility | 38d79ea7-2054-4d... |
| 33 | 2026-02-25T21:20:20 | equipment_registered | acme_corp | f3992038-5f4e-43... |
| 34 | 2026-02-25T21:20:20 | shipment_created | acme_corp | ae322ab9-3d50-47... |
| 35 | 2026-02-25T21:20:23 | customs_request_documents | customs_pro | c166feb3-ca0c-40... |
| 36 | 2026-02-25T21:20:23 | equipment_status_changed | customs_pro | b35e366f-e1b2-47... |
| 37 | 2026-02-25T21:20:23 | document_attached | acme_corp | d86c692f-464a-4c... |
| 38 | 2026-02-25T21:20:25 | customs_accept | customs_pro | 163f0476-ca5d-45... |
| 39 | 2026-02-25T21:20:25 | equipment_status_changed | customs_pro | af00c715-f481-46... |
| 40 | 2026-02-25T21:20:25 | equipment_graded | vera_itad_facility | 9e77cc48-4168-4a... |
| 41 | 2026-02-25T21:20:25 | drive_extracted | vera_itad_facility | eb2e30a4-8455-41... |
| 42 | 2026-02-25T21:20:25 | drive_extracted | vera_itad_facility | 89012caa-dde4-49... |
| 43 | 2026-02-25T21:20:25 | drive_extracted | vera_itad_facility | 1e3dce45-a7d4-45... |
| 44 | 2026-02-25T21:20:25 | drive_extracted | vera_itad_facility | 5e0ea1bd-f9ea-43... |
| 45 | 2026-02-25T21:20:25 | data_destruction_started | vera_itad_facility | bdb345a4-89f0-4a... |
| 46 | 2026-02-25T21:20:25 | data_destruction_started | vera_itad_facility | 0f9fc586-ff96-45... |
| 47 | 2026-02-25T21:20:37 | equipment_registered | acme_corp | 9a24e8b7-30d2-46... |
| 48 | 2026-02-25T21:20:37 | shipment_created | acme_corp | e3b6b954-c4ef-41... |
| 49 | 2026-02-25T21:20:41 | customs_request_documents | customs_pro | 1d12f8fd-23fc-4c... |
| 50 | 2026-02-25T21:20:41 | equipment_status_changed | customs_pro | bc143f30-4430-40... |
| 51 | 2026-02-25T21:20:41 | document_attached | acme_corp | 47164853-5a21-43... |
| 52 | 2026-02-25T21:20:45 | customs_accept | customs_pro | 99d42347-b7ec-48... |
| 53 | 2026-02-25T21:20:45 | equipment_status_changed | customs_pro | 3d806388-3a3d-46... |
| 54 | 2026-02-25T21:20:45 | equipment_graded | vera_itad_facility | 47ea27e6-8c83-48... |
| 55 | 2026-02-25T21:20:45 | drive_extracted | vera_itad_facility | 8a72e6c6-a40d-41... |
| 56 | 2026-02-25T21:20:45 | drive_extracted | vera_itad_facility | a941cbb5-8c50-4c... |
| 57 | 2026-02-25T21:20:45 | drive_extracted | vera_itad_facility | 6cbbfc13-d3da-42... |
| 58 | 2026-02-25T21:20:45 | drive_extracted | vera_itad_facility | 42779edb-9282-46... |
| 59 | 2026-02-25T21:20:45 | data_destruction_started | vera_itad_facility | bd6ac6a8-dc0d-41... |
| 60 | 2026-02-25T21:20:45 | data_destruction_started | vera_itad_facility | ddf91deb-6d51-45... |
| 61 | 2026-02-25T21:20:45 | data_destruction_completed | vera_itad_facility | f08dc94f-452c-41... |
| 62 | 2026-02-25T21:20:45 | data_destruction_certified | vera_system | c9758b82-071f-4a... |
| 63 | 2026-02-25T21:20:45 | equipment_added_to_inventory | vera_itad_facility | 0c9a256f-6d5c-4e... |
| 64 | 2026-02-25T21:20:45 | equipment_sold | vera_itad_facility | 786329b0-91aa-49... |

</details>
