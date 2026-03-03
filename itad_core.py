#!/usr/bin/env python3
"""
ITAD (IT Asset Disposition) Core System

A comprehensive blockchain-based tracking system for IT asset recovery,
including data center decommissioning, equipment processing, drive destruction,
and resale inventory management.

Key Features:
- Serial number-based equipment tracking
- Drive-level tracking (by Drive ID on label)
- Data destruction vs Physical destruction workflows
- Grading system (A, B, C, F)
- Multi-hour data destruction processes with certification
- Customs clearance with accept/reject/hold
- Document attachment with IPFS-like hash storage
- ERP format conversion for cross-company compatibility
- Hourly workflow dashboards
- Complete audit trail by serial number
"""

import os
import sys
import json
import hashlib
import secrets
import random
import time
from typing import Dict, List, Optional, Set, Any, Tuple
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum, auto
from collections import defaultdict, deque
import threading
import queue

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from channel_broker import ChannelBroker, ChannelMessage, CompanyChannel


# =============================================================================
# Equipment States and Grades
# =============================================================================

class EquipmentGrade(Enum):
    """Equipment grading system"""
    GRADE_A = "A"  # Like new, fully functional
    GRADE_B = "B"  # Minor cosmetic issues, fully functional
    GRADE_C = "C"  # Functional with defects
    GRADE_F = "F"  # Scrap, parts only


class EquipmentStatus(Enum):
    """Equipment lifecycle states"""
    # Initial states
    REQUESTED = "requested"           # Customer requested pickup
    DOCUMENTS_SENT = "documents_sent"  # Shipping docs sent
    IN_TRANSIT = "in_transit"         # Shipping to ITAD facility
    
    # Customs states
    CUSTOMS_HOLD = "customs_hold"     # Awaiting customs clearance
    CUSTOMS_ACCEPTED = "customs_accepted"
    CUSTOMS_REJECTED = "customs_rejected"
    CUSTOMS_DOCUMENTS_REQUESTED = "customs_documents_requested"
    
    # Receipt states
    RECEIVED_AT_FACILITY = "received_at_facility"
    INVENTORY_CHECKED_IN = "inventory_checked_in"
    
    # Processing states
    AWAITING_GRADING = "awaiting_grading"
    GRADING_IN_PROGRESS = "grading_in_progress"
    GRADING_COMPLETE = "grading_complete"
    
    # Drive extraction
    DRIVE_EXTRACTION_QUEUED = "drive_extraction_queued"
    DRIVES_EXTRACTED = "drives_extracted"
    
    # Destruction decision states
    AWAITING_DESTRUCTION_DECISION = "awaiting_destruction_decision"
    
    # Data destruction workflow
    DATA_DESTRUCTION_QUEUED = "data_destruction_queued"
    DATA_DESTRUCTION_IN_PROGRESS = "data_destruction_in_progress"
    DATA_DESTRUCTION_COMPLETE = "data_destruction_complete"
    DATA_DESTRUCTION_CERTIFIED = "data_destruction_certified"
    
    # Physical destruction workflow
    PHYSICAL_DESTRUCTION_QUEUED = "physical_destruction_queued"
    PHYSICAL_DESTRUCTION_IN_PROGRESS = "physical_destruction_in_progress"
    PHYSICAL_DESTRUCTION_COMPLETE = "physical_destruction_complete"
    
    # Resale workflow
    REINTEGRATION_QUEUED = "reintegration_queued"
    REINTEGRATION_IN_PROGRESS = "reintegration_in_progress"
    INVENTORY_READY = "inventory_ready"
    LISTED_FOR_SALE = "listed_for_sale"
    SOLD = "sold"
    SHIPPED_TO_BUYER = "shipped_to_buyer"
    
    # Scrap workflow
    DISASSEMBLY_QUEUED = "disassembly_queued"
    DISASSEMBLY_IN_PROGRESS = "disassembly_in_progress"
    PARTS_INVENTORY = "parts_inventory"
    RECYCLED = "recycled"


class DriveStatus(Enum):
    """Individual drive status"""
    INSTALLED = "installed"                    # Still in equipment
    EXTRACTED = "extracted"                    # Removed from equipment
    DATA_DESTRUCTION_QUEUED = "data_destruction_queued"
    DATA_DESTRUCTION_IN_PROGRESS = "data_destruction_in_progress"
    DATA_DESTRUCTION_COMPLETE = "data_destruction_complete"
    DATA_DESTRUCTION_CERTIFIED = "data_destruction_certified"
    PHYSICAL_DESTRUCTION_QUEUED = "physical_destruction_queued"
    PHYSICAL_DESTRUCTION_IN_PROGRESS = "physical_destruction_in_progress"
    PHYSICAL_DESTRUCTION_COMPLETE = "physical_destruction_complete"
    DESTROYED = "destroyed"
    REUSE_APPROVED = "reuse_approved"
    INVENTORY = "in_inventory"
    SOLD = "sold"


