#!/usr/bin/env python3
"""
Generate execution sequence logs, journal listings, and encrypted JSON files
"""

import json
import hashlib
import base64
from datetime import datetime
from pathlib import Path
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

# Read the journal
journal_path = "timestamp_journal_itad.log"
jsons_dir = Path("jsons")
jsons_dir.mkdir(exist_ok=True)

# Parse journal entries
entries = []
with open(journal_path, 'r') as f:
    for line in f:
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        parts = line.split('|')
        if len(parts) >= 10:
            entries.append({
                'sequence': int(parts[0]),
                'local_timestamp': parts[1],
                'vera_timestamp': parts[2],
                'receipt_id': parts[3],
                'request_id': parts[4],
                'event_hash': parts[5],
                'event_type': parts[6],
                'source_system': parts[7],
                'source_company': parts[8],
                'merkle_root': parts[9]
            })

print(f"Parsed {len(entries)} journal entries")

# Generate encryption key
def get_fernet_key():
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=b'babblib_salt_2024',
        iterations=100000,
    )
    key = base64.urlsafe_b64encode(kdf.derive(b'babblib_encryption_key'))
    return Fernet(key)

fernet = get_fernet_key()

# Create unencrypted JSONL file (JSON Lines)
jsonl_path = jsons_dir / "journal_entries.jsonl"
with open(jsonl_path, 'w') as f:
    for entry in entries:
        f.write(json.dumps(entry, separators=(',', ':')) + '\n')
print(f"Created {jsonl_path}")

# Create encrypted JSONX files (one per entry)
for entry in entries:
    jsonx_path = jsons_dir / f"entry_{entry['sequence']:04d}.jsonx"
    json_data = json.dumps(entry, indent=2)
    encrypted_data = fernet.encrypt(json_data.encode())
    with open(jsonx_path, 'wb') as f:
        f.write(encrypted_data)
print(f"Created {len(entries)} encrypted .jsonx files")

# Create batch encrypted file
batch_jsonx_path = jsons_dir / "journal_batch.jsonx"
batch_data = json.dumps({'entries': entries}, indent=2)
encrypted_batch = fernet.encrypt(batch_data.encode())
with open(batch_jsonx_path, 'wb') as f:
    f.write(encrypted_batch)
print(f"Created {batch_jsonx_path}")

# Create Sequence-Log.md
sequence_log = """# Execution Sequence Log Report

## Overview

**Generated**: {generated_at}
**Source Journal**: `timestamp_journal_itad.log`
**Total Events**: {total_events}
**Time Range**: {start_time} → {end_time}
**Duration**: {duration}

---

## Event Type Summary

| Event Type | Count | Percentage |
|------------|-------|------------|
{event_summary}

---

## Source Company Distribution

| Company | Event Count |
|---------|-------------|
{company_summary}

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
**Total Entries**: {total_events}

### Encrypted Format (.jsonx)
**Files**: `jsons/entry_0001.jsonx` through `jsons/entry_{last_seq:04d}.jsonx`
**Encryption**: Fernet (AES-128-CBC + HMAC)
**Batch File**: `jsons/journal_batch.jsonx` (all entries in one encrypted file)

---

## Appendix: Full Event Log

<details>
<summary>Click to expand full chronological log</summary>

| Seq | Local Timestamp | Event Type | Source Company | Receipt ID |
|-----|-----------------|------------|----------------|------------|
{full_log}

</details>
"""

# Calculate statistics
event_counts = {}
company_counts = {}
for entry in entries:
    et = entry['event_type']
    ec = entry['source_company']
    event_counts[et] = event_counts.get(et, 0) + 1
    company_counts[ec] = company_counts.get(ec, 0) + 1

event_summary = '\n'.join(
    f"| {et} | {c} | {c/len(entries)*100:.1f}% |"
    for et, c in sorted(event_counts.items(), key=lambda x: -x[1])
)

company_summary = '\n'.join(
    f"| {ec} | {c} |"
    for ec, c in sorted(company_counts.items(), key=lambda x: -x[1])
)

full_log = '\n'.join(
    f"| {e['sequence']} | {e['local_timestamp'][:19]} | {e['event_type']} | {e['source_company']} | {e['receipt_id'][:16]}... |"
    for e in entries
)

start_time = entries[0]['vera_timestamp'][:19] if entries else 'N/A'
end_time = entries[-1]['vera_timestamp'][:19] if entries else 'N/A'

# Calculate duration
try:
    start_dt = datetime.fromisoformat(entries[0]['vera_timestamp'].replace('Z', '+00:00'))
    end_dt = datetime.fromisoformat(entries[-1]['vera_timestamp'].replace('Z', '+00:00'))
    duration_sec = (end_dt - start_dt).total_seconds()
    duration = f"{duration_sec:.1f} seconds"
except:
    duration = "N/A"

sequence_log_content = sequence_log.format(
    generated_at=datetime.now().isoformat(),
    total_events=len(entries),
    start_time=start_time,
    end_time=end_time,
    duration=duration,
    event_summary=event_summary,
    company_summary=company_summary,
    full_log=full_log,
    last_seq=entries[-1]['sequence'] if entries else 0
)

