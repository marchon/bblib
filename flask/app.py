#!/usr/bin/env python3
"""
Babblib Flask Server - mTLS Secure Data Delivery

This Flask application demonstrates:
1. Mutual TLS (mTLS) authentication
2. Certificate-based user identification
3. Envelope-encrypted data delivery
4. Per-user access control

Usage:
    cd flask
    pip install -r requirements.txt
    python app.py

Then visit https://localhost:5443 in your browser.
The server will request a client certificate for authentication.
"""

import os
import sys
import json
import base64
from datetime import datetime
from functools import wraps

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, request, jsonify, render_template, session, abort
from flask_sslify import SSLify
from cryptography import x509
from cryptography.hazmat.primitives import hashes

from crypto_engine import (
    SecureDataEncryptor, 
    SecureDataDecryptor,
    EncryptedDataBlock
)

# Configuration
CERTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'certs')
SERVER_CERT = os.path.join(CERTS_DIR, 'server.crt')
SERVER_KEY = os.path.join(CERTS_DIR, 'server.key')
CA_CERT = os.path.join(CERTS_DIR, 'ca.crt')

# In-memory "database" of encrypted data blocks
# In production, this would be a real database
data_store = {}

app = Flask(__name__)
app.secret_key = os.urandom(32)  # For session management

# Load certificates for user identification
def load_user_certificates():
    """Load all user certificates for envelope creation"""
    certs = {}
    for user_id in ['user1', 'user2', 'user3']:
        cert_path = os.path.join(CERTS_DIR, f'{user_id}.crt')
        if os.path.exists(cert_path):
            with open(cert_path, 'rb') as f:
                certs[user_id] = x509.load_pem_x509_certificate(f.read())
    return certs

user_certs = load_user_certificates()

# Initialize encryptor
encryptor = SecureDataEncryptor(padding_size=8)


def get_client_certificate():
    """
    Extract client certificate information from the request.
    
    When running behind nginx with ssl_verify_client, the certificate
    is passed via headers. When running standalone with Flask's ssl_context,
    we can access it differently.
    """
    # Check for nginx proxy headers first
    cert_subject = request.headers.get('X-SSL-Client-S-DN')
    cert_verify = request.headers.get('X-SSL-Client-Verify')
    
    if cert_subject:
        return {
            'subject': cert_subject,
            'verified': cert_verify == 'SUCCESS'
        }
    
    # For direct Flask SSL (development), we can't easily get the cert
    # In production with proper WSGI server, you'd use request.environ.get('SSL_CLIENT_CERT')
    cert_pem = request.environ.get('SSL_CLIENT_CERT')
    if cert_pem:
        try:
            cert = x509.load_pem_x509_certificate(cert_pem.encode())
            return {
                'subject': cert.subject.rfc4514_string(),
                'fingerprint': cert.fingerprint(hashes.SHA256()).hex(),
                'verified': True,
                'cert': cert
            }
        except Exception:
            pass
    
    return None


