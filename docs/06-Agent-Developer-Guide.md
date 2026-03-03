# Babblib: Agent Developer Guide

## Building Intelligent Agents on the Babblib Platform

This guide is for developers creating autonomous agents, bots, and automated workflows that interact with the Babblib ecosystem.

---

## Agent Architecture Overview

### What is a Babblib Agent?

An **agent** is an autonomous software entity that:
- Monitors Babblib events via MQTT/Webhooks
- Makes decisions based on business rules or ML models
- Takes actions through Babblib APIs
- Maintains state and learns from outcomes

```
┌─────────────────────────────────────────────────────────────┐
│                    BABBLIB PLATFORM                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐    │
│  │Equipment │  │Shipment  │  │Document  │  │Timestamp │    │
│  │  Events  │  │  Events  │  │  Events  │  │  Events  │    │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘    │
└───────┼─────────────┼─────────────┼─────────────┼──────────┘
        │             │             │             │
        └─────────────┴──────┬──────┴─────────────┘
                             │
                    ┌────────┴────────┐
                    │  MQTT/Webhooks  │
                    │  Event Stream   │
                    └────────┬────────┘
                             │
        ┌────────────────────┼────────────────────┐
        │                    │                    │
   ┌────┴────┐          ┌────┴────┐         ┌────┴────┐
   │ Customs │          │  ITAD   │         │Fraud    │
   │  Agent  │          │  Agent  │         │Detection│
   │         │          │         │         │  Agent  │
   └────┬────┘          └────┬────┘         └────┬────┘
        │                    │                    │
        └────────────────────┼────────────────────┘
                             │
                    ┌────────┴────────┐
                    │   Babblib API   │
                    │  (Actions/Write)│
                    └─────────────────┘
```

---

## Getting Started

### 1. Agent Registration

```python
import babblib
from babblib.agent import Agent, AgentRole

# Register your agent
agent = babblib.agent.register(
    name="customs-classifier",
    description="Automatically classifies and routes customs declarations",
    role=AgentRole.PROCESSOR,  # Can read and write
    permissions=[
        "shipment:read",
        "customs:write",
        "document:read"
    ],
    webhook_endpoint="https://your-agent.babblib.io/webhook",
    owner="your-company-id"
)

print(f"Agent ID: {agent.id}")
print(f"API Key: {agent.api_key}")  # Store securely!
```

### 2. Event Subscription

```python
from babblib.mqtt import MQTTClient

class CustomsAgent:
    def __init__(self):
        self.client = MQTTClient(
            agent_id="customs-classifier",
            api_key=os.environ['AGENT_API_KEY']
        )
    
    def on_shipment_created(self, event):
        """Handle new shipment events"""
        shipment = event.payload
        
        # Your logic here
        if self.requires_customs_review(shipment):
            self.request_documents(shipment)
    
    def start(self):
        self.client.subscribe(
            topics=["shipment.created"],
            handler=self.on_shipment_created
        )
        self.client.loop_forever()

if __name__ == "__main__":
    agent = CustomsAgent()
    agent.start()
```

### 3. Taking Actions

```python
    def approve_customs(self, shipment_id):
        """Approve shipment through customs"""
        result = self.client.api.customs.process(
            shipment_id=shipment_id,
            decision="ACCEPT",
            notes="Automatically approved by customs-classifier agent",
            agent_id=self.agent_id  # Tracks that agent performed action
        )
        
        # Result includes Verae timestamp
        print(f"Approved at: {result.vera_timestamp}")
        return result
```

---

## Agent Types & Patterns

### Pattern 1: Event Processor

**Use Case**: Automatically process customs declarations

