#!/usr/bin/env python3
"""
TechSupplier Ltd - Supplier Company Executable

Role: Manufacturing and fulfillment
Channel: 0x0dcc5588803b6609 (SHA-256 hash of 'tech_supplier')

Theory of Constraints:
- Throughput: Production capacity
- Constraint: Raw material availability
- Drum: Production schedule
"""

import sys
import time
import json
from datetime import datetime

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] [TechSupplier] {msg}")

class TechSupplierProcess:
    """TechSupplier Ltd ERP Process"""
    
    COMPANY_ID = 'tech_supplier'
    CHANNEL_HASH = '0x0dcc5588803b6609'
    ROLE = 'supplier'
    
    def __init__(self):
        self.running = True
        self.message_count = 0
        self.transactions = []
        self.production_queue = []
        log(f"Starting TechSupplier Ltd ERP Process")
        log(f"Channel Hash: {self.CHANNEL_HASH}")
        log(f"Role: {self.ROLE}")
        
    def run(self):
        """Main process loop"""
        log("═══════════════════════════════════════════════════")
        log("TECHSUPPLIER LTD - MANUFACTURING & FULFILLMENT")
        log("═══════════════════════════════════════════════════")
        log("")
        log("Listening on channel for relevant events...")
        log("")
        
        try:
            while self.running:
                time.sleep(1)
        except KeyboardInterrupt:
            log("\nShutdown requested...")
        
        self.shutdown()
    
    def handle_message(self, msg_type: str, sender: str, payload: dict):
        """Handle incoming ERP messages"""
        self.message_count += 1
        timestamp = datetime.now().strftime('%H:%M:%S')
        
        if msg_type == 'purchase_order':
            log(f"📥 NEW PURCHASE ORDER from {sender}")
            log(f"    PO Number: {payload.get('po_number')}")
            log(f"    Amount: ${payload.get('amount'):,}")
            log(f"    Item: {payload.get('item')}")
            log(f"    [Adding to production queue...]")
            self.production_queue.append(payload)
            
        elif msg_type == 'lc_issued':
            log(f"📥 Letter of Credit received from {sender}")
            log(f"    LC Number: {payload.get('lc_number')}")
            log(f"    Payment secured - production authorized")
            
        elif msg_type == 'tracking_update':
            log(f"📍 Shipment location update from {sender}")
            log(f"    Current: {payload.get('location')}")
            
        else:
            log(f"📨 Message from {sender}: {msg_type}")
        
        self.transactions.append({
            'time': timestamp,
            'from': sender,
            'type': msg_type,
            'payload': payload
        })
    
    def acknowledge_po(self, po_ref: str):
        """Send acknowledgment for Purchase Order"""
        log(f"📤 Sending ACK for PO {po_ref}")
        log(f"    Status: ACCEPTED")
        log(f"    Production slot: CONFIRMED")
        return True
    
    def create_shipment(self, ship_data: dict):
        """Create shipment notification"""
        log(f"📤 Creating shipment")
        log(f"    Ship ID: {ship_data.get('ship_id')}")
        log(f"    Container: {ship_data.get('container')}")
        log(f"    Notifying: acme_corp, global_ship")
        return True
    
    def send_invoice(self, invoice_data: dict):
        """Send invoice to buyer"""
        log(f"📤 Sending invoice")
        log(f"    Invoice #: {invoice_data.get('invoice_number')}")
        log(f"    Amount: ${invoice_data.get('amount'):,}")
        log(f"    Due: {invoice_data.get('due_date')}")
        return True
    
    def get_status(self) -> dict:
        """Get process status"""
        return {
            'company': self.COMPANY_ID,
            'channel': self.CHANNEL_HASH,
            'messages_received': self.message_count,
            'production_queue': len(self.production_queue),
            'role': self.ROLE
        }
    
    def shutdown(self):
        """Graceful shutdown"""
        log("")
        log("═══════════════════════════════════════════════════")
        log("SHUTDOWN SUMMARY")
        log("═══════════════════════════════════════════════════")
        log(f"Total messages processed: {self.message_count}")
        log(f"Production queue items: {len(self.production_queue)}")
        log("TechSupplier Ltd ERP Process stopped")
        self.running = False


def main():
    """Main entry point"""
    import argparse
    parser = argparse.ArgumentParser(description='TechSupplier Ltd ERP Process')
    parser.add_argument('--interactive', '-i', action='store_true', help='Interactive mode')
    args = parser.parse_args()
    
    process = TechSupplierProcess()
    
    if args.interactive:
        log("Interactive mode - Type commands:")
        log("  ack <po_ref>        - Acknowledge PO")
        log("  ship <id> <container> - Create shipment")
        log("  invoice <amount>    - Send invoice")
        log("  status              - Show status")
        log("  quit                - Exit")
        log("")
        
        while process.running:
            try:
                cmd = input("TechSupplier> ").strip().split()
                if not cmd:
                    continue
                
                if cmd[0] == 'ack' and len(cmd) >= 2:
                    process.acknowledge_po(cmd[1])
                elif cmd[0] == 'ship' and len(cmd) >= 3:
                    process.create_shipment({
                        'ship_id': cmd[1],
                        'container': cmd[2]
                    })
                elif cmd[0] == 'invoice' and len(cmd) >= 2:
                    process.send_invoice({
                        'invoice_number': f'INV-{int(time.time())}',
                        'amount': float(cmd[1]),
                        'due_date': 'Net 30'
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
