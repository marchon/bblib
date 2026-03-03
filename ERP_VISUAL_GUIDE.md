# Multi-Company ERP Visual Guide

Visual explanations of the multi-company ERP tracking system.

## System Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         MULTI-COMPANY ERP SYSTEM                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   ┌─────────────┐  Create PO   ┌─────────────┐  Acknowledge  ┌───────────┐ │
│   │  Acme Corp  │─────────────▶│ TechSupplier│──────────────▶│  Acme     │ │
│   │   (Buyer)   │◀─────────────│ (Supplier)  │◀──────────────│   Corp    │ │
│   └──────┬──────┘              └──────┬──────┘               └───────────┘ │
│          │                            │                                     │
│          │ Request LC                 │ Create Shipment                     │
│          ▼                            ▼                                     │
│   ┌─────────────┐              ┌─────────────┐                              │
│   │Pacific Fin. │              │ GlobalShip  │                              │
│   │   (Bank)    │              │  (Shipper)  │                              │
│   └──────┬──────┘              └──────┬──────┘                              │
│          │                            │                                     │
│          │ Issue LC                   │ Tracking                            │
│          ▼                            ▼                                     │
│   ┌─────────────┐              ┌─────────────┐                              │
│   │ TechSupplier│◀─────────────│   Acme      │                              │
│   │             │   Receive    │    Corp     │                              │
│   └─────────────┘              └──────┬──────┘                              │
│                                       │                                     │
│                                       │ Clear Customs                       │
│                                       ▼                                     │
│                              ┌─────────────┐                                │
│                              │ CustomsPro  │                                │
│                              │  (Customs)  │                                │
│                              └─────────────┘                                │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

## The Chain Structure

```
┌──────────┐     ┌──────────┐     ┌──────────┐     ┌──────────┐
│ Block 0  │────▶│ Block 1  │────▶│ Block 2  │────▶│ Block 3  │────▶ ...
│ Genesis  │     │   PO     │     │   ACK    │     │   LC     │
└──────────┘     └──────────┘     └──────────┘     └──────────┘
      │                │                │                │
      │                │                │                │
   prev_hash      prev_hash        prev_hash        prev_hash
   = 0000...      = hash(0)       = hash(1)       = hash(2)
      │                │                │                │
   hash(0)         hash(1)         hash(2)         hash(3)
      │                │                │                │
      ▼                ▼                ▼                ▼
  2a3659...        500a1c...        1bb6de...        e303bf...
```

## Block Contents