```python
class CustomsProcessorAgent(Agent):
    """
    Automatically processes low-risk customs declarations
    and escalates high-risk ones for human review
    """
    
    def on_customs_declaration(self, event):
        declaration = event.payload
        
        # Risk scoring
        risk_score = self.calculate_risk(declaration)
        
        if risk_score < 0.3:
            # Auto-approve low risk
            self.approve(declaration)
            
        elif risk_score < 0.7:
            # Request additional docs
            self.request_documents(declaration)
            
        else:
            # Escalate to human
            self.escalate(declaration, reason="High risk score")
    
    def calculate_risk(self, declaration):
        # Your risk model
        risk = 0.0
        
        # Factor 1: Origin country
        if declaration.origin_country in HIGH_RISK_COUNTRIES:
            risk += 0.3
        
        # Factor 2: Equipment type
        if declaration.equipment_type in SENSITIVE_TYPES:
            risk += 0.2
        
        # Factor 3: Value
        if declaration.value > 100000:
            risk += 0.2
        
        return min(risk, 1.0)
```

### Pattern 2: Monitor/Alert

**Use Case**: Alert on SLA breaches or anomalies

```python
class SLAMonitorAgent(Agent):
    """
    Monitors ITAD processing times and alerts on SLA breaches
    """
    
    def __init__(self):
        self.sla_thresholds = {
            'customs_clearance': timedelta(hours=48),
            'drive_extraction': timedelta(hours=24),
            'data_destruction': timedelta(days=7)
        }
    
    def on_status_update(self, event):
        equipment_id = event.payload['equipment_id']
        new_status = event.payload['status']
        timestamp = event.payload['timestamp']
        
        # Check if this transition meets SLA
        history = self.get_equipment_history(equipment_id)
        
        if new_status == 'customs_cleared':
            time_in_customs = timestamp - history['shipped_at']
            
            if time_in_customs > self.sla_thresholds['customs_clearance']:
                self.alert(
                    severity='warning',
                    message=f"Customs SLA breach: {equipment_id}",
                    context={
                        'equipment_id': equipment_id,
                        'time_in_customs': str(time_in_customs),
                        'sla': str(self.sla_thresholds['customs_clearance'])
                    }
                )
```

### Pattern 3: Orchestrator

**Use Case**: Coordinate multi-step workflows

```python
class ITADWorkflowOrchestrator(Agent):
    """
    Orchestrates the complete ITAD workflow from receipt to resale
    """
    
    WORKFLOW_STATES = [
        'received_at_facility',
        'inspection_complete',
        'drives_extracted',
        'data_destruction_complete',
        'certified',
        'graded',
        'listed_for_sale'
    ]
    
    def on_equipment_received(self, event):
        equipment = event.payload
        
        # Start workflow
        workflow_id = self.start_workflow(
            equipment_id=equipment['serial_number'],
            steps=self.WORKFLOW_STATES
        )
        
        # Trigger next step
        self.trigger_inspection(equipment)
    
    def on_inspection_complete(self, event):
        inspection = event.payload
        equipment_id = inspection['equipment_id']
        
        if inspection['grade'] == 'F':
            # Scrap instead of resale
            self.update_workflow(equipment_id, path='disposal')
            self.schedule_disassembly(equipment_id)
        else:
            # Continue to extraction
            self.update_workflow(equipment_id, step='inspection_complete')
            self.trigger_drive_extraction(equipment_id)
    
    def on_destruction_certified(self, event):
        certificate = event.payload
        
        # Auto-grade based on condition
        grade = self.auto_grade(certificate['equipment_id'])
        
        # Update inventory
        self.add_to_inventory(
            equipment_id=certificate['equipment_id'],
            grade=grade,
            destruction_certified=True
        )
```

### Pattern 4: Predictive Agent

**Use Case**: Predict delays and optimize workflows

