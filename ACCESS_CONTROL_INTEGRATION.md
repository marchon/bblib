# Access Control Models Integration Guide

This guide explains how to integrate RBAC, ABAC, and ReBAC with the Babblib validation server architecture.

## Overview

The `access_control_models.py` module provides three complementary access control paradigms:

| Model | Best For | Decisions Based On |
|-------|----------|-------------------|
| **RBAC** | Role hierarchies, org charts | User roles |
| **ABAC** | Fine-grained, context-aware policies | User, resource, environment attributes |
| **ReBAC** | Collaboration, sharing, relationships | Relationships between entities |

## Quick Start

### 1. Basic RBAC Setup

```python
from access_control_models import RBACManager, Permission

# Create RBAC manager
rbac = RBACManager()

# Create custom roles
rbac.create_role(Role(
    name='data_scientist',
    permissions={Permission.READ, Permission.WRITE},
    description='Can read and analyze data'
))

# Assign roles to users
rbac.assign_role('alice', 'admin')
rbac.assign_role('bob', 'data_scientist')
rbac.assign_role('carol', 'viewer')

# Check permissions
if rbac.check_permission('bob', Permission.WRITE):
    print("Bob can write data")
```

### 2. ABAC Setup

```python
from access_control_models import ABACManager, SubjectAttributes, ResourceAttributes

abac = ABACManager()

# Register a user with attributes
subject = SubjectAttributes(
    user_id='alice',
    department='Engineering',
    clearance_level='secret',
    roles=['developer', 'admin'],
    auth_method='certificate',
    device_trust_level='high'
)
abac.register_subject(subject)

# Register a resource
resource = ResourceAttributes(
    data_id='nuclear_designs.pdf',
    classification='secret',
    owner_id='alice',
    department='Engineering',
    created_at=datetime.now(),
    data_type='document'
)
abac.register_resource(resource)

# Check authorization
allowed, reason, policies = abac.authorize(
    'alice', 
    'nuclear_designs.pdf', 
    'read'
)
```

### 3. ReBAC Setup

```python
from access_control_models import ReBACManager, Relationship

rebac = ReBACManager()

# Alice owns the document
rebac.add_relationship(Relationship(
    subject_id='alice',
    relation='owner',
    object_id='project_x_data',
    object_type='data'
))

# Alice shares with Bob as editor
rebac.share('alice', 'project_x_data', 'bob', 'editor')

# Bob can now access
allowed, reason = rebac.authorize('bob', 'project_x_data', 'write')
```

## Integration with Validation Server

### Full Integration Example

```python
from validation_server import ValidationServer
from access_control_models import HybridAccessControl, SubjectAttributes, ResourceAttributes

# Initialize both systems
validation_server = ValidationServer('certs/ca.crt', 'certs/ca.key')
access_control = HybridAccessControl()

# When a user registers...
def register_user(cert_pem: str, user_info: dict):
    # Parse certificate
    cert = x509.load_pem_x509_certificate(cert_pem.encode())
    fingerprint = cert.fingerprint(hashes.SHA256()).hex()
    
    # 1. Register with validation server
    reg_id = validation_server.directory.register_certificate(cert, user_info)
    
    # 2. Setup access control
    subject = SubjectAttributes(
        user_id=user_info['user_id'],
        department=user_info['department'],
        clearance_level=user_info['clearance_level'],
        roles=user_info.get('roles', [])
    )
    access_control.setup_user(
        user_info['user_id'],
        subject,
        user_info.get('roles', [])
    )
    
    return reg_id

# When data is encrypted...
def encrypt_data(data: bytes, owner_id: str, classification: str):
    # 1. Create resource attributes
    data_id = secrets.token_urlsafe(16)
    resource = ResourceAttributes(
        data_id=data_id,
        classification=classification,
        owner_id=owner_id,
        department=get_user_department(owner_id),
        created_at=datetime.now(),
        data_type='document'
    )
    
    # 2. Setup in access control
    access_control.setup_resource(data_id, resource, owner_id)
    
    # 3. Encrypt with validation server
    policy = AccessPolicy(min_clearance=classification)
    return validation_server.encrypt_data_with_policy(data, policy)

# When user requests access...
def request_access(user_id: str, data_id: str, cert_pem: str):
    # 1. Check access control
    env = EnvironmentAttributes.now(network_location='internal')
    auth_result = access_control.authorize(user_id, data_id, 'read', env)
    
    if not auth_result['allowed']:
        return {
            'error': 'access_denied',
            'reason': auth_result['final_reason'],
            'decisions': auth_result['decisions']
        }
    
    # 2. Issue session key from validation server
    session_key = validation_server.request_access(cert_pem, data_id)
    
    return {
        'success': True,
        'session_key': session_key,
        'authorized_by': auth_result['final_reason']
    }
```

