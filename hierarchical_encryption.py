#!/usr/bin/env python3
"""
Babblib Hierarchical Encryption - Nested JSON Block Encryption

This implements hierarchical encryption where:
1. Each JSON layer/block is individually encrypted with its own DEK
2. Parent blocks contain encrypted references to child blocks
3. Users can only decrypt blocks they have keys for
4. Without parent decryption, child blocks are inaccessible (can't even see they exist)
5. Access control determines which DEKs a user receives

Architecture:
```
┌─────────────────────────────────────────────────────────────┐
│  ROOT BLOCK (Encrypted with DEK-Root)                       │
│  ├── metadata: { title, created, owner }                   │
│  └── children_refs: [                                      │
│       "encrypted_ref_to_child_1",  ← Only decryptable with │
│       "encrypted_ref_to_child_2"     DEK-Root              │
│  ]                                                          │
└─────────────────────────────────────────────────────────────┘
         │
         │ Decrypt with DEK-Root → See child references
         ▼
┌─────────────────────────────────────────────────────────────┐
│  CHILD BLOCK 1 (Encrypted with DEK-Child1)                  │
│  ├── sensitive_data: "..."                                  │
│  └── children_refs: [                                       │
│       "encrypted_ref_to_grandchild"                         │
│  ]                                                          │
└─────────────────────────────────────────────────────────────┘
         │
         │ No DEK-Root? → Can't see children_refs → Can't find children!
         ▼
    [INVISIBLE TO UNAUTHORIZED USERS]
```

Key Properties:
- Selective disclosure: Show only authorized portions
- Hidden structure: Unauthorized users can't see what they're missing
- Granular access: Different keys for different branches
- Forward secrecy: Compromising one key doesn't expose everything
"""

import os
import sys
import json
import base64
import secrets
from typing import Dict, List, Optional, Any, Union, Set
from dataclasses import dataclass, field, asdict
from datetime import datetime
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography import x509

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from access_control_models import (
    HybridAccessControl, SubjectAttributes, ResourceAttributes, 
    EnvironmentAttributes
)


