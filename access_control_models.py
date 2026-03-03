#!/usr/bin/env python3
"""
Babblib Access Control Models

Implements multiple access control paradigms integrated with the
PKI-based encrypted data system:

1. RBAC (Role-Based Access Control)
   - Users assigned to roles
   - Roles have permissions
   - Simple, hierarchical

2. ABAC (Attribute-Based Access Control)
   - Decisions based on attributes of user, resource, environment
   - Fine-grained, context-aware
   - Policy evaluation at runtime

3. ReBAC (Relationship-Based Access Control)
   - Access based on relationships between entities
   - Graph-based permission model
   - Good for collaboration/document sharing

4. Hybrid Model
   - Combines RBAC + ABAC + ReBAC
   - Most flexible for complex scenarios
"""

import os
import sys
import json
from datetime import datetime, time
from typing import Dict, List, Optional, Set, Callable, Any, Union
from dataclasses import dataclass, field
from enum import Enum, auto
import fnmatch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from validation_server import ValidationServer, AccessPolicy, UserAttributes


# =============================================================================
# RBAC (Role-Based Access Control)
# =============================================================================

class Permission(Enum):
    """Standard permissions for encrypted data"""
    READ = "read"
    WRITE = "write"
    SHARE = "share"
    DELETE = "delete"
    ADMIN = "admin"


@dataclass
class Role:
    """A role with associated permissions"""
    name: str
    permissions: Set[Permission]
    description: str = ""
    parent_role: Optional[str] = None  # For role hierarchy
    
    def has_permission(self, permission: Permission) -> bool:
        """Check if role has a specific permission"""
        return permission in self.permissions


class RBACManager:
    """
    Role-Based Access Control Manager
    
    Classic RBAC model:
    - Users are assigned to roles
    - Roles have permissions  
    - Permissions determine what actions are allowed
    """
    
    def __init__(self):
        self.roles: Dict[str, Role] = {}
        self.user_roles: Dict[str, Set[str]] = {}  # user_id -> set of role names
        self._setup_default_roles()
    
    def _setup_default_roles(self):
        """Setup common organizational roles"""
        self.roles = {
            'viewer': Role(
                name='viewer',
                permissions={Permission.READ},
                description='Can read/view data'
            ),
            'editor': Role(
                name='editor',
                permissions={Permission.READ, Permission.WRITE},
                description='Can read and modify data'
            ),
            'contributor': Role(
                name='contributor',
                permissions={Permission.READ, Permission.WRITE, Permission.SHARE},
                description='Can read, write, and share data'
            ),
            'admin': Role(
                name='admin',
                permissions={Permission.READ, Permission.WRITE, Permission.SHARE, 
                           Permission.DELETE, Permission.ADMIN},
                description='Full access to data'
            ),
            'auditor': Role(
                name='auditor',
                permissions={Permission.READ},
                description='Read-only access for compliance'
            )
        }
    
    def create_role(self, role: Role) -> None:
        """Create a new role"""
        self.roles[role.name] = role
    
    def assign_role(self, user_id: str, role_name: str) -> bool:
        """Assign a role to a user"""
        if role_name not in self.roles:
            return False
        
        if user_id not in self.user_roles:
            self.user_roles[user_id] = set()
        
        self.user_roles[user_id].add(role_name)
        return True
    
    def revoke_role(self, user_id: str, role_name: str) -> bool:
        """Revoke a role from a user"""
        if user_id in self.user_roles and role_name in self.user_roles[user_id]:
            self.user_roles[user_id].remove(role_name)
            return True
        return False
    
    def get_user_permissions(self, user_id: str) -> Set[Permission]:
        """Get all permissions for a user (union of all roles)"""
        permissions = set()
        role_names = self.user_roles.get(user_id, set())
        
        for role_name in role_names:
            if role_name in self.roles:
                permissions.update(self.roles[role_name].permissions)
        
        return permissions
    
    def check_permission(self, user_id: str, permission: Permission) -> bool:
        """Check if user has a specific permission"""
        return permission in self.get_user_permissions(user_id)
    
    def get_role_hierarchy(self, role_name: str) -> List[str]:
        """Get role inheritance chain"""
        hierarchy = []
        current = role_name
        
        while current and current in self.roles:
            hierarchy.append(current)
            current = self.roles[current].parent_role
        
        return hierarchy


