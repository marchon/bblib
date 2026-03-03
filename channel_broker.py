#!/usr/bin/env python3
"""
Erlang-Style Channel Broker for Multi-Company ERP
Based on Theory of Constraints (Goldratt)

Core Concepts:
- Drum: The chain's heartbeat (block creation rate)
- Buffer: Pending transactions queue
- Rope: Channel subscriptions (pull-based flow)
- Bottleneck: Companies that can't keep up with throughput
- Throughput: Rate of successful transaction processing

Architecture:
```
┌─────────────────────────────────────────────────────────────────────┐
│                    CHANNEL BROKER (GenServer Style)                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  Channels (Hash-based addressing):                                   │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                 │
│  │channel_acme │  │channel_tech │  │channel_bank │  ...            │
│  │ (0xA1B2...) │  │ (0xC3D4...) │  │ (0xE5F6...) │                 │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘                 │
│         │                │                │                         │
│         ▼                ▼                ▼                         │
│    [Message Queue]  [Message Queue]  [Message Queue]               │
│         │                │                │                         │
│         └────────────────┴────────────────┘                         │
│                          │                                          │
│                    ┌─────┴─────┐                                    │
│                    │  Router   │ ← Routes by recipient hash        │
│                    └─────┬─────┘                                    │
│                          │                                          │
│  Company Processes:      │                                          │
│  ┌──────────┐      ┌─────┴──────┐     ┌──────────┐                │
│  │ AcmeCorp │◀─────│  Channel   │────▶│TechSupplr│                │
│  │ Process  │      │  Listener  │     │ Process  │                │
│  └──────────┘      └────────────┘     └──────────┘                │
│                                                                      │
│  TOC Metrics:                                                        │
│  - Throughput: Messages/sec per company                              │
│  - Buffer Size: Pending message count                                │
│  - Bottleneck: Company with lowest throughput                        │
│  - Drum Beat: Block creation interval                                │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
"""

import os
import sys
import json
import time
import hashlib
import secrets
import threading
import queue
from typing import Dict, List, Set, Optional, Callable, Any
from dataclasses import dataclass, field
from datetime import datetime
from collections import defaultdict, deque
import select

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


