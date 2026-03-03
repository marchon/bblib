#!/usr/bin/env python3
"""
Babblib Flask Server with Validation Server Integration

This Flask app integrates with the validation server architecture to provide:
1. Certificate registration endpoint
2. Attribute assignment (admin)
3. Policy-based encryption
4. Dynamic access requests

Users unknown at encryption time can register certificates and request access.
"""

import os
import sys
import json
import base64
from datetime import datetime
from functools import wraps

# Add parent to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, request, jsonify, render_template, session
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization

from validation_server import (
    ValidationServer, 
    AccessPolicy, 
    MockAttributeDirectory,
    PolicyBasedEncryptor,
    PolicyBasedDecryptor
)
from crypto_engine import load_private_key

app = Flask(__name__)
app.secret_key = os.urandom(32)

# Configuration
CERTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'certs')

# Initialize validation server
validation_server = ValidationServer(
    ca_cert_path=os.path.join(CERTS_DIR, 'ca.crt'),
    private_key_path=os.path.join(CERTS_DIR, 'ca.key')
)

encryptor = PolicyBasedEncryptor(validation_server)
decryptor = PolicyBasedDecryptor(validation_server)


def get_cert_from_request() -> tuple:
    """
    Extract certificate from request.
    In production, this comes from mTLS headers.
    In demo, from X-Dev-Bypass-Auth header.
    """
    # Demo mode: load certificate by user ID
    user_id = request.headers.get('X-Dev-Bypass-Auth')
    if user_id:
        cert_path = os.path.join(CERTS_DIR, f'{user_id}.crt')
        key_path = os.path.join(CERTS_DIR, f'{user_id}.key')
        if os.path.exists(cert_path):
            with open(cert_path, 'rb') as f:
                cert = x509.load_pem_x509_certificate(f.read())
            with open(cert_path, 'rb') as f:
                cert_pem = f.read().decode()
            return cert, cert_pem, user_id
    
    # Real mTLS mode (when behind nginx)
    cert_pem = request.headers.get('X-SSL-Client-Cert')
    if cert_pem:
        cert = x509.load_pem_x509_certificate(cert_pem.encode())
        fingerprint = cert.fingerprint(hashes.SHA256()).hex()
        user = validation_server.directory.get_user_by_fingerprint(fingerprint)
        user_id = user.user_id if user else None
        return cert, cert_pem, user_id
    
    return None, None, None


# ==================== Routes ====================

@app.route('/')
def index():
    """Main page"""
    return render_template('validation_index.html')