```python
class DelayPredictionAgent(Agent):
    """
    Predicts customs delays and suggests proactive actions
    """
    
    def __init__(self):
        self.model = load_model('customs_delay_predictor.pkl')
    
    def on_shipment_created(self, event):
        shipment = event.payload
        
        # Extract features
        features = {
            'origin_country': shipment['from_company']['country'],
            'destination_country': shipment['to_company']['country'],
            'equipment_types': [e['type'] for e in shipment['equipment']],
            'declared_value': shipment['value'],
            'carrier': shipment['carrier'],
            'day_of_week': datetime.now().weekday(),
            'historical_delays': self.get_historical_delays(
                shipment['from_company']['country'],
                shipment['to_company']['country']
            )
        }
        
        # Predict delay probability
        delay_prob = self.model.predict_proba(features)[0][1]
        
        if delay_prob > 0.7:
            # Proactive action
            self.recommend_action(
                shipment_id=shipment['id'],
                action='upload_documents_early',
                reason=f"{delay_prob:.0%} chance of customs delay"
            )
            
            # Notify relevant parties
            self.notify(
                recipients=[shipment['from_company'], shipment['to_company']],
                message="High probability of customs delay. Recommend early document submission."
            )
```

---

## Agent Communication

### Agent-to-Agent Messaging

```python
# Agent A sends message to Agent B
message = {
    'from_agent': 'customs-classifier',
    'to_agent': 'fraud-detector',
    'message_type': 'SUSPICIOUS_ACTIVITY',
    'payload': {
        'shipment_id': 'SHIP-001',
        'reason': 'Unusual routing pattern',
        'confidence': 0.85
    },
    'timestamp': datetime.utcnow().isoformat()
}

self.client.send_agent_message(message)

# Agent B receives and responds
class FraudDetectionAgent(Agent):
    def on_agent_message(self, message):
        if message['message_type'] == 'SUSPICIOUS_ACTIVITY':
            # Investigate
            investigation_result = self.investigate(message['payload'])
            
            # Reply
            self.reply_to_agent(
                original_message=message,
                response={
                    'action': 'HOLD_SHIPMENT' if investigation_result.fraudulent else 'CONTINUE',
                    'evidence': investigation_result.evidence
                }
            )
```

### Multi-Agent Coordination

```python
class AgentCoordinationProtocol:
    """
    Protocol for coordinating multiple agents on complex workflows
    """
    
    def coordinate_destruction_job(self, equipment_id):
        # Phase 1: Quorum agreement
        agents = ['scheduling-agent', 'compliance-agent', 'capacity-agent']
        
        proposals = {}
        for agent in agents:
            proposal = self.request_proposal(agent, equipment_id)
            proposals[agent] = proposal
        
        # Phase 2: Consensus
        agreed_schedule = self.find_consensus(proposals)
        
        # Phase 3: Commit
        for agent in agents:
            self.instruct_agent(agent, 'COMMIT', agreed_schedule)
        
        return agreed_schedule
```

---

## State Management

### Persistent State

```python
from babblib.agent.state import AgentState

class StatefulAgent(Agent):
    def __init__(self):
        self.state = AgentState(
            agent_id=self.id,
            backend='redis'  # or 'postgres', 'dynamodb'
        )
    
    def on_destruction_started(self, event):
        drive_id = event.payload['drive_id']
        
        # Track in-flight destructions
        self.state.set(
            key=f"destruction:{drive_id}",
            value={
                'started_at': event.timestamp,
                'estimated_completion': event.payload['estimated_duration'],
                'status': 'in_progress'
            },
            ttl=86400  # Expire after 24 hours
        )
    
    def on_destruction_completed(self, event):
        drive_id = event.payload['drive_id']
        
        # Retrieve and update
        record = self.state.get(f"destruction:{drive_id}")
        record['completed_at'] = event.timestamp
        record['status'] = 'complete'
        record['actual_duration'] = (
            event.timestamp - record['started_at']
        )
        
        self.state.set(f"destruction:{drive_id}", record)
        
        # Analytics
        self.update_average_destruction_time(record['actual_duration'])
```

### Event Sourcing

```python
class EventSourcedAgent(Agent):
    """
    Rebuilds state from event history
    """
    
    def rebuild_state(self, equipment_id):
        """Rebuild equipment state from blockchain history"""
        events = self.client.get_equipment_history(equipment_id)
        
        state = EquipmentState()
        
        for event in events:
            state = self.apply_event(state, event)
        
        return state
    
    def apply_event(self, state, event):
        """Apply single event to state"""
        handlers = {
            'equipment_registered': self.apply_registration,
            'shipment_created': self.apply_shipment,
            'customs_cleared': self.apply_customs_clearance,
            'drive_extracted': self.apply_drive_extraction,
            'data_destruction_completed': self.apply_destruction
        }
        
        handler = handlers.get(event['type'])
        if handler:
            return handler(state, event['payload'])
        
        return state
```