@dataclass
class ChannelMessage:
    """A message sent through the channel system"""
    message_id: str
    channel_hash: str
    sender_id: str
    recipient_ids: List[str]
    message_type: str  # transaction, notification, query, response
    payload: dict
    timestamp: float
    ttl: int = 3  # Time to live (hops)
    
    def to_dict(self) -> dict:
        return {
            'message_id': self.message_id,
            'channel_hash': self.channel_hash,
            'sender_id': self.sender_id,
            'recipient_ids': self.recipient_ids,
            'message_type': self.message_type,
            'payload': self.payload,
            'timestamp': self.timestamp,
            'ttl': self.ttl
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'ChannelMessage':
        return cls(
            message_id=data['message_id'],
            channel_hash=data['channel_hash'],
            sender_id=data['sender_id'],
            recipient_ids=data['recipient_ids'],
            message_type=data['message_type'],
            payload=data['payload'],
            timestamp=data['timestamp'],
            ttl=data.get('ttl', 3)
        )


@dataclass
class CompanyChannel:
    """
    A channel for a specific company (Erlang actor style)
    
    Each company has:
    - A unique hash-based channel ID
    - A message mailbox (queue)
    - Throughput metrics (TOC)
    """
    company_id: str
    channel_hash: str
    mailbox: queue.Queue = field(default_factory=queue.Queue)
    subscribers: Set[str] = field(default_factory=set)
    
    # TOC Metrics
    messages_received: int = 0
    messages_processed: int = 0
    total_processing_time: float = 0.0
    buffer_size_history: deque = field(default_factory=lambda: deque(maxlen=100))
    
    def get_throughput(self) -> float:
        """Calculate throughput (messages per second)"""
        if self.total_processing_time == 0:
            return 0.0
        return self.messages_processed / self.total_processing_time
    
    def get_average_buffer_size(self) -> float:
        """Get average buffer (mailbox) size"""
        if not self.buffer_size_history:
            return 0.0
        return sum(self.buffer_size_history) / len(self.buffer_size_history)
    
    def is_bottleneck(self, threshold_ratio: float = 0.5) -> bool:
        """Check if this channel is a bottleneck"""
        # A bottleneck has high buffer growth rate
        if len(self.buffer_size_history) < 10:
            return False
        
        recent = list(self.buffer_size_history)[-10:]
        growth_rate = recent[-1] - recent[0]
        return growth_rate > 5  # Growing by more than 5 messages


class TheoryOfConstraintsMetrics:
    """
    Metrics based on Goldratt's Theory of Constraints
    
    Throughput: Rate at which the system generates money (or value)
    Inventory: Money invested in things intended to be sold
    Operating Expense: Money spent to turn inventory into throughput
    """
    
    def __init__(self):
        self.start_time = time.time()
        self.total_transactions = 0
        self.successful_transactions = 0
        self.block_creation_times: deque = deque(maxlen=100)
        self.company_throughputs: Dict[str, List[float]] = defaultdict(list)
        
        # TOC specific
        self.throughput_history: deque = deque(maxlen=100)  # Value per second
        self.inventory_history: deque = deque(maxlen=100)   # Pending blocks
        self.operating_expense = 0.0  # Simulated processing cost
    
    def record_transaction(self, value: float, success: bool = True):
        """Record a transaction for throughput calculation"""
        self.total_transactions += 1
        if success:
            self.successful_transactions += 1
            self.throughput_history.append(value)
    
    def record_block_creation(self, processing_time: float):
        """Record block creation time (Drum beat)"""
        self.block_creation_times.append(processing_time)
    
    def get_drum_beat(self) -> float:
        """Get average time between blocks (seconds)"""
        if not self.block_creation_times:
            return 0.0
        return sum(self.block_creation_times) / len(self.block_creation_times)
    
    def get_system_throughput(self) -> float:
        """Get system throughput (value per second)"""
        elapsed = time.time() - self.start_time
        if elapsed == 0:
            return 0.0
        return sum(self.throughput_history) / elapsed
    
    def identify_bottleneck(self, channels: Dict[str, CompanyChannel]) -> Optional[str]:
        """
        Identify the constraint (bottleneck) in the system
        
        Returns: company_id of the bottleneck, or None
        """
        if not channels:
            return None
        
        # Find company with lowest throughput
        min_throughput = float('inf')
        bottleneck = None
        
        for company_id, channel in channels.items():
            throughput = channel.get_throughput()
            if throughput < min_throughput:
                min_throughput = throughput
                bottleneck = company_id
        
        # Only report if it's significantly lower
        if min_throughput < 1.0:  # Less than 1 msg/sec
            return bottleneck
        
        return None
    
    def get_report(self) -> dict:
        """Generate TOC metrics report"""
        return {
            'throughput': {
                'value_per_second': self.get_system_throughput(),
                'total_transactions': self.total_transactions,
                'success_rate': self.successful_transactions / max(self.total_transactions, 1),
                'drum_beat_seconds': self.get_drum_beat()
            },
            'inventory': {
                'pending_transactions': len(self.inventory_history),
                'average_processing_time': sum(self.block_creation_times) / max(len(self.block_creation_times), 1)
            },
            'operating_expense': {
                'total': self.operating_expense,
                'cost_per_transaction': self.operating_expense / max(self.total_transactions, 1)
            }
        }


class ChannelBroker:
    """
    Central message broker (Erlang gen_server style)
    
    Manages:
    - Channel creation and routing
    - Message delivery
    - TOC metrics collection
    - Bottleneck detection
    """
    
    def __init__(self):
        self.channels: Dict[str, CompanyChannel] = {}
        self.message_history: deque = deque(maxlen=1000)
        self.toc_metrics = TheoryOfConstraintsMetrics()
        self.running = False
        self.broker_thread = None
        
        # Channel hash mapping
        self.company_to_hash: Dict[str, str] = {}
    
    def _compute_channel_hash(self, company_id: str) -> str:
        """Compute deterministic channel hash for a company"""
        if company_id in self.company_to_hash:
            return self.company_to_hash[company_id]
        
        # Use SHA-256 for consistent hashing
        hash_value = hashlib.sha256(company_id.encode()).hexdigest()[:16]
        self.company_to_hash[company_id] = hash_value
        return hash_value
    
    def register_company(self, company_id: str) -> str:
        """Register a company and create its channel"""
        channel_hash = self._compute_channel_hash(company_id)
        
        if company_id not in self.channels:
            self.channels[company_id] = CompanyChannel(
                company_id=company_id,
                channel_hash=channel_hash
            )
            print(f"[Broker] Registered channel for {company_id}: 0x{channel_hash}")
        
        return channel_hash
    
    def subscribe(self, subscriber_id: str, target_company_id: str):
        """Subscribe one company to another's channel"""
        if target_company_id in self.channels:
            self.channels[target_company_id].subscribers.add(subscriber_id)
            print(f"[Broker] {subscriber_id} subscribed to {target_company_id}")
    
    def publish(self, message: ChannelMessage) -> bool:
        """
        Publish a message to relevant channels
        
        Implements selective delivery based on recipient_ids
        """
        self.message_history.append(message)
        
        delivered = False
        for recipient_id in message.recipient_ids:
            if recipient_id in self.channels:
                channel = self.channels[recipient_id]
                channel.mailbox.put(message)
                channel.messages_received += 1
                channel.buffer_size_history.append(channel.mailbox.qsize())
                delivered = True
        
        # Also deliver to subscribers (TOC: rope mechanism)
        for channel in self.channels.values():
            if message.sender_id in channel.subscribers:
                if message.sender_id not in message.recipient_ids:
                    channel.mailbox.put(message)
                    channel.messages_received += 1
        
        return delivered
    
    def get_message(self, company_id: str, timeout: float = 1.0) -> Optional[ChannelMessage]:
        """
        Get a message from company's mailbox (blocking)
        
        This is the "pull" part of drum-buffer-rope
        """
        if company_id not in self.channels:
            return None
        
        channel = self.channels[company_id]
        
        try:
            start_time = time.time()
            message = channel.mailbox.get(timeout=timeout)
            processing_time = time.time() - start_time
            
            # Update TOC metrics
            channel.messages_processed += 1
            channel.total_processing_time += processing_time
            
            return message
        except queue.Empty:
            return None
    
    def check_bottlenecks(self) -> List[str]:
        """Check for bottleneck channels"""
        bottlenecks = []
        for company_id, channel in self.channels.items():
            if channel.is_bottleneck():
                bottlenecks.append(company_id)
        return bottlenecks
    
    def get_channel_status(self, company_id: str) -> Optional[dict]:
        """Get status of a company's channel"""
        if company_id not in self.channels:
            return None
        
        channel = self.channels[company_id]
        return {
            'company_id': company_id,
            'channel_hash': f"0x{channel.channel_hash}",
            'mailbox_size': channel.mailbox.qsize(),
            'messages_received': channel.messages_received,
            'messages_processed': channel.messages_processed,
            'throughput': channel.get_throughput(),
            'avg_buffer_size': channel.get_average_buffer_size(),
            'is_bottleneck': channel.is_bottleneck(),
            'subscribers': list(channel.subscribers)
        }
    
    def start_monitoring(self):
        """Start background monitoring thread"""
        self.running = True
        self.broker_thread = threading.Thread(target=self._monitor_loop)
        self.broker_thread.daemon = True
        self.broker_thread.start()
    
    def stop_monitoring(self):
        """Stop background monitoring"""
        self.running = False
        if self.broker_thread:
            self.broker_thread.join(timeout=2.0)
    
    def _monitor_loop(self):
        """Background monitoring loop"""
        while self.running:
            # Check for bottlenecks every 5 seconds
            time.sleep(5)
            
            bottlenecks = self.check_bottlenecks()
            if bottlenecks:
                print(f"\n[TOC ALERT] Bottlenecks detected: {bottlenecks}")
                print("            System throughput constrained")


class CompanyExecutable:
    """
    Base class for company executables
    
    Each company runs as a separate process with:
    - Its own channel hash
    - Message processing loop
    - State machine for ERP transactions
    """
    
    def __init__(self, company_id: str, role: str, broker: ChannelBroker):
        self.company_id = company_id
        self.role = role
        self.broker = broker
        self.channel_hash = broker.register_company(company_id)
        
        # State
        self.running = False
        self.process_thread = None
        self.state: Dict[str, Any] = {}
        self.transaction_log: List[dict] = []
        
        # TOC metrics
        self.processed_messages = 0
        self.last_drum_beat = time.time()
    
    def start(self):
        """Start the company process"""
        self.running = True
        self.process_thread = threading.Thread(target=self._process_loop)
        self.process_thread.daemon = True
        self.process_thread.start()
        print(f"[Company] {self.company_id} ({self.role}) started on channel 0x{self.channel_hash}")
    
    def stop(self):
        """Stop the company process"""
        self.running = False
        if self.process_thread:
            self.process_thread.join(timeout=2.0)
        print(f"[Company] {self.company_id} stopped")
    
    def send_message(self, recipient_ids: List[str], message_type: str, payload: dict):
        """Send a message to other companies"""
        message = ChannelMessage(
            message_id=secrets.token_urlsafe(8),
            channel_hash=self.channel_hash,
            sender_id=self.company_id,
            recipient_ids=recipient_ids,
            message_type=message_type,
            payload=payload,
            timestamp=time.time()
        )
        
        self.broker.publish(message)
    
    def _process_loop(self):
        """Main processing loop (the "Drum")"""
        while self.running:
            # Wait for messages (Rope mechanism)
            message = self.broker.get_message(self.company_id, timeout=0.1)
            
            if message:
                self._handle_message(message)
                self.processed_messages += 1
            
            # TOC: Check if we're the bottleneck
            current_time = time.time()
            if current_time - self.last_drum_beat > 5.0:
                self._report_status()
                self.last_drum_beat = current_time
    
    def _handle_message(self, message: ChannelMessage):
        """Override in subclasses to handle specific message types"""
        print(f"[{self.company_id}] Received {message.message_type} from {message.sender_id}")
        self.transaction_log.append(message.to_dict())
    
    def _report_status(self):
        """Report company status"""
        status = self.broker.get_channel_status(self.company_id)
        if status:
            throughput = status['throughput']
            buffer_size = status['mailbox_size']
            print(f"[{self.company_id}] Throughput: {throughput:.2f} msg/s, Buffer: {buffer_size}")


def run_distributed_demo():
    """
    Run a distributed ERP demo with separate company processes
    
    Demonstrates:
    - Hash-based channel routing
    - TOC metrics (throughput, bottlenecks)
    - Drum-buffer-rope synchronization
    """
    print("=" * 80)
    print("DISTRIBUTED ERP WITH THEORY OF CONSTRAINTS")
    print("=" * 80)
    print()
    print("Goldratt's TOC Concepts Applied:")
    print("  • Drum: Block creation heartbeat")
    print("  • Buffer: Message queues (mailboxes)")
    print("  • Rope: Channel subscriptions")
    print("  • Throughput: Messages processed per second")
    print("  • Bottleneck: Company with lowest throughput")
    print()
    
    # Create broker
    broker = ChannelBroker()
    broker.start_monitoring()
    
    # Create company executables
    companies = [
        ('acme_corp', 'buyer'),
        ('tech_supplier', 'supplier'),
        ('global_ship', 'shipper'),
        ('pacific_finance', 'bank'),
        ('customs_pro', 'customs')
    ]
    
    company_processes = {}
    
    print("[Setup] Creating company executables...")
    for company_id, role in companies:
        company = CompanyExecutable(company_id, role, broker)
        company_processes[company_id] = company
        print(f"  ✓ {company_id} ({role}) -> Channel 0x{company.channel_hash}")
    
    # Start all companies
    print("\n[Startup] Starting company processes...")
    for company in company_processes.values():
        company.start()
        time.sleep(0.1)  # Stagger startup
    
    # Simulate supply chain transactions
    print("\n[Execution] Running supply chain transactions...")
    print()
    
    acme = company_processes['acme_corp']
    tech = company_processes['tech_supplier']
    shipper = company_processes['global_ship']
    bank = company_processes['pacific_finance']
    customs = company_processes['customs_pro']
    
    # Transaction 1: PO
    print("─" * 60)
    print("Transaction 1: Acme creates PO, sends to TechSupplier")
    print("─" * 60)
    acme.send_message(
        recipient_ids=['tech_supplier'],
        message_type='purchase_order',
        payload={'po_number': 'PO-2024-001', 'amount': 500000, 'item': 'Widgets'}
    )
    time.sleep(0.5)
    
    # Transaction 2: Ack
    print("\nTransaction 2: TechSupplier acknowledges")
    tech.send_message(
        recipient_ids=['acme_corp'],
        message_type='acknowledgment',
        payload={'ack_id': 'ACK-001', 'po_ref': 'PO-2024-001', 'status': 'accepted'}
    )
    time.sleep(0.5)
    
    # Transaction 3: LC Request
    print("\nTransaction 3: Acme requests Letter of Credit")
    acme.send_message(
        recipient_ids=['pacific_finance'],
        message_type='lc_request',
        payload={'lc_req_id': 'LC-REQ-001', 'amount': 500000}
    )
    time.sleep(0.5)
    
    # Transaction 4: LC Issue
    print("\nTransaction 4: Bank issues LC to both parties")
    bank.send_message(
        recipient_ids=['acme_corp', 'tech_supplier'],
        message_type='lc_issued',
        payload={'lc_number': 'LC-2024-456', 'amount': 500000}
    )
    time.sleep(0.5)
    
    # Transaction 5: Shipment
    print("\nTransaction 5: TechSupplier creates shipment")
    tech.send_message(
        recipient_ids=['global_ship', 'acme_corp'],
        message_type='shipment_created',
        payload={'ship_id': 'SHIP-789', 'container': 'COSU1234567'}
    )
    time.sleep(0.5)
    
    # Transaction 6: Tracking
    print("\nTransaction 6: GlobalShip sends tracking")
    shipper.send_message(
        recipient_ids=['acme_corp', 'tech_supplier'],
        message_type='tracking_update',
        payload={'tracking_id': 'TRK-789', 'location': 'Pacific Ocean'}
    )
    time.sleep(0.5)
    
    # Let messages process
    print("\n[Processing] Allowing message processing...")
    time.sleep(2)
    
    # Show channel status
    print("\n" + "=" * 80)
    print("CHANNEL STATUS (TOC Metrics)")
    print("=" * 80)
    
    for company_id in company_processes:
        status = broker.get_channel_status(company_id)
        if status:
            print(f"\n{company_id}:")
            print(f"  Channel Hash: {status['channel_hash']}")
            print(f"  Throughput: {status['throughput']:.2f} msg/s")
            print(f"  Buffer Size: {status['mailbox_size']}")
            print(f"  Messages: {status['messages_processed']} processed / {status['messages_received']} received")
            if status['is_bottleneck']:
                print(f"  ⚠️  BOTTLENECK DETECTED!")
    
    # TOC Report
    print("\n" + "=" * 80)
    print("THEORY OF CONSTRAINTS REPORT")
    print("=" * 80)
    
    toc_report = broker.toc_metrics.get_report()
    print(f"\nSystem Throughput: {toc_report['throughput']['value_per_second']:.2f} value/sec")
    print(f"Drum Beat: {toc_report['throughput']['drum_beat_seconds']:.3f} sec/block")
    print(f"Success Rate: {toc_report['throughput']['success_rate']*100:.1f}%")
    
    bottleneck = broker.toc_metrics.identify_bottleneck(broker.channels)
    if bottleneck:
        print(f"\n🔴 CONSTRAINT (Bottleneck): {bottleneck}")
        print("   This company limits overall system throughput")
    else:
        print("\n🟢 No bottlenecks detected - system operating efficiently")
    
    # Show processed transactions per company
    print("\n" + "=" * 80)
    print("COMPANY TRANSACTION LOGS")
    print("=" * 80)
    
    for company_id, company in company_processes.items():
        print(f"\n{company_id} ({company.role}):")
        print(f"  Processed {len(company.transaction_log)} messages:")
        for msg in company.transaction_log[:5]:  # Show first 5
            print(f"    - {msg['message_type']} from {msg['sender_id']}")
        if len(company.transaction_log) > 5:
            print(f"    ... and {len(company.transaction_log) - 5} more")
    
    # Cleanup
    print("\n[Cleanup] Stopping company processes...")
    for company in company_processes.values():
        company.stop()
    
    broker.stop_monitoring()
    
    print("\n" + "=" * 80)
    print("DISTRIBUTED ERP DEMO COMPLETE")
    print("=" * 80)
    print("\nKey Achievements:")
    print("✓ Hash-based channel routing (Erlang-style)")
    print("✓ Theory of Constraints metrics")
    print("✓ Bottleneck detection")
    print("✓ Selective message delivery")
    print("✓ Distributed company processes")
    print("=" * 80)


if __name__ == '__main__':
    run_distributed_demo()