# =============================================================================
# ABAC (Attribute-Based Access Control)
# =============================================================================

@dataclass
class SubjectAttributes:
    """Attributes of the subject (user)"""
    user_id: str
    department: str
    clearance_level: str
    roles: List[str]
    location: Optional[str] = None
    employment_type: str = "full_time"  # full_time, contractor, intern
    manager_id: Optional[str] = None
    
    # Dynamic attributes
    auth_method: str = "password"  # password, mfa, certificate
    device_trust_level: str = "high"  # high, medium, low
    
    def to_dict(self) -> dict:
        return {
            'user_id': self.user_id,
            'department': self.department,
            'clearance_level': self.clearance_level,
            'roles': self.roles,
            'location': self.location,
            'employment_type': self.employment_type,
            'manager_id': self.manager_id,
            'auth_method': self.auth_method,
            'device_trust_level': self.device_trust_level
        }


@dataclass
class ResourceAttributes:
    """Attributes of the resource (encrypted data)"""
    data_id: str
    classification: str  # public, internal, confidential, secret, top_secret
    owner_id: str
    department: str
    created_at: datetime
    data_type: str  # document, database, image, etc.
    tags: List[str] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        return {
            'data_id': self.data_id,
            'classification': self.classification,
            'owner_id': self.owner_id,
            'department': self.department,
            'created_at': self.created_at.isoformat(),
            'data_type': self.data_type,
            'tags': self.tags
        }


@dataclass
class EnvironmentAttributes:
    """Environmental/contextual attributes"""
    time_of_day: time
    day_of_week: int  # 0=Monday, 6=Sunday
    is_business_hours: bool
    network_location: str  # internal, vpn, external
    ip_address: Optional[str] = None
    geolocation: Optional[str] = None
    threat_level: str = "low"  # low, medium, high
    
    @classmethod
    def now(cls, network_location: str = "internal") -> 'EnvironmentAttributes':
        """Create from current time"""
        now = datetime.now()
        hour = now.hour
        is_business = 9 <= hour < 17 and now.weekday() < 5
        
        return cls(
            time_of_day=now.time(),
            day_of_week=now.weekday(),
            is_business_hours=is_business,
            network_location=network_location
        )
    
    def to_dict(self) -> dict:
        return {
            'time_of_day': self.time_of_day.isoformat(),
            'day_of_week': self.day_of_week,
            'is_business_hours': self.is_business_hours,
            'network_location': self.network_location,
            'ip_address': self.ip_address,
            'geolocation': self.geolocation,
            'threat_level': self.threat_level
        }


@dataclass
class ABACPolicy:
    """
    ABAC Policy Rule
    
    A policy consists of conditions that must all be true for access to be granted.
    Each condition is a function that takes (subject, resource, environment) and returns bool.
    """
    name: str
    description: str
    actions: List[str]  # What actions this policy applies to (read, write, etc.)
    conditions: List[Callable[[SubjectAttributes, ResourceAttributes, EnvironmentAttributes], bool]]
    effect: str = "permit"  # permit or deny
    priority: int = 0  # Higher priority policies evaluated first
    
    def evaluate(self, subject: SubjectAttributes, resource: ResourceAttributes, 
                 environment: EnvironmentAttributes) -> bool:
        """Evaluate all conditions"""
        try:
            return all(condition(subject, resource, environment) for condition in self.conditions)
        except Exception as e:
            print(f"[ABAC] Policy evaluation error: {e}")
            return False