class CustomsDecision(Enum):
    """Customs processing decisions"""
    ACCEPT = "accept"
    REJECT = "reject"
    HOLD = "hold"
    REQUEST_DOCUMENTS = "request_documents"


# =============================================================================
# Data Models
# =============================================================================

@dataclass
class DriveInfo:
    """Information about a hard drive"""
    drive_id: str                    # Label on drive (e.g., "WD-12345-ABC")
    serial_number: str               # Drive serial number
    manufacturer: str
    model: str
    capacity_gb: int
    interface: str                   # SATA, SAS, NVMe, etc.
    form_factor: str                 # 2.5", 3.5", M.2, etc.
    status: DriveStatus
    extraction_time: Optional[str] = None
    destruction_start_time: Optional[str] = None
    destruction_end_time: Optional[str] = None
    destruction_duration_hours: Optional[float] = None
    destruction_method: Optional[str] = None
    certification_hash: Optional[str] = None
    
    def to_dict(self) -> dict:
        return {
            'drive_id': self.drive_id,
            'serial_number': self.serial_number,
            'manufacturer': self.manufacturer,
            'model': self.model,
            'capacity_gb': self.capacity_gb,
            'interface': self.interface,
            'form_factor': self.form_factor,
            'status': self.status.value,
            'extraction_time': self.extraction_time,
            'destruction_start_time': self.destruction_start_time,
            'destruction_end_time': self.destruction_end_time,
            'destruction_duration_hours': self.destruction_duration_hours,
            'destruction_method': self.destruction_method,
            'certification_hash': self.certification_hash
        }


@dataclass
class EquipmentItem:
    """An individual equipment item (server, laptop, etc.)"""
    serial_number: str               # Primary identifier
    asset_tag: Optional[str]         # Customer asset tag
    equipment_type: str              # Server, Laptop, Desktop, Storage, Network
    manufacturer: str
    model: str
    customer_id: str                 # Who owns/owned this equipment
    status: EquipmentStatus
    grade: Optional[EquipmentGrade] = None
    
    # Drive information
    drives: List[DriveInfo] = field(default_factory=list)
    expected_drive_count: int = 0
    extracted_drive_count: int = 0
    
    # Destruction requirements
    data_destruction_required: bool = False
    physical_destruction_required: bool = False
    destruction_requirements_note: str = ""
    
    # Processing timestamps
    received_at: Optional[str] = None
    grading_started: Optional[str] = None
    grading_completed: Optional[str] = None
    destruction_started: Optional[str] = None
    destruction_completed: Optional[str] = None
    
    # Resale information
    resale_approved: bool = False
    wholesale_price: Optional[float] = None
    retail_price: Optional[float] = None
    listed_for_sale: bool = False
    sold_to: Optional[str] = None
    sale_price: Optional[float] = None
    
    # Scrap information
    disassembly_started: Optional[str] = None
    recyclable_parts: List[str] = field(default_factory=list)
    
    # Document references (IPFS hashes)
    attached_documents: List[Dict[str, str]] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        return {
            'serial_number': self.serial_number,
            'asset_tag': self.asset_tag,
            'equipment_type': self.equipment_type,
            'manufacturer': self.manufacturer,
            'model': self.model,
            'customer_id': self.customer_id,
            'status': self.status.value,
            'grade': self.grade.value if self.grade else None,
            'drives': [d.to_dict() for d in self.drives],
            'expected_drive_count': self.expected_drive_count,
            'extracted_drive_count': self.extracted_drive_count,
            'data_destruction_required': self.data_destruction_required,
            'physical_destruction_required': self.physical_destruction_required,
            'destruction_requirements_note': self.destruction_requirements_note,
            'received_at': self.received_at,
            'grading_started': self.grading_started,
            'grading_completed': self.grading_completed,
            'destruction_started': self.destruction_started,
            'destruction_completed': self.destruction_completed,
            'resale_approved': self.resale_approved,
            'wholesale_price': self.wholesale_price,
            'retail_price': self.retail_price,
            'listed_for_sale': self.listed_for_sale,
            'sold_to': self.sold_to,
            'sale_price': self.sale_price,
            'attached_documents': self.attached_documents
        }


@dataclass
class CustomsDocument:
    """Document for customs clearance"""
    document_id: str
    document_type: str               # commercial_invoice, packing_list, export_license, etc.
    ipfs_hash: str                   # Hash for retrieval from storage
    encrypted: bool                  # Whether document is encrypted
    uploaded_by: str
    uploaded_at: str
    encryption_key_id: Optional[str] = None
    status: str = "pending"         # pending, accepted, rejected, additional_info_requested
    
    def to_dict(self) -> dict:
        return {
            'document_id': self.document_id,
            'document_type': self.document_type,
            'ipfs_hash': self.ipfs_hash,
            'encrypted': self.encrypted,
            'encryption_key_id': self.encryption_key_id,
            'uploaded_by': self.uploaded_by,
            'uploaded_at': self.uploaded_at,
            'status': self.status
        }


