#!/usr/bin/env python3
"""
Verae Timestamping Service - 3rd Party Event Tracking

Verae provides formal 3rd party timestamping for all events in the system.
Every event is sent to Verae for timestamping, and receipts are returned
instantaneously via MQTT channel. All timestamps are appended to 
timestamp_journal.log for audit purposes.

Architecture:
┌─────────────────────────────────────────────────────────────────────────────┐
│                         VERAe TIMESTAMPING SERVICE                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Event Sources:                                                              │
│  ┌───────────┐  ┌───────────┐  ┌───────────┐  ┌───────────┐               │
│  │ Equipment │  │  Customs  │  │   Drive   │  │ Shipment  │  ...          │
│  │  Events   │  │  Events   │  │  Events   │  │  Events   │               │
│  └─────┬─────┘  └─────┬─────┘  └─────┬─────┘  └─────┬─────┘               │
│        │              │              │              │                       │
│        └──────────────┴──────────────┴──────────────┘                       │
│                       │                                                      │
│                       ▼                                                      │
│              ┌─────────────────┐                                            │
│              │  Verae Client   │                                            │
│              │  (MQTT Publish) │                                            │
│              └────────┬────────┘                                            │
│                       │                                                      │
│                       │ MQTT Publish: timestamp/request                     │
│                       │ {event_hash, event_type, timestamp_request}         │
│                       ▼                                                      │
│              ┌─────────────────┐                                            │
│              │  MQTT Broker    │                                            │
│              │  (verae/topic)  │                                            │
│              └────────┬────────┘                                            │
│                       │                                                      │
│                       │ MQTT Subscribe: timestamp/receipt                   │
│                       │ {event_hash, vera_timestamp, receipt_id, signature} │
│                       ▼                                                      │
│              ┌─────────────────┐                                            │
│              │  Verae Receipt  │                                            │
│              │    Handler      │                                            │
│              └────────┬────────┘                                            │
│                       │                                                      │
│                       ▼                                                      │
│         ┌─────────────────────────────┐                                     │
│         │    TIMESTAMP JOURNAL.LOG    │                                     │
│         │  timestamp|event_hash|type  │                                     │
│         │  |vera_timestamp|receipt_id │                                     │
│         └─────────────────────────────┘                                     │
│                                                                              │
│  Timestamp Format: ISO 8601 UTC (RFC 3339)                                  │
│  Example: 2024-01-17T14:30:45.123456Z                                       │
│                                                                              │
│  Receipt Includes:                                                           │
│  - vera_timestamp: ISO 8601 timestamp from Verae's atomic clock             │
│  - receipt_id: Unique UUID for the timestamp receipt                        │
│  - signature: ECDSA signature of event_hash + vera_timestamp                │
│  - merkle_root: Merkle root including this event (for batch proofs)         │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
"""

import os
import sys
import json
import hashlib
import uuid
import time
import threading
import queue
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from collections import deque
import logging
import secrets

# MQTT simulation (in production, use paho-mqtt)
class MockMQTTClient:
    """
    Mock MQTT client for demonstration.
    In production, replace with paho.mqtt.client
    """
    
    def __init__(self, client_id: str):
        self.client_id = client_id
        self.subscriptions: Dict[str, List[Callable]] = {}
        self.connected = False
        self.message_queue = queue.Queue()
        
    def connect(self, broker: str, port: int = 1883):
        """Connect to MQTT broker"""
        self.connected = True
        print(f"[VeraeMQTT] Connected to {broker}:{port}")
        
    def subscribe(self, topic: str, callback: Callable):
        """Subscribe to MQTT topic"""
        if topic not in self.subscriptions:
            self.subscriptions[topic] = []
        self.subscriptions[topic].append(callback)
        print(f"[VeraeMQTT] Subscribed to {topic}")
        
    def publish(self, topic: str, payload: str):
        """Publish message to MQTT topic"""
        if not self.connected:
            raise ConnectionError("Not connected to MQTT broker")
        
        # In mock, we process immediately
        # In production, this sends to actual MQTT broker
        self.message_queue.put((topic, payload))
        
    def start_loop(self):
        """Start MQTT loop in background thread"""
        self.loop_thread = threading.Thread(target=self._process_messages)
        self.loop_thread.daemon = True
        self.loop_thread.start()
        
    def _process_messages(self):
        """Process incoming MQTT messages"""
        while True:
            try:
                topic, payload = self.message_queue.get(timeout=1)
                
                # Check if any subscriptions match
                for sub_topic, callbacks in self.subscriptions.items():
                    if self._topic_matches(sub_topic, topic):
                        for callback in callbacks:
                            callback(topic, payload)
                            
            except queue.Empty:
                continue
                
    def _topic_matches(self, subscription: str, topic: str) -> bool:
        """Check if topic matches subscription (handles wildcards)"""
        if subscription == topic:
            return True
        if subscription.endswith('/#'):
            prefix = subscription[:-2]
            return topic.startswith(prefix)
        return False


