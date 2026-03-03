#!/usr/bin/env python3
"""
Multi-Company ERP Tracking System with Immutable Chain

A distributed, permissioned ledger for supply chain tracking where:
1. Multiple companies participate in a shared system
2. Data is append-only and immutable (blockchain-style chain)
3. Each entry is encrypted for specific companies (selective disclosure)
4. Companies can only see data relevant to them
5. Cross-company sharing with granular access control
6. Full audit trail and integrity verification

Architecture:
```
┌─────────────────────────────────────────────────────────────────────┐
│                    IMMUTABLE ERP CHAIN                              │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  Genesis Block (Created by Platform)                                │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  Block 0                                                    │   │
│  │  ├── hash: "0000..."                                       │   │
│  │  ├── prev_hash: "0000..." (genesis)                        │   │
│  │  ├── timestamp                                             │   │
│  │  ├── data: { system_init: true }                          │   │
│  │  └── encrypted_for: ["platform"]                          │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                              │                                       │
│                              ▼                                       │
│  Block 1 (Acme Corp creates Purchase Order)                         │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  Block 1                                                    │   │
│  │  ├── hash: "a1b2c3..." (includes Block 0 hash)             │   │
│  │  ├── prev_hash: "0000..." (Block 0 hash)                   │   │
│  │  ├── timestamp                                             │   │
│  │  ├── data: { PO-001: $100,000 widgets }                    │   │
│  │  └── encrypted_for: ["acme_corp", "tech_supplier"]         │   │
│  │       └─ DEK encrypted with each company's public key      │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                              │                                       │
│                              ▼                                       │
│  Block 2 (Tech Supplier acknowledges PO)                            │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  Block 2                                                    │   │
│  │  ├── hash: "d4e5f6..." (includes Block 1 hash)             │   │
│  │  ├── prev_hash: "a1b2c3..." (Block 1 hash)                 │   │
│  │  ├── data: { ACK: PO-001, delivery: 30 days }              │   │
│  │  └── encrypted_for: ["acme_corp", "tech_supplier"]         │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                              │                                       │
│                              ▼                                       │
│  Block 3 (Global Shipper creates tracking)                          │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  Block 3                                                    │   │
│  │  ├── hash: "g7h8i9..."                                      │   │
│  │  ├── prev_hash: "d4e5f6..."                                 │   │
│  │  ├── data: { tracking: TRK-789, location: Shanghai }       │   │
│  │  └── encrypted_for: ["acme_corp", "tech_supplier", "shipper"]│   │
│  └─────────────────────────────────────────────────────────────┘   │
│                              │                                       │
│                              ▼                                       │
│  Block 4 (Finance Bank processes LC)                                │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  Block 4                                                    │   │
│  │  ├── hash: "j0k1l2..."                                      │   │
│  │  ├── prev_hash: "g7h8i9..."                                 │   │
│  │  ├── data: { LC-456: issued, amount: $100,000 }            │   │
│  │  └── encrypted_for: ["acme_corp", "finance_bank"]          │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                              │                                       │
│                              ▼                                       │
│  Block 5 (Customs Broker clears shipment)                           │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  Block 5                                                    │   │
│  │  ├── hash: "m3n4o5..."                                      │   │
│  │  ├── prev_hash: "j0k1l2..."                                 │   │
│  │  ├── data: { customs_cleared: true, duty: $5,000 }         │   │
│  │  └── encrypted_for: ["acme_corp", "customs_broker"]        │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘

Company Views:
┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐
│   Acme Corp      │  │  Tech Supplier   │  │  Global Shipper  │
│   (Buyer)        │  │   (Seller)       │  │   (Logistics)    │
├──────────────────┤  ├──────────────────┤  ├──────────────────┤
│ Sees:            │  │ Sees:            │  │ Sees:            │
│ • Block 1 (PO)   │  │ • Block 1 (PO)   │  │ • Block 3 (Track)│
│ • Block 2 (ACK)  │  │ • Block 2 (ACK)  │  │ • Block 3 only!  │
│ • Block 3 (Track)│  │ • Block 3 (Track)│  │                  │
│ • Block 4 (LC)   │  │                  │  │                  │
│ • Block 5 (Cust) │  │                  │  │                  │
└──────────────────┘  └──────────────────┘  └──────────────────┘

Key Properties:
1. Immutability: Hash chain prevents tampering
2. Selective Disclosure: Each company has different view
3. Cross-Company Sharing: Granular access control
4. Audit Trail: Complete history with integrity proofs
5. Privacy: Companies can't see unrelated transactions
"""