## Use Cases

### Use Case 1: Corporate Document Sharing

**Requirements:**
- Employees can share documents with specific people
- Documents have classification levels
- Access restricted by department for sensitive docs
- Audit all access

**Solution:**
```python
# Setup
ac = HybridAccessControl()

# User has roles (RBAC) + attributes (ABAC)
ac.setup_user('bob', SubjectAttributes(
    user_id='bob',
    department='Engineering',
    clearance_level='secret',
    roles=['senior_engineer']
), ['editor'])

# Encrypt confidential document
doc_id = encrypt_data(
    data=design_spec,
    owner_id='alice',
    classification='confidential'
)

# Alice shares with Bob (ReBAC)
ac.rebac.share('alice', doc_id, 'bob', 'editor')

# Bob tries to access
result = ac.authorize('bob', doc_id, 'read')
# -> Allowed via ReBAC (explicit share)

# Dave (different department) tries to access
result = ac.authorize('dave', doc_id, 'read')
# -> Denied by ABAC (department mismatch for confidential)
```

### Use Case 2: Time-Based Access

**Requirements:**
- Contractors can only access during business hours
- No access from external networks
- Different clearance for different projects

**Solution:**
```python
# Add custom ABAC policy
from access_control_models import ABACPolicy

def contractor_time_check(subject, resource, env):
    if subject.employment_type == 'contractor':
        # Contractors: business hours only
        if not env.is_business_hours:
            return False
    return True

def network_check(subject, resource, env):
    # Secret data: internal network only
    if resource.classification == 'secret':
        return env.network_location == 'internal'
    return True

policy = ABACPolicy(
    name="contractor_restrictions",
    description="Contractors limited to business hours",
    actions=['read', 'write'],
    conditions=[contractor_time_check, network_check]
)
ac.abac.add_policy(policy)

# Check at 2 AM from VPN
env = EnvironmentAttributes(
    time_of_day=time(2, 0),
    is_business_hours=False,
    network_location='vpn'
)
result = ac.authorize('contractor_joe', 'secret_doc', 'read', env)
# -> Denied: outside business hours
```

### Use Case 3: Hierarchical Access

**Requirements:**
- Managers can access their team's data
- Auto-inherit permissions from role hierarchy

**Solution:**
```python
# Setup role hierarchy
ac.rbac.create_role(Role(
    name='engineering_manager',
    permissions={Permission.READ, Permission.WRITE, Permission.ADMIN},
    parent_role='editor',  # Inherits from editor
    description='Manages engineering team'
))

ac.rbac.assign_role('alice', 'engineering_manager')

# Alice automatically gets 'editor' permissions too
perms = ac.rbac.get_user_permissions('alice')
# -> {read, write, share, delete, admin}

# ReBAC: Alice manages team
for team_member in ['bob', 'carol']:
    ac.rebac.add_relationship(Relationship(
        subject_id=team_member,
        relation='member',
        object_id='engineering_team',
        object_type='group'
    ))

# Team data accessible to manager
ac.rebac.add_relationship(Relationship(
    subject_id='engineering_team',
    relation='has_access',
    object_id='team_metrics',
    object_type='data'
))
```

## Policy Examples

### ABAC Policy Library

```python
# Business Hours Only
def business_hours_only(subject, resource, env):
    if resource.classification in ['confidential', 'secret']:
        return env.is_business_hours
    return True

# Geo-fencing
def us_only(subject, resource, env):
    if resource.classification == 'secret':
        return env.geolocation and env.geolocation.startswith('US')
    return True

# Need-to-Know
def need_to_know(subject, resource, env):
    # Check if user is in project's need-to-know list
    return subject.user_id in resource.tags  # tags contain authorized users

# Device Trust
def trusted_device_only(subject, resource, env):
    if resource.classification == 'secret':
        return subject.device_trust_level == 'high'
    return True

# Two-Person Rule
def two_person_rule(subject, resource, env):
    """Require approval from another user for top secret"""
    if resource.classification == 'top_secret':
        # Check if another authorized user has also requested access
        return check_approval_pending(subject.user_id, resource.data_id)
    return True
```