---

## ML Model Integration

### Real-Time Inference

```python
import tensorflow as tf
from babblib.agent.ml import MLAgent

class AnomalyDetectionAgent(MLAgent):
    def __init__(self):
        super().__init__()
        self.model = tf.keras.models.load_model('anomaly_detector.h5')
        self.scaler = load_scaler('feature_scaler.pkl')
    
    def on_transaction(self, event):
        # Extract features
        features = self.extract_features(event.payload)
        
        # Normalize
        features_scaled = self.scaler.transform([features])
        
        # Predict
        anomaly_score = self.model.predict(features_scaled)[0][0]
        
        if anomaly_score > 0.8:
            # Anomaly detected
            self.flag_for_review(
                transaction_id=event.payload['id'],
                anomaly_score=anomaly_score,
                features=features
            )
    
    def extract_features(self, transaction):
        return [
            transaction['value'],
            len(transaction['equipment']),
            hash(transaction['from_company']) % 1000,  # Encoded
            datetime.fromisoformat(transaction['timestamp']).hour,
            self.historical_volume(transaction['from_company'])
        ]
```

### Model Retraining Pipeline

```python
class SelfImprovingAgent(MLAgent):
    def __init__(self):
        self.model_version = 1
        self.retrain_threshold = 1000  # New samples before retrain
        self.performance_threshold = 0.85
    
    def on_feedback(self, event):
        """Learn from human feedback"""
        prediction = event.payload['prediction']
        actual = event.payload['actual_outcome']
        
        # Store for retraining
        self.training_buffer.append({
            'features': prediction['features'],
            'label': actual,
            'timestamp': event.timestamp
        })
        
        # Check if retraining needed
        if len(self.training_buffer) >= self.retrain_threshold:
            self.retrain_model()
    
    def retrain_model(self):
        """Retrain model with new data"""
        # Prepare dataset
        X, y = self.prepare_dataset(self.training_buffer)
        
        # Train
        new_model = self.train_model(X, y)
        
        # Validate
        performance = self.evaluate(new_model)
        
        if performance > self.performance_threshold:
            # Deploy new model
            self.deploy_model(new_model)
            self.model_version += 1
            
            # Clear buffer
            self.training_buffer = []
            
            # Log
            self.log_event(
                type='model_updated',
                version=self.model_version,
                performance=performance
            )
```

---

## Testing Agents

### Unit Testing

```python
import pytest
from unittest.mock import Mock, patch

class TestCustomsAgent:
    @pytest.fixture
    def agent(self):
        return CustomsProcessorAgent()
    
    def test_low_risk_auto_approved(self, agent):
        # Arrange
        event = Mock()
        event.payload = {
            'origin_country': 'US',
            'equipment_type': 'Laptop',
            'value': 1000
        }
        
        agent.approve = Mock()
        
        # Act
        agent.on_customs_declaration(event)
        
        # Assert
        agent.approve.assert_called_once()
    
    def test_high_risk_escalated(self, agent):
        # Arrange
        event = Mock()
        event.payload = {
            'origin_country': 'XX',  # High risk
            'equipment_type': 'Server',
            'value': 500000
        }
        
        agent.escalate = Mock()
        
        # Act
        agent.on_customs_declaration(event)
        
        # Assert
        agent.escalate.assert_called_once()
```

### Integration Testing

