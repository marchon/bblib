# Theory of Constraints (TOC) Integration Guide

## Overview

This ERP system implements **Eliyahu Goldratt's Theory of Constraints** to manage the distributed supply chain. TOC provides a framework for identifying and managing bottlenecks in any system.

## Core TOC Concepts Applied

### 1. Throughput
**Definition**: The rate at which the system generates money through sales.

**In Our ERP**:
```python
# System throughput - successful transactions per second
throughput = successful_transactions / elapsed_time

# Company throughput - messages processed per second
company_throughput = messages_processed / processing_time
```

**Metrics Tracked**:
- Transactions per second (system level)
- Messages per second (company level)
- Value per second (financial throughput)

### 2. Inventory
**Definition**: Money invested in things intended to be sold.

**In Our ERP**:
```python
# Buffer size - pending messages in queue
inventory = mailbox_queue_size

# Pending transactions
pending = len(pending_transactions)
```

**Metrics Tracked**:
- Message queue size per company
- Pending transaction count
- Average buffer size over time

### 3. Operating Expense
**Definition**: Money spent to turn inventory into throughput.

**In Our ERP**:
```python
# Processing cost
opex = processing_time * cost_per_second
```

**Metrics Tracked**:
- Processing time per message
- Computational resources used

### 4. The Five Focusing Steps

#### Step 1: Identify the Constraint
**Implementation**:
```python
def identify_bottleneck(channels):
    # Find company with lowest throughput
    min_throughput = infinity
    bottleneck = None
    
    for company_id, channel in channels.items():
        throughput = channel.get_throughput()
        if throughput < min_throughput:
            min_throughput = throughput
            bottleneck = company_id
    
    return bottleneck
```

**Output**:
```
🔴 CONSTRAINT (Bottleneck): customs_pro
   This company limits overall system throughput
```

#### Step 2: Exploit the Constraint
**Implementation**: Ensure bottleneck resource is fully utilized
```python
# Prioritize messages to bottleneck
# Don't let bottleneck wait for work
if company_id == bottleneck:
    process_immediately(message)
```

#### Step 3: Subordinate Everything Else
**Implementation**: Other companies pace themselves to bottleneck
```python
# If bottleneck can handle 10 msg/s, others should too
max_rate = bottleneck_throughput
for company in companies:
    if company != bottleneck:
        company.throttle_to(max_rate)
```

#### Step 4: Elevate the Constraint
**Implementation**: Increase bottleneck capacity
```
📋 TOC RECOMMENDATION (Step 4: Elevate)
    - Increase capacity at customs_pro
      Options: 
      * Add resources (more customs agents)
      * Optimize process (automated clearance)
      * Parallel processing (multiple inspectors)
```

#### Step 5: Return to Step 1
Continuously monitor and improve.

## The Drum-Buffer-Rope Mechanism

### Drum
**Purpose**: Sets the pace for the entire system.

**Implementation**:
```python
class CompanyExecutable:
    def _process_loop(self):
        while self.running:
            # Wait for messages (pull-based)
            message = self.broker.get_message(timeout=0.1)
            
            if message:
                self._handle_message(message)
                
            # TOC: Check drum beat every 5 seconds
            if time_since_last_check > 5.0:
                self._report_status()
```

**In Practice**:
- The "drum" is the company's message processing loop
- Regular heartbeat keeps system synchronized
- Metrics reported at consistent intervals

### Buffer
**Purpose**: Protects throughput from disruption.

**Implementation**:
```python
class CompanyChannel:
    def __init__(self):
        self.mailbox = queue.Queue()  # The buffer
        self.buffer_size_history = deque(maxlen=100)
    
    def get_average_buffer_size(self):
        return sum(self.buffer_size_history) / len(self.buffer_size_history)
```

**In Practice**:
- Message queue acts as buffer
- Monitors buffer growth (indicates constraint)
- Alerts when buffer grows too fast

### Rope
**Purpose**: Pulls work through the system.

**Implementation**:
```python
def get_message(company_id, timeout):
    """Pull-based message retrieval (rope)"""
    channel = channels[company_id]
    
    # Block until message available (pull)
    message = channel.mailbox.get(timeout=timeout)
    
    return message
```

**In Practice**:
- Companies pull messages when ready
- No push overload
- Natural backpressure mechanism

## Hash-Based Channel Routing

### Channel Assignment
```python
def _compute_channel_hash(company_id: str) -> str:
    """Deterministic channel assignment"""
    hash_value = sha256(company_id.encode()).hexdigest()[:16]
    return f"0x{hash_value}"

# Results:
# acme_corp       → 0xcca8c7942f8c15a2
# tech_supplier   → 0x0dcc5588803b6609
# global_ship     → 0x648d088791ca983c
# pacific_finance → 0xc734e604a5a25385
# customs_pro     → 0x842c04ce8a2d8ace
```

### Message Routing
```
Message from Acme Corp:
  Sender: 0xcca8c7942f8c15a2
  Recipients: [0x0dcc5588803b6609]  # TechSupplier
  
Broker routes to TechSupplier's mailbox
```