def require_client_cert(f):
    """Decorator to require a valid client certificate"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        client_cert = get_client_certificate()
        
        # For development: allow bypass with header
        bypass = request.headers.get('X-Dev-Bypass-Auth')
        if bypass == 'user1' or bypass == 'user2' or bypass == 'user3':
            # Simulate having that user's certificate
            user_id = bypass
            client_cert = {
                'subject': f'CN=User {user_id[-1]},emailAddress={user_id}@babblib.demo',
                'fingerprint': user_certs[user_id].fingerprint(hashes.SHA256()).hex(),
                'verified': True,
                'cert': user_certs[user_id]
            }
            request.current_user = client_cert
            return f(*args, **kwargs)
        
        if not client_cert or not client_cert.get('verified'):
            return jsonify({
                'error': 'Client certificate required',
                'message': 'Please provide a valid client certificate'
            }), 401
        
        request.current_user = client_cert
        return f(*args, **kwargs)
    
    return decorated_function


def get_user_id_from_cert(cert_info):
    """Map certificate fingerprint to user ID"""
    fingerprint = cert_info.get('fingerprint')
    for user_id, cert in user_certs.items():
        if cert.fingerprint(hashes.SHA256()).hex() == fingerprint:
            return user_id
    return None


# Routes
@app.route('/')
def index():
    """Main page with the secure data viewer"""
    return render_template('index.html')


@app.route('/api/whoami')
@require_client_cert
def whoami():
    """Return information about the authenticated user"""
    user_id = get_user_id_from_cert(request.current_user)
    return jsonify({
        'authenticated': True,
        'user_id': user_id,
        'subject': request.current_user.get('subject'),
        'timestamp': datetime.utcnow().isoformat()
    })


@app.route('/api/secure-data')
@require_client_cert
def get_secure_data():
    """
    Return encrypted data block with envelope for the authenticated user.
    
    The data is encrypted such that only authorized users can decrypt it.
    Each user gets the same encrypted data but a different envelope
    containing the AES key encrypted with their public key.
    """
    user_id = get_user_id_from_cert(request.current_user)
    
    # Initialize sample data if not exists
    if 'sample_data' not in data_store:
        # Create encrypted data accessible to user1 and user2 only
        sample_content = json.dumps({
            'attributes': {
                'Age': 51,
                'Gender': 'SISMALE',
                'State': 'NH',
                'Department': 'Engineering',
                'Clearance': 'Secret'
            },
            'metadata': {
                'created': datetime.utcnow().isoformat(),
                'version': '1.0'
            }
        }).encode()
        
        # Encrypt for user1 and user2 only - user3 is NOT authorized
        authorized = [user_certs['user1'], user_certs['user2']]
        data_block = encryptor.encrypt_for_users(sample_content, authorized)
        
        data_store['sample_data'] = data_block
        print(f"[INIT] Created encrypted data block")
        print(f"       Envelopes: {list(data_block.envelopes.keys())}")
    
    data_block = data_store['sample_data']
    user_fingerprint = request.current_user.get('fingerprint')
    
    # Check if user has access
    has_access = user_fingerprint in data_block.envelopes
    
    # Return appropriate response
    response = {
        'authenticated': True,
        'user_id': user_id,
        'has_access': has_access,
        'data_block': data_block.to_dict()
    }
    
    return jsonify(response)


@app.route('/api/create-data', methods=['POST'])
@require_client_cert
def create_data():
    """
    Create new encrypted data accessible to specified users.
    
    Request body: {
        "content": "data to encrypt",
        "authorized_users": ["user1", "user2"]
    }
    """
    user_id = get_user_id_from_cert(request.current_user)
    
    data = request.get_json()
    if not data or 'content' not in data:
        return jsonify({'error': 'Missing content'}), 400
    
    content = data['content'].encode()
    authorized_users = data.get('authorized_users', [])
    
    # Get certificates for authorized users
    authorized_certs = []
    for uid in authorized_users:
        if uid in user_certs:
            authorized_certs.append(user_certs[uid])
    
    if not authorized_certs:
        return jsonify({'error': 'No valid authorized users'}), 400
    
    # Encrypt the data
    data_block = encryptor.encrypt_for_users(content, authorized_certs)
    
    # Store it
    data_id = f"data_{len(data_store) + 1}"
    data_store[data_id] = data_block
    
    return jsonify({
        'success': True,
        'data_id': data_id,
        'envelopes_created': len(data_block.envelopes)
    })


@app.route('/api/admin/decrypt', methods=['POST'])
@require_client_cert
def admin_decrypt():
    """
    Decrypt data using server-side private key (for demo purposes).
    
    In a real application, decryption would happen client-side in the browser
    using the WebCrypto API with the user's private key.
    """
    # This is for demonstration - in production, the server should NEVER
    # have access to the user's private key
    
    data = request.get_json()
    if not data or 'data_id' not in data or 'user_id' not in data:
        return jsonify({'error': 'Missing parameters'}), 400
    
    data_id = data['data_id']
    target_user_id = data['user_id']
    
    if data_id not in data_store:
        return jsonify({'error': 'Data not found'}), 404
    
    # Load the target user's private key (DEMO ONLY!)
    key_path = os.path.join(CERTS_DIR, f'{target_user_id}.key')
    if not os.path.exists(key_path):
        return jsonify({'error': 'User key not found'}), 404
    
    from crypto_engine import load_private_key
    try:
        private_key = load_private_key(key_path)
    except Exception as e:
        return jsonify({'error': f'Failed to load key: {str(e)}'}), 500
    
    # Attempt decryption
    data_block = data_store[data_id]
    decryptor = SecureDataDecryptor()
    
    result = decryptor.decrypt_with_private_key(
        data_block,
        private_key,
        user_certs[target_user_id]
    )
    
    if result:
        return jsonify({
            'success': True,
            'decrypted': result.decode()
        })
    else:
        return jsonify({
            'success': False,
            'message': 'Access denied or decryption failed'
        })


# Error handlers
@app.errorhandler(401)
def unauthorized(error):
    return jsonify({
        'error': 'Unauthorized',
        'message': 'Valid client certificate required'
    }), 401


@app.errorhandler(403)
def forbidden(error):
    return jsonify({
        'error': 'Forbidden',
        'message': 'You do not have permission to access this resource'
    }), 403


def create_sample_encrypted_data():
    """Initialize the data store with sample encrypted data"""
    # Already handled in get_secure_data endpoint
    pass


if __name__ == '__main__':
    print("=" * 60)
    print("Babblib Flask Server with mTLS")
    print("=" * 60)
    
    # Check if certificates exist
    if not os.path.exists(SERVER_CERT) or not os.path.exists(CA_CERT):
        print("\n⚠️  Certificates not found!")
        print("   Please generate certificates first:")
        print("   python cert_generator.py")
        sys.exit(1)
    
    print("\nConfiguration:")
    print(f"  Server cert: {SERVER_CERT}")
    print(f"  CA cert:     {CA_CERT}")
    print(f"  Port:        5443")
    print()
    
    # Run with SSL context
    # For full mTLS, you'd need a WSGI server like gunicorn with proper SSL config
    # Flask's built-in server has limited mTLS support
    
    print("Starting server...")
    print("Visit: https://localhost:5443")
    print()
    print("Note: For full mTLS with client certificates,")
    print("      use nginx as a reverse proxy.")
    print("      See flask/nginx.conf for configuration.")
    print()
    
    # Development mode: SSL without client cert verification
    # For production, use nginx as shown in nginx.conf
    context = (SERVER_CERT, SERVER_KEY)
    
    app.run(
        host='0.0.0.0',
        port=5443,
        ssl_context=context,
        debug=True
    )
