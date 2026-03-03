#!/usr/bin/env python3
"""
ERP Orchestrator - Run All Companies with TOC Monitoring

This orchestrator:
1. Starts the channel broker
2. Launches all 5 company executables
3. Simulates the supply chain flow
4. Monitors TOC metrics (throughput, bottlenecks)
5. Provides a unified view

Theory of Constraints Flow:
```
Drum (Block Creation) → Buffer (Message Queues) → Rope (Subscriptions)
         │                        │                       │
         ▼                        ▼                       ▼
   Every 2 seconds        Mailbox queues        Channel routing
   new block created      per company           hash-based
```
"""

import os
import sys
import time
import json
import subprocess
import threading
import signal
from datetime import datetime
from typing import Dict, List

# Import our modules
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from channel_broker import ChannelBroker, ChannelMessage


def log(msg, level="INFO"):
    """Log with timestamp"""
    timestamp = datetime.now().strftime('%H:%M:%S.%f')[:-3]
    print(f"[{timestamp}] [Orchestrator] [{level}] {msg}")


class ERPOrchestrator:
    """
    Orchestrates the distributed ERP system
    
    Manages:
    - Channel broker
    - Company processes
    - Message flow
    - TOC monitoring
    """
    
    def __init__(self):
        self.broker = None
        self.company_processes: Dict[str, subprocess.Popen] = {}
        self.running = False
        self.monitoring_thread = None
        
    def start_system(self):
        """Start the entire ERP system"""
        log("=" * 80)
        log("DISTRIBUTED ERP SYSTEM ORCHESTRATOR")
        log("=" * 80)
        log("")
        log("Starting system components...")
        log("")
        
        # Start channel broker
        log("[1] Starting Channel Broker...")
        self.broker = ChannelBroker()
        self.broker.start_monitoring()
        log("    ✓ Broker started")
        
        # Register all companies
        companies = [
            ('acme_corp', 'company_acme.py'),
            ('tech_supplier', 'company_tech.py'),
            ('global_ship', 'company_shipper.py'),
            ('pacific_finance', 'company_bank.py'),
            ('customs_pro', 'company_customs.py')
        ]
        
        log("")
        log("[2] Starting Company Executables...")
        for company_id, script in companies:
            self.start_company(company_id, script)
            time.sleep(0.5)  # Stagger startup
        
        log("")
        log("[3] All components started successfully!")
        log("")
        
        # Start monitoring
        self.running = True
        self.monitoring_thread = threading.Thread(target=self._monitor_loop)
        self.monitoring_thread.start()
        
    def start_company(self, company_id: str, script: str):
        """Start a company executable"""
        log(f"  Starting {company_id}...")
        
        # Start the process
        process = subprocess.Popen(
            [sys.executable, script],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            universal_newlines=True
        )
        
        self.company_processes[company_id] = process
        
        # Start output reader thread
        output_thread = threading.Thread(
            target=self._read_company_output,
            args=(company_id, process)
        )
        output_thread.daemon = True
        output_thread.start()
        
        # Register with broker
        channel_hash = self.broker.register_company(company_id)
        log(f"    ✓ {company_id} started on channel {channel_hash}")
        
    def _read_company_output(self, company_id: str, process: subprocess.Popen):
        """Read and display output from company process"""
        try:
            for line in process.stdout:
                line = line.strip()
                if line:
                    # Prefix with company name
                    print(f"  [{company_id}] {line}")
        except Exception as e:
            log(f"Error reading output from {company_id}: {e}", "ERROR")
            
    def _monitor_loop(self):
        """Monitor system health and TOC metrics"""
        while self.running:
            time.sleep(5)
            
            if not self.broker:
                continue
                
            # Check for bottlenecks
            bottlenecks = self.broker.check_bottlenecks()
            if bottlenecks:
                log("")
                log("⚠️  THEORY OF CONSTRAINTS ALERT", "WARNING")
                log(f"    Bottlenecks detected: {bottlenecks}")
                log("    System throughput is constrained")
                
                # Suggest elevation (TOC Step 4)
                log("")
                log("📋 TOC RECOMMENDATION (Step 4: Elevate)", "WARNING")
                for bottleneck in bottlenecks:
                    log(f"    - Increase capacity at {bottleneck}")
                    log(f"      Options: Add resources, optimize process, parallel processing")
                log("")
            
            # Show throughput
            toc_report = self.broker.toc_metrics.get_report()
            if toc_report['throughput']['total_transactions'] > 0:
                log(f"System Throughput: {toc_report['throughput']['success_rate']*100:.1f}% success rate")
                
    def run_supply_chain_scenario(self):
        """Run the complete supply chain scenario"""
        log("")
        log("=" * 80)
        log("EXECUTING SUPPLY CHAIN SCENARIO")
        log("=" * 80)
        log("")
        
        # This would normally communicate with the company processes
        # For this demo, we simulate the flow through the broker
        
        transactions = [
            {
                'name': 'Purchase Order',
                'sender': 'acme_corp',
                'recipients': ['tech_supplier'],
                'type': 'purchase_order',
                'payload': {'po_number': 'PO-2024-001', 'amount': 500000, 'item': 'Widgets'}
            },
            {
                'name': 'PO Acknowledgment',
                'sender': 'tech_supplier',
                'recipients': ['acme_corp'],
                'type': 'acknowledgment',
                'payload': {'ack_id': 'ACK-001', 'po_ref': 'PO-2024-001', 'status': 'accepted'}
            },
            {
                'name': 'LC Request',
                'sender': 'acme_corp',
                'recipients': ['pacific_finance'],
                'type': 'lc_request',
                'payload': {'lc_req_id': 'LC-REQ-001', 'amount': 500000}
            },
            {
                'name': 'LC Issued',
                'sender': 'pacific_finance',
                'recipients': ['acme_corp', 'tech_supplier'],
                'type': 'lc_issued',
                'payload': {'lc_number': 'LC-2024-456', 'amount': 500000}
            },
            {
                'name': 'Shipment Created',
                'sender': 'tech_supplier',
                'recipients': ['global_ship', 'acme_corp'],
                'type': 'shipment_created',
                'payload': {'ship_id': 'SHIP-789', 'container': 'COSU1234567'}
            },
            {
                'name': 'Tracking Update',
                'sender': 'global_ship',
                'recipients': ['acme_corp', 'tech_supplier'],
                'type': 'tracking_update',
                'payload': {'tracking_id': 'TRK-789', 'location': 'Pacific Ocean'}
            },
            {
                'name': 'Customs Clearance',
                'sender': 'customs_pro',
                'recipients': ['acme_corp'],
                'type': 'customs_cleared',
                'payload': {'entry_number': '12345-67890', 'duty_amount': 25000}
            },
            {
                'name': 'Invoice',
                'sender': 'tech_supplier',
                'recipients': ['acme_corp', 'pacific_finance'],
                'type': 'invoice',
                'payload': {'invoice_number': 'INV-001', 'amount': 500000}
            },
            {
                'name': 'Payment Instruction',
                'sender': 'acme_corp',
                'recipients': ['pacific_finance'],
                'type': 'payment_instruction',
                'payload': {'instruction_id': 'PAY-INST-001', 'amount': 500000}
            },
            {
                'name': 'Payment Confirmation',
                'sender': 'pacific_finance',
                'recipients': ['acme_corp', 'tech_supplier'],
                'type': 'payment_confirmed',
                'payload': {'confirmation_id': 'PAY-CONF-001', 'amount': 500000}
            }
        ]
        
        for i, tx in enumerate(transactions, 1):
            log(f"Transaction {i}: {tx['name']}")
            
            # Create message
            message = ChannelMessage(
                message_id=f"msg-{i}",
                channel_hash=self.broker._compute_channel_hash(tx['sender']),
                sender_id=tx['sender'],
                recipient_ids=tx['recipients'],
                message_type=tx['type'],
                payload=tx['payload'],
                timestamp=time.time()
            )
            
            # Publish to broker
            self.broker.publish(message)
            
            # Update TOC metrics
            self.broker.toc_metrics.record_transaction(
                value=tx['payload'].get('amount', 0),
                success=True
            )
            
            time.sleep(0.3)  # Simulate processing time
        
        log("")
        log("Supply chain scenario complete!")
        log("")
        
    def show_system_status(self):
        """Display system status"""
        log("")
        log("=" * 80)
        log("SYSTEM STATUS")
        log("=" * 80)
        log("")
        
        # Channel status
        log("Channel Status:")
        for company_id in self.company_processes:
            status = self.broker.get_channel_status(company_id)
            if status:
                log(f"  {company_id}:")
                log(f"    Hash: {status['channel_hash']}")
                log(f"    Throughput: {status['throughput']:.2f} msg/s")
                log(f"    Buffer: {status['mailbox_size']} messages")
                if status['is_bottleneck']:
                    log(f"    ⚠️ BOTTLENECK!")
        
        # TOC Report
        log("")
        log("Theory of Constraints Report:")
        toc_report = self.broker.toc_metrics.get_report()
        log(f"  System Throughput: {toc_report['throughput']['success_rate']*100:.1f}%")
        log(f"  Drum Beat: {toc_report['throughput']['drum_beat_seconds']:.3f}s")
        log(f"  Total Transactions: {toc_report['throughput']['total_transactions']}")
        
        bottleneck = self.broker.toc_metrics.identify_bottleneck(self.broker.channels)
        if bottleneck:
            log(f"  🔴 Constraint: {bottleneck}")
        else:
            log(f"  🟢 No constraints detected")
            
    def shutdown(self):
        """Graceful shutdown"""
        log("")
        log("=" * 80)
        log("SHUTTING DOWN SYSTEM")
        log("=" * 80)
        log("")
        
        self.running = False
        
        # Stop company processes
        log("Stopping company processes...")
        for company_id, process in self.company_processes.items():
            log(f"  Stopping {company_id}...")
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
        
        # Stop broker
        if self.broker:
            log("Stopping channel broker...")
            self.broker.stop_monitoring()
        
        log("")
        log("System shutdown complete")


def main():
    """Main entry point"""
    orchestrator = ERPOrchestrator()
    
    def signal_handler(sig, frame):
        log("\nShutdown signal received...")
        orchestrator.shutdown()
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    
    try:
        # Start system
        orchestrator.start_system()
        
        # Run scenario
        time.sleep(1)  # Let processes initialize
        orchestrator.run_supply_chain_scenario()
        
        # Let system process messages
        log("")
        log("Allowing message processing (5 seconds)...")
        time.sleep(5)
        
        # Show final status
        orchestrator.show_system_status()
        
        # Keep running until user interrupts
        log("")
        log("System running. Press Ctrl+C to shutdown.")
        while True:
            time.sleep(1)
            
    except KeyboardInterrupt:
        pass
    finally:
        orchestrator.shutdown()


if __name__ == '__main__':
    main()