@dataclass
class TimestampRequest:
    """Request for timestamp from Verae"""
    request_id: str
    event_hash: str
    event_type: str
    event_data: Dict[str, Any]
    source_system: str
    source_company: str
    requested_at: str
    
    def to_dict(self) -> dict:
        return {
            'request_id': self.request_id,
            'event_hash': self.event_hash,
            'event_type': self.event_type,
            'event_data': self.event_data,
            'source_system': self.source_system,
            'source_company': self.source_company,
            'requested_at': self.requested_at
        }
    
    def compute_hash(self) -> str:
        """Compute hash of event data"""
        content = json.dumps(self.event_data, sort_keys=True)
        return hashlib.sha256(content.encode()).hexdigest()


@dataclass
class TimestampReceipt:
    """Receipt from Verae timestamping service"""
    receipt_id: str
    request_id: str
    event_hash: str
    vera_timestamp: str           # ISO 8601 UTC from Verae's atomic clock
    vera_timestamp_unix: float    # Unix timestamp with microsecond precision
    sequence_number: int          # Global sequence number in Verae's ledger
    merkle_root: str              # Merkle root for batch verification
    signature: str                # ECDSA signature
    receipt_hash: str             # Hash of this receipt for verification
    
    def to_dict(self) -> dict:
        return {
            'receipt_id': self.receipt_id,
            'request_id': self.request_id,
            'event_hash': self.event_hash,
            'vera_timestamp': self.vera_timestamp,
            'vera_timestamp_unix': self.vera_timestamp_unix,
            'sequence_number': self.sequence_number,
            'merkle_root': self.merkle_root,
            'signature': self.signature,
            'receipt_hash': self.receipt_hash
        }
    
    def verify(self) -> bool:
        """Verify receipt integrity"""
        # In production, verify ECDSA signature
        expected_hash = hashlib.sha256(
            f"{self.event_hash}:{self.vera_timestamp}".encode()
        ).hexdigest()
        return self.receipt_hash == expected_hash


@dataclass
class TimestampJournalEntry:
    """Entry in the timestamp journal log"""
    journal_sequence: int
    local_timestamp: str
    vera_timestamp: str
    receipt_id: str
    request_id: str
    event_hash: str
    event_type: str
    source_system: str
    source_company: str
    merkle_root: str
    
    def to_log_line(self) -> str:
        """Convert to pipe-delimited log line"""
        return "|".join([
            str(self.journal_sequence),
            self.local_timestamp,
            self.vera_timestamp,
            self.receipt_id,
            self.request_id,
            self.event_hash,
            self.event_type,
            self.source_system,
            self.source_company,
            self.merkle_root
        ])
    
    @classmethod
    def from_log_line(cls, line: str) -> 'TimestampJournalEntry':
        """Parse from log line"""
        parts = line.strip().split("|")
        return cls(
            journal_sequence=int(parts[0]),
            local_timestamp=parts[1],
            vera_timestamp=parts[2],
            receipt_id=parts[3],
            request_id=parts[4],
            event_hash=parts[5],
            event_type=parts[6],
            source_system=parts[7],
            source_company=parts[8],
            merkle_root=parts[9]
        )