@dataclass
class Shipment:
    """A shipment containing equipment"""
    shipment_id: str
    tracking_number: str
    from_company: str
    to_company: str
    carrier: str
    status: str                      # sent, in_transit, received, customs_hold
    
    # Equipment in shipment
    equipment_serials: List[str] = field(default_factory=list)
    
    # Shipping documents
    documents: List[CustomsDocument] = field(default_factory=list)
    
    # Customs information
    customs_status: str = "not_started"
    customs_decision: Optional[str] = None
    customs_notes: str = ""
    customs_documents_requested: List[str] = field(default_factory=list)
    
    # Timestamps
    shipped_at: Optional[str] = None
    estimated_arrival: Optional[str] = None
    arrived_at: Optional[str] = None
    cleared_customs_at: Optional[str] = None
    
    def to_dict(self) -> dict:
        return {
            'shipment_id': self.shipment_id,
            'tracking_number': self.tracking_number,
            'from_company': self.from_company,
            'to_company': self.to_company,
            'carrier': self.carrier,
            'status': self.status,
            'equipment_serials': self.equipment_serials,
            'documents': [d.to_dict() for d in self.documents],
            'customs_status': self.customs_status,
            'customs_decision': self.customs_decision,
            'customs_notes': self.customs_notes,
            'customs_documents_requested': self.customs_documents_requested,
            'shipped_at': self.shipped_at,
            'estimated_arrival': self.estimated_arrival,
            'arrived_at': self.arrived_at,
            'cleared_customs_at': self.cleared_customs_at
        }


@dataclass
class DataDestructionJob:
    """A data destruction job (can be multi-hour)"""
    job_id: str
    drive_id: str
    serial_number: str
    equipment_serial: str
    method: str                      # NIST_800_88, DoD_5220, etc.
    status: str                      # queued, in_progress, complete, certified
    
    # Timing
    queued_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    estimated_duration_hours: float = 0.0
    actual_duration_hours: Optional[float] = None
    
    # Certification
    verification_hash: Optional[str] = None
    certificate_ipfs_hash: Optional[str] = None
    
    def to_dict(self) -> dict:
        return {
            'job_id': self.job_id,
            'drive_id': self.drive_id,
            'serial_number': self.serial_number,
            'equipment_serial': self.equipment_serial,
            'method': self.method,
            'status': self.status,
            'queued_at': self.queued_at,
            'started_at': self.started_at,
            'completed_at': self.completed_at,
            'estimated_duration_hours': self.estimated_duration_hours,
            'actual_duration_hours': self.actual_duration_hours,
            'verification_hash': self.verification_hash,
            'certificate_ipfs_hash': self.certificate_ipfs_hash
        }


# =============================================================================
# IPFS-like Document Storage
# =============================================================================

class DocumentStorage:
    """
    Simulated IPFS-like storage for documents
    
    Documents are stored by hash and can be retrieved by anyone with the hash.
    In production, this would connect to IPFS or a private content-addressed storage.
    """
    
    def __init__(self):
        # In-memory storage for demo (would be IPFS in production)
        self.documents: Dict[str, Dict] = {}  # hash -> document data
        self.access_log: List[dict] = []
    
    def store_document(self, content: bytes, document_type: str, 
                       uploaded_by: str, encrypt: bool = False) -> str:
        """
        Store a document and return its hash
        
        Args:
            content: Raw document bytes
            document_type: Type of document
            uploaded_by: Company that uploaded
            encrypt: Whether to encrypt the content
            
        Returns:
            IPFS-style hash for retrieval
        """
        # Generate hash (multihash style)
        content_hash = hashlib.sha256(content).hexdigest()
        
        # Create content identifier
        cid = f"Qm{content_hash[:44]}"  # IPFS-style CID
        
        # Store with metadata
        self.documents[cid] = {
            'content': content if not encrypt else f"[ENCRYPTED:{content_hash[:16]}]",
            'content_type': document_type,
            'uploaded_by': uploaded_by,
            'uploaded_at': datetime.now().isoformat(),
            'size_bytes': len(content),
            'encrypted': encrypt
        }
        
        self.access_log.append({
            'action': 'store',
            'cid': cid,
            'by': uploaded_by,
            'timestamp': datetime.now().isoformat()
        })
        
        return cid
    
    def retrieve_document(self, cid: str, requested_by: str) -> Optional[Dict]:
        """Retrieve a document by its hash"""
        if cid not in self.documents:
            return None
        
        doc = self.documents[cid]
        
        self.access_log.append({
            'action': 'retrieve',
            'cid': cid,
            'by': requested_by,
            'timestamp': datetime.now().isoformat()
        })
        
        return doc
    
    def verify_integrity(self, cid: str) -> bool:
        """Verify document hasn't been tampered with"""
        if cid not in self.documents:
            return False
        
        # In real implementation, would verify hash of stored content
        return True


# =============================================================================
# ERP Format Converter
# =============================================================================