class ABACManager:
    """
    Attribute-Based Access Control Manager
    
    Makes access decisions based on attributes of:
    - Subject (user)
    - Resource (data)
    - Environment (context)
    """
    
    def __init__(self):
        self.policies: List[ABACPolicy] = []
        self.subject_attrs: Dict[str, SubjectAttributes] = {}
        self.resource_attrs: Dict[str, ResourceAttributes] = {}
        self._setup_default_policies()
    
    def _setup_default_policies(self):
        """Setup common ABAC policies"""
        
        # Policy 1: Clearance must be >= classification
        def clearance_check(subject, resource, env):
            levels = ['public', 'internal', 'confidential', 'secret', 'top_secret']
            subject_idx = levels.index(subject.clearance_level)
            resource_idx = levels.index(resource.classification)
            return subject_idx >= resource_idx
        
        policy1 = ABACPolicy(
            name="clearance_requirement",
            description="User clearance must be sufficient for data classification",
            actions=['read', 'write'],
            conditions=[clearance_check],
            priority=100
        )
        
        # Policy 2: Business hours only for confidential+ data
        def business_hours_check(subject, resource, env):
            if resource.classification in ['confidential', 'secret', 'top_secret']:
                return env.is_business_hours
            return True
        
        policy2 = ABACPolicy(
            name="business_hours",
            description="Confidential+ data only accessible during business hours",
            actions=['read', 'write'],
            conditions=[business_hours_check],
            priority=90
        )
        
        # Policy 3: Department match for secret data
        def department_check(subject, resource, env):
            if resource.classification == 'secret':
                return subject.department == resource.department
            return True
        
        policy3 = ABACPolicy(
            name="department_separation",
            description="Secret data only accessible within same department",
            actions=['read', 'write'],
            conditions=[department_check],
            priority=80
        )
        
        # Policy 4: VPN required for external access
        def vpn_check(subject, resource, env):
            if env.network_location == 'external':
                return False  # External access denied by default
            return True
        
        policy4 = ABACPolicy(
            name="network_security",
            description="External network access denied",
            actions=['read', 'write'],
            conditions=[vpn_check],
            effect="deny",
            priority=200  # High priority - deny takes precedence
        )
        
        # Policy 5: MFA required for top_secret
        def mfa_check(subject, resource, env):
            if resource.classification == 'top_secret':
                return subject.auth_method == 'mfa' or subject.auth_method == 'certificate'
            return True
        
        policy5 = ABACPolicy(
            name="mfa_requirement",
            description="MFA required for top secret data",
            actions=['read', 'write'],
            conditions=[mfa_check],
            priority=95
        )
        
        self.policies = [policy1, policy2, policy3, policy4, policy5]
        # Sort by priority (highest first)
        self.policies.sort(key=lambda p: p.priority, reverse=True)
    
    def add_policy(self, policy: ABACPolicy) -> None:
        """Add a new policy"""
        self.policies.append(policy)
        self.policies.sort(key=lambda p: p.priority, reverse=True)
    
    def register_subject(self, subject: SubjectAttributes) -> None:
        """Register a subject's attributes"""
        self.subject_attrs[subject.user_id] = subject
    
    def register_resource(self, resource: ResourceAttributes) -> None:
        """Register a resource's attributes"""
        self.resource_attrs[resource.data_id] = resource
    
    def authorize(self, user_id: str, data_id: str, action: str,
                  environment: Optional[EnvironmentAttributes] = None) -> tuple:
        """
        Authorize an action
        
        Returns: (allowed: bool, reason: str, matched_policies: list)
        """
        if environment is None:
            environment = EnvironmentAttributes.now()
        
        subject = self.subject_attrs.get(user_id)
        resource = self.resource_attrs.get(data_id)
        
        if not subject:
            return False, "Subject not found", []
        if not resource:
            return False, "Resource not found", []
        
        matched_policies = []
        
        for policy in self.policies:
            if action not in policy.actions:
                continue
            
            if policy.evaluate(subject, resource, environment):
                matched_policies.append(policy.name)
                
                if policy.effect == "deny":
                    return False, f"Denied by policy: {policy.name}", matched_policies
                elif policy.effect == "permit":
                    return True, f"Permitted by policy: {policy.name}", matched_policies
        
        # Default deny
        return False, "No matching policy (default deny)", matched_policies
    
    def get_applicable_policies(self, action: str) -> List[ABACPolicy]:
        """Get all policies applicable to an action"""
        return [p for p in self.policies if action in p.actions]


# =============================================================================
# ReBAC (Relationship-Based Access Control)
# =============================================================================

@dataclass
class Relationship:
    """A relationship between two entities"""
    subject_id: str
    relation: str  # owner, editor, viewer, manager, member, etc.
    object_id: str
    object_type: str  # data, group, organization, etc.
    created_at: datetime = field(default_factory=datetime.now)
    expires_at: Optional[datetime] = None
    
    def is_active(self) -> bool:
        """Check if relationship is still active"""
        if self.expires_at and datetime.now() > self.expires_at:
            return False
        return True