```python
@pytest.mark.integration
class TestAgentIntegration:
    def test_end_to_end_workflow(self):
        """Test agent in sandbox environment"""
        
        # Start agent
        agent = CustomsProcessorAgent()
        agent.start()
        
        # Create test shipment
        shipment = babblib.sandbox.create_shipment(
            origin='US',
            destination='CA',
            value=5000
        )
        
        # Wait for processing
        time.sleep(2)
        
        # Verify agent action
        updated = babblib.sandbox.get_shipment(shipment.id)
        assert updated.customs_status == 'cleared'
        assert updated.processed_by_agent == agent.id
```

---

## Deployment

### Container Deployment

```dockerfile
# Dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY agent/ .

# Babblib agent configuration
ENV BABBLIB_AGENT_ID=${AGENT_ID}
ENV BABBLIB_API_KEY=${API_KEY}
ENV BABBLIB_ENVIRONMENT=production

CMD ["python", "-m", "agent.main"]
```

### Kubernetes Deployment

```yaml
# agent-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: customs-classifier-agent
spec:
  replicas: 3  # High availability
  selector:
    matchLabels:
      app: customs-agent
  template:
    metadata:
      labels:
        app: customs-agent
    spec:
      containers:
      - name: agent
        image: babblib/customs-agent:v1.2.3
        env:
        - name: BABBLIB_API_KEY
          valueFrom:
            secretKeyRef:
              name: babblib-secrets
              key: agent-api-key
        resources:
          requests:
            memory: "256Mi"
            cpu: "250m"
          limits:
            memory: "512Mi"
            cpu: "500m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 30
          periodSeconds: 10
```

---

## Best Practices

### 1. Idempotency

```python
def on_shipment_created(self, event):
    shipment_id = event.payload['id']
    
    # Check if already processed
    if self.state.get(f"processed:{shipment_id}"):
        logger.info(f"Shipment {shipment_id} already processed, skipping")
        return
    
    # Process
    self.process_shipment(event.payload)
    
    # Mark as processed
    self.state.set(f"processed:{shipment_id}", True)
```

### 2. Error Handling

```python
from tenacity import retry, stop_after_attempt, wait_exponential

class ResilientAgent(Agent):
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type(APIException)
    )
    def process_with_retry(self, event):
        return self.client.api.process_event(event)
    
    def on_event(self, event):
        try:
            self.process_with_retry(event)
        except Exception as e:
            # Send to dead letter queue
            self.dlq.publish({
                'event': event,
                'error': str(e),
                'timestamp': datetime.utcnow().isoformat()
            })
            
            # Alert
            self.alert_ops(f"Agent failed to process event: {e}")
```

### 3. Observability

```python
from prometheus_client import Counter, Histogram, Gauge

class ObservableAgent(Agent):
    # Metrics
    events_processed = Counter('agent_events_total', 'Events processed', ['event_type'])
    processing_time = Histogram('agent_processing_seconds', 'Time spent processing')
    active_jobs = Gauge('agent_active_jobs', 'Currently processing jobs')
    
    @processing_time.time()
    def on_event(self, event):
        self.active_jobs.inc()
        
        try:
            self.process(event)
            self.events_processed.labels(event_type=event.type).inc()
        finally:
            self.active_jobs.dec()
```

---

## Agent Marketplace

### Publishing Your Agent

```python
# Submit to Babblib Agent Marketplace
babblib.marketplace.publish(
    agent_id="customs-classifier-v2",
    name="Advanced Customs Classifier",
    description="ML-powered customs risk scoring with 95% accuracy",
    category="customs",
    pricing={
        'model': 'per_transaction',
        'price': 0.01  # $0.01 per classification
    },
    capabilities=[
        'risk_scoring',
        'document_request',
        'auto_approval'
    ],
    requirements={
        'min_babblib_version': '2.0',
        'permissions': ['customs:read', 'customs:write']
    }
)
```

### Installing Agents

```bash
# CLI installation
babblib agent install customs-classifier

# Programmatic
client.agents.install('customs-classifier', config={
    'auto_approve_threshold': 0.3,
    'escalation_threshold': 0.7
})
```

---

*Document Version: 1.0*  
*SDK Version: 2.1.0*  
*Support: dev-support@babblib.io*  
*Last Updated: 2024-02-25*