import os
import sys
import json
import base64
import hashlib
import secrets
from typing import Dict, List, Optional, Set, Any, Tuple
from dataclasses import dataclass, field, asdict
from datetime import datetime
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding, ec
from cryptography import x509
from enum import Enum, auto

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crypto_engine import SecureDataEncryptor, SecureDataDecryptor
from cert_generator import generate_test_certificates, load_certificate, load_private_key


class ERPDataType(Enum):
    """Types of ERP data that can be recorded"""
    PURCHASE_ORDER = "purchase_order"
    SALES_ORDER = "sales_order"
    INVOICE = "invoice"
    SHIPMENT = "shipment"
    TRACKING = "tracking"
    PAYMENT = "payment"
    ACKNOWLEDGMENT = "acknowledgment"
    CUSTOMS_CLEARANCE = "customs_clearance"
    LETTER_OF_CREDIT = "letter_of_credit"
    QUALITY_INSPECTION = "quality_inspection"


@dataclass
class Company:
    """Represents a participating company"""
    company_id: str
    name: str
    role: str  # buyer, supplier, shipper, bank, customs, etc.
    cert_path: str
    key_path: str
    
    # Loaded at runtime
    certificate: Optional[x509.Certificate] = None
    private_key: Optional[rsa.RSAPrivateKey] = None
    
    def load_credentials(self):
        """Load certificate and private key"""
        self.certificate = load_certificate(self.cert_path)
        self.private_key = load_private_key(self.key_path)
        return self