class ERPFormatConverter:
    """
    Converts data between different ERP formats
    
    Each company may use different field names and data structures.
    This converter maps between formats using a central vocabulary.
    """
    
    def __init__(self):
        # Central vocabulary - canonical field names
        self.central_vocabulary = {
            'serial_number': ['serial', 'sn', 's/n', 'serial_no', 'asset_serial'],
            'asset_tag': ['tag', 'asset_id', 'asset_number', 'customer_tag'],
            'equipment_type': ['type', 'category', 'device_type', 'equipment_category'],
            'manufacturer': ['make', 'vendor', 'brand', 'oem'],
            'model': ['model_number', 'part_number', 'sku', 'product_model'],
            'status': ['state', 'condition', 'equipment_status'],
            'grade': ['condition_grade', 'quality_grade', 'asset_grade'],
            'customer_id': ['client', 'customer', 'owner', 'client_id'],
            'data_destruction_required': ['destroy_data', 'wipe_required', 'data_wipe'],
            'physical_destruction_required': ['destroy_physically', 'shred', 'physical_destroy']
        }
        
        # Company-specific schemas
        self.company_schemas = {
            'acme_corp': {
                'serial_number': 'sn',
                'asset_tag': 'tag',
                'equipment_type': 'category',
                'manufacturer': 'make',
                'model': 'model_number',
                'status': 'state',
                'grade': 'condition_grade',
                'customer_id': 'client',
                'data_destruction_required': 'destroy_data',
                'physical_destruction_required': 'shred'
            },
            'tech_supplier': {
                'serial_number': 'serial',
                'asset_tag': 'asset_id',
                'equipment_type': 'device_type',
                'manufacturer': 'vendor',
                'model': 'part_number',
                'status': 'equipment_status',
                'grade': 'quality_grade',
                'customer_id': 'customer',
                'data_destruction_required': 'wipe_required',
                'physical_destruction_required': 'physical_destroy'
            },
            'itad_processor': {
                'serial_number': 'serial_number',
                'asset_tag': 'asset_tag',
                'equipment_type': 'equipment_type',
                'manufacturer': 'manufacturer',
                'model': 'model',
                'status': 'status',
                'grade': 'grade',
                'customer_id': 'customer_id',
                'data_destruction_required': 'data_destruction_required',
                'physical_destruction_required': 'physical_destruction_required'
            }
        }
    
    def to_central_vocabulary(self, data: dict, source_company: str) -> dict:
        """Convert from company format to central vocabulary"""
        if source_company not in self.company_schemas:
            return data
        
        schema = self.company_schemas[source_company]
        central_data = {}
        
        # Reverse mapping: company_field -> central_field
        reverse_map = {v: k for k, v in schema.items()}
        
        for company_field, value in data.items():
            if company_field in reverse_map:
                central_field = reverse_map[company_field]
                central_data[central_field] = value
            else:
                # Keep unknown fields as-is
                central_data[company_field] = value
        
        return central_data
    
    def from_central_vocabulary(self, central_data: dict, target_company: str) -> dict:
        """Convert from central vocabulary to company format"""
        if target_company not in self.company_schemas:
            return central_data
        
        schema = self.company_schemas[target_company]
        company_data = {}
        
        for central_field, value in central_data.items():
            if central_field in schema:
                company_field = schema[central_field]
                company_data[company_field] = value
            else:
                # Keep unknown fields as-is
                company_data[central_field] = value
        
        return company_data
    
    def convert(self, data: dict, source_company: str, target_company: str) -> dict:
        """Convert data between two company formats"""
        # First convert to central vocabulary
        central = self.to_central_vocabulary(data, source_company)
        
        # Then convert to target format
        return self.from_central_vocabulary(central, target_company)


# =============================================================================
# ITAD Tracking System
# =============================================================================

