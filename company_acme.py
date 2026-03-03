#!/usr/bin/env python3
"""
Acme Corporation - Buyer Company Executable

Role: Purchase Order initiator
Channel: 0xcca8c7942f8c15a2 (SHA-256 hash of 'acme_corp')

Theory of Constraints:
- Throughput: Rate of PO creation
- Constraint: Supplier acknowledgment time
- Drum: Customer demand
"""

import sys
import time
import json
import socket
import threading
from datetime import datetime

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] [AcmeCorp] {msg}")

class AcmeCorpProcess:
    """Acme Corporation ERP Process"""
    
    COMPANY_ID = 'acme_corp'
    CHANNEL_HASH = '0xcca8c7942f8c15a2'
    ROLE = 'buyer'
    
    def __init__(self):
        self.running = True
        self.message_count = 0
        self.transactions = []
        log(f"Starting Acme Corporation ERP Process")
        log(f"Channel Hash: {self.CHANNEL_HASH}")
        log(f"Role: {self.ROLE}")
        
    def run(self):
        """Main process loop"""
        log("═══════════════════════════════════════════════════")
        log("ACME CORPORATION - ENTERPRISE RESOURCE PLANNING")
        log("═══════════════════════════════════════════════════")
        log("")
        log("Listening on channel for relevant events...")
        log("")
        
        # Simulate receiving messages
        try:
            while self.running:
                # In real implementation, this would connect to broker
                # For demo, we simulate message processing
                time.sleep(1)
                
                # Check for keyboard interrupt
        except KeyboardInterrupt:
            log("\nShutdown requested...")
        
        self.shutdown()
    
    def handle_message(self, msg_type: str, sender: str, payload: dict):
        """Handle incoming ERP messages"""
        self.message_count += 1
        timestamp = datetime.now().strftime('%H:%M:%S')
        
        if msg_type == 'acknowledgment':
            log(f"📥 Received ACK from {sender}")
            log(f"    PO {payload.get('po_ref')} acknowledged")
            log(f"    Status: {payload.get('status')}")
            
        elif msg_type == 'lc_issued':
            log(f"📥 Received LC from {sender}")
            log(f"    LC Number: {payload.get('lc_number')}")
            log(f"    Amount: ${payload.get('amount'):,}")
            
        elif msg_type == 'shipment_created':
            log(f"📥 Shipment notification from {sender}")
            log(f"    Ship ID: {payload.get('ship_id')}")
            log(f"    Container: {payload.get('container')}")
            
        elif msg_type == 'tracking_update':
            log(f"📍 Tracking update from {sender}")
            log(f"    Location: {payload.get('location')}")
            
        elif msg_type == 'invoice':
            log(f"📄 Invoice received from {sender}")
            log(f"    Amount due: ${payload.get('amount'):,}")
            
        elif msg_type == 'customs_cleared':
            log(f"✅ Customs clearance from {sender}")
            log(f"    Entry: {payload.get('entry_number')}")
            
        else:
            log(f"📨 Message from {sender}: {msg_type}")
        
        self.transactions.append({
            'time': timestamp,
            'from': sender,
            'type': msg_type,
            'payload': payload
        })
    
    def send_purchase_order(self, po_data: dict):
        """Send Purchase Order to supplier"""
        log(f"📤 Sending Purchase Order to tech_supplier")
        log(f"    PO Number: {po_data.get('po_number')}")
        log(f"    Amount: ${po_data.get('amount'):,}")
        log(f"    Item: {po_data.get('item')}")
        # In real implementation, would publish to broker
        return True
    
    def request_letter_of_credit(self, lc_data: dict):
        """Request Letter of Credit from bank"""
        log(f"📤 Requesting Letter of Credit from pacific_finance")
        log(f"    Amount: ${lc_data.get('amount'):,}")
        return True
    
    def send_payment_instruction(self, payment_data: dict):
        """Send payment instruction to bank"""
        log(f"📤 Sending payment instruction to pacific_finance")
        log(f"    Invoice: {payment_data.get('invoice_ref')}")
        log(f"    Amount: ${payment_data.get('amount'):,}")
        return True
    
    def get_status(self) -> dict:
        """Get process status"""
        return {
            'company': self.COMPANY_ID,
            'channel': self.CHANNEL_HASH,
            'messages_received': self.message_count,
            'transactions': len(self.transactions),
            'role': self.ROLE
        }
    
    def shutdown(self):
        """Graceful shutdown"""
        log("")
        log("═══════════════════════════════════════════════════")
        log("SHUTDOWN SUMMARY")
        log("═══════════════════════════════════════════════════")
        log(f"Total messages processed: {self.message_count}")
        log(f"Transactions recorded: {len(self.transactions)}")
        log("Acme Corporation ERP Process stopped")
        self.running = False


def main():
    """Main entry point"""
    import argparse
    parser = argparse.ArgumentParser(description='Acme Corporation ERP Process')
    parser.add_argument('--interactive', '-i', action='store_true', help='Interactive mode')
    args = parser.parse_args()
    
    process = AcmeCorpProcess()
    
    if args.interactive:
        log("Interactive mode - Type commands:")
        log("  po <amount> <item>  - Send Purchase Order")
        log("  lc <amount>         - Request Letter of Credit")
        log("  pay <amount>        - Send Payment")
        log("  status              - Show status")
        log("  quit                - Exit")
        log("")
        
        while process.running:
            try:
                cmd = input("AcmeCorp> ").strip().split()
                if not cmd:
                    continue
                
                if cmd[0] == 'po' and len(cmd) >= 3:
                    process.send_purchase_order({
                        'po_number': f'PO-{int(time.time())}',
                        'amount': float(cmd[1]),
                        'item': ' '.join(cmd[2:])
                    })
                elif cmd[0] == 'lc' and len(cmd) >= 2:
                    process.request_letter_of_credit({
                        'lc_req_id': f'LC-REQ-{int(time.time())}',
                        'amount': float(cmd[1])
                    })
                elif cmd[0] == 'pay' and len(cmd) >= 2:
                    process.send_payment_instruction({
                        'invoice_ref': f'INV-{int(time.time())}',
                        'amount': float(cmd[1])
                    })
                elif cmd[0] == 'status':
                    status = process.get_status()
                    for key, value in status.items():
                        log(f"  {key}: {value}")
                elif cmd[0] == 'quit':
                    break
                else:
                    log("Unknown command")
            except KeyboardInterrupt:
                break
            except Exception as e:
                log(f"Error: {e}")
        
        process.shutdown()
    else:
        process.run()


if __name__ == '__main__':
    main()