```
┌─────────────────────────────────────────────────────────────────┐
│                         BLOCK STRUCTURE                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  HEADER (Unencrypted - for chain integrity)                     │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ Sequence Number: 5                                       │   │
│  │ Timestamp: 2024-03-15T10:30:00Z                          │   │
│  │ Previous Hash: 1bb6de5a25d51865...                       │   │
│  │ Block Hash: e303bf791b6e1324...                          │   │
│  │ Creator: TechSupplier Ltd                                │   │
│  │ Data Type: shipment                                      │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                  │
│  ENCRYPTED PAYLOAD (AES-256-GCM)                                │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ ┌─────────────────────────────────────────────────────┐ │   │
│  │ │ Shipment ID: SHIP-2024-789                          │ │   │
│  │ │ Container: COSU1234567                              │ │   │
│  │ │ Departure: Shanghai                                 │ │   │
│  │ │ Destination: Los Angeles                            │ │   │
│  │ │ Value: $500,000                                     │ │   │
│  │ └─────────────────────────────────────────────────────┘ │   │
│  │                       ▲                                 │   │
│  │                       │                                 │   │
│  │         Encrypted with DEK (Data Encryption Key)        │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                  │
│  ACCESS CONTROL (Who can decrypt)                               │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  Authorized Companies:                                   │   │
│  │  • Acme Corp (DEK encrypted with Acme's public key)     │   │
│  │  • TechSupplier (DEK encrypted with Tech's public key)  │   │
│  │  • GlobalShip (DEK encrypted with GlobalShip's key)     │   │
│  │                                                          │   │
│  │  CustomsPro CANNOT decrypt - no envelope!               │   │
│  │  Pacific Finance CANNOT decrypt - no envelope!          │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                  │
│  METADATA (Non-sensitive, for indexing)                         │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ Public Summary: "Widgets shipped from Shanghai"         │   │
│  │ References: PO-2024-001, LC-2024-456                    │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

## Company Views Comparison

### Acme Corp (Buyer) - Full Visibility
```
┌────────────────────────────────────────────────────────────┐
│  Acme Corp View (10/11 blocks visible)                     │
├────────────────────────────────────────────────────────────┤
│                                                            │
│  #1  [purchase_order]    ✓ Visible to Acme               │
│  #2  [acknowledgment]    ✓ Visible to Acme               │
│  #3  [lc_request]        ✓ Visible to Acme               │
│  #4  [lc_issued]         ✓ Visible to Acme               │
│  #5  [shipment]          ✓ Visible to Acme               │
│  #6  [tracking]          ✓ Visible to Acme               │
│  #7  [customs_clearance] ✓ Visible to Acme               │
│  #8  [invoice]           ✓ Visible to Acme               │
│  #9  [payment_request]   ✓ Visible to Acme               │
│  #10 [payment_confirmed] ✓ Visible to Acme               │
│                                                            │
│  #0  [genesis]           ✓ System block (all see)         │
│                                                            │
│  Visibility: ████████████████████████████ 91%             │
│                                                            │
└────────────────────────────────────────────────────────────┘
```

### TechSupplier (Manufacturer)
```
┌────────────────────────────────────────────────────────────┐
│  TechSupplier View (7/11 blocks visible)                   │
├────────────────────────────────────────────────────────────┤
│                                                            │
│  #1  [purchase_order]    ✓ Created by Acme, shared        │
│  #2  [acknowledgment]    ✓ Created by TechSupplier        │
│  #3  [lc_request]        ✗ NOT SHARED (Acme-Bank only)   │
│  #4  [lc_issued]         ✓ Shared with TechSupplier       │
│  #5  [shipment]          ✓ Created by TechSupplier        │
│  #6  [tracking]          ✓ Shared with TechSupplier       │
│  #7  [customs_clearance] ✗ NOT SHARED (Acme-Customs)     │
│  #8  [invoice]           ✓ Created by TechSupplier        │
│  #9  [payment_request]   ✗ NOT SHARED (Acme-Bank only)   │
│  #10 [payment_confirmed] ✓ Shared with TechSupplier       │
│                                                            │
│  #0  [genesis]           ✓ System block                   │
│                                                            │
│  Visibility: ████████████████████░░░░░░░░ 64%             │
│                                                            │
│  Cannot see: LC Request, Customs, Payment Request         │
│                                                            │
└────────────────────────────────────────────────────────────┘
```

### GlobalShip (Logistics)
```
┌────────────────────────────────────────────────────────────┐
│  GlobalShip View (2/11 blocks visible)                     │
├────────────────────────────────────────────────────────────┤
│                                                            │
│  #1  [purchase_order]    ✗ NOT SHARED                      │
│  #2  [acknowledgment]    ✗ NOT SHARED                      │
│  #3  [lc_request]        ✗ NOT SHARED                      │
│  #4  [lc_issued]         ✗ NOT SHARED                      │
│  #5  [shipment]          ✓ Created by TechSupplier        │
│  #6  [tracking]          ✓ Created by GlobalShip          │
│  #7  [customs_clearance] ✗ NOT SHARED                      │
│  #8  [invoice]           ✗ NOT SHARED                      │
│  #9  [payment_request]   ✗ NOT SHARED                      │
│  #10 [payment_confirmed] ✗ NOT SHARED                      │
│                                                            │
│  #0  [genesis]           ✓ System block                   │
│                                                            │
│  Visibility: ████░░░░░░░░░░░░░░░░░░░░░░ 18%               │
│                                                            │
│  Only sees: Shipment, Tracking                            │
│  Does NOT know about: PO value, LC details, Invoice       │
│                                                            │
└────────────────────────────────────────────────────────────┘
```

### Pacific Finance (Bank)
```
┌────────────────────────────────────────────────────────────┐
│  Pacific Finance View (5/11 blocks visible)                │
├────────────────────────────────────────────────────────────┤
│                                                            │
│  Only sees financial transactions:                         │
│                                                            │
│  #3  [lc_request]        ✓ Created by Acme for Bank       │
│  #4  [lc_issued]         ✓ Created by Bank                │
│  #8  [invoice]           ✓ Shared for payment             │
│  #9  [payment_request]   ✓ Created by Acme for Bank       │
│  #10 [payment_confirmed] ✓ Created by Bank                │
│                                                            │
│  Does NOT see:                                            │
│  • Shipment details (operational)                         │
│  • Customs clearance (operational)                        │
│  • Tracking updates (operational)                         │
│                                                            │
│  Visibility: ████████████░░░░░░░░░░░░░░ 45%               │
│                                                            │
└────────────────────────────────────────────────────────────┘
```

### CustomsPro (Customs Broker)
```
┌────────────────────────────────────────────────────────────┐
│  CustomsPro View (1/11 blocks visible)                     │
├────────────────────────────────────────────────────────────┤
│                                                            │
│  #7  [customs_clearance] ✓ Created by CustomsPro          │
│                                                            │
│  All other blocks:                                        │
│  ✗ ENCRYPTED - Cannot see they exist!                     │
│                                                            │
│  Visibility: ██░░░░░░░░░░░░░░░░░░░░░░░░ 9%                │
│                                                            │
│  CustomsPro knows:                                        │
│  • Shipment arrived                                       │
│  • Duty amount                                            │
│                                                            │
│  CustomsPro does NOT know:                                │
│  • Who the buyer is                                       │
│  • Who the supplier is                                    │
│  • Value of goods (except duty portion)                   │
│  • Payment terms                                          │
│                                                            │
└────────────────────────────────────────────────────────────┘
```

## Security Model

```
┌─────────────────────────────────────────────────────────────────┐
│                     SECURITY LAYERS                             │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Layer 4: Application                                          │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ • Company authentication (X.509 certificates)           │   │
│  │ • Access control policies                               │   │
│  │ • Audit logging                                         │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                  │
│  Layer 3: Encryption                                           │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ • Per-block AES-256-GCM encryption                      │   │
│  │ • Unique DEK per block                                  │   │
│  │ • DEK encrypted per-company with RSA-OAEP               │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                  │
│  Layer 2: Chain Integrity                                       │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ • SHA-256 cryptographic hashes                          │   │
│  │ • Immutable linked list structure                       │   │
│  │ • Tamper detection via hash verification                │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                  │
│  Layer 1: Transport                                            │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ • mTLS (Mutual TLS) for authentication                  │   │
│  │ • Certificate pinning                                   │   │
│  │ • Encrypted connections                                 │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

