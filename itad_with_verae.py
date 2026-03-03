#!/usr/bin/env python3
"""
ITAD System with Verae Timestamping Integration

This module extends the core ITAD system with comprehensive Verae
timestamping for all events. Every state change, document upload,
customs decision, drive extraction, and destruction event is
timestamped by Verae and logged to timestamp_journal.log.
"""

import os
import sys
import time
import hashlib
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from itad_core import (
    ITADTrackingSystem, EquipmentItem, EquipmentStatus, EquipmentGrade,
    DriveInfo, DriveStatus, Shipment, CustomsDecision, CustomsDocument,
    DataDestructionJob
)
from verae_timestamp_service import VeraeTimestampService, TimestampReceipt


class ITADWithVerae(ITADTrackingSystem):
    """
    ITAD Tracking System with Verae Timestamping
    
    Every significant event in the equipment lifecycle is timestamped
    by Verae for formal 3rd party verification.
    """
    
    def __init__(self):
        super().__init__()
        
        # Initialize Verae timestamping service
        self.verae = VeraeTimestampService(
            client_id="vera_itad_system",
            mqtt_broker="mqtt.verae.com",
            mqtt_port=8883,
            journal_file="timestamp_journal_itad.log"
        )
        
        print("[ITAD+Verae] System initialized with Verae timestamping")
    
    # ==================================================================
    # Timestamp-Enhanced Equipment Operations
    # ==================================================================
    
    def register_equipment(self, equipment: EquipmentItem) -> str:
        """Register equipment with Verae timestamp"""
        # Call parent method
        serial = super().register_equipment(equipment)
        
        # Timestamp the registration event
        self.verae.request_timestamp(
            event_type="equipment_registered",
            event_data={
                'serial_number': equipment.serial_number,
                'asset_tag': equipment.asset_tag,
                'equipment_type': equipment.equipment_type,
                'manufacturer': equipment.manufacturer,
                'model': equipment.model,
                'customer_id': equipment.customer_id,
                'expected_drive_count': equipment.expected_drive_count,
                'data_destruction_required': equipment.data_destruction_required,
                'physical_destruction_required': equipment.physical_destruction_required
            },
            source_system="itad_core",
            source_company=equipment.customer_id
        )
        
        return serial
    
    def create_shipment(self, shipment: Shipment) -> str:
        """Create shipment with Verae timestamp"""
        # Call parent method
        shipment_id = super().create_shipment(shipment)
        
        # Timestamp the shipment creation
        self.verae.request_timestamp(
            event_type="shipment_created",
            event_data={
                'shipment_id': shipment.shipment_id,
                'tracking_number': shipment.tracking_number,
                'from_company': shipment.from_company,
                'to_company': shipment.to_company,
                'carrier': shipment.carrier,
                'equipment_count': len(shipment.equipment_serials),
                'equipment_serials': shipment.equipment_serials,
                'shipped_at': shipment.shipped_at,
                'estimated_arrival': shipment.estimated_arrival
            },
            source_system="itad_core",
            source_company=shipment.from_company
        )
        
        return shipment_id
    
    def process_customs(self, shipment_id: str, decision: CustomsDecision,
                       notes: str = "", requested_documents: list = None) -> bool:
        """Process customs with Verae timestamp"""
        # Call parent method
        result = super().process_customs(shipment_id, decision, notes, requested_documents)
        
        if result and shipment_id in self.shipments:
            shipment = self.shipments[shipment_id]
            
            # Timestamp the customs decision
            self.verae.request_timestamp(
                event_type=f"customs_{decision.value}",
                event_data={
                    'shipment_id': shipment_id,
                    'decision': decision.value,
                    'notes': notes,
                    'requested_documents': requested_documents or [],
                    'processing_time_seconds': shipment.cleared_customs_at,
                    'equipment_count': len(shipment.equipment_serials),
                    'affected_equipment': shipment.equipment_serials
                },
                source_system="itad_core",
                source_company="customs_pro"
            )
            
            # Also timestamp each equipment's status change
            for serial in shipment.equipment_serials:
                if serial in self.equipment:
                    eq = self.equipment[serial]
                    self.verae.request_timestamp(
                        event_type="equipment_status_changed",
                        event_data={
                            'serial_number': serial,
                            'from_status': 'in_transit',
                            'to_status': eq.status.value,
                            'trigger': f'customs_{decision.value}',
                            'shipment_id': shipment_id
                        },
                        source_system="itad_core",
                        source_company="customs_pro"
                    )
        
        return result
    
    def attach_document(self, serial_number: str, document_type: str,
                       content: bytes, uploaded_by: str,
                       encrypt: bool = False) -> str:
        """Attach document with Verae timestamp"""
        # Call parent method
        cid = super().attach_document(serial_number, document_type, content, uploaded_by, encrypt)
        
        if cid:
            # Timestamp the document upload
            self.verae.request_timestamp(
                event_type="document_attached",
                event_data={
                    'serial_number': serial_number,
                    'document_type': document_type,
                    'ipfs_hash': cid,
                    'uploaded_by': uploaded_by,
                    'encrypted': encrypt,
                    'size_bytes': len(content)
                },
                source_system="itad_core",
                source_company=uploaded_by
            )
        
        return cid
    
    def grade_equipment(self, serial_number: str, grade: EquipmentGrade,
                       graded_by: str = "itad_processor") -> bool:
        """
        Grade equipment with Verae timestamp
        
        This is a new method that timestamps the grading event.
        """
        if serial_number not in self.equipment:
            return False
        
        equipment = self.equipment[serial_number]
        old_grade = equipment.grade.value if equipment.grade else None
        
        # Update grade
        equipment.grade = grade
        equipment.status = EquipmentStatus.GRADING_COMPLETE
        equipment.grading_completed = datetime.now().isoformat()
        
        # Timestamp the grading
        self.verae.request_timestamp(
            event_type="equipment_graded",
            event_data={
                'serial_number': serial_number,
                'old_grade': old_grade,
                'new_grade': grade.value,
                'equipment_type': equipment.equipment_type,
                'manufacturer': equipment.manufacturer,
                'model': equipment.model,
                'implied_disposition': self._get_disposition_for_grade(grade)
            },
            source_system="itad_core",
            source_company=graded_by
        )
        
        return True
    
    def _get_disposition_for_grade(self, grade: EquipmentGrade) -> str:
        """Get implied disposition based on grade"""
        if grade == EquipmentGrade.GRADE_A:
            return "retail_resale"
        elif grade == EquipmentGrade.GRADE_B:
            return "wholesale_resale"
        elif grade == EquipmentGrade.GRADE_C:
            return "discount_or_parts"
        else:  # GRADE_F
            return "scrap_disassembly"
    
    def extract_drive(self, serial_number: str, drive: DriveInfo,
                     extracted_by: str = "itad_processor") -> bool:
        """
        Record drive extraction with Verae timestamp
        """
        if serial_number not in self.equipment:
            return False
        
        equipment = self.equipment[serial_number]
        
        # Set extraction time
        drive.extraction_time = datetime.now().isoformat()
        drive.status = DriveStatus.EXTRACTED
        
        # Add to equipment
        equipment.drives.append(drive)
        equipment.extracted_drive_count = len(equipment.drives)
        
        # Timestamp the extraction
        self.verae.request_timestamp(
            event_type="drive_extracted",
            event_data={
                'equipment_serial': serial_number,
                'drive_id': drive.drive_id,
                'drive_serial': drive.serial_number,
                'manufacturer': drive.manufacturer,
                'model': drive.model,
                'capacity_gb': drive.capacity_gb,
                'interface': drive.interface,
                'form_factor': drive.form_factor,
                'extraction_sequence': equipment.extracted_drive_count,
                'total_expected': equipment.expected_drive_count
            },
            source_system="itad_core",
            source_company=extracted_by
        )
        
        return True
    
    def start_data_destruction(self, drive_id: str, method: str = "NIST_800_88",
                              started_by: str = "itad_processor") -> bool:
        """
        Start data destruction with Verae timestamp
        """
        # Find the drive
        drive = None
        equipment_serial = None
        
        for serial, eq in self.equipment.items():
            for d in eq.drives:
                if d.drive_id == drive_id:
                    drive = d
                    equipment_serial = serial
                    break
            if drive:
                break
        
        if not drive:
            return False
        
        # Update drive status
        drive.status = DriveStatus.DATA_DESTRUCTION_IN_PROGRESS
        drive.destruction_start_time = datetime.now().isoformat()
        drive.destruction_method = method
        
        # Create destruction job
        job = DataDestructionJob(
            job_id=f"JOB-{drive_id}",
            drive_id=drive_id,
            serial_number=drive.serial_number,
            equipment_serial=equipment_serial,
            method=method,
            status="in_progress",
            queued_at=datetime.now().isoformat(),
            started_at=datetime.now().isoformat(),
            estimated_duration_hours=self._estimate_destruction_time(drive.capacity_gb, method)
        )
        
        self.destruction_jobs[job.job_id] = job
        
        # Timestamp the start
        self.verae.request_timestamp(
            event_type="data_destruction_started",
            event_data={
                'job_id': job.job_id,
                'drive_id': drive_id,
                'drive_serial': drive.serial_number,
                'equipment_serial': equipment_serial,
                'method': method,
                'capacity_gb': drive.capacity_gb,
                'estimated_duration_hours': job.estimated_duration_hours,
                'started_at': job.started_at
            },
            source_system="itad_core",
            source_company=started_by
        )
        
        return True
    
    def complete_data_destruction(self, drive_id: str,
                                 completed_by: str = "itad_processor") -> bool:
        """
        Complete data destruction with Verae timestamp
        """
        # Find the drive and job
        drive = None
        job = None
        
        for j in self.destruction_jobs.values():
            if j.drive_id == drive_id and j.status == "in_progress":
                job = j
                break
        
        if not job:
            return False
        
        # Find drive
        for eq in self.equipment.values():
            for d in eq.drives:
                if d.drive_id == drive_id:
                    drive = d
                    break
            if drive:
                break
        
        if not drive:
            return False
        
        # Calculate actual duration
        start_str = job.started_at
        if start_str.endswith('Z'):
            start_str = start_str[:-1] + '+00:00'
        start = datetime.fromisoformat(start_str)
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        end = datetime.now(timezone.utc)
        actual_hours = (end - start).total_seconds() / 3600
        
        # Update job
        job.status = "complete"
        job.completed_at = end.isoformat()
        job.actual_duration_hours = actual_hours
        job.verification_hash = hashlib.sha256(
            f"{drive_id}:{job.started_at}:{job.completed_at}".encode()
        ).hexdigest()[:32]
        
        # Update drive
        drive.status = DriveStatus.DATA_DESTRUCTION_COMPLETE
        drive.destruction_end_time = job.completed_at
        drive.destruction_duration_hours = actual_hours
        drive.certification_hash = job.verification_hash
        
        # Generate certificate
        cert_content = f"""
CERTIFICATE OF DATA DESTRUCTION
================================
Drive ID: {drive_id}
Drive Serial: {drive.serial_number}
Method: {job.method}
Started: {job.started_at}
Completed: {job.completed_at}
Duration: {actual_hours:.2f} hours
Verification Hash: {job.verification_hash}
Certificate ID: CERT-{job.job_id}
        """.strip()
        
        job.certificate_ipfs_hash = self.document_storage.store_document(
            content=cert_content.encode(),
            document_type="data_destruction_certificate",
            uploaded_by=completed_by,
            encrypt=False
        )
        
        drive.certification_hash = job.certificate_ipfs_hash
        
        # Timestamp the completion
        self.verae.request_timestamp(
            event_type="data_destruction_completed",
            event_data={
                'job_id': job.job_id,
                'drive_id': drive_id,
                'drive_serial': drive.serial_number,
                'method': job.method,
                'started_at': job.started_at,
                'completed_at': job.completed_at,
                'actual_duration_hours': actual_hours,
                'verification_hash': job.verification_hash,
                'certificate_ipfs_hash': job.certificate_ipfs_hash
            },
            source_system="itad_core",
            source_company=completed_by
        )
        
        return True
    
    def certify_data_destruction(self, drive_id: str,
                                certified_by: str = "verae_system") -> bool:
        """
        Certify data destruction with Verae timestamp
        """
        # Find drive
        drive = None
        for eq in self.equipment.values():
            for d in eq.drives:
                if d.drive_id == drive_id:
                    drive = d
                    break
            if drive:
                break
        
        if not drive or drive.status != DriveStatus.DATA_DESTRUCTION_COMPLETE:
            return False
        
        # Update status
        drive.status = DriveStatus.DATA_DESTRUCTION_CERTIFIED
        
        # Find job
        job = None
        for j in self.destruction_jobs.values():
            if j.drive_id == drive_id:
                job = j
                break
        
        if job:
            job.status = "certified"
        
        # Timestamp the certification
        self.verae.request_timestamp(
            event_type="data_destruction_certified",
            event_data={
                'drive_id': drive_id,
                'drive_serial': drive.serial_number,
                'certification_hash': drive.certification_hash,
                'certificate_ipfs_hash': job.certificate_ipfs_hash if job else None,
                'certified_at': datetime.now().isoformat()
            },
            source_system="itad_core",
            source_company=certified_by
        )
        
        return True
    
    def complete_physical_destruction(self, drive_id: str,
                                     method: str = "shredding",
                                     witnessed_by: str = "itad_processor") -> bool:
        """
        Complete physical destruction with Verae timestamp
        """
        # Find drive
        drive = None
        for eq in self.equipment.values():
            for d in eq.drives:
                if d.drive_id == drive_id:
                    drive = d
                    break
            if drive:
                break
        
        if not drive:
            return False
        
        # Update status
        drive.status = DriveStatus.PHYSICAL_DESTRUCTION_COMPLETE
        destruction_time = datetime.now().isoformat()
        
        # Timestamp the destruction
        self.verae.request_timestamp(
            event_type="physical_destruction_completed",
            event_data={
                'drive_id': drive_id,
                'drive_serial': drive.serial_number,
                'destruction_method': method,
                'witnessed_by': witnessed_by,
                'destruction_time': destruction_time,
                'physical_state': 'destroyed',
                'data_previously_destroyed': drive.status == DriveStatus.DATA_DESTRUCTION_CERTIFIED
            },
            source_system="itad_core",
            source_company=witnessed_by
        )
        
        return True
    
    def add_to_inventory(self, serial_number: str, pricing: dict,
                        added_by: str = "itad_processor") -> bool:
        """
        Add equipment to resale inventory with Verae timestamp
        """
        if serial_number not in self.equipment:
            return False
        
        equipment = self.equipment[serial_number]
        equipment.status = EquipmentStatus.INVENTORY_READY
        equipment.resale_approved = True
        equipment.wholesale_price = pricing.get('wholesale')
        equipment.retail_price = pricing.get('retail')
        
        # Timestamp inventory addition
        self.verae.request_timestamp(
            event_type="equipment_added_to_inventory",
            event_data={
                'serial_number': serial_number,
                'grade': equipment.grade.value if equipment.grade else None,
                'equipment_type': equipment.equipment_type,
                'manufacturer': equipment.manufacturer,
                'model': equipment.model,
                'wholesale_price': equipment.wholesale_price,
                'retail_price': equipment.retail_price,
                'data_destruction_completed': all(
                    d.status in [DriveStatus.DATA_DESTRUCTION_CERTIFIED, 
                                DriveStatus.PHYSICAL_DESTRUCTION_COMPLETE]
                    for d in equipment.drives
                ),
                'drives_count': len(equipment.drives)
            },
            source_system="itad_core",
            source_company=added_by
        )
        
        return True
    
    def sell_equipment(self, serial_number: str, buyer: str, price: float,
                      sale_type: str = "wholesale",
                      sold_by: str = "itad_processor") -> bool:
        """
        Record equipment sale with Verae timestamp
        """
        if serial_number not in self.equipment:
            return False
        
        equipment = self.equipment[serial_number]
        equipment.status = EquipmentStatus.SOLD
        equipment.sold_to = buyer
        equipment.sale_price = price
        
        # Timestamp the sale
        self.verae.request_timestamp(
            event_type="equipment_sold",
            event_data={
                'serial_number': serial_number,
                'buyer': buyer,
                'sale_price': price,
                'sale_type': sale_type,
                'original_wholesale_price': equipment.wholesale_price,
                'original_retail_price': equipment.retail_price,
                'margin': price - (equipment.wholesale_price or 0),
                'grade': equipment.grade.value if equipment.grade else None,
                'equipment_type': equipment.equipment_type
            },
            source_system="itad_core",
            source_company=sold_by
        )
        
        return True
    
    def _estimate_destruction_time(self, capacity_gb: int, method: str) -> float:
        """Estimate data destruction time in hours"""
        # Base rate: ~100GB per hour for NIST 800-88
        base_rate = 100
        
        if method == "DoD_5220":
            base_rate = 50  # Slower (7-pass)
        elif method == "NIST_800_88":
            base_rate = 100  # Standard
        elif method == "quick_erase":
            base_rate = 500  # Fast (not recommended)
        
        return capacity_gb / base_rate
    
    def get_verae_stats(self) -> dict:
        """Get Verae timestamping statistics"""
        return self.verae.get_stats()
    
    def read_timestamp_journal(self, limit: int = 100) -> list:
        """Read entries from timestamp journal"""
        return self.verae.read_journal(limit)