## Flask Integration

```python
from flask import Flask, request, jsonify
from access_control_models import HybridAccessControl, EnvironmentAttributes

app = Flask(__name__)
ac = HybridAccessControl()

@app.route('/api/data/<data_id>/access', methods=['POST'])
def request_access(data_id):
    user_id = get_current_user_id()  # From session/cert
    
    # Build environment from request
    env = EnvironmentAttributes(
        time_of_day=datetime.now().time(),
        day_of_week=datetime.now().weekday(),
        is_business_hours=is_business_hours(),
        network_location=get_network_location(request),
        ip_address=request.remote_addr,
        threat_level=get_current_threat_level()
    )
    
    result = ac.authorize(user_id, data_id, 'read', env)
    
    if result['allowed']:
        # Issue decryption key
        return jsonify({
            'access': 'granted',
            'authorized_by': result['final_reason'],
            'key': issue_session_key(user_id, data_id)
        })
    else:
        return jsonify({
            'access': 'denied',
            'reason': result['final_reason'],
            'models_checked': list(result['decisions'].keys())
        }), 403

@app.route('/api/data/<data_id>/share', methods=['POST'])
def share_data(data_id):
    owner_id = get_current_user_id()
    data = request.get_json()
    target_user = data['user_id']
    relation = data.get('role', 'viewer')
    
    if ac.rebac.share(owner_id, data_id, target_user, relation):
        return jsonify({'success': True, 'shared_with': target_user})
    else:
        return jsonify({'error': 'Not authorized to share'}), 403
```

## Audit and Compliance

All access decisions are logged:

```python
# Query audit log
for entry in ac.audit_log:
    print(f"{entry['timestamp']}: {entry['user_id']} -> {entry['data_id']}")
    print(f"  Decision: {'ALLOWED' if entry['allowed'] else 'DENIED'}")
    print(f"  Reason: {entry['final_reason']}")
    print(f"  Models: {entry['decisions']}")

# Compliance report
def generate_compliance_report():
    denied_access = [e for e in ac.audit_log if not e['allowed']]
    by_user = {}
    for e in denied_access:
        uid = e['user_id']
        by_user[uid] = by_user.get(uid, 0) + 1
    
    return {
        'total_attempts': len(ac.audit_log),
        'denied_attempts': len(denied_access),
        'denial_rate': len(denied_access) / len(ac.audit_log),
        'top_denied_users': sorted(by_user.items(), key=lambda x: x[1], reverse=True)[:5]
    }
```

## Performance Considerations

| Model | Evaluation Speed | Memory Usage | Best Use |
|-------|-----------------|--------------|----------|
| RBAC | O(1) - hash lookup | Low | Primary check, high volume |
| ABAC | O(n) - policy count | Medium | Complex scenarios |
| ReBAC | O(m) - relationships | High (graph) | Collaboration features |

**Optimization Tips:**
1. Check RBAC first (fastest)
2. Cache ABAC policy results
3. Use lazy loading for ReBAC graph
4. Pre-compute role hierarchies

## Migration from Simple Policy

If you're currently using the basic `AccessPolicy` from `validation_server.py`:

```python
# Before (simple)
policy = AccessPolicy(
    min_clearance='secret',
    allowed_departments=['Engineering']
)

# After (hybrid)
# 1. Convert to ABAC attributes
subject = SubjectAttributes(
    user_id=user_id,
    department=user_attrs['department'],
    clearance_level=user_attrs['clearance_level'],
    roles=user_attrs['roles']
)
resource = ResourceAttributes(
    data_id=data_id,
    classification='secret',
    owner_id=owner_id,
    department='Engineering'
)

# 2. Use hybrid manager
ac = HybridAccessControl()
ac.abac.register_subject(subject)
ac.abac.register_resource(resource)

# 3. Evaluate
result = ac.authorize(user_id, data_id, 'read')
```

## Next Steps

1. **Try the demo:** `python access_control_models.py`
2. **Integrate with Flask:** Use the examples above
3. **Customize policies:** Add your organization-specific rules
4. **Add monitoring:** Track access patterns and anomalies