@app.route('/api/directory/register', methods=['POST'])
def register_certificate():
    """
    Register a new certificate with the directory.
    
    Request: { "cert_pem": "...", "user_info": {...} }
    Response: { "registration_id": "...", "status": "pending" }
    """
    data = request.get_json()
    if not data or 'cert_pem' not in data:
        return jsonify({'error': 'Missing cert_pem'}), 400
    
    try:
        cert = x509.load_pem_x509_certificate(data['cert_pem'].encode())
        reg_id = validation_server.directory.register_certificate(
            cert, 
            data.get('user_info', {})
        )
        return jsonify({
            'success': True,
            'registration_id': reg_id,
            'status': 'pending_approval',
            'message': 'Certificate registered, pending admin approval'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 400


@app.route('/api/directory/approve', methods=['POST'])
def approve_registration():
    """
    Approve a pending registration (admin only).
    
    Request: { 
        "registration_id": "...", 
        "attributes": {
            "department": "Engineering",
            "clearance_level": "secret",
            "roles": ["developer"]
        }
    }
    """
    data = request.get_json()
    if not data or 'registration_id' not in data or 'attributes' not in data:
        return jsonify({'error': 'Missing registration_id or attributes'}), 400
    
    try:
        user_attrs = validation_server.directory.approve_registration(
            data['registration_id'],
            data['attributes']
        )
        return jsonify({
            'success': True,
            'user': user_attrs.to_dict()
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 400


@app.route('/api/directory/me')
def get_my_attributes():
    """Get the authenticated user's attributes"""
    cert, cert_pem, user_id = get_cert_from_request()
    if not cert:
        return jsonify({'error': 'No certificate provided'}), 401
    
    user_attrs = validation_server.directory.get_user_by_cert(cert)
    if not user_attrs:
        return jsonify({
            'error': 'User not registered',
            'cert_subject': cert.subject.rfc4514_string(),
            'message': 'Please register your certificate first'
        }), 403
    
    return jsonify({
        'user': user_attrs.to_dict()
    })


@app.route('/api/encrypt', methods=['POST'])
def encrypt_data():
    """
    Encrypt data with an access policy.
    
    Request: {
        "data": "base64_encoded_data",
        "policy": {
            "min_clearance": "secret",
            "allowed_departments": ["Engineering"],
            "required_roles": ["developer"]
        }
    }
    
    Response: { "data_id": "...", "policy_expression": "..." }
    """
    data = request.get_json()
    if not data or 'data' not in data:
        return jsonify({'error': 'Missing data'}), 400
    
    # Decode data
    try:
        plaintext = base64.b64decode(data['data'])
    except Exception:
        return jsonify({'error': 'Invalid base64 data'}), 400
    
    # Build policy
    policy_data = data.get('policy', {})
    policy = AccessPolicy(
        min_clearance=policy_data.get('min_clearance', 'public'),
        allowed_departments=policy_data.get('allowed_departments'),
        required_roles=policy_data.get('required_roles')
    )
    
    # Encrypt
    data_id = encryptor.encrypt(plaintext, policy)
    
    return jsonify({
        'success': True,
        'data_id': data_id,
        'policy_expression': policy.to_expression(),
        'message': 'Data encrypted. Users must satisfy policy to decrypt.'
    })


@app.route('/api/data/<data_id>')
def get_encrypted_data(data_id):
    """
    Get encrypted data by ID.
    Anyone can fetch this, but only authorized users can decrypt.
    """
    encrypted_data = validation_server.get_encrypted_data(data_id)
    if not encrypted_data:
        return jsonify({'error': 'Data not found'}), 404
    
    return jsonify({
        'data_id': data_id,
        'encrypted_data': base64.b64encode(encrypted_data.encrypted_data).decode(),
        'nonce': base64.b64encode(encrypted_data.nonce).decode(),
        'policy': encrypted_data.policy.to_dict(),
        'policy_expression': encrypted_data.policy.to_expression()
    })


@app.route('/api/access/request', methods=['POST'])
def request_access():
    """
    Request access to encrypted data.
    
    Request: { "data_id": "..." }
    Response: { "session_key": {...} } or { "error": "Access denied" }
    """
    cert, cert_pem, user_id = get_cert_from_request()
    if not cert:
        return jsonify({'error': 'No certificate provided'}), 401
    
    data = request.get_json()
    if not data or 'data_id' not in data:
        return jsonify({'error': 'Missing data_id'}), 400
    
    data_id = data['data_id']
    
    # Request access
    session_key = validation_server.request_access(cert_pem, data_id)
    
    if not session_key:
        # Get user info for better error message
        user_attrs = validation_server.directory.get_user_by_cert(cert)
        encrypted_data = validation_server.get_encrypted_data(data_id)
        
        error_msg = 'Access denied'
        if user_attrs and encrypted_data:
            error_msg = f"Your attributes ({user_attrs.department}, {user_attrs.clearance_level}) " \
                       f"do not satisfy policy: {encrypted_data.policy.to_expression()}"
        elif not user_attrs:
            error_msg = 'User not registered in directory'
        
        return jsonify({
            'error': 'access_denied',
            'message': error_msg
        }), 403
    
    return jsonify({
        'success': True,
        'session_key': session_key.to_dict(),
        'expires_at': session_key.expires_at.isoformat()
    })


@app.route('/api/decrypt', methods=['POST'])
def decrypt_data():
    """
    Full decryption endpoint - requests access and decrypts in one call.
    
    Request: { "data_id": "..." }
    Response: { "decrypted_data": "..." } or error
    """
    cert, cert_pem, user_id = get_cert_from_request()
    if not cert:
        return jsonify({'error': 'No certificate provided'}), 401
    
    # Get private key (in production, decryption happens client-side)
    # This is for demo purposes only
    if not user_id:
        return jsonify({'error': 'Unknown user - cannot decrypt server-side'}), 403
    
    key_path = os.path.join(CERTS_DIR, f'{user_id}.key')
    if not os.path.exists(key_path):
        return jsonify({'error': 'Private key not found'}), 500
    
    private_key = load_private_key(key_path)
    
    data = request.get_json()
    if not data or 'data_id' not in data:
        return jsonify({'error': 'Missing data_id'}), 400
    
    data_id = data['data_id']
    
    # Decrypt
    result = decryptor.decrypt(data_id, cert_pem, private_key)
    
    if result:
        return jsonify({
            'success': True,
            'decrypted_data': base64.b64encode(result).decode(),
            'decrypted_text': result.decode('utf-8', errors='replace')
        })
    else:
        return jsonify({
            'error': 'decryption_failed',
            'message': 'Access denied or decryption error'
        }), 403


@app.route('/api/admin/pending')
def list_pending_registrations():
    """List pending certificate registrations (admin)"""
    pending = validation_server.directory.pending_registrations
    return jsonify({
        'pending_count': len(pending),
        'registrations': [
            {
                'registration_id': reg_id,
                'email': info['email'],
                'registered_at': info['registered_at'],
                'user_info': info['user_info']
            }
            for reg_id, info in pending.items()
        ]
    })


@app.route('/api/admin/users')
def list_registered_users():
    """List all registered users (admin)"""
    users = validation_server.directory.users
    return jsonify({
        'user_count': len(users),
        'users': [user.to_dict() for user in users.values()]
    })


# Initialize demo data
@app.before_first_request
def init_demo():
    """Initialize demo users and data"""
    print("[Init] Setting up demo data...")
    
    # Import existing certificates as demo users
    from validation_server import load_certificate, load_private_key
    
    for user_id, dept, clearance, roles in [
        ('user1', 'Engineering', 'secret', ['developer', 'admin']),
        ('user2', 'Sales', 'confidential', ['sales_rep']),
        ('user3', 'Engineering', 'public', ['intern'])
    ]:
        cert_path = os.path.join(CERTS_DIR, f'{user_id}.crt')
        if os.path.exists(cert_path):
            cert = load_certificate(cert_path)
            reg_id = validation_server.directory.register_certificate(cert, {'auto': True})
            validation_server.directory.approve_registration(reg_id, {
                'user_id': user_id,
                'department': dept,
                'clearance_level': clearance,
                'roles': roles
            })
            print(f"  ✓ Registered {user_id}: {dept}, {clearance}")
    
    # Create sample encrypted data
    policy_secret = AccessPolicy(
        min_clearance='secret',
        allowed_departments=['Engineering'],
        data_id='sample-secret'
    )
    secret_data = b"Nuclear reactor design specifications - CONFIDENTIAL"
    data_id = encryptor.encrypt(secret_data, policy_secret)
    print(f"  ✓ Created secret data: {data_id[:16]}...")
    
    policy_public = AccessPolicy(
        min_clearance='public',
        data_id='sample-public'
    )
    public_data = b"Company picnic announcement - ALL HANDS"
    data_id2 = encryptor.encrypt(public_data, policy_public)
    print(f"  ✓ Created public data: {data_id2[:16]}...")


if __name__ == '__main__':
    print("=" * 60)
    print("Babblib Validation Server (Flask)")
    print("=" * 60)
    print("\nEndpoints:")
    print("  POST /api/directory/register  - Register new certificate")
    print("  POST /api/directory/approve   - Approve registration (admin)")
    print("  GET  /api/directory/me        - Get my attributes")
    print("  POST /api/encrypt             - Encrypt data with policy")
    print("  GET  /api/data/<id>           - Get encrypted data")
    print("  POST /api/access/request      - Request access to data")
    print("  POST /api/decrypt             - Decrypt data (demo)")
    print("\nVisit: https://localhost:5443")
    print("=" * 60)
    
    context = (
        os.path.join(CERTS_DIR, 'server.crt'),
        os.path.join(CERTS_DIR, 'server.key')
    )
    
    app.run(
        host='0.0.0.0',
        port=5443,
        ssl_context=context,
        debug=True
    )