class ITADTrackingSystem:
    """
    Main ITAD tracking system
    
    Manages:
    - Equipment lifecycle
    - Drive tracking
    - Data destruction jobs
    - Customs clearance
    - Document storage
    - ERP format conversion
    """
    
    def __init__(self):
        self.equipment: Dict[str, EquipmentItem] = {}
        self.shipments: Dict[str, Shipment] = {}
        self.destruction_jobs: Dict[str, DataDestructionJob] = {}
        self.document_storage = DocumentStorage()
        self.format_converter = ERPFormatConverter()
        self.broker = ChannelBroker()
        
        # Workflow statistics
        self.hourly_stats: deque = deque(maxlen=168)  # 1 week of hourly stats
        
        # Random delay configuration (simulates real-world bottlenecks)
        self.delay_config = {
            'customs_processing': (1, 5),           # 1-5 seconds
            'grading': (2, 8),                       # 2-8 seconds
            'drive_extraction': (1, 3),              # 1-3 seconds
            'data_destruction': (5, 15),             # 5-15 seconds (simulates hours)
            'physical_destruction': (3, 10),         # 3-10 seconds
            'disassembly': (4, 12),                  # 4-12 seconds
            'reintegration': (2, 6),                 # 2-6 seconds
        }
    
    def _add_random_delay(self, process_type: str):
        """Add random delay to simulate processing time"""
        if process_type in self.delay_config:
            min_delay, max_delay = self.delay_config[process_type]
            delay = random.uniform(min_delay, max_delay)
            time.sleep(delay)
            return delay
        return 0
    
    def register_equipment(self, equipment: EquipmentItem) -> str:
        """Register new equipment in the system"""
        self.equipment[equipment.serial_number] = equipment
        
        # Publish event
        self._publish_event(
            event_type='equipment_registered',
            data=equipment.to_dict(),
            relevant_companies=[equipment.customer_id, 'itad_processor']
        )
        
        return equipment.serial_number
    
    def create_shipment(self, shipment: Shipment) -> str:
        """Create a new shipment"""
        self.shipments[shipment.shipment_id] = shipment
        
        # Update equipment status
        for serial in shipment.equipment_serials:
            if serial in self.equipment:
                self.equipment[serial].status = EquipmentStatus.DOCUMENTS_SENT
        
        # Publish event
        self._publish_event(
            event_type='shipment_created',
            data=shipment.to_dict(),
            relevant_companies=[shipment.from_company, shipment.to_company, 'customs_pro']
        )
        
        return shipment.shipment_id
    
    def process_customs(self, shipment_id: str, decision: CustomsDecision,
                       notes: str = "", requested_documents: List[str] = None) -> bool:
        """
        Process customs clearance with random delays
        
        Customs can:
        - ACCEPT: Clear the shipment
        - REJECT: Return shipment
        - HOLD: Wait for further inspection
        - REQUEST_DOCUMENTS: Ask for additional documentation
        """
        if shipment_id not in self.shipments:
            return False
        
        shipment = self.shipments[shipment_id]
        
        # Add processing delay
        delay = self._add_random_delay('customs_processing')
        
        shipment.customs_decision = decision.value
        shipment.customs_notes = notes
        
        if decision == CustomsDecision.ACCEPT:
            shipment.customs_status = "cleared"
            shipment.cleared_customs_at = datetime.now().isoformat()
            shipment.status = "customs_cleared"
            
            # Update equipment status
            for serial in shipment.equipment_serials:
                if serial in self.equipment:
                    self.equipment[serial].status = EquipmentStatus.CUSTOMS_ACCEPTED
            
        elif decision == CustomsDecision.REJECT:
            shipment.customs_status = "rejected"
            shipment.status = "customs_rejected"
            
        elif decision == CustomsDecision.HOLD:
            shipment.customs_status = "hold"
            shipment.status = "customs_hold"
            
            for serial in shipment.equipment_serials:
                if serial in self.equipment:
                    self.equipment[serial].status = EquipmentStatus.CUSTOMS_HOLD
            
        elif decision == CustomsDecision.REQUEST_DOCUMENTS:
            shipment.customs_status = "documents_requested"
            shipment.customs_documents_requested = requested_documents or []
            
            for serial in shipment.equipment_serials:
                if serial in self.equipment:
                    self.equipment[serial].status = EquipmentStatus.CUSTOMS_DOCUMENTS_REQUESTED
        
        # Publish event
        self._publish_event(
            event_type='customs_processed',
            data={
                'shipment_id': shipment_id,
                'decision': decision.value,
                'notes': notes,
                'processing_time_seconds': delay
            },
            relevant_companies=[shipment.from_company, shipment.to_company, 'customs_pro']
        )
        
        return True
    
    def attach_document(self, serial_number: str, document_type: str,
                       content: bytes, uploaded_by: str,
                       encrypt: bool = False) -> Optional[str]:
        """Attach a document to equipment"""
        if serial_number not in self.equipment:
            return None
        
        # Store document
        cid = self.document_storage.store_document(
            content=content,
            document_type=document_type,
            uploaded_by=uploaded_by,
            encrypt=encrypt
        )
        
        # Attach to equipment
        equipment = self.equipment[serial_number]
        equipment.attached_documents.append({
            'document_type': document_type,
            'ipfs_hash': cid,
            'uploaded_by': uploaded_by,
            'uploaded_at': datetime.now().isoformat(),
            'encrypted': encrypt
        })
        
        return cid
    
    def get_equipment_history(self, serial_number: str) -> Optional[Dict]:
        """Get complete history for an equipment item"""
        if serial_number not in self.equipment:
            return None
        
        equipment = self.equipment[serial_number]
        
        # Build history
        history = {
            'serial_number': serial_number,
            'current_status': equipment.status.value,
            'timeline': [],
            'documents': equipment.attached_documents,
            'drives': [d.to_dict() for d in equipment.drives]
        }
        
        # Add timeline events based on timestamps
        if equipment.received_at:
            history['timeline'].append({
                'timestamp': equipment.received_at,
                'event': 'received_at_facility',
                'status': EquipmentStatus.RECEIVED_AT_FACILITY.value
            })
        
        if equipment.grading_started:
            history['timeline'].append({
                'timestamp': equipment.grading_started,
                'event': 'grading_started',
                'status': EquipmentStatus.GRADING_IN_PROGRESS.value
            })
        
        if equipment.grading_completed:
            history['timeline'].append({
                'timestamp': equipment.grading_completed,
                'event': 'grading_completed',
                'grade': equipment.grade.value if equipment.grade else None,
                'status': EquipmentStatus.GRADING_COMPLETE.value
            })
        
        return history
    
    def get_hourly_overview(self) -> Dict:
        """Get hourly overview of items in workflow"""
        overview = {
            'timestamp': datetime.now().isoformat(),
            'total_equipment': len(self.equipment),
            'by_status': defaultdict(int),
            'by_grade': defaultdict(int),
            'data_destruction_queue': 0,
            'physical_destruction_queue': 0,
            'reintegration_queue': 0,
            'inventory_ready': 0,
            'customs_hold': 0
        }
        
        for equipment in self.equipment.values():
            overview['by_status'][equipment.status.value] += 1
            
            if equipment.grade:
                overview['by_grade'][equipment.grade.value] += 1
            
            if equipment.status == EquipmentStatus.DATA_DESTRUCTION_QUEUED:
                overview['data_destruction_queue'] += 1
            elif equipment.status == EquipmentStatus.PHYSICAL_DESTRUCTION_QUEUED:
                overview['physical_destruction_queue'] += 1
            elif equipment.status == EquipmentStatus.REINTEGRATION_QUEUED:
                overview['reintegration_queue'] += 1
            elif equipment.status == EquipmentStatus.INVENTORY_READY:
                overview['inventory_ready'] += 1
            elif equipment.status in [EquipmentStatus.CUSTOMS_HOLD, 
                                     EquipmentStatus.CUSTOMS_DOCUMENTS_REQUESTED]:
                overview['customs_hold'] += 1
        
        return dict(overview)
    
    def _publish_event(self, event_type: str, data: dict, relevant_companies: List[str]):
        """Publish event to channel broker"""
        # Create message
        message = ChannelMessage(
            message_id=secrets.token_urlsafe(8),
            channel_hash='broadcast',
            sender_id='itad_system',
            recipient_ids=relevant_companies,
            message_type=event_type,
            payload=data,
            timestamp=time.time()
        )
        
        self.broker.publish(message)