@dataclass
class EncryptedEnvelope:
    """Envelope containing DEK encrypted for a specific company"""
    company_id: str
    encrypted_dek: bytes
    
    def to_dict(self) -> dict:
        return {
            'company_id': self.company_id,
            'encrypted_dek': base64.b64encode(self.encrypted_dek).decode()
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'EncryptedEnvelope':
        return cls(
            company_id=data['company_id'],
            encrypted_dek=base64.b64decode(data['encrypted_dek'])
        )


@dataclass
class ERPChainBlock:
    """
    A block in the ERP chain
    
    Structure:
    - Block header (unencrypted for chain integrity)
    - Encrypted data payload
    - Envelopes for authorized companies
    """
    block_id: str
    sequence_number: int
    timestamp: str
    prev_hash: str
    block_hash: str  # Hash of this block's content
    
    # Block creator
    creator_company_id: str
    
    # Data (encrypted)
    data_type: str
    encrypted_payload: bytes
    nonce: bytes
    
    # Access control - who can decrypt
    encrypted_envelopes: List[EncryptedEnvelope]
    authorized_companies: List[str]
    
    # Metadata (unencrypted for indexing)
    metadata: dict  # Non-sensitive info like data_type, references
    
    def to_dict(self) -> dict:
        return {
            'block_id': self.block_id,
            'sequence_number': self.sequence_number,
            'timestamp': self.timestamp,
            'prev_hash': self.prev_hash,
            'block_hash': self.block_hash,
            'creator_company_id': self.creator_company_id,
            'data_type': self.data_type,
            'encrypted_payload': base64.b64encode(self.encrypted_payload).decode(),
            'nonce': base64.b64encode(self.nonce).decode(),
            'encrypted_envelopes': [e.to_dict() for e in self.encrypted_envelopes],
            'authorized_companies': self.authorized_companies,
            'metadata': self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'ERPChainBlock':
        return cls(
            block_id=data['block_id'],
            sequence_number=data['sequence_number'],
            timestamp=data['timestamp'],
            prev_hash=data['prev_hash'],
            block_hash=data['block_hash'],
            creator_company_id=data['creator_company_id'],
            data_type=data['data_type'],
            encrypted_payload=base64.b64decode(data['encrypted_payload']),
            nonce=base64.b64decode(data['nonce']),
            encrypted_envelopes=[EncryptedEnvelope.from_dict(e) for e in data['encrypted_envelopes']],
            authorized_companies=data['authorized_companies'],
            metadata=data['metadata']
        )
    
    def calculate_hash(self) -> str:
        """Calculate hash of block content (excluding the hash itself)"""
        content = {
            'sequence_number': self.sequence_number,
            'timestamp': self.timestamp,
            'prev_hash': self.prev_hash,
            'creator_company_id': self.creator_company_id,
            'data_type': self.data_type,
            'encrypted_payload': base64.b64encode(self.encrypted_payload).decode(),
            'nonce': base64.b64encode(self.nonce).decode(),
            'authorized_companies': sorted(self.authorized_companies),
            'metadata': self.metadata
        }
        content_str = json.dumps(content, sort_keys=True)
        return hashlib.sha256(content_str.encode()).hexdigest()
    
    def verify_integrity(self) -> bool:
        """Verify block hash integrity"""
        return self.calculate_hash() == self.block_hash


class MultiCompanyERPSystem:
    """
    Multi-company ERP tracking system with immutable chain
    
    Features:
    - Append-only chain
    - Per-block encryption for selective companies
    - Cross-company data sharing
    - Full audit trail
    - Integrity verification
    """
    
    def __init__(self):
        self.chain: List[ERPChainBlock] = []
        self.companies: Dict[str, Company] = {}
        self.pending_transactions: List[dict] = []
        
        # Create genesis block
        self._create_genesis_block()
    
    def _create_genesis_block(self):
        """Create the genesis (first) block"""
        genesis_data = {
            'system_init': True,
            'version': '1.0',
            'description': 'Multi-Company ERP Chain Genesis'
        }
        
        # For genesis, use a dummy encryption (or publicly readable)
        dek = AESGCM.generate_key(bit_length=256)
        aesgcm = AESGCM(dek)
        nonce = os.urandom(12)
        encrypted_payload = aesgcm.encrypt(nonce, json.dumps(genesis_data).encode(), None)
        
        genesis = ERPChainBlock(
            block_id='genesis',
            sequence_number=0,
            timestamp=datetime.now().isoformat(),
            prev_hash='0' * 64,  # 64 zeros for genesis
            block_hash='',  # Will be calculated
            creator_company_id='system',
            data_type='genesis',
            encrypted_payload=encrypted_payload,
            nonce=nonce,
            encrypted_envelopes=[],
            authorized_companies=['system'],
            metadata={'type': 'genesis', 'public': True}
        )
        
        genesis.block_hash = genesis.calculate_hash()
        self.chain.append(genesis)
        print(f"[ERP] Genesis block created: {genesis.block_hash[:16]}...")
    
    def register_company(self, company: Company) -> None:
        """Register a company in the system"""
        company.load_credentials()
        self.companies[company.company_id] = company
        print(f"[ERP] Registered company: {company.name} ({company.company_id})")
    
    def create_transaction(
        self,
        creator: Company,
        data_type: ERPDataType,
        data: dict,
        share_with: List[str]
    ) -> ERPChainBlock:
        """
        Create a new transaction block
        
        Args:
            creator: Company creating the transaction
            data_type: Type of ERP data
            data: The actual data payload
            share_with: List of company IDs to share with
        """
        # Ensure creator is in share list
        all_recipients = list(set([creator.company_id] + share_with))
        
        # Get previous block
        prev_block = self.chain[-1]
        
        # Generate DEK for this block
        dek = AESGCM.generate_key(bit_length=256)
        aesgcm = AESGCM(dek)
        nonce = os.urandom(12)
        
        # Encrypt data
        data_bytes = json.dumps(data).encode()
        encrypted_payload = aesgcm.encrypt(nonce, data_bytes, None)
        
        # Create envelopes for each recipient
        encrypted_envelopes = []
        for company_id in all_recipients:
            if company_id in self.companies:
                company = self.companies[company_id]
                # Encrypt DEK with company's public key
                encrypted_dek = company.certificate.public_key().encrypt(
                    dek,
                    padding.OAEP(
                        mgf=padding.MGF1(algorithm=hashes.SHA256()),
                        algorithm=hashes.SHA256(),
                        label=None
                    )
                )
                envelope = EncryptedEnvelope(
                    company_id=company_id,
                    encrypted_dek=encrypted_dek
                )
                encrypted_envelopes.append(envelope)
        
        # Create metadata (non-sensitive)
        metadata = {
            'data_type': data_type.value,
            'creator': creator.name,
            'recipients': [self.companies.get(cid, Company(cid, cid, '', '', '')).name 
                          for cid in all_recipients],
            'references': data.get('references', []),
            'public_summary': data.get('public_summary', f"{data_type.value} transaction")
        }
        
        # Create block
        block = ERPChainBlock(
            block_id=secrets.token_urlsafe(16),
            sequence_number=len(self.chain),
            timestamp=datetime.now().isoformat(),
            prev_hash=prev_block.block_hash,
            block_hash='',  # Will be calculated
            creator_company_id=creator.company_id,
            data_type=data_type.value,
            encrypted_payload=encrypted_payload,
            nonce=nonce,
            encrypted_envelopes=encrypted_envelopes,
            authorized_companies=all_recipients,
            metadata=metadata
        )
        
        # Calculate hash
        block.block_hash = block.calculate_hash()
        
        # Add to chain
        self.chain.append(block)
        
        print(f"[ERP] Block #{block.sequence_number} created by {creator.name}")
        print(f"      Type: {data_type.value}")
        print(f"      Shared with: {[self.companies.get(cid, Company(cid, cid, '', '', '')).name for cid in all_recipients]}")
        print(f"      Hash: {block.block_hash[:16]}...")
        
        return block
    
    def get_blocks_for_company(self, company_id: str) -> List[ERPChainBlock]:
        """Get all blocks visible to a company"""
        return [block for block in self.chain if company_id in block.authorized_companies]
    
    def decrypt_block(self, block: ERPChainBlock, company: Company) -> Optional[dict]:
        """
        Decrypt a block for a specific company
        
        Returns the decrypted data or None if company not authorized
        """
        # Find envelope for this company
        envelope = None
        for env in block.encrypted_envelopes:
            if env.company_id == company.company_id:
                envelope = env
                break
        
        if not envelope:
            return None
        
        # Decrypt DEK with company's private key
        try:
            dek = company.private_key.decrypt(
                envelope.encrypted_dek,
                padding.OAEP(
                    mgf=padding.MGF1(algorithm=hashes.SHA256()),
                    algorithm=hashes.SHA256(),
                    label=None
                )
            )
        except Exception as e:
            print(f"[Decrypt] Failed to decrypt DEK: {e}")
            return None
        
        # Decrypt payload
        try:
            aesgcm = AESGCM(dek)
            decrypted_bytes = aesgcm.decrypt(block.nonce, block.encrypted_payload, None)
            return json.loads(decrypted_bytes.decode())
        except Exception as e:
            print(f"[Decrypt] Failed to decrypt payload: {e}")
            return None
    
    def verify_chain_integrity(self) -> Tuple[bool, List[str]]:
        """
        Verify the entire chain integrity
        
        Returns: (is_valid, list of errors)
        """
        errors = []
        
        for i, block in enumerate(self.chain):
            # Verify block hash
            if not block.verify_integrity():
                errors.append(f"Block {i}: Hash mismatch")
            
            # Verify chain linkage (except genesis)
            if i > 0:
                prev_block = self.chain[i - 1]
                if block.prev_hash != prev_block.block_hash:
                    errors.append(f"Block {i}: Previous hash mismatch")
                
                if block.sequence_number != i:
                    errors.append(f"Block {i}: Sequence number mismatch")
        
        return len(errors) == 0, errors
    
    def get_transaction_history(self, reference_id: str) -> List[Tuple[ERPChainBlock, Optional[dict]]]:
        """Get all transactions related to a reference ID"""
        history = []
        for block in self.chain:
            decrypted = None
            # Try to decrypt with any available company
            for company_id in block.authorized_companies:
                if company_id in self.companies:
                    company = self.companies[company_id]
                    decrypted = self.decrypt_block(block, company)
                    if decrypted:
                        break
            
            if decrypted and reference_id in str(decrypted):
                history.append((block, decrypted))
        
        return history
    
    def generate_company_report(self, company_id: str) -> dict:
        """Generate a report of all data visible to a company"""
        blocks = self.get_blocks_for_company(company_id)
        company = self.companies.get(company_id)
        
        if not company:
            return {'error': 'Company not found'}
        
        transactions = []
        for block in blocks:
            decrypted = self.decrypt_block(block, company)
            transactions.append({
                'sequence': block.sequence_number,
                'type': block.data_type,
                'creator': block.creator_company_id,
                'timestamp': block.timestamp,
                'data': decrypted
            })
        
        return {
            'company_id': company_id,
            'company_name': company.name,
            'total_visible_blocks': len(blocks),
            'chain_length': len(self.chain),
            'transactions': transactions
        }


def run_multi_company_demo():
    """
    Run a complete multi-company ERP demo scenario
    
    Scenario: International Widget Supply Chain
    ============================================
    
    Companies:
    1. Acme Corporation (Buyer - US)
    2. TechSupplier Ltd (Manufacturer - China)
    3. GlobalShip Logistics (Shipper - Singapore)
    4. Pacific Finance Bank (Bank - Hong Kong)
    5. CustomsPro Brokers (Customs - US)
    
    Transaction Flow:
    -----------------
    1. Acme creates Purchase Order → shares with TechSupplier
    2. TechSupplier acknowledges PO → shares with Acme
    3. Acme requests Letter of Credit → shares with Pacific Finance
    4. Pacific Finance issues LC → shares with Acme and TechSupplier
    5. TechSupplier creates Shipment → shares with Acme, GlobalShip
    6. GlobalShip creates Tracking → shares with Acme, TechSupplier
    7. Shipment arrives, CustomsPro clears → shares with Acme
    8. TechSupplier sends Invoice → shares with Acme, Pacific Finance
    9. Acme initiates Payment → shares with Pacific Finance
    10. Pacific Finance confirms Payment → shares with Acme, TechSupplier
    """
    
    print("=" * 80)
    print("MULTI-COMPANY ERP TRACKING SYSTEM - DEMO")
    print("=" * 80)
    print()
    
    # Generate certificates for companies
    print("[1] Generating company certificates...")
    
    companies = [
        ('acme_corp', 'Acme Corporation', 'buyer'),
        ('tech_supplier', 'TechSupplier Ltd', 'supplier'),
        ('global_ship', 'GlobalShip Logistics', 'shipper'),
        ('pacific_finance', 'Pacific Finance Bank', 'bank'),
        ('customs_pro', 'CustomsPro Brokers', 'customs')
    ]
    
    # Generate certs if they don't exist
    from cert_generator import create_ca_certificate, create_client_certificate
    
    ca_key, ca_cert = create_ca_certificate("ERP Root CA")
    
    company_objects = {}
    for comp_id, name, role in companies:
        # Generate cert (returns: private_key, certificate)
        key, cert = create_client_certificate(
            ca_key, ca_cert,
            common_name=name,
            email=f"{comp_id}@erp.demo"
        )
        
        # Save
        cert_path = f'certs/{comp_id}.crt'
        key_path = f'certs/{comp_id}.key'
        
        from cert_generator import save_certificate, save_private_key
        save_certificate(cert, cert_path)
        save_private_key(key, key_path)
        
        company = Company(
            company_id=comp_id,
            name=name,
            role=role,
            cert_path=cert_path,
            key_path=key_path
        )
        company_objects[comp_id] = company
        print(f"  ✓ {name} ({role})")
    
    # Initialize ERP system
    print("\n[2] Initializing ERP system...")
    erp = MultiCompanyERPSystem()
    
    for company in company_objects.values():
        erp.register_company(company)
    
    print(f"  ✓ Chain initialized with genesis block")
    print(f"  ✓ {len(company_objects)} companies registered")
    
    # Execute transaction sequence
    print("\n[3] Executing supply chain transactions...")
    print()
    
    acme = company_objects['acme_corp']
    tech = company_objects['tech_supplier']
    shipper = company_objects['global_ship']
    bank = company_objects['pacific_finance']
    customs = company_objects['customs_pro']
    
    # Transaction 1: Purchase Order
    print("─" * 60)
    print("Transaction 1: Acme Corp creates Purchase Order")
    print("─" * 60)
    po_data = {
        'po_number': 'PO-2024-001',
        'product': 'High-Performance Widgets Model X',
        'quantity': 10000,
        'unit_price': 50.00,
        'total_value': 500000.00,
        'currency': 'USD',
        'delivery_terms': 'CIF Los Angeles',
        'delivery_date': '2024-04-15',
        'payment_terms': 'Letter of Credit at 90 days',
        'public_summary': 'Large widget purchase order',
        'references': ['PO-2024-001']
    }
    block1 = erp.create_transaction(
        creator=acme,
        data_type=ERPDataType.PURCHASE_ORDER,
        data=po_data,
        share_with=['tech_supplier']
    )
    
    # Transaction 2: Acknowledgment
    print("\n" + "─" * 60)
    print("Transaction 2: TechSupplier acknowledges PO")
    print("─" * 60)
    ack_data = {
        'ack_number': 'ACK-2024-001',
        'po_reference': 'PO-2024-001',
        'status': 'ACCEPTED',
        'production_start': '2024-02-01',
        'estimated_shipment': '2024-03-15',
        'notes': 'Production slot confirmed. Quality inspection included.',
        'public_summary': 'PO acknowledged, production scheduled',
        'references': ['PO-2024-001', 'ACK-2024-001']
    }
    block2 = erp.create_transaction(
        creator=tech,
        data_type=ERPDataType.ACKNOWLEDGMENT,
        data=ack_data,
        share_with=['acme_corp']
    )
    
    # Transaction 3: Letter of Credit Request
    print("\n" + "─" * 60)
    print("Transaction 3: Acme requests Letter of Credit from Bank")
    print("─" * 60)
    lc_request_data = {
        'request_id': 'LC-REQ-001',
        'po_reference': 'PO-2024-001',
        'amount': 500000.00,
        'currency': 'USD',
        'beneficiary': 'TechSupplier Ltd',
        'expiry_date': '2024-06-30',
        'terms': 'Payment against shipping documents',
        'public_summary': 'LC requested for widget purchase',
        'references': ['PO-2024-001', 'LC-REQ-001']
    }
    block3 = erp.create_transaction(
        creator=acme,
        data_type=ERPDataType.LETTER_OF_CREDIT,
        data=lc_request_data,
        share_with=['pacific_finance']
    )
    
    # Transaction 4: Letter of Credit Issued
    print("\n" + "─" * 60)
    print("Transaction 4: Pacific Finance issues Letter of Credit")
    print("─" * 60)
    lc_issue_data = {
        'lc_number': 'LC-2024-456',
        'request_reference': 'LC-REQ-001',
        'po_reference': 'PO-2024-001',
        'amount': 500000.00,
        'currency': 'USD',
        'issuing_bank': 'Pacific Finance Bank',
        'advising_bank': 'Industrial & Commercial Bank of China',
        'beneficiary': 'TechSupplier Ltd',
        'applicant': 'Acme Corporation',
        'expiry_date': '2024-06-30',
        'status': 'ISSUED',
        'documents_required': [
            'Commercial Invoice',
            'Packing List',
            'Bill of Lading',
            'Certificate of Origin',
            'Inspection Certificate'
        ],
        'public_summary': 'LC issued and advised to beneficiary',
        'references': ['PO-2024-001', 'LC-REQ-001', 'LC-2024-456']
    }
    block4 = erp.create_transaction(
        creator=bank,
        data_type=ERPDataType.LETTER_OF_CREDIT,
        data=lc_issue_data,
        share_with=['acme_corp', 'tech_supplier']
    )
    
    # Transaction 5: Shipment Created
    print("\n" + "─" * 60)
    print("Transaction 5: TechSupplier creates Shipment")
    print("─" * 60)
    shipment_data = {
        'shipment_id': 'SHIP-2024-789',
        'po_reference': 'PO-2024-001',
        'lc_reference': 'LC-2024-456',
        'shipper': 'TechSupplier Ltd',
        'consignee': 'Acme Corporation',
        'vessel': 'COSCO SHANGHAI',
        'container_number': 'COSU1234567',
        'seal_number': 'SL789012',
        'departure_port': 'Shanghai, China',
        'destination_port': 'Los Angeles, USA',
        'departure_date': '2024-03-15',
        'estimated_arrival': '2024-04-02',
        'number_of_packages': 500,
        'gross_weight_kg': 25000,
        'volume_cbm': 85.5,
        'incoterm': 'CIF',
        'public_summary': 'Widgets shipped from Shanghai',
        'references': ['PO-2024-001', 'LC-2024-456', 'SHIP-2024-789']
    }
    block5 = erp.create_transaction(
        creator=tech,
        data_type=ERPDataType.SHIPMENT,
        data=shipment_data,
        share_with=['acme_corp', 'global_ship']
    )
    
    # Transaction 6: Tracking Update
    print("\n" + "─" * 60)
    print("Transaction 6: GlobalShip provides Tracking Update")
    print("─" * 60)
    tracking_data = {
        'tracking_id': 'TRK-2024-789',
        'shipment_reference': 'SHIP-2024-789',
        'carrier': 'GlobalShip Logistics',
        'current_location': 'Pacific Ocean - Midpoint',
        'last_port': 'Tokyo, Japan',
        'next_port': 'Long Beach, USA',
        'vessel_status': 'ON_SCHEDULE',
        'last_update': '2024-03-22T08:30:00Z',
        'eta_current': '2024-04-02',
        'temperature_c': 22,
        'humidity_percent': 65,
        'container_condition': 'GOOD',
        'public_summary': 'Shipment en route, on schedule',
        'references': ['SHIP-2024-789', 'TRK-2024-789']
    }
    block6 = erp.create_transaction(
        creator=shipper,
        data_type=ERPDataType.TRACKING,
        data=tracking_data,
        share_with=['acme_corp', 'tech_supplier']
    )
    
    # Transaction 7: Customs Clearance
    print("\n" + "─" * 60)
    print("Transaction 7: CustomsPro clears shipment at port")
    print("─" * 60)
    customs_data = {
        'entry_number': '12345-67890',
        'shipment_reference': 'SHIP-2024-789',
        'importer': 'Acme Corporation',
        'customs_port': 'Port of Los Angeles',
        'arrival_date': '2024-04-02',
        'clearance_date': '2024-04-03',
        'duty_amount': 25000.00,
        'duty_currency': 'USD',
        'hts_code': '8473.30.1180',
        'country_of_origin': 'China',
        'inspection_result': 'PASSED',
        'customs_status': 'CLEARED',
        'public_summary': 'Shipment cleared customs',
        'references': ['SHIP-2024-789', '12345-67890']
    }
    block7 = erp.create_transaction(
        creator=customs,
        data_type=ERPDataType.CUSTOMS_CLEARANCE,
        data=customs_data,
        share_with=['acme_corp']
    )
    
    # Transaction 8: Invoice
    print("\n" + "─" * 60)
    print("Transaction 8: TechSupplier sends Invoice")
    print("─" * 60)
    invoice_data = {
        'invoice_number': 'INV-2024-001',
        'po_reference': 'PO-2024-001',
        'shipment_reference': 'SHIP-2024-789',
        'lc_reference': 'LC-2024-456',
        'seller': 'TechSupplier Ltd',
        'buyer': 'Acme Corporation',
        'invoice_date': '2024-04-03',
        'due_date': '2024-07-02',
        'line_items': [
            {'description': 'Widgets Model X', 'qty': 10000, 'unit_price': 50.00, 'total': 500000.00}
        ],
        'subtotal': 500000.00,
        'freight': 0.00,  # CIF terms
        'insurance': 0.00,
        'total': 500000.00,
        'currency': 'USD',
        'bank_details': 'Industrial & Commercial Bank of China',
        'public_summary': 'Invoice for widget shipment',
        'references': ['PO-2024-001', 'SHIP-2024-789', 'LC-2024-456', 'INV-2024-001']
    }
    block8 = erp.create_transaction(
        creator=tech,
        data_type=ERPDataType.INVOICE,
        data=invoice_data,
        share_with=['acme_corp', 'pacific_finance']
    )
    
    # Transaction 9: Payment Instruction
    print("\n" + "─" * 60)
    print("Transaction 9: Acme instructs Bank to pay Invoice")
    print("─" * 60)
    payment_instruction_data = {
        'instruction_id': 'PAY-INST-001',
        'invoice_reference': 'INV-2024-001',
        'lc_reference': 'LC-2024-456',
        'payer': 'Acme Corporation',
        'payee': 'TechSupplier Ltd',
        'amount': 500000.00,
        'currency': 'USD',
        'instruction_date': '2024-04-05',
        'value_date': '2024-04-08',
        'payment_method': 'Letter of Credit Drawdown',
        'public_summary': 'Payment authorized against LC',
        'references': ['INV-2024-001', 'LC-2024-456', 'PAY-INST-001']
    }
    block9 = erp.create_transaction(
        creator=acme,
        data_type=ERPDataType.PAYMENT,
        data=payment_instruction_data,
        share_with=['pacific_finance']
    )
    
    # Transaction 10: Payment Confirmation
    print("\n" + "─" * 60)
    print("Transaction 10: Pacific Finance confirms Payment completed")
    print("─" * 60)
    payment_confirm_data = {
        'confirmation_id': 'PAY-CONF-001',
        'instruction_reference': 'PAY-INST-001',
        'invoice_reference': 'INV-2024-001',
        'lc_reference': 'LC-2024-456',
        'amount': 500000.00,
        'currency': 'USD',
        'debit_account': 'Acme Corp Account 123456789',
        'credit_account': 'TechSupplier Account 987654321',
        'execution_date': '2024-04-08',
        'status': 'COMPLETED',
        'swift_reference': 'SWIFT-20240408-ABC123',
        'fees': 150.00,
        'net_amount': 499850.00,
        'public_summary': 'Payment completed, LC utilized',
        'references': ['PAY-INST-001', 'INV-2024-001', 'LC-2024-456', 'PAY-CONF-001']
    }
    block10 = erp.create_transaction(
        creator=bank,
        data_type=ERPDataType.PAYMENT,
        data=payment_confirm_data,
        share_with=['acme_corp', 'tech_supplier']
    )
    
    # Summary
    print("\n" + "=" * 80)
    print("SUPPLY CHAIN COMPLETE")
    print("=" * 80)
    print(f"\nTotal blocks in chain: {len(erp.chain)}")
    print(f"Transactions processed: 10")
    print(f"Companies involved: 5")
    print(f"Total value tracked: $500,000.00")
    
    # Verify chain integrity
    print("\n[4] Verifying chain integrity...")
    is_valid, errors = erp.verify_chain_integrity()
    if is_valid:
        print("  ✓ Chain integrity verified - all hashes valid")
    else:
        print("  ✗ Chain integrity errors:")
        for error in errors:
            print(f"    - {error}")
    
    # Show each company's view
    print("\n[5] Company Views (Selective Disclosure)")
    print("=" * 80)
    
    for comp_id, company in company_objects.items():
        print(f"\n{'='*60}")
        print(f"Company: {company.name} ({company.role})")
        print(f"{'='*60}")
        
        visible_blocks = erp.get_blocks_for_company(comp_id)
        print(f"Visible blocks: {len(visible_blocks)} / {len(erp.chain)}")
        
        for block in visible_blocks:
            decrypted = erp.decrypt_block(block, company)
            if decrypted:
                ref = decrypted.get('references', [''])[0] if decrypted.get('references') else ''
                summary = decrypted.get('public_summary', block.data_type)
                print(f"  #{block.sequence_number:2d} [{block.data_type:20s}] {summary[:50]}...")
        
        # Show what they CAN'T see
        invisible_count = len(erp.chain) - len(visible_blocks)
        if invisible_count > 0:
            print(f"  ... ({invisible_count} blocks not visible - encrypted for other parties)")
    
    # Final summary
    print("\n" + "=" * 80)
    print("KEY FEATURES DEMONSTRATED:")
    print("=" * 80)
    print("✓ Immutable append-only chain with cryptographic hashes")
    print("✓ Selective disclosure - each company sees only relevant data")
    print("✓ Cross-company sharing with granular access control")
    print("✓ Complete audit trail from PO to Payment")
    print("✓ Chain integrity verification")
    print("✓ Privacy - companies cannot see unrelated transactions")
    print("=" * 80)


if __name__ == '__main__':
    run_multi_company_demo()