## Bottleneck Detection Algorithm

```python
def is_bottleneck(self, threshold_ratio: float = 0.5) -> bool:
    """
    Detect if this channel is a bottleneck
    
    A bottleneck shows:
    1. High buffer growth rate
    2. Low throughput relative to input
    3. Increasing queue depth
    """
    if len(self.buffer_size_history) < 10:
        return False
    
    # Calculate growth rate
    recent = list(self.buffer_size_history)[-10:]
    growth_rate = recent[-1] - recent[0]
    
    # If queue growing by more than 5 messages, it's a bottleneck
    is_bottleneck = growth_rate > 5
    
    return is_bottleneck
```

## Visualizing the System

### Normal Operation
```
Acme Corp:      [░░░░░░░░░░] 10 msg/s  ✓
TechSupplier:   [░░░░░░░░░░] 12 msg/s  ✓
GlobalShip:     [░░░░░░░░░░] 8 msg/s   ✓
PacificFinance: [░░░░░░░░░░] 9 msg/s   ✓
CustomsPro:     [░░░░░░░░░░] 11 msg/s  ✓

System: 🟢 Healthy - No constraints
```

### Bottleneck Detected
```
Acme Corp:      [░░░░░░░░░░] 10 msg/s  ✓
TechSupplier:   [░░░░░░░░░░] 12 msg/s  ✓
GlobalShip:     [▓▓▓▓▓▓▓░░░] 3 msg/s   ⚠️ BUFFER GROWING
PacificFinance: [░░░░░░░░░░] 9 msg/s   ✓
CustomsPro:     [░░░░░░░░░░] 11 msg/s  ✓

System: 🔴 Constraint at GlobalShip
        Throughput limited to 3 msg/s
```

## Performance Metrics

### Throughput Calculation
```
Throughput = Messages Processed / Time

Example:
  Messages processed: 100
  Time elapsed: 10 seconds
  Throughput: 10 msg/s
```

### Buffer Utilization
```
Buffer Utilization = Current Size / Max Size

Example:
  Current queue: 45 messages
  Max capacity: 100 messages
  Utilization: 45%
```

### Drum Beat
```
Drum Beat = Average time between blocks

Example:
  Block 1: 10:00:00
  Block 2: 10:00:02
  Block 3: 10:00:04
  Drum Beat: 2 seconds
```

## Optimization Strategies

### When Bottleneck Detected

1. **Immediate (Exploit)**:
   - Ensure bottleneck never starves
   - Prioritize bottleneck's work queue
   - Remove non-essential work

2. **Short-term (Subordinate)**:
   - Other companies pace to bottleneck
   - Reduce upstream production
   - Add buffer before bottleneck

3. **Long-term (Elevate)**:
   - Add resources to bottleneck
   - Optimize bottleneck process
   - Automate bottleneck tasks
   - Parallel processing

4. **Strategic**:
   - Re-architect to eliminate bottleneck
   - Outsource bottleneck function
   - Technology upgrade

## Code Example: TOC Monitoring

```python
class TheoryOfConstraintsMetrics:
    def monitor_and_alert(self):
        """Continuous monitoring with alerts"""
        
        # Check every 5 seconds
        while running:
            time.sleep(5)
            
            # Step 1: Identify constraint
            bottleneck = self.identify_bottleneck(channels)
            
            if bottleneck:
                # Alert: Constraint found
                alert(f"Constraint at {bottleneck}")
                
                # Step 2: Exploit
                prioritize(bottleneck)
                
                # Step 3: Subordinate
                for company in companies:
                    if company != bottleneck:
                        company.throttle_to(bottleneck.throughput)
                
                # Step 4: Recommend elevation
                recommend_elevation(bottleneck)
```

## Integration with ERP

### Transaction Flow with TOC

```
1. Acme creates PO
   └─► TOC: Check if Acme is constraint
   
2. TechSupplier receives PO
   └─► TOC: Update TechSupplier metrics
   
3. TechSupplier processes PO
   └─► TOC: Measure processing time
   
4. TechSupplier sends ACK
   └─► TOC: Calculate throughput
   
5. [Continues...]

At each step:
  - Measure throughput
  - Update buffer sizes
  - Check for bottlenecks
  - Alert if constraint detected
```

## Summary

The TOC integration provides:

1. **Visibility**: Real-time metrics on system performance
2. **Focus**: Clear identification of constraints
3. **Optimization**: Data-driven capacity planning
4. **Predictability**: Understanding system limits
5. **Continuous Improvement**: Framework for ongoing optimization

## References

- Goldratt, E. M. (1984). *The Goal*
- Goldratt, E. M. (1997). *Critical Chain*
- Goldratt, E. M. (1999). *Theory of Constraints*

## Running the Demo

```bash
# Run with TOC monitoring
python3 channel_broker.py

# Run orchestrated version
python3 erp_orchestrator.py

# Run individual companies
python3 company_acme.py
python3 company_tech.py
python3 company_shipper.py
python3 company_bank.py
python3 company_customs.py
```