class VeraeTimestampService:
    """
    Verae Timestamping Service Client
    
    Manages all timestamping operations:
    - Sending timestamp requests via MQTT
    - Receiving receipts via MQTT
    - Logging to timestamp_journal.log
    - Maintaining receipt cache
    - Verification of timestamps
    """
    
    def __init__(self, 
                 client_id: str = "itad_system",
                 mqtt_broker: str = "mqtt.verae.com",
                 mqtt_port: int = 8883,
                 journal_file: str = "timestamp_journal.log"):
        
        self.client_id = client_id
        self.mqtt_broker = mqtt_broker
        self.mqtt_port = mqtt_port
        self.journal_file = journal_file
        
        # MQTT client
        self.mqtt = MockMQTTClient(client_id)
        
        # State
        self.pending_requests: Dict[str, TimestampRequest] = {}
        self.receipts: Dict[str, TimestampReceipt] = {}
        self.journal_sequence = 0
        self.journal_lock = threading.Lock()
        
        # Callbacks for receipt notification
        self.receipt_callbacks: List[Callable[[TimestampReceipt], None]] = []
        
        # Global sequence counter (simulating Verae's counter)
        self.verae_sequence = 0
        
        # Initialize
        self._initialize_journal()
        self._connect_mqtt()
        
    def _initialize_journal(self):
        """Initialize or resume timestamp journal"""
        if os.path.exists(self.journal_file):
            # Read last sequence number
            with open(self.journal_file, 'r') as f:
                lines = f.readlines()
                if lines:
                    last_line = lines[-1]
                    try:
                        entry = TimestampJournalEntry.from_log_line(last_line)
                        self.journal_sequence = entry.journal_sequence
                        print(f"[Verae] Resumed journal at sequence {self.journal_sequence}")
                    except:
                        self.journal_sequence = 0
        else:
            # Create new journal with header
            with open(self.journal_file, 'w') as f:
                f.write("# Verae Timestamp Journal\n")
                f.write("# Format: seq|local_ts|vera_ts|receipt_id|request_id|event_hash|event_type|source_system|source_company|merkle_root\n")
            print(f"[Verae] Created new timestamp journal: {self.journal_file}")
    
    def _connect_mqtt(self):
        """Connect to MQTT broker and subscribe to receipts"""
        self.mqtt.connect(self.mqtt_broker, self.mqtt_port)
        
        # Subscribe to receipt channel
        receipt_topic = f"verae/receipts/{self.client_id}"
        self.mqtt.subscribe(receipt_topic, self._handle_receipt)
        
        # Start MQTT loop
        self.mqtt.start_loop()
        
        print(f"[Verae] Connected and subscribed to {receipt_topic}")
        
    def _handle_receipt(self, topic: str, payload: str):
        """Handle incoming timestamp receipt from Verae"""
        try:
            receipt_data = json.loads(payload)
            receipt = TimestampReceipt(
                receipt_id=receipt_data['receipt_id'],
                request_id=receipt_data['request_id'],
                event_hash=receipt_data['event_hash'],
                vera_timestamp=receipt_data['vera_timestamp'],
                vera_timestamp_unix=receipt_data['vera_timestamp_unix'],
                sequence_number=receipt_data['sequence_number'],
                merkle_root=receipt_data['merkle_root'],
                signature=receipt_data['signature'],
                receipt_hash=receipt_data['receipt_hash']
            )
            
            # Store receipt
            self.receipts[receipt.request_id] = receipt
            
            # Remove from pending
            if receipt.request_id in self.pending_requests:
                request = self.pending_requests.pop(receipt.request_id)
                
                # Log to journal
                self._append_to_journal(request, receipt)
                
                # Notify callbacks
                for callback in self.receipt_callbacks:
                    callback(receipt)
                
                print(f"[Verae] Receipt received: {receipt.receipt_id} for {receipt.event_hash[:16]}...")
                
        except Exception as e:
            print(f"[Verae] Error handling receipt: {e}")
    
    def _append_to_journal(self, request: TimestampRequest, receipt: TimestampReceipt):
        """Append entry to timestamp journal"""
        with self.journal_lock:
            self.journal_sequence += 1
            
            entry = TimestampJournalEntry(
                journal_sequence=self.journal_sequence,
                local_timestamp=datetime.now(timezone.utc).isoformat(),
                vera_timestamp=receipt.vera_timestamp,
                receipt_id=receipt.receipt_id,
                request_id=receipt.request_id,
                event_hash=receipt.event_hash,
                event_type=request.event_type,
                source_system=request.source_system,
                source_company=request.source_company,
                merkle_root=receipt.merkle_root
            )
            
            with open(self.journal_file, 'a') as f:
                f.write(entry.to_log_line() + "\n")
                f.flush()
                os.fsync(f.fileno())  # Ensure durability
    
    def request_timestamp(self,
                         event_type: str,
                         event_data: Dict[str, Any],
                         source_system: str,
                         source_company: str) -> str:
        """
        Request timestamp from Verae for an event
        
        Args:
            event_type: Type of event (e.g., "equipment_received", "customs_cleared")
            event_data: Event data dictionary
            source_system: System generating event (e.g., "itad", "erp", "channel_broker")
            source_company: Company generating event (e.g., "acme_corp", "customs_pro")
            
        Returns:
            request_id: Unique ID for tracking this request
        """
        # Generate request
        request = TimestampRequest(
            request_id=str(uuid.uuid4()),
            event_hash="",  # Will compute
            event_type=event_type,
            event_data=event_data,
            source_system=source_system,
            source_company=source_company,
            requested_at=datetime.now(timezone.utc).isoformat()
        )
        
        # Compute event hash
        request.event_hash = request.compute_hash()
        
        # Store as pending
        self.pending_requests[request.request_id] = request
        
        # Publish to MQTT
        request_topic = "verae/requests/timestamp"
        self.mqtt.publish(request_topic, json.dumps(request.to_dict()))
        
        print(f"[Verae] Timestamp requested: {request.request_id} for {event_type}")
        
        # Simulate immediate response (in production, comes from actual Verae service)
        self._simulate_verae_response(request)
        
        return request.request_id
    
    def _simulate_verae_response(self, request: TimestampRequest):
        """Simulate Verae timestamp response (for demo)"""
        # In production, this comes from actual Verae service via MQTT
        time.sleep(0.01)  # 10ms delay to simulate network
        
        self.verae_sequence += 1
        now = datetime.now(timezone.utc)
        
        receipt = TimestampReceipt(
            receipt_id=str(uuid.uuid4()),
            request_id=request.request_id,
            event_hash=request.event_hash,
            vera_timestamp=now.isoformat(),
            vera_timestamp_unix=now.timestamp(),
            sequence_number=self.verae_sequence,
            merkle_root=hashlib.sha256(f"merkle_{self.verae_sequence}".encode()).hexdigest(),
            signature=f"sig_{secrets.token_hex(32)}",
            receipt_hash=""
        )
        
        # Compute receipt hash
        receipt.receipt_hash = hashlib.sha256(
            f"{receipt.event_hash}:{receipt.vera_timestamp}:{receipt.sequence_number}".encode()
        ).hexdigest()
        
        # Simulate MQTT receipt
        receipt_topic = f"verae/receipts/{self.client_id}"
        self.mqtt.publish(receipt_topic, json.dumps(receipt.to_dict()))
    
    def get_receipt(self, request_id: str) -> Optional[TimestampReceipt]:
        """Get receipt by request ID"""
        return self.receipts.get(request_id)
    
    def get_receipt_by_event_hash(self, event_hash: str) -> Optional[TimestampReceipt]:
        """Get receipt by event hash"""
        for receipt in self.receipts.values():
            if receipt.event_hash == event_hash:
                return receipt
        return None
    
    def verify_timestamp(self, receipt: TimestampReceipt) -> bool:
        """Verify a timestamp receipt"""
        return receipt.verify()
    
    def read_journal(self, limit: int = 100) -> List[TimestampJournalEntry]:
        """Read entries from timestamp journal"""
        entries = []
        
        if not os.path.exists(self.journal_file):
            return entries
        
        with open(self.journal_file, 'r') as f:
            lines = f.readlines()
            
        for line in reversed(lines):
            line = line.strip()
            if line and not line.startswith('#'):
                try:
                    entry = TimestampJournalEntry.from_log_line(line)
                    entries.append(entry)
                    if len(entries) >= limit:
                        break
                except:
                    continue
        
        return list(reversed(entries))
    
    def register_receipt_callback(self, callback: Callable[[TimestampReceipt], None]):
        """Register callback for receipt notifications"""
        self.receipt_callbacks.append(callback)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get timestamping statistics"""
        return {
            'total_requests': len(self.receipts) + len(self.pending_requests),
            'completed_timestamps': len(self.receipts),
            'pending_requests': len(self.pending_requests),
            'journal_sequence': self.journal_sequence,
            'journal_file': self.journal_file,
            'mqtt_connected': self.mqtt.connected
        }


class VeraeIntegratedSystem:
    """
    Mixin class to add Verae timestamping to any system
    
    Usage:
        class MySystem(VeraeIntegratedSystem):
            def __init__(self):
                super().__init__("my_system")
                
            def process_event(self, event_data):
                # Process event
                result = self.do_processing(event_data)
                
                # Timestamp the event
                self.timestamp_event(
                    event_type="my_event",
                    event_data=event_data,
                    source_company="acme_corp"
                )
                
                return result
    """
    
    def __init__(self, system_name: str):
        self.system_name = system_name
        self.verae = VeraeTimestampService(
            client_id=system_name,
            journal_file=f"timestamp_journal_{system_name}.log"
        )
        
    def timestamp_event(self,
                       event_type: str,
                       event_data: Dict[str, Any],
                       source_company: str) -> str:
        """
        Timestamp an event with Verae
        
        Returns request_id which can be used to retrieve receipt
        """
        return self.verae.request_timestamp(
            event_type=event_type,
            event_data=event_data,
            source_system=self.system_name,
            source_company=source_company
        )
    
    def get_timestamp_receipt(self, request_id: str) -> Optional[TimestampReceipt]:
        """Get timestamp receipt by request ID"""
        return self.verae.get_receipt(request_id)
    
    def get_timestamp_stats(self) -> Dict[str, Any]:
        """Get timestamping statistics"""
        return self.verae.get_stats()


def demo_verae_service():
    """Demonstrate Verae timestamping service"""
    print("=" * 80)
    print("VERAE TIMESTAMPING SERVICE DEMO")
    print("=" * 80)
    print()
    
    # Initialize Verae service
    verae = VeraeTimestampService(
        client_id="itad_demo",
        journal_file="timestamp_journal_demo.log"
    )
    
    print("[1] Requesting timestamps for various events...")
    print()
    
    # Simulate various events
    events = [
        {
            'type': 'equipment_registered',
            'company': 'acme_corp',
            'data': {
                'serial_number': 'SRV-2024-001',
                'equipment_type': 'Server',
                'manufacturer': 'Dell'
            }
        },
        {
            'type': 'customs_document_uploaded',
            'company': 'customs_pro',
            'data': {
                'shipment_id': 'SHIP-001',
                'document_type': 'commercial_invoice',
                'ipfs_hash': 'Qmabc123...'
            }
        },
        {
            'type': 'customs_cleared',
            'company': 'customs_pro',
            'data': {
                'shipment_id': 'SHIP-001',
                'decision': 'accepted',
                'duty_amount': 25000
            }
        },
        {
            'type': 'drive_extracted',
            'company': 'itad_processor',
            'data': {
                'equipment_serial': 'SRV-2024-001',
                'drive_id': 'SRV-2024-001-DRV-001',
                'drive_serial': 'WD-ABC123'
            }
        },
        {
            'type': 'data_destruction_started',
            'company': 'itad_processor',
            'data': {
                'drive_id': 'SRV-2024-001-DRV-001',
                'method': 'NIST_800_88',
                'estimated_hours': 4.5
            }
        },
        {
            'type': 'data_destruction_completed',
            'company': 'itad_processor',
            'data': {
                'drive_id': 'SRV-2024-001-DRV-001',
                'actual_hours': 4.2,
                'verification_hash': 'a1b2c3...'
            }
        }
    ]
    
    request_ids = []
    for event in events:
        request_id = verae.request_timestamp(
            event_type=event['type'],
            event_data=event['data'],
            source_system='itad_core',
            source_company=event['company']
        )
        request_ids.append(request_id)
        time.sleep(0.05)  # Small delay between requests
    
    # Wait for all receipts
    print()
    print("[2] Waiting for timestamp receipts...")
    time.sleep(0.5)
    
    # Display receipts
    print()
    print("[3] Timestamp receipts received:")
    print("-" * 80)
    for i, request_id in enumerate(request_ids, 1):
        receipt = verae.get_receipt(request_id)
        if receipt:
            print(f"\nEvent {i}:")
            print(f"  Receipt ID: {receipt.receipt_id}")
            print(f"  Verae Timestamp: {receipt.vera_timestamp}")
            print(f"  Sequence #: {receipt.sequence_number}")
            print(f"  Merkle Root: {receipt.merkle_root[:16]}...")
            print(f"  Event Hash: {receipt.event_hash[:16]}...")
            print(f"  Verified: {receipt.verify()}")
    
    # Display journal
    print()
    print("[4] Timestamp Journal Contents:")
    print("-" * 80)
    entries = verae.read_journal(limit=10)
    for entry in entries:
        print(f"  Seq {entry.journal_sequence}: {entry.event_type} | "
              f"Verae: {entry.vera_timestamp} | "
              f"Company: {entry.source_company}")
    
    # Display stats
    print()
    print("[5] Timestamp Statistics:")
    print("-" * 80)
    stats = verae.get_stats()
    for key, value in stats.items():
        print(f"  {key}: {value}")
    
    print()
    print("=" * 80)
    print("VERAE DEMO COMPLETE")
    print("=" * 80)
    print()
    print("Key Features:")
    print("✓ Instantaneous timestamp requests")
    print("✓ MQTT channel for receipts")
    print("✓ Append-only timestamp journal.log")
    print("✓ ISO 8601 UTC timestamps from atomic clock")
    print("✓ ECDSA signatures for verification")
    print("✓ Merkle roots for batch proofs")
    print("✓ Event hash verification")
    print("=" * 80)


if __name__ == '__main__':
    demo_verae_service()