## Data Flow Example

### Purchase Order Creation

```
Step 1: Acme Corp creates PO
═══════════════════════════════════════════════════════════════

Acme's System:
┌────────────────────────────────────────┐
│ 1. Generate random DEK                  │
│    DEK = 0x8f2a9b... (256 bits)        │
│                                         │
│ 2. Encrypt PO data with DEK             │
│    Encrypted = AES-GCM(PO, DEK)        │
│                                         │
│ 3. Get public keys of recipients        │
│    - Acme's own public key              │
│    - TechSupplier's public key          │
│                                         │
│ 4. Encrypt DEK for each recipient       │
│    Envelope_Acme = RSA-OAEP(DEK,       │
│                            Acme_PK)    │
│    Envelope_Tech = RSA-OAEP(DEK,       │
│                            Tech_PK)    │
│                                         │
│ 5. Calculate block hash                 │
│    Hash = SHA256(block_contents)       │
│                                         │
│ 6. Add to chain                         │
│    Chain.append(block)                  │
└────────────────────────────────────────┘
         │
         │ Broadcast to network
         ▼
┌────────────────────────────────────────┐
│ Other companies receive block          │
│                                        │
│ TechSupplier:                          │
│ ✓ Can decrypt envelope (has private    │
│   key matching envelope)               │
│ → Sees PO contents                     │
│                                        │
│ GlobalShip:                            │
│ ✗ Cannot decrypt envelope (no matching │
│   private key)                         │
│ → Block is invisible                   │
│                                        │
│ Bank:                                  │
│ ✗ Cannot decrypt envelope              │
│ → Block is invisible                   │
└────────────────────────────────────────┘
```