class ReBACManager:
    """
    Relationship-Based Access Control Manager
    
    Access is determined by relationships between entities.
    Good for:
    - Document collaboration
    - Social network features
    - Shared resources
    - Delegation
    
    Examples:
    - User is "owner" of Document
    - User is "editor" of Document
    - User is "member" of Group
    - Group has "access" to Resource
    """
    
    def __init__(self):
        self.relationships: Dict[str, List[Relationship]] = {}  # object_id -> relationships
        self.permission_graph: Dict[str, Dict[str, List[str]]] = {
            # Relation -> {actions}
            'owner': {'*': ['read', 'write', 'share', 'delete', 'admin']},
            'editor': {'*': ['read', 'write', 'share']},
            'viewer': {'*': ['read']},
            'manager': {'*': ['read', 'write', 'admin']},
            'member': {'group': ['read', 'contribute']},
            'admin': {'*': ['read', 'write', 'delete', 'admin']},
        }
    
    def add_relationship(self, relationship: Relationship) -> None:
        """Add a relationship"""
        obj_id = relationship.object_id
        if obj_id not in self.relationships:
            self.relationships[obj_id] = []
        self.relationships[obj_id].append(relationship)
    
    def remove_relationship(self, subject_id: str, relation: str, object_id: str) -> bool:
        """Remove a specific relationship"""
        if object_id not in self.relationships:
            return False
        
        original_count = len(self.relationships[object_id])
        self.relationships[object_id] = [
            r for r in self.relationships[object_id]
            if not (r.subject_id == subject_id and r.relation == relation)
        ]
        
        return len(self.relationships[object_id]) < original_count
    
    def get_relationships(self, object_id: str, active_only: bool = True) -> List[Relationship]:
        """Get all relationships for an object"""
        rels = self.relationships.get(object_id, [])
        if active_only:
            rels = [r for r in rels if r.is_active()]
        return rels
    
    def check_relation(self, subject_id: str, relation: str, object_id: str) -> bool:
        """Check if a specific relationship exists"""
        rels = self.get_relationships(object_id)
        for r in rels:
            if r.subject_id == subject_id and r.relation == relation:
                return True
        return False
    
    def get_relations_for_subject(self, subject_id: str, object_id: str) -> List[str]:
        """Get all relations a subject has to an object"""
        rels = self.get_relationships(object_id)
        return [r.relation for r in rels if r.subject_id == subject_id]
    
    def authorize(self, subject_id: str, object_id: str, action: str) -> tuple:
        """
        Authorize an action based on relationships
        
        Returns: (allowed: bool, reason: str)
        """
        relations = self.get_relations_for_subject(subject_id, object_id)
        
        if not relations:
            return False, "No relationship found"
        
        for relation in relations:
            perms = self.permission_graph.get(relation, {})
            
            # Check for wildcard permissions
            if '*' in perms and action in perms['*']:
                return True, f"Authorized as {relation}"
            
            # Check for object-type specific permissions
            # (would need to look up object type here)
        
        return False, f"Relation(s) {relations} do not permit {action}"
    
    def share(self, owner_id: str, object_id: str, user_id: str, 
              relation: str = 'viewer') -> bool:
        """
        Share an object with another user
        Only owners/admins can share
        """
        # Check if owner_id has permission to share
        owner_rels = self.get_relations_for_subject(owner_id, object_id)
        if not any(r in ['owner', 'admin'] for r in owner_rels):
            return False
        
        # Add the relationship
        rel = Relationship(
            subject_id=user_id,
            relation=relation,
            object_id=object_id,
            object_type='data'  # Assume data for now
        )
        self.add_relationship(rel)
        return True
    
    def get_collaborators(self, object_id: str) -> Dict[str, List[str]]:
        """Get all collaborators grouped by relation"""
        rels = self.get_relationships(object_id)
        collaborators = {}
        for r in rels:
            if r.relation not in collaborators:
                collaborators[r.relation] = []
            collaborators[r.relation].append(r.subject_id)
        return collaborators


# =============================================================================
# Hybrid Access Control Manager
# =============================================================================