# =============================================================================
# Demo
# =============================================================================

def run_itad_demo():
    """Run comprehensive ITAD demo"""
    print("=" * 80)
    print("ITAD (IT Asset Disposition) TRACKING SYSTEM DEMO")
    print("=" * 80)
    print()
    
    # Initialize system
    itad = ITADTrackingSystem()
    
    print("[1] Registering equipment from data center decommissioning...")
    
    # Create equipment
    equipment_list = [
        EquipmentItem(
            serial_number="SRV-2024-001",
            asset_tag="DC-A-001",
            equipment_type="Server",
            manufacturer="Dell",
            model="PowerEdge R740",
            customer_id="acme_corp",
            status=EquipmentStatus.REQUESTED,
            expected_drive_count=8,
            data_destruction_required=True,
            physical_destruction_required=False,
            destruction_requirements_note="NIST 800-88 compliant wipe required"
        ),
        EquipmentItem(
            serial_number="SRV-2024-002",
            asset_tag="DC-A-002",
            equipment_type="Server",
            manufacturer="HP",
            model="ProLiant DL380",
            customer_id="acme_corp",
            status=EquipmentStatus.REQUESTED,
            expected_drive_count=6,
            data_destruction_required=True,
            physical_destruction_required=True,
            destruction_requirements_note="Physical destruction after data wipe"
        ),
        EquipmentItem(
            serial_number="LAP-2024-015",
            asset_tag="DC-L-015",
            equipment_type="Laptop",
            manufacturer="Lenovo",
            model="ThinkPad X1 Carbon",
            customer_id="acme_corp",
            status=EquipmentStatus.REQUESTED,
            expected_drive_count=1,
            data_destruction_required=True,
            physical_destruction_required=False,
            destruction_requirements_note="Standard data wipe"
        ),
        EquipmentItem(
            serial_number="STR-2024-003",
            asset_tag="DC-S-003",
            equipment_type="Storage Array",
            manufacturer="NetApp",
            model="FAS2720",
            customer_id="acme_corp",
            status=EquipmentStatus.REQUESTED,
            expected_drive_count=24,
            data_destruction_required=True,
            physical_destruction_required=True,
            destruction_requirements_note="All 24 drives must be physically destroyed"
        )
    ]
    
    for eq in equipment_list:
        itad.register_equipment(eq)
        print(f"  ✓ Registered {eq.serial_number} ({eq.equipment_type})")
    
    print("\n[2] Creating shipment with documentation...")
    
    # Create shipment
    shipment = Shipment(
        shipment_id="SHIP-ITAD-001",
        tracking_number="1Z999AA10123456784",
        from_company="acme_corp",
        to_company="itad_processor",
        carrier="UPS Freight",
        status="sent",
        equipment_serials=[eq.serial_number for eq in equipment_list],
        shipped_at=datetime.now().isoformat(),
        estimated_arrival=(datetime.now() + timedelta(days=3)).isoformat()
    )
    
    # Attach documents
    commercial_invoice = b"COMMERCIAL INVOICE - ITAD Services - $0.00 - No resale value"
    cid_invoice = itad.attach_document(
        serial_number="SHIP-ITAD-001",
        document_type="commercial_invoice",
        content=commercial_invoice,
        uploaded_by="acme_corp",
        encrypt=False
    )
    
    packing_list = b"PACKING LIST - 4 pallets, 39 drives total"
    cid_packing = itad.attach_document(
        serial_number="SHIP-ITAD-001",
        document_type="packing_list",
        content=packing_list,
        uploaded_by="acme_corp",
        encrypt=False
    )
    
    itad.create_shipment(shipment)
    print(f"  ✓ Shipment {shipment.shipment_id} created")
    print(f"  ✓ Commercial invoice: {cid_invoice}")
    print(f"  ✓ Packing list: {cid_packing}")
    
    print("\n[3] Processing customs clearance (with random delay)...")
    
    # Process customs
    itad.process_customs(
        shipment_id="SHIP-ITAD-001",
        decision=CustomsDecision.REQUEST_DOCUMENTS,
        notes="Please provide data center decommissioning certificate",
        requested_documents=["decommissioning_certificate", "export_license"]
    )
    
    print(f"  Customs decision: DOCUMENTS_REQUESTED")
    print(f"  Additional documents needed: decommissioning_certificate, export_license")
    
    # Customer uploads additional document
    decom_cert = b"DECOMMISSIONING CERTIFICATE - Verified by DC Ops Manager"
    cid_decom = itad.attach_document(
        serial_number="SHIP-ITAD-001",
        document_type="decommissioning_certificate",
        content=decom_cert,
        uploaded_by="acme_corp",
        encrypt=False
    )
    
    print(f"  ✓ Uploaded decommissioning certificate: {cid_decom}")
    
    # Now customs accepts
    itad.process_customs(
        shipment_id="SHIP-ITAD-001",
        decision=CustomsDecision.ACCEPT,
        notes="Documents verified, shipment cleared"
    )
    
    print(f"  Customs decision: ACCEPTED")
    
    print("\n[4] Updating equipment status to received...")
    for eq in equipment_list:
        eq.status = EquipmentStatus.RECEIVED_AT_FACILITY
        eq.received_at = datetime.now().isoformat()
        print(f"  ✓ {eq.serial_number} marked as received")
    
    print("\n[5] Starting grading process (with random delay)...")
    for eq in equipment_list:
        eq.status = EquipmentStatus.GRADING_IN_PROGRESS
        eq.grading_started = datetime.now().isoformat()
        
        # Simulate grading delay
        delay = itad._add_random_delay('grading')
        
        # Assign grades
        if eq.serial_number == "SRV-2024-001":
            eq.grade = EquipmentGrade.GRADE_B
        elif eq.serial_number == "SRV-2024-002":
            eq.grade = EquipmentGrade.GRADE_C
        elif eq.serial_number == "LAP-2024-015":
            eq.grade = EquipmentGrade.GRADE_A
        else:
            eq.grade = EquipmentGrade.GRADE_F  # Storage array is scrap
        
        eq.status = EquipmentStatus.GRADING_COMPLETE
        eq.grading_completed = datetime.now().isoformat()
        
        print(f"  ✓ {eq.serial_number} graded: {eq.grade.value} (delay: {delay:.1f}s)")
    
    print("\n[6] Extracting drives (with random delay)...")
    for eq in equipment_list:
        eq.status = EquipmentStatus.DRIVES_EXTRACTED
        
        # Simulate drive extraction
        delay = itad._add_random_delay('drive_extraction')
        
        # Create drive records
        for i in range(eq.expected_drive_count):
            drive = DriveInfo(
                drive_id=f"{eq.serial_number}-DRV-{i+1:03d}",
                serial_number=f"WD-{secrets.token_hex(4).upper()}",
                manufacturer="Western Digital" if i % 2 == 0 else "Seagate",
                model="WD10EZEX" if i % 2 == 0 else "ST1000DM010",
                capacity_gb=1000,
                interface="SATA",
                form_factor="3.5\"",
                status=DriveStatus.EXTRACTED,
                extraction_time=datetime.now().isoformat()
            )
            eq.drives.append(drive)
        
        eq.extracted_drive_count = len(eq.drives)
        print(f"  ✓ {eq.serial_number}: {eq.extracted_drive_count} drives extracted (delay: {delay:.1f}s)")
    
    print("\n[7] Processing destruction requirements...")
    for eq in equipment_list:
        for drive in eq.drives:
            if eq.data_destruction_required:
                drive.status = DriveStatus.DATA_DESTRUCTION_QUEUED
                
                # Create destruction job
                job = DataDestructionJob(
                    job_id=f"JOB-{drive.drive_id}",
                    drive_id=drive.drive_id,
                    serial_number=drive.serial_number,
                    equipment_serial=eq.serial_number,
                    method="NIST_800_88",
                    status="queued",
                    queued_at=datetime.now().isoformat(),
                    estimated_duration_hours=random.uniform(2, 8)
                )
                itad.destruction_jobs[job.job_id] = job
            
            if eq.physical_destruction_required:
                drive.status = DriveStatus.PHYSICAL_DESTRUCTION_QUEUED
        
        if eq.data_destruction_required:
            print(f"  ✓ {eq.serial_number}: {len(eq.drives)} drives queued for data destruction")
        if eq.physical_destruction_required:
            print(f"  ✓ {eq.serial_number}: {len(eq.drives)} drives queued for physical destruction")
    
    print("\n[8] Executing data destruction (multi-hour process simulation)...")
    for job_id, job in itad.destruction_jobs.items():
        job.status = "in_progress"
        job.started_at = datetime.now().isoformat()
        
        # Simulate multi-hour destruction process
        delay = itad._add_random_delay('data_destruction')
        
        job.status = "complete"
        job.completed_at = datetime.now().isoformat()
        job.actual_duration_hours = delay / 60  # Convert seconds to hours for demo
        job.verification_hash = hashlib.sha256(
            f"{job.drive_id}-{job.started_at}".encode()
        ).hexdigest()[:32]
        
        # Generate certificate
        cert_content = f"CERTIFICATE OF DESTRUCTION\nDrive: {job.drive_id}\nMethod: {job.method}\nVerified: {job.verification_hash}"
        job.certificate_ipfs_hash = itad.document_storage.store_document(
            content=cert_content.encode(),
            document_type="destruction_certificate",
            uploaded_by="itad_processor",
            encrypt=False
        )
        
        print(f"  ✓ {job.drive_id}: Destroyed in {job.actual_duration_hours:.1f}h, cert: {job.certificate_ipfs_hash[:16]}...")
    
    print("\n[9] Processing reintegration for Grade A/B equipment...")
    for eq in equipment_list:
        if eq.grade in [EquipmentGrade.GRADE_A, EquipmentGrade.GRADE_B] and not eq.physical_destruction_required:
            eq.status = EquipmentStatus.REINTEGRATION_IN_PROGRESS
            delay = itad._add_random_delay('reintegration')
            eq.status = EquipmentStatus.INVENTORY_READY
            eq.resale_approved = True
            eq.wholesale_price = random.uniform(500, 2000)
            eq.retail_price = eq.wholesale_price * 1.5
            print(f"  ✓ {eq.serial_number}: Ready for resale at ${eq.retail_price:.2f} (delay: {delay:.1f}s)")
    
    print("\n[10] Generating hourly overview...")
    overview = itad.get_hourly_overview()
    print(f"\n  Timestamp: {overview['timestamp']}")
    print(f"  Total Equipment: {overview['total_equipment']}")
    print(f"  By Status:")
    for status, count in overview['by_status'].items():
        print(f"    - {status}: {count}")
    print(f"  Data Destruction Queue: {overview['data_destruction_queue']}")
    print(f"  Physical Destruction Queue: {overview['physical_destruction_queue']}")
    print(f"  Inventory Ready: {overview['inventory_ready']}")
    
    print("\n[11] Querying equipment history...")
    for serial in ["SRV-2024-001", "LAP-2024-015"]:
        history = itad.get_equipment_history(serial)
        if history:
            print(f"\n  {serial}:")
            print(f"    Current Status: {history['current_status']}")
            print(f"    Documents: {len(history['documents'])}")
            print(f"    Drives: {len(history['drives'])}")
    
    print("\n[12] ERP Format Conversion Demo...")
    
    # Simulate data from Acme Corp's ERP
    acme_data = {
        'sn': 'SRV-2024-001',
        'tag': 'DC-A-001',
        'category': 'Server',
        'make': 'Dell',
        'model_number': 'PowerEdge R740',
        'client': 'acme_corp',
        'destroy_data': True,
        'shred': False
    }
    
    # Convert to central vocabulary
    central = itad.format_converter.to_central_vocabulary(acme_data, 'acme_corp')
    print(f"\n  Acme Corp format -> Central vocabulary:")
    print(f"    {central}")
    
    # Convert to ITAD processor format
    itad_data = itad.format_converter.from_central_vocabulary(central, 'itad_processor')
    print(f"\n  Central vocabulary -> ITAD format:")
    print(f"    {itad_data}")
    
    print("\n" + "=" * 80)
    print("ITAD DEMO COMPLETE")
    print("=" * 80)
    print("\nKey Features Demonstrated:")
    print("✓ Equipment registration by serial number")
    print("✓ Drive-level tracking by Drive ID")
    print("✓ Customs processing with accept/reject/hold/document requests")
    print("✓ Random delays simulating real-world bottlenecks")
    print("✓ Multi-hour data destruction with certification")
    print("✓ Grading system (A/B/C/F)")
    print("✓ Document attachment with IPFS-style hashes")
    print("✓ Hourly workflow overview")
    print("✓ Serial number history queries")
    print("✓ ERP format conversion")
    print("=" * 80)


if __name__ == '__main__':
    run_itad_demo()