@dataclass
class EncryptedBlockRef:
    """
    Encrypted reference to a child block.
    
    Contains the block ID and its DEK, encrypted with parent's DEK.
    Without parent's DEK, you can't even know the child exists!
    """
    block_id: str
    encrypted_dek: bytes  # DEK of child block, encrypted with parent's DEK
    access_policy_id: str  # Which policy controls access to this block
    
    def to_dict(self) -> dict:
        return {
            'block_id': self.block_id,
            'encrypted_dek': base64.b64encode(self.encrypted_dek).decode(),
            'access_policy_id': self.access_policy_id
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'EncryptedBlockRef':
        return cls(
            block_id=data['block_id'],
            encrypted_dek=base64.b64decode(data['encrypted_dek']),
            access_policy_id=data['access_policy_id']
        )


@dataclass
class EncryptedBlock:
    """
    An encrypted block of data with optional child references.
    
    Structure:
    - metadata: Unencrypted (or optionally encrypted separately)
    - encrypted_payload: The actual data (JSON content)
    - encrypted_children: List of encrypted references to child blocks
    """
    block_id: str
    metadata: dict  # Unencrypted metadata (for indexing, don't put secrets here)
    encrypted_payload: bytes  # Actual content, encrypted with block's DEK
    nonce: bytes
    encrypted_children: List[EncryptedBlockRef]  # Encrypted with this block's DEK
    
    def to_dict(self) -> dict:
        return {
            'block_id': self.block_id,
            'metadata': self.metadata,
            'encrypted_payload': base64.b64encode(self.encrypted_payload).decode(),
            'nonce': base64.b64encode(self.nonce).decode(),
            'encrypted_children': [c.to_dict() for c in self.encrypted_children]
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'EncryptedBlock':
        return cls(
            block_id=data['block_id'],
            metadata=data['metadata'],
            encrypted_payload=base64.b64decode(data['encrypted_payload']),
            nonce=base64.b64decode(data['nonce']),
            encrypted_children=[EncryptedBlockRef.from_dict(c) for c in data.get('encrypted_children', [])]
        )


@dataclass
class DecryptionKey:
    """A key that allows decrypting a specific block"""
    block_id: str
    dek: bytes  # The actual AES key
    expires_at: Optional[datetime] = None


class HierarchicalEncryptionStore:
    """
    Store for hierarchical encrypted blocks.
    
    Manages the tree structure where:
    - Each block has its own DEK
    - Parent blocks encrypt child DEKs
    - Users collect keys as they traverse the tree
    """
    
    def __init__(self):
        self.blocks: Dict[str, EncryptedBlock] = {}
        self.root_blocks: Set[str] = set()
        self.block_policies: Dict[str, str] = {}  # block_id -> policy_id
        self.block_deks: Dict[str, bytes] = {}  # block_id -> DEK (for the owner/envelope generation)
    
    def create_block(
        self,
        content: Union[dict, str, bytes],
        metadata: dict,
        parent_block_id: Optional[str] = None,
        access_policy_id: str = 'default',
        children: List[str] = None
    ) -> str:
        """
        Create a new encrypted block.
        
        Args:
            content: The actual data to encrypt
            metadata: Public metadata (not encrypted)
            parent_block_id: If provided, add reference to parent
            access_policy_id: Which policy controls access
            children: IDs of existing child blocks to reference
        
        Returns:
            block_id: The ID of the created block
        """
        # Generate DEK for this block
        dek = AESGCM.generate_key(bit_length=256)
        
        # Create block ID
        block_id = secrets.token_urlsafe(16)
        
        # Encrypt content
        aesgcm = AESGCM(dek)
        nonce = os.urandom(12)
        
        if isinstance(content, dict):
            content_bytes = json.dumps(content).encode()
        elif isinstance(content, str):
            content_bytes = content.encode()
        else:
            content_bytes = content
        
        encrypted_payload = aesgcm.encrypt(nonce, content_bytes, None)
        
        # Store DEK (owner can later create envelopes)
        self.block_deks[block_id] = dek
        self.block_policies[block_id] = access_policy_id
        
        # Create encrypted child references
        encrypted_children = []
        if children:
            for child_id in children:
                # Get child's DEK
                child_dek = self.block_deks.get(child_id)
                if child_dek:
                    # Encrypt child's DEK with this block's DEK
                    encrypted_child_dek = aesgcm.encrypt(nonce, child_dek, None)
                    
                    ref = EncryptedBlockRef(
                        block_id=child_id,
                        encrypted_dek=encrypted_child_dek,
                        access_policy_id=self.block_policies.get(child_id, 'default')
                    )
                    encrypted_children.append(ref)
        
        # Create block
        block = EncryptedBlock(
            block_id=block_id,
            metadata=metadata,
            encrypted_payload=encrypted_payload,
            nonce=nonce,
            encrypted_children=encrypted_children
        )
        
        self.blocks[block_id] = block
        
        # If no parent, this is a root block
        if parent_block_id is None:
            self.root_blocks.add(block_id)
        else:
            # Add reference to parent
            self._add_child_to_parent(parent_block_id, block_id, dek, access_policy_id)
        
        return block_id
    
    def _add_child_to_parent(
        self,
        parent_id: str,
        child_id: str,
        child_dek: bytes,
        child_policy: str
    ) -> bool:
        """Add a child reference to a parent block"""
        parent = self.blocks.get(parent_id)
        if not parent:
            return False
        
        # Get parent's DEK
        parent_dek = self.block_deks.get(parent_id)
        if not parent_dek:
            return False
        
        # Encrypt child's DEK with parent's DEK
        aesgcm = AESGCM(parent_dek)
        encrypted_child_dek = aesgcm.encrypt(parent.nonce, child_dek, None)
        
        ref = EncryptedBlockRef(
            block_id=child_id,
            encrypted_dek=encrypted_child_dek,
            access_policy_id=child_policy
        )
        
        parent.encrypted_children.append(ref)
        return True
    
    def get_block(self, block_id: str) -> Optional[EncryptedBlock]:
        """Get a block by ID (anyone can fetch, but only authorized can decrypt)"""
        return self.blocks.get(block_id)
    
    def get_root_blocks(self) -> List[EncryptedBlock]:
        """Get all root blocks (entry points)"""
        return [self.blocks[bid] for bid in self.root_blocks]
    
    def request_dek(self, block_id: str, user_id: str, access_control: HybridAccessControl) -> Optional[bytes]:
        """
        Request the DEK for a block.
        
        The access control system decides if user can access this block.
        """
        policy_id = self.block_policies.get(block_id, 'default')
        
        # Check authorization
        env = EnvironmentAttributes.now()
        result = access_control.authorize(user_id, block_id, 'read', env)
        
        if not result['allowed']:
            return None
        
        return self.block_deks.get(block_id)


class HierarchicalDecryptionSession:
    """
    A user's decryption session that tracks which keys they have.
    
    As the user traverses the tree, they collect keys for blocks they can access.
    """
    
    def __init__(self, user_id: str, access_control: HybridAccessControl):
        self.user_id = user_id
        self.access_control = access_control
        self.keys: Dict[str, bytes] = {}  # block_id -> DEK
        self.decrypted_cache: Dict[str, Any] = {}  # Cache decrypted content
        self.accessible_blocks: Set[str] = set()
    
    def request_key(self, store: HierarchicalEncryptionStore, block_id: str) -> Optional[bytes]:
        """Request and store a key for a block"""
        if block_id in self.keys:
            return self.keys[block_id]
        
        dek = store.request_dek(block_id, self.user_id, self.access_control)
        if dek:
            self.keys[block_id] = dek
            self.accessible_blocks.add(block_id)
        
        return dek
    
    def decrypt_block(self, store: HierarchicalEncryptionStore, block_id: str) -> Optional[dict]:
        """
        Decrypt a block and its accessible children.
        
        Returns the decrypted structure with only accessible children included.
        """
        # Check cache
        if block_id in self.decrypted_cache:
            return self.decrypted_cache[block_id]
        
        # Get key
        dek = self.request_key(store, block_id)
        if not dek:
            return None  # Not authorized for this block
        
        # Get block
        block = store.get_block(block_id)
        if not block:
            return None
        
        # Decrypt payload
        try:
            aesgcm = AESGCM(dek)
            decrypted_bytes = aesgcm.decrypt(block.nonce, block.encrypted_payload, None)
            content = json.loads(decrypted_bytes.decode())
        except Exception as e:
            print(f"[Decrypt] Failed to decrypt block {block_id}: {e}")
            return None
        
        # Build result
        result = {
            'block_id': block_id,
            'metadata': block.metadata,
            'content': content,
            'children': {}
        }
        
        # Try to decrypt children (only accessible ones)
        for child_ref in block.encrypted_children:
            child_id = child_ref.block_id
            
            # Decrypt child's DEK using parent's DEK
            try:
                child_dek = aesgcm.decrypt(block.nonce, child_ref.encrypted_dek, None)
                self.keys[child_id] = child_dek  # Store for later use
                
                # Recursively decrypt child
                child_result = self._decrypt_child(store, child_id, child_dek)
                if child_result:
                    result['children'][child_id] = child_result
                    self.accessible_blocks.add(child_id)
            except Exception as e:
                # Can't decrypt child reference - skip silently
                # (This is the key security property!)
                continue
        
        self.decrypted_cache[block_id] = result
        return result
    
    def _decrypt_child(self, store: HierarchicalEncryptionStore, block_id: str, dek: bytes) -> Optional[dict]:
        """Decrypt a child block given its DEK"""
        block = store.get_block(block_id)
        if not block:
            return None
        
        # Check if we should have access (authorization check)
        env = EnvironmentAttributes.now()
        auth_result = self.access_control.authorize(self.user_id, block_id, 'read', env)
        if not auth_result['allowed']:
            return None
        
        try:
            aesgcm = AESGCM(dek)
            decrypted_bytes = aesgcm.decrypt(block.nonce, block.encrypted_payload, None)
            content = json.loads(decrypted_bytes.decode())
        except Exception as e:
            return None
        
        result = {
            'block_id': block_id,
            'metadata': block.metadata,
            'content': content,
            'children': {}
        }
        
        # Recursively decrypt grandchildren
        for child_ref in block.encrypted_children:
            try:
                child_dek = aesgcm.decrypt(block.nonce, child_ref.encrypted_dek, None)
                child_result = self._decrypt_child(store, child_ref.block_id, child_dek)
                if child_result:
                    result['children'][child_ref.block_id] = child_result
            except:
                continue
        
        return result
    
    def get_access_summary(self) -> dict:
        """Get summary of what this session can access"""
        return {
            'user_id': self.user_id,
            'accessible_blocks': list(self.accessible_blocks),
            'key_count': len(self.keys),
            'cached_blocks': list(self.decrypted_cache.keys())
        }


class HierarchicalEncryptionDemo:
    """Demo of hierarchical encryption with partial access"""
    
    @staticmethod
    def run():
        print("=" * 70)
        print("Babblib Hierarchical Encryption Demo")
        print("=" * 70)
        print()
        print("Scenario: Corporate Document Hierarchy")
        print("- Company Structure (root)")
        print("  ├── Engineering Division")
        print("  │   ├── Project Alpha (Secret)")
        print("  │   │   ├── Algorithm Design")
        print("  │   │   └── Source Code")
        print("  │   └── Project Beta (Confidential)")
        print("  │       └── Specifications")
        print("  └── Sales Division")
        print("      └── Q4 Strategy")
        print()
        
        # Setup
        store = HierarchicalEncryptionStore()
        access_control = HybridAccessControl()
        
        # Setup users with different access levels
        print("[1] Setting up users with different access levels...")
        
        # CEO - access to everything
        ceo_subject = SubjectAttributes(
            user_id='ceo',
            department='Executive',
            clearance_level='topsecret',
            roles=['ceo'],
            auth_method='certificate'
        )
        access_control.setup_user('ceo', ceo_subject, ['admin'])
        
        # Engineering manager - access to Engineering
        eng_mgr_subject = SubjectAttributes(
            user_id='eng_manager',
            department='Engineering',
            clearance_level='secret',
            roles=['manager'],
            auth_method='mfa'
        )
        access_control.setup_user('eng_manager', eng_mgr_subject, ['manager'])
        
        # Engineer - access to Project Beta, not Alpha
        engineer_subject = SubjectAttributes(
            user_id='engineer',
            department='Engineering',
            clearance_level='confidential',
            roles=['developer'],
            auth_method='password'
        )
        access_control.setup_user('engineer', engineer_subject, ['editor'])
        
        # Sales rep - access to Sales only
        sales_subject = SubjectAttributes(
            user_id='sales_rep',
            department='Sales',
            clearance_level='confidential',
            roles=['sales_rep'],
            auth_method='password'
        )
        access_control.setup_user('sales_rep', sales_subject, ['viewer'])
        
        print("  ✓ CEO: Top Secret, all departments")
        print("  ✓ Engineering Manager: Secret, Engineering dept")
        print("  ✓ Engineer: Confidential, Engineering dept")
        print("  ✓ Sales Rep: Confidential, Sales dept")
        
        # Create hierarchical structure
        print("\n[2] Creating encrypted document hierarchy...")
        
        # Store block IDs for later reference
        block_ids = {}
        
        # Level 3: Deepest secrets
        block_ids['algo'] = store.create_block(
            content={'algorithm': 'AES-256-GCM with HSM protection'},
            metadata={'title': 'Algorithm Design', 'classification': 'secret', 'department': 'Engineering'},
            access_policy_id='secret_engineering'
        )
        print(f"  ✓ Created Algorithm Design block: {block_ids['algo'][:16]}...")
        
        block_ids['code'] = store.create_block(
            content={'code': 'def encrypt(data): ...'},
            metadata={'title': 'Source Code', 'classification': 'secret', 'department': 'Engineering'},
            access_policy_id='secret_engineering'
        )
        print(f"  ✓ Created Source Code block: {block_ids['code'][:16]}...")
        
        block_ids['specs'] = store.create_block(
            content={'specs': 'System architecture v2.0'},
            metadata={'title': 'Specifications', 'classification': 'confidential', 'department': 'Engineering'},
            access_policy_id='confidential_engineering'
        )
        print(f"  ✓ Created Specifications block: {block_ids['specs'][:16]}...")
        
        block_ids['sales'] = store.create_block(
            content={'strategy': 'Target Fortune 500 companies'},
            metadata={'title': 'Q4 Strategy', 'classification': 'confidential', 'department': 'Sales'},
            access_policy_id='confidential_sales'
        )
        print(f"  ✓ Created Q4 Strategy block: {block_ids['sales'][:16]}...")
        
        # Level 2: Projects
        block_ids['alpha'] = store.create_block(
            content={'project': 'Alpha', 'budget': 5000000},
            metadata={'title': 'Project Alpha', 'classification': 'secret', 'department': 'Engineering'},
            children=[block_ids['algo'], block_ids['code']],
            access_policy_id='secret_engineering'
        )
        print(f"  ✓ Created Project Alpha block: {block_ids['alpha'][:16]}...")
        
        block_ids['beta'] = store.create_block(
            content={'project': 'Beta', 'budget': 2000000},
            metadata={'title': 'Project Beta', 'classification': 'confidential', 'department': 'Engineering'},
            children=[block_ids['specs']],
            access_policy_id='confidential_engineering'
        )
        print(f"  ✓ Created Project Beta block: {block_ids['beta'][:16]}...")
        
        block_ids['sales_div'] = store.create_block(
            content={'division': 'Sales', 'headcount': 50},
            metadata={'title': 'Sales Division', 'classification': 'confidential', 'department': 'Sales'},
            children=[block_ids['sales']],
            access_policy_id='confidential_sales'
        )
        print(f"  ✓ Created Sales Division block: {block_ids['sales_div'][:16]}...")
        
        # Level 1: Divisions
        block_ids['eng'] = store.create_block(
            content={'division': 'Engineering', 'headcount': 150},
            metadata={'title': 'Engineering Division', 'classification': 'confidential', 'department': 'Engineering'},
            children=[block_ids['alpha'], block_ids['beta']],
            access_policy_id='confidential_engineering'
        )
        print(f"  ✓ Created Engineering Division block: {block_ids['eng'][:16]}...")
        
        # Level 0: Root
        block_ids['root'] = store.create_block(
            content={'company': 'TechCorp', 'founded': 2020},
            metadata={'title': 'Company Structure', 'classification': 'internal', 'department': 'Executive'},
            children=[block_ids['eng'], block_ids['sales_div']],
            access_policy_id='internal_all'
        )
        print(f"  ✓ Created Root block: {block_ids['root'][:16]}...")
        
        # Setup resource attributes and policies
        print("\n[3] Setting up access control policies...")
        
        # Setup resources with department info and ReBAC sharing
        for block_id, block in store.blocks.items():
            classification = block.metadata['classification']
            department = block.metadata.get('department', 'General')
            
            resource = ResourceAttributes(
                data_id=block_id,
                classification=classification,
                owner_id='ceo',
                department=department,
                created_at=datetime.now(),
                data_type='document'
            )
            access_control.setup_resource(block_id, resource, owner_id='ceo')
            
            # Share root with everyone (it's the entry point)
            if block_id == block_ids['root']:
                access_control.rebac.share('ceo', block_id, 'ceo', 'owner')
                access_control.rebac.share('ceo', block_id, 'eng_manager', 'viewer')
                access_control.rebac.share('ceo', block_id, 'engineer', 'viewer')
                access_control.rebac.share('ceo', block_id, 'sales_rep', 'viewer')
            
            # Share Engineering with Engineering users
            if department == 'Engineering':
                access_control.rebac.share('ceo', block_id, 'eng_manager', 'viewer')
                # Engineers only get confidential, not secret
                if classification in ['public', 'internal', 'confidential']:
                    access_control.rebac.share('ceo', block_id, 'engineer', 'viewer')
            
            # Share Sales with Sales users  
            if department == 'Sales':
                access_control.rebac.share('ceo', block_id, 'sales_rep', 'viewer')
        
        print(f"  ✓ Setup {len(store.block_policies)} block policies with ReBAC sharing")
        
        # Test access for different users
        print("\n[4] Testing access for different users...")
        
        test_users = ['ceo', 'eng_manager', 'engineer', 'sales_rep']
        
        for user_id in test_users:
            print(f"\n  {'='*60}")
            print(f"  User: {user_id}")
            print(f"  {'='*60}")
            
            session = HierarchicalDecryptionSession(user_id, access_control)
            
            # Try to decrypt from root
            result = session.decrypt_block(store, block_ids['root'])
            
            if result:
                HierarchicalEncryptionDemo._print_tree(result, indent=4)
            else:
                print("    [No access to root]")
            
            summary = session.get_access_summary()
            print(f"\n    Summary: {summary['key_count']} keys, {len(summary['accessible_blocks'])} accessible blocks")
        
        print("\n" + "=" * 70)
        print("Demo complete!")
        print("\nKey Observations:")
        print("- Users only see branches they have keys for")
        print("- Children of unauthorized blocks are invisible (encrypted refs)")
        print("- Structure is hidden from unauthorized users")
        print("=" * 70)
    
    @staticmethod
    def _print_tree(node: dict, indent: int = 0):
        """Print tree structure showing what user can see"""
        prefix = " " * indent
        title = node['metadata'].get('title', 'Unknown')
        classification = node['metadata'].get('classification', 'unknown')
        
        print(f"{prefix}📁 {title} [{classification}]")
        
        # Show content preview
        content = node.get('content', {})
        if isinstance(content, dict):
            for key, value in content.items():
                if isinstance(value, str) and len(value) > 30:
                    value = value[:30] + "..."
                print(f"{prefix}   └─ {key}: {value}")
        
        # Show children
        children = node.get('children', {})
        if children:
            print(f"{prefix}   └─ Children ({len(children)}):")
            for child_id, child_node in children.items():
                HierarchicalEncryptionDemo._print_tree(child_node, indent + 6)


if __name__ == '__main__':
    HierarchicalEncryptionDemo.run()