def run_itad_with_verae_demo():
    """Run comprehensive ITAD demo with Verae timestamping"""
    print("=" * 80)
    print("ITAD SYSTEM WITH VERAE TIMESTAMPING - DEMO")
    print("=" * 80)
    print()
    
    # Initialize system
    itad = ITADWithVerae()
    
    print("[1] Registering equipment with Verae timestamps...")
    
    # Create and register equipment
    equipment = EquipmentItem(
        serial_number="SRV-2024-VERAE-001",
        asset_tag="DC-V-001",
        equipment_type="Server",
        manufacturer="Dell",
        model="PowerEdge R740",
        customer_id="acme_corp",
        status=EquipmentStatus.REQUESTED,
        expected_drive_count=4,
        data_destruction_required=True,
        physical_destruction_required=False,
        destruction_requirements_note="NIST 800-88 compliant wipe required, Verae timestamped"
    )
    
    itad.register_equipment(equipment)
    print(f"  ✓ Equipment registered and timestamped")
    
    print("\n[2] Creating shipment with Verae timestamp...")
    
    shipment = Shipment(
        shipment_id="SHIP-VERAE-001",
        tracking_number="1ZVERAE00123456784",
        from_company="acme_corp",
        to_company="vera_itad_facility",
        carrier="UPS Freight",
        status="sent",
        equipment_serials=[equipment.serial_number],
        shipped_at=datetime.now().isoformat()
    )
    
    itad.create_shipment(shipment)
    print(f"  ✓ Shipment created and timestamped")
    
    print("\n[3] Processing customs with Verae timestamp...")
    
    # Request additional documents first
    itad.process_customs(
        shipment_id="SHIP-VERAE-001",
        decision=CustomsDecision.REQUEST_DOCUMENTS,
        notes="Verae timestamp required for customs clearance verification",
        requested_documents=["decommissioning_certificate", "vera_timestamp_manifest"]
    )
    print(f"  ✓ Customs documents requested and timestamped")
    
    # Upload document
    doc_content = b"DECOMMISSIONING CERTIFICATE - Verified - Verae Timestamp: " + datetime.now().isoformat().encode()
    cid = itad.attach_document(
        serial_number="SRV-2024-VERAE-001",
        document_type="decommissioning_certificate",
        content=doc_content,
        uploaded_by="acme_corp",
        encrypt=False
    )
    if cid:
        print(f"  ✓ Document uploaded and timestamped: {cid[:16]}...")
    else:
        print(f"  ✗ Document upload failed")
    
    # Now accept
    itad.process_customs(
        shipment_id="SHIP-VERAE-001",
        decision=CustomsDecision.ACCEPT,
        notes="Documents verified with Verae timestamps"
    )
    print(f"  ✓ Customs accepted and timestamped")
    
    print("\n[4] Grading equipment with Verae timestamp...")
    
    # Simulate receipt
    equipment.status = EquipmentStatus.RECEIVED_AT_FACILITY
    equipment.received_at = datetime.now().isoformat()
    
    # Grade
    itad.grade_equipment(
        serial_number="SRV-2024-VERAE-001",
        grade=EquipmentGrade.GRADE_B,
        graded_by="vera_itad_facility"
    )
    print(f"  ✓ Equipment graded 'B' and timestamped")
    
    print("\n[5] Extracting drives with Verae timestamps...")
    
    # Extract 4 drives
    for i in range(1, 5):
        drive = DriveInfo(
            drive_id=f"SRV-2024-VERAE-001-DRV-{i:03d}",
            serial_number=f"WD-{secrets.token_hex(4).upper()}",
            manufacturer="Western Digital",
            model="WD10EZEX",
            capacity_gb=1000,
            interface="SATA",
            form_factor="3.5\"",
            status=DriveStatus.INSTALLED
        )
        
        itad.extract_drive(
            serial_number="SRV-2024-VERAE-001",
            drive=drive,
            extracted_by="vera_itad_facility"
        )
        print(f"  ✓ Drive {drive.drive_id} extracted and timestamped")
    
    print("\n[6] Starting data destruction with Verae timestamps...")
    
    # Start destruction for first 2 drives
    for i in [1, 2]:
        drive_id = f"SRV-2024-VERAE-001-DRV-{i:03d}"
        itad.start_data_destruction(
            drive_id=drive_id,
            method="NIST_800_88",
            started_by="vera_itad_facility"
        )
        print(f"  ✓ Data destruction started for {drive_id}")
    
    print("\n[7] Completing data destruction with Verae timestamps...")
    
    # Complete destruction for first drive
    time.sleep(0.1)  # Simulate processing
    
    itad.complete_data_destruction(
        drive_id="SRV-2024-VERAE-001-DRV-001",
        completed_by="vera_itad_facility"
    )
    print(f"  ✓ Data destruction completed and timestamped")
    
    # Certify
    itad.certify_data_destruction(
        drive_id="SRV-2024-VERAE-001-DRV-001",
        certified_by="vera_system"
    )
    print(f"  ✓ Data destruction certified and timestamped")
    
    print("\n[8] Adding to inventory with Verae timestamp...")
    
    itad.add_to_inventory(
        serial_number="SRV-2024-VERAE-001",
        pricing={'wholesale': 800.00, 'retail': 1200.00},
        added_by="vera_itad_facility"
    )
    print(f"  ✓ Equipment added to inventory and timestamped")
    
    print("\n[9] Selling equipment with Verae timestamp...")
    
    itad.sell_equipment(
        serial_number="SRV-2024-VERAE-001",
        buyer="tech_reseller_corp",
        price=950.00,
        sale_type="wholesale",
        sold_by="vera_itad_facility"
    )
    print(f"  ✓ Equipment sold and timestamped")
    
    # Display timestamp statistics
    print("\n[10] Verae Timestamp Statistics:")
    print("-" * 80)
    
    stats = itad.get_verae_stats()
    for key, value in stats.items():
        print(f"  {key}: {value}")
    
    # Display journal entries
    print("\n[11] Timestamp Journal Entries:")
    print("-" * 80)
    
    entries = itad.read_timestamp_journal(limit=20)
    for entry in entries:
        print(f"  {entry.journal_sequence:3d} | {entry.event_type:30s} | "
              f"{entry.vera_timestamp[:19]} | {entry.source_company}")
    
    print("\n" + "=" * 80)
    print("ITAD + VERAe DEMO COMPLETE")
    print("=" * 80)
    print()
    print("Every event in the equipment lifecycle has been:")
    print("✓ Timestamped by Verae (3rd party formal timestamping)")
    print("✓ Receipt received via MQTT channel")
    print("✓ Appended to timestamp_journal.log")
    print("✓ Cryptographically signed and verifiable")
    print()
    print("Verae provides:")
    print("  - ISO 8601 UTC timestamps from atomic clock")
    print("  - Cryptographic receipts with ECDSA signatures")
    print("  - Merkle roots for batch verification")
    print("  - Formal 3rd party attestation")
    print("=" * 80)


if __name__ == '__main__':
    import secrets
    run_itad_with_verae_demo()
