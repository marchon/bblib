#!/usr/bin/env python3
"""
GlobalShip Logistics - Shipping Company Executable

Role: Transportation and tracking
Channel: 0x648d088791ca983c (SHA-256 hash of 'global_ship')

Theory of Constraints:
- Throughput: Shipping capacity (containers/vessels)
- Constraint: Port congestion
- Drum: Vessel schedule
"""

import sys
import time
import json
from datetime import datetime

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] [GlobalShip] {msg}")

class GlobalShipProcess:
    """GlobalShip Logistics ERP Process"""
    
    COMPANY_ID = 'global_ship'
    CHANNEL_HASH = '0x648d088791ca983c'
    ROLE = 'shipper'
    
    def __init__(self):
        self.running = True
        self.message_count = 0
        self.transactions = []
        self.active_shipments = {}
        log(f"Starting GlobalShip Logistics ERP Process")
        log(f"Channel Hash: {self.CHANNEL_HASH}")
        log(f"Role: {self.ROLE}")
        
    def run(self):
        """Main process loop"""
        log("═══════════════════════════════════════════════════")
        log("GLOBALSHIP LOGISTICS - TRANSPORTATION & TRACKING")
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
        
        if msg_type == 'shipment_created':
            log(f"📥 NEW SHIPMENT from {sender}")
            log(f"    Ship ID: {payload.get('ship_id')}")
            log(f"    Container: {payload.get('container')}")
            log(f"    [Adding to tracking system...]")
            self.active_shipments[payload.get('ship_id')] = {
                'container': payload.get('container'),
                'status': 'in_transit',
                'location': 'Shanghai Port'
            }
            
        else:
            log(f"📨 Message from {sender}: {msg_type}")
        
        self.transactions.append({
            'time': timestamp,
            'from': sender,
            'type': msg_type,
            'payload': payload
        })
    
    def send_tracking_update(self, tracking_data: dict):
        """Send tracking update to relevant parties"""
        ship_id = tracking_data.get('tracking_id')
        log(f"📤 Sending tracking update")
        log(f"    Ship ID: {ship_id}")
        log(f"    Location: {tracking_data.get('location')}")
        log(f"    Status: {tracking_data.get('vessel_status')}")
        
        # Update internal tracking
        if ship_id in self.active_shipments:
            self.active_shipments[ship_id]['location'] = tracking_data.get('location')
        
        return True
    
    def get_status(self) -> dict:
        """Get process status"""
        return {
            'company': self.COMPANY_ID,
            'channel': self.CHANNEL_HASH,
            'messages_received': self.message_count,
            'active_shipments': len(self.active_shipments),
            'role': self.ROLE
        }
    
    def shutdown(self):
        """Graceful shutdown"""
        log("")
        log("═══════════════════════════════════════════════════")
        log("SHUTDOWN SUMMARY")
        log("═══════════════════════════════════════════════════")
        log(f"Total messages processed: {self.message_count}")
        log(f"Active shipments: {len(self.active_shipments)}")
        log("GlobalShip Logistics ERP Process stopped")
        self.running = False


def main():
    """Main entry point"""
    import argparse
    parser = argparse.ArgumentParser(description='GlobalShip Logistics ERP Process')
    parser.add_argument('--interactive', '-i', action='store_true', help='Interactive mode')
    args = parser.parse_args()
    
    process = GlobalShipProcess()
    
    if args.interactive:
        log("Interactive mode - Type commands:")
        log("  track <ship_id> <location> - Send tracking update")
        log("  status                     - Show status")
        log("  quit                       - Exit")
        log("")
        
        while process.running:
            try:
                cmd = input("GlobalShip> ").strip().split()
                if not cmd:
                    continue
                
                if cmd[0] == 'track' and len(cmd) >= 3:
                    process.send_tracking_update({
                        'tracking_id': cmd[1],
                        'location': ' '.join(cmd[2:]),
                        'vessel_status': 'ON_SCHEDULE'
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