## Tamper Detection

```
What happens if someone tries to modify Block #2?

Original Chain:
Block 0 ──▶ Block 1 ──▶ Block 2 ──▶ Block 3
hash=abc   hash=def   hash=ghi   hash=jkl
           ▲          ▲          ▲
           │          │          │
        prev=abc   prev=def   prev=ghi

Attacker modifies Block 2:
Block 0 ──▶ Block 1 ──▶ Block 2' ──▶ Block 3
hash=abc   hash=def   hash=xyz!   hash=jkl
           ▲          ▲            ▲
           │          │            │
        prev=abc   prev=def     prev=ghi (WRONG!)
                          ▲
                          │
                    Still says prev=def
                    but content changed

Verification detects:
1. Block 2' hash doesn't match stored hash
2. Block 3's prev_hash doesn't match Block 2' hash

Result: INTEGRITY CHECK FAILS!
```

## Performance Characteristics

```
┌─────────────────────────────────────────────────────────────┐
│                    PERFORMANCE METRICS                       │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  Block Creation                    Block Decryption         │
│  ┌────────────────────┐           ┌────────────────────┐   │
│  │ Generate DEK       │ 0.1ms    │ Find envelope      │1ms│ │
│  │ Encrypt payload    │ 2ms      │ Decrypt DEK        │10ms│
│  │ Create envelopes   │ 5ms × n  │ Decrypt payload    │ 2ms│
│  │ Calculate hash     │ 1ms      │                    │   │
│  │                    │          │                    │   │
│  │ Total: ~50ms       │          │ Total: ~13ms       │   │
│  │ (for 5 companies)  │          │                    │   │
│  └────────────────────┘           └────────────────────┘   │
│                                                              │
│  Chain Verification                                          │
│  ┌────────────────────┐                                      │
│  │ Per block: 2ms     │                                      │
│  │ For 1000 blocks:   │                                      │
│  │   2000ms = 2s      │                                      │
│  └────────────────────┘                                      │
│                                                              │
│  Storage (per block)                                         │
│  ┌────────────────────┐                                      │
│  │ Encrypted payload  │ ~1KB                                 │
│  │ Envelopes (5)      │ ~1KB                                 │
│  │ Metadata           │ ~0.5KB                               │
│  │                    │                                      │
│  │ Total: ~2.5KB      │                                      │
│  └────────────────────┘                                      │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

## Summary

```
┌─────────────────────────────────────────────────────────────┐
│                        KEY BENEFITS                          │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ✅ IMMUTABILITY                                             │
│     Cryptographic hash chain prevents tampering             │
│                                                              │
│  ✅ PRIVACY                                                  │
│     Companies only see data they're authorized for          │
│                                                              │
│  ✅ AUDITABILITY                                             │
│     Complete history with integrity verification            │
│                                                              │
│  ✅ COLLABORATION                                            │
│     Selective sharing with granular access control          │
│                                                              │
│  ✅ TRUSTLESS                                                │
│     Cryptographic verification removes need for trust       │
│                                                              │
│  ✅ COMPLIANCE                                               │
│     Audit trails for regulatory requirements                │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

Run the demo: `python3 multi_company_erp.py`