class HybridAccessControl:
    """
    Combines RBAC + ABAC + ReBAC for maximum flexibility
    
    Evaluation order:
    1. ReBAC (explicit relationships take precedence)
    2. ABAC (attribute-based policies)
    3. RBAC (role-based fallback)
    4. Default deny
    """
    
    def __init__(self):
        self.rbac = RBACManager()
        self.abac = ABACManager()
        self.rebac = ReBACManager()
        self.audit_log: List[dict] = []
    
    def authorize(self, user_id: str, data_id: str, action: str = 'read',
                  environment: Optional[EnvironmentAttributes] = None) -> dict:
        """
        Comprehensive authorization check using all models
        
        Evaluation order:
        1. ReBAC (explicit relationships) - can grant or pass
        2. ABAC (attribute policies) - can grant or deny
        3. RBAC (role fallback) - can grant if ABAC didn't deny
        4. Default deny
        
        Returns detailed result with which model granted/denied access
        """
        result = {
            'user_id': user_id,
            'data_id': data_id,
            'action': action,
            'timestamp': datetime.now().isoformat(),
            'allowed': False,
            'decisions': {},
            'denied_by': None,
            'final_reason': ''
        }
        
        # 1. Check ReBAC first (explicit relationships take priority)
        rebac_allowed, rebac_reason = self.rebac.authorize(user_id, data_id, action)
        result['decisions']['rebac'] = {
            'allowed': rebac_allowed,
            'reason': rebac_reason
        }
        
        if rebac_allowed:
            result['allowed'] = True
            result['final_reason'] = f"ReBAC: {rebac_reason}"
            self._log_access(result)
            return result
        
        # 2. Check ABAC (attribute-based policies)
        if environment is None:
            environment = EnvironmentAttributes.now()
        
        abac_allowed, abac_reason, abac_policies = self.abac.authorize(
            user_id, data_id, action, environment
        )
        result['decisions']['abac'] = {
            'allowed': abac_allowed,
            'reason': abac_reason,
            'matched_policies': abac_policies
        }
        
        if abac_allowed:
            result['allowed'] = True
            result['final_reason'] = f"ABAC: {abac_reason}"
            self._log_access(result)
            return result
        elif abac_policies and not abac_allowed:
            # ABAC explicitly denied (policy matched but effect was deny)
            result['denied_by'] = 'abac'
            result['final_reason'] = f"ABAC denied: {abac_reason}"
            self._log_access(result)
            return result
        
        # 3. Check RBAC (role-based fallback) - only if ABAC didn't deny
        try:
            rbac_allowed = self.rbac.check_permission(user_id, Permission(action.lower()))
        except ValueError:
            rbac_allowed = False
        
        result['decisions']['rbac'] = {
            'allowed': rbac_allowed,
            'roles': list(self.rbac.user_roles.get(user_id, set()))
        }
        
        if rbac_allowed:
            result['allowed'] = True
            result['final_reason'] = "RBAC: Role has permission"
            self._log_access(result)
            return result
        
        # Default deny
        result['final_reason'] = "All access control models denied"
        self._log_access(result)
        return result
    
    def _log_access(self, result: dict) -> None:
        """Log access attempt"""
        self.audit_log.append(result)
    
    def setup_user(self, user_id: str, subject_attrs: SubjectAttributes,
                   roles: List[str]) -> None:
        """Setup a user across all models"""
        # RBAC: Assign roles
        for role in roles:
            self.rbac.assign_role(user_id, role)
        
        # ABAC: Register subject attributes
        self.abac.register_subject(subject_attrs)
    
    def setup_resource(self, data_id: str, resource_attrs: ResourceAttributes,
                       owner_id: Optional[str] = None) -> None:
        """Setup a resource across all models"""
        # ABAC: Register resource attributes
        self.abac.register_resource(resource_attrs)
        
        # ReBAC: Set owner relationship
        if owner_id:
            rel = Relationship(
                subject_id=owner_id,
                relation='owner',
                object_id=data_id,
                object_type='data'
            )
            self.rebac.add_relationship(rel)


# =============================================================================
# Demo
# =============================================================================