with open('Sequence-Log.md', 'w') as f:
    f.write(sequence_log_content)
print("Created Sequence-Log.md")

# Create journal-list.md
journal_list = """# Journal List Report

## File Information

| Property | Value |
|----------|-------|
| **Source File** | `timestamp_journal_itad.log` |
| **Generated** | {generated_at} |
| **Total Entries** | {total_entries} |
| **Unique Event Types** | {unique_types} |
| **Unique Companies** | {unique_companies} |
| **First Entry** | {first_entry} |
| **Last Entry** | {last_entry} |

---

## Journal Entry List

| # | Seq | Event Type | Source System | Source Company | Vera Timestamp | Receipt ID |
|---|-----|------------|---------------|----------------|----------------|------------|
{entry_rows}

---

## Entry Details

{entry_details}

---

## Hash Reference Table

| Seq | Event Hash | Merkle Root | Verification |
|-----|------------|-------------|--------------|
{hash_rows}

---

## Export Formats

### 1. Unencrypted JSON Lines (.jsonl)
```
jsons/journal_entries.jsonl
```
- One JSON object per line
- Total: {total_entries} lines
- Format: `{{"sequence": N, "local_timestamp": "...", ...}}`

### 2. Individual Encrypted Files (.jsonx)
```
jsons/entry_0001.jsonx
jsons/entry_0002.jsonx
...
jsons/entry_{last_seq:04d}.jsonx
```
- Each file contains one encrypted JSON entry
- Encryption: Fernet (AES-128-CBC with HMAC)

### 3. Batch Encrypted File (.jsonx)
```
jsons/journal_batch.jsonx
```
- Contains all {total_entries} entries in one encrypted file
- Structure: `{{"entries": [{{...}}, {{...}}]}}`

---

## Metadata

```json
{metadata_json}
```
"""

entry_rows = '\n'.join(
    f"| {i+1} | {e['sequence']} | {e['event_type']} | {e['source_system']} | {e['source_company']} | {e['vera_timestamp'][:19]} | {e['receipt_id'][:20]}... |"
    for i, e in enumerate(entries)
)

entry_details_list = []
for e in entries:
    detail = f"""### Entry {e['sequence']}: {e['event_type']}

```yaml
sequence: {e['sequence']}
event_type: {e['event_type']}
source_system: {e['source_system']}
source_company: {e['source_company']}
timestamps:
  local: {e['local_timestamp']}
  vera:  {e['vera_timestamp']}
identifiers:
  receipt_id: {e['receipt_id']}
  request_id: {e['request_id']}
cryptographic:
  event_hash: {e['event_hash']}
  merkle_root: {e['merkle_root']}
```
"""
    entry_details_list.append(detail)

hash_rows = '\n'.join(
    f"| {e['sequence']} | {e['event_hash'][:32]}... | {e['merkle_root'][:32]}... | SHA256 |"
    for e in entries
)

metadata = {
    'source_file': 'timestamp_journal_itad.log',
    'generated_at': datetime.now().isoformat(),
    'total_entries': len(entries),
    'unique_event_types': len(event_counts),
    'unique_companies': len(company_counts),
    'event_types': list(event_counts.keys()),
    'companies': list(company_counts.keys()),
    'sequence_range': [entries[0]['sequence'], entries[-1]['sequence']] if entries else [],
    'files_generated': {
        'markdown': ['Sequence-Log.md', 'journal-list.md'],
        'jsonl': ['jsons/journal_entries.jsonl'],
        'jsonx': [f'jsons/entry_{e["sequence"]:04d}.jsonx' for e in entries[:3]] + ['...'] + [f"jsons/entry_{entries[-1]['sequence']:04d}.jsonx"] if entries else [],
        'batch_jsonx': ['jsons/journal_batch.jsonx']
    }
}

journal_list_content = journal_list.format(
    generated_at=datetime.now().isoformat(),
    total_entries=len(entries),
    unique_types=len(event_counts),
    unique_companies=len(company_counts),
    first_entry=start_time,
    last_entry=end_time,
    entry_rows=entry_rows,
    entry_details='\n'.join(entry_details_list),
    hash_rows=hash_rows,
    last_seq=entries[-1]['sequence'] if entries else 0,
    metadata_json=json.dumps(metadata, indent=2)
)

with open('journal-list.md', 'w') as f:
    f.write(journal_list_content)
print("Created journal-list.md")

print("\n" + "="*60)
print("GENERATION COMPLETE")
print("="*60)
print(f"\nFiles created:")
print(f"  - Sequence-Log.md ({len(sequence_log_content):,} bytes)")
print(f"  - journal-list.md ({len(journal_list_content):,} bytes)")
print(f"  - jsons/journal_entries.jsonl (unencrypted)")
print(f"  - jsons/entry_{{0001..{entries[-1]['sequence']:04d}}}.jsonx (encrypted)")
print(f"  - jsons/journal_batch.jsonx (encrypted batch)")
print(f"\nTotal entries processed: {len(entries)}")
