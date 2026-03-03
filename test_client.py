#!/usr/bin/env python3
"""
Babblib Command-Line Test Client

This script demonstrates how to:
1. Load client certificates
2. Make mTLS connections to the Flask server
3. Decrypt received data using the private key

Usage:
    # First, generate certificates and start the Flask server
    python cert_generator.py
    cd flask && python app.py
    
    # Then in another terminal:
    python test_client.py --user user1
    python test_client.py --user user2
    python test_client.py --user user3  # Should fail - not authorized
"""

import argparse
import json
import ssl
import sys
import urllib.request
import urllib.error

import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from crypto_engine import (
    SecureDataDecryptor,
    EncryptedDataBlock,
    load_private_key,
    load_certificate
)


def make_mtls_request(url, cert_path, key_path, ca_path):
    """
    Make an HTTPS request with mutual TLS authentication.
    
    Args:
        url: The URL to request
        cert_path: Path to client certificate (PEM)
        key_path: Path to client private key (PEM)
        ca_path: Path to CA certificate (PEM)
        
    Returns:
        Response body as bytes
    """
    # Create SSL context with client cert
    context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH, cafile=ca_path)
    context.load_cert_chain(certfile=cert_path, keyfile=key_path)
    
    # Require client cert verification
    context.verify_mode = ssl.CERT_REQUIRED
    
    # Make request
    request = urllib.request.Request(url)
    
    with urllib.request.urlopen(request, context=context, timeout=30) as response:
        return response.read()


def test_whoami(base_url, cert_path, key_path, ca_path):
    """Test the /api/whoami endpoint"""
    print("\n[1] Testing /api/whoami...")
    
    try:
        response = make_mtls_request(
            f"{base_url}/api/whoami",
            cert_path, key_path, ca_path
        )
        data = json.loads(response)
        print(f"    ✓ Authenticated as: {data.get('user_id', 'unknown')}")
        print(f"    Subject: {data.get('subject', 'N/A')}")
        return True
    except urllib.error.HTTPError as e:
        print(f"    ✗ Failed: {e.code} {e.reason}")
        return False


def test_secure_data(base_url, cert_path, key_path, ca_path):
    """Test the /api/secure-data endpoint and decrypt the response"""
    print("\n[2] Testing /api/secure-data...")
    
    try:
        response = make_mtls_request(
            f"{base_url}/api/secure-data",
            cert_path, key_path, ca_path
        )
        data = json.loads(response)
        
        user_id = data.get('user_id', 'unknown')
        has_access = data.get('has_access', False)
        
        print(f"    User: {user_id}")
        print(f"    Has Access: {has_access}")
        
        if not has_access:
            print(f"    ✓ Correctly denied access (no envelope)")
            return True
        
        # Load the encrypted data block
        data_block = EncryptedDataBlock.from_dict(data['data_block'])
        
        print(f"    Envelopes available: {len(data_block.envelopes)}")
        print(f"    Padding entries: {len(data_block.padding_entries)}")
        
        # Decrypt the data
        print("\n[3] Decrypting data...")
        
        private_key = load_private_key(key_path)
        certificate = load_certificate(cert_path)
        
        decryptor = SecureDataDecryptor()
        result = decryptor.decrypt_with_private_key(
            data_block, private_key, certificate
        )
        
        if result:
            decrypted_data = json.loads(result.decode())
            print(f"    ✓ Decryption successful!")
            print(f"\n    Decrypted Content:")
            print(f"    {json.dumps(decrypted_data, indent=4)}")
            return True
        else:
            print(f"    ✗ Decryption failed")
            return False
            
    except urllib.error.HTTPError as e:
        print(f"    ✗ Failed: {e.code} {e.reason}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description='Babblib Test Client'
    )
    parser.add_argument(
        '--user',
        choices=['user1', 'user2', 'user3'],
        default='user1',
        help='Which user to authenticate as'
    )
    parser.add_argument(
        '--url',
        default='https://localhost:5443',
        help='Base URL of the server'
    )
    parser.add_argument(
        '--certs-dir',
        default='certs',
        help='Directory containing certificates'
    )
    
    args = parser.parse_args()
    
    # Build certificate paths
    certs_dir = args.certs_dir
    cert_path = os.path.join(certs_dir, f"{args.user}.crt")
    key_path = os.path.join(certs_dir, f"{args.user}.key")
    ca_path = os.path.join(certs_dir, "ca.crt")
    
    # Verify files exist
    for path in [cert_path, key_path, ca_path]:
        if not os.path.exists(path):
            print(f"Error: Certificate file not found: {path}")
            print("Run 'python cert_generator.py' first.")
            sys.exit(1)
    
    print("=" * 60)
    print("Babblib Test Client")
    print("=" * 60)
    print(f"User: {args.user}")
    print(f"Server: {args.url}")
    print(f"Certificate: {cert_path}")
    
    # Run tests
    success = True
    
    if not test_whoami(args.url, cert_path, key_path, ca_path):
        success = False
    
    if not test_secure_data(args.url, cert_path, key_path, ca_path):
        success = False
    
    print("\n" + "=" * 60)
    if success:
        print("All tests passed! ✓")
    else:
        print("Some tests failed. ✗")
    print("=" * 60)
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