def demo_access_control_models():
    """Demonstrate all access control models"""
    print("=" * 70)
    print("Babblib Access Control Models Demo")
    print("=" * 70)
    
    # Setup hybrid system
    ac = HybridAccessControl()
    
    # Create users with different attributes
    print("\n[1] Setting up users...")
    
    users = [
        ('alice', SubjectAttributes(
            user_id='alice',
            department='Engineering',
            clearance_level='secret',
            roles=['developer', 'admin'],
            location='US-East',
            auth_method='certificate'
        ), ['admin', 'editor']),
        
        ('bob', SubjectAttributes(
            user_id='bob',
            department='Engineering',
            clearance_level='confidential',
            roles=['developer'],
            location='US-West',
            auth_method='mfa'
        ), ['editor']),
        
        ('carol', SubjectAttributes(
            user_id='carol',
            department='Sales',
            clearance_level='confidential',
            roles=['sales_rep'],
            location='Europe',
            auth_method='password'
        ), ['viewer']),
        
        ('dave', SubjectAttributes(
            user_id='dave',
            department='Engineering',
            clearance_level='public',
            roles=['intern'],
            location='Asia',
            auth_method='password'
        ), ['viewer']),
    ]
    
    for user_id, attrs, roles in users:
        ac.setup_user(user_id, attrs, roles)
        print(f"  ✓ {user_id}: {attrs.department}, {attrs.clearance_level}, roles={roles}")
    
    # Create resources
    print("\n[2] Setting up resources...")
    
    resources = [
        ('doc_secret', ResourceAttributes(
            data_id='doc_secret',
            classification='secret',
            owner_id='alice',
            department='Engineering',
            created_at=datetime.now(),
            data_type='document',
            tags=['algorithm', 'proprietary']
        ), 'alice'),
        
        ('doc_confidential', ResourceAttributes(
            data_id='doc_confidential',
            classification='confidential',
            owner_id='carol',
            department='Sales',
            created_at=datetime.now(),
            data_type='spreadsheet',
            tags=['sales', 'q4']
        ), 'carol'),
        
        ('doc_public', ResourceAttributes(
            data_id='doc_public',
            classification='public',
            owner_id='alice',
            department='HR',
            created_at=datetime.now(),
            data_type='announcement',
            tags=['company-wide']
        ), 'alice'),
    ]
    
    for data_id, attrs, owner in resources:
        ac.setup_resource(data_id, attrs, owner)
        print(f"  ✓ {data_id}: {attrs.classification}, {attrs.department}, owner={owner}")
    
    # Share doc_secret with bob
    print("\n[3] Sharing doc_secret with bob (editor access)...")
    ac.rebac.share('alice', 'doc_secret', 'bob', 'editor')
    
    # Test access scenarios
    print("\n[4] Testing access scenarios...")
    
    scenarios = [
        ('alice', 'doc_secret', 'read', 'Internal', 'Alice (owner) accessing secret doc'),
        ('bob', 'doc_secret', 'read', 'Internal', 'Bob (editor) accessing secret doc'),
        ('carol', 'doc_secret', 'read', 'Internal', 'Carol (Sales) accessing secret doc - should fail'),
        ('dave', 'doc_secret', 'read', 'Internal', 'Dave (intern) accessing secret doc - should fail'),
        ('bob', 'doc_confidential', 'read', 'Internal', 'Bob accessing Sales doc'),
        ('carol', 'doc_confidential', 'write', 'Internal', 'Carol writing Sales doc'),
        ('alice', 'doc_secret', 'read', 'External', 'Alice accessing from external network - should fail'),
    ]
    
    for user_id, data_id, action, network, description in scenarios:
        print(f"\n  {description}")
        env = EnvironmentAttributes.now(network_location=network.lower())
        result = ac.authorize(user_id, data_id, action, env)
        
        status = "✓ ALLOWED" if result['allowed'] else "✗ DENIED"
        print(f"    {status} - {result['final_reason']}")
        
        # Show which models were checked
        for model, decision in result['decisions'].items():
            print(f"      {model.upper()}: {'✓' if decision['allowed'] else '✗'}")
    
    # Show audit log
    print("\n[5] Audit Log:")
    for entry in ac.audit_log:
        status = "GRANTED" if entry['allowed'] else "DENIED"
        print(f"  {status}: {entry['user_id']} -> {entry['data_id']} ({entry['action']})")
    
    print("\n" + "=" * 70)
    print("Demo complete!")
    print("=" * 70)


if __name__ == '__main__':
    demo_access_control_models()
