#!/usr/bin/env python3
"""
Certificate Generator for Babblib Demo

Generates test CA and client certificates for mTLS authentication.
These certificates can be imported into browsers for testing.
"""

import os
import ipaddress
from datetime import datetime, timedelta
from typing import Dict, Tuple, Optional

from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def generate_rsa_key(key_size: int = 2048) -> rsa.RSAPrivateKey:
    """Generate an RSA private key"""
    return rsa.generate_private_key(
        public_exponent=65537,
        key_size=key_size
    )


def create_ca_certificate(
    common_name: str,
    validity_days: int = 365
) -> Tuple[rsa.RSAPrivateKey, x509.Certificate]:
    """
    Create a self-signed CA certificate.
    
    Args:
        common_name: The CA's common name
        validity_days: How long the certificate is valid
        
    Returns:
        Tuple of (private_key, certificate)
    """
    private_key = generate_rsa_key()
    
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
        x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "New Hampshire"),
        x509.NameAttribute(NameOID.LOCALITY_NAME, "Nashua"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Babblib Demo"),
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, "Security"),
        x509.NameAttribute(NameOID.COMMON_NAME, common_name),
    ])
    
    cert = x509.CertificateBuilder().subject_name(
        subject
    ).issuer_name(
        issuer
    ).public_key(
        private_key.public_key()
    ).serial_number(
        x509.random_serial_number()
    ).not_valid_before(
        datetime.utcnow()
    ).not_valid_after(
        datetime.utcnow() + timedelta(days=validity_days)
    ).add_extension(
        x509.BasicConstraints(ca=True, path_length=None),
        critical=True
    ).add_extension(
        x509.KeyUsage(
            digital_signature=True,
            key_cert_sign=True,
            crl_sign=True,
            content_commitment=False,
            key_encipherment=False,
            data_encipherment=False,
            key_agreement=False,
            encipher_only=False,
            decipher_only=False
        ),
        critical=True
    ).sign(private_key, hashes.SHA256())
    
    return private_key, cert


def create_client_certificate(
    ca_key: rsa.RSAPrivateKey,
    ca_cert: x509.Certificate,
    common_name: str,
    email: str,
    validity_days: int = 365
) -> Tuple[rsa.RSAPrivateKey, x509.Certificate]:
    """
    Create a client certificate signed by the CA.
    
    Args:
        ca_key: The CA's private key
        ca_cert: The CA's certificate
        common_name: The client's common name (e.g., "User1")
        email: The client's email address
        validity_days: How long the certificate is valid
        
    Returns:
        Tuple of (private_key, certificate)
    """
    private_key = generate_rsa_key()
    
    subject = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
        x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "New Hampshire"),
        x509.NameAttribute(NameOID.LOCALITY_NAME, "Nashua"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Babblib Demo"),
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, "Users"),
        x509.NameAttribute(NameOID.COMMON_NAME, common_name),
        x509.NameAttribute(NameOID.EMAIL_ADDRESS, email),
    ])
    
    cert = x509.CertificateBuilder().subject_name(
        subject
    ).issuer_name(
        ca_cert.subject
    ).public_key(
        private_key.public_key()
    ).serial_number(
        x509.random_serial_number()
    ).not_valid_before(
        datetime.utcnow()
    ).not_valid_after(
        datetime.utcnow() + timedelta(days=validity_days)
    ).add_extension(
        x509.BasicConstraints(ca=False, path_length=None),
        critical=True
    ).add_extension(
        x509.KeyUsage(
            digital_signature=True,
            key_cert_sign=False,
            crl_sign=False,
            content_commitment=True,
            key_encipherment=True,
            data_encipherment=False,
            key_agreement=False,
            encipher_only=False,
            decipher_only=False
        ),
        critical=True
    ).add_extension(
        x509.ExtendedKeyUsage([
            x509.ExtendedKeyUsageOID.CLIENT_AUTH,
            x509.ExtendedKeyUsageOID.EMAIL_PROTECTION
        ]),
        critical=False
    ).sign(ca_key, hashes.SHA256())
    
    return private_key, cert


def save_certificate(
    cert: x509.Certificate,
    path: str
) -> None:
    """Save a certificate to a PEM file"""
    with open(path, 'wb') as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))


def save_private_key(
    key: rsa.RSAPrivateKey,
    path: str,
    password: Optional[bytes] = None
) -> None:
    """Save a private key to a PEM file"""
    encryption = (
        serialization.BestAvailableEncryption(password)
        if password else serialization.NoEncryption()
    )
    
    with open(path, 'wb') as f:
        f.write(key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=encryption
        ))


def generate_test_certificates(
    output_dir: str = "certs",
    ca_name: str = "Babblib Demo CA"
) -> Dict[str, Dict]:
    """
    Generate a complete set of test certificates.
    
    Creates:
    - CA certificate (ca.crt, ca.key)
    - User1 certificate (user1.crt, user1.key, user1.p12)
    - User2 certificate (user2.crt, user2.key, user2.p12)
    - User3 certificate (user3.crt, user3.key, user3.p12)
    
    Args:
        output_dir: Directory to save certificates
        ca_name: Common name for the CA
        
    Returns:
        Dictionary with all generated keys and certificates
    """
    os.makedirs(output_dir, exist_ok=True)
    
    print(f"Creating CA: {ca_name}")
    ca_key, ca_cert = create_ca_certificate(ca_name)
    
    # Save CA files
    save_certificate(ca_cert, os.path.join(output_dir, "ca.crt"))
    save_private_key(ca_key, os.path.join(output_dir, "ca.key"))
    print(f"  ✓ CA saved to {output_dir}/ca.crt")
    
    # Generate user certificates
    users = [
        ("user1", "User One", "user1@babblib.demo"),
        ("user2", "User Two", "user2@babblib.demo"),
        ("user3", "User Three", "user3@babblib.demo"),
    ]
    
    result = {
        'ca': {'key': ca_key, 'cert': ca_cert},
    }
    
    for user_id, common_name, email in users:
        print(f"Creating user certificate: {common_name} ({email})")
        user_key, user_cert = create_client_certificate(
            ca_key, ca_cert, common_name, email
        )
        
        # Save certificate and key
        save_certificate(user_cert, os.path.join(output_dir, f"{user_id}.crt"))
        save_private_key(user_key, os.path.join(output_dir, f"{user_id}.key"))
        
        # Create PKCS#12 file for browser import
        # Note: cryptography library doesn't support PKCS#12 export directly
        # We'll create a combined PEM file instead
        p12_path = os.path.join(output_dir, f"{user_id}.pem")
        with open(p12_path, 'wb') as f:
            f.write(user_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.TraditionalOpenSSL,
                encryption_algorithm=serialization.NoEncryption()
            ))
            f.write(user_cert.public_bytes(serialization.Encoding.PEM))
        
        print(f"  ✓ Certificate saved to {output_dir}/{user_id}.crt")
        print(f"  ✓ Key saved to {output_dir}/{user_id}.key")
        print(f"  ✓ Combined PEM saved to {output_dir}/{user_id}.pem")
        
        result[user_id] = {'key': user_key, 'cert': user_cert}
    
    # Create a README
    readme_path = os.path.join(output_dir, "README.txt")
    with open(readme_path, 'w') as f:
        f.write("""Babblib Demo Certificates
==========================

Generated Files:
- ca.crt: CA certificate (import to browser's trusted CAs for testing)
- ca.key: CA private key (keep secure!)

User Certificates:
- user1.crt/key/pem: User One (user1@babblib.demo)
- user2.crt/key/pem: User Two (user2@babblib.demo)
- user3.crt/key/pem: User Three (user3@babblib.demo)

Importing to Browser:
---------------------

Chrome/Edge:
1. Open Settings -> Privacy and Security -> Security -> Manage certificates
2. Import user1.pem, user2.pem, or user3.pem to "Personal" certificates
3. Import ca.crt to "Trusted Root Certification Authorities"

Firefox:
1. Open Settings -> Privacy & Security -> Certificates -> View Certificates
2. Import user1.pem, user2.pem, or user3.pem to "Your Certificates"
3. Import ca.crt to "Authorities" and trust to identify websites

Using with curl:
----------------
curl --cert certs/user1.pem --cacert certs/ca.crt https://localhost:5443/secure

WARNING: These are test certificates only!
Do not use in production.
""")
    
    print(f"\n✓ Certificate generation complete!")
    print(f"  See {readme_path} for usage instructions")
    
    return result


def load_certificate(cert_path: str) -> x509.Certificate:
    """Load a PEM-encoded X.509 certificate from file"""
    with open(cert_path, 'rb') as f:
        return x509.load_pem_x509_certificate(f.read())


def load_private_key(key_path: str, password: Optional[bytes] = None):
    """Load a PEM-encoded private key from file"""
    with open(key_path, 'rb') as f:
        key_data = f.read()
    
    if password:
        password = password.encode('utf-8')
    
    return serialization.load_pem_private_key(key_data, password=password)


def generate_server_certificate(
    ca_key: rsa.RSAPrivateKey,
    ca_cert: x509.Certificate,
    hostname: str = "localhost",
    output_dir: str = "certs"
) -> Tuple[rsa.RSAPrivateKey, x509.Certificate]:
    """
    Generate a server certificate for HTTPS/mTLS.
    
    Args:
        ca_key: The CA's private key
        ca_cert: The CA's certificate
        hostname: Server hostname
        output_dir: Directory to save certificate
        
    Returns:
        Tuple of (private_key, certificate)
    """
    private_key = generate_rsa_key()
    
    subject = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
        x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "New Hampshire"),
        x509.NameAttribute(NameOID.LOCALITY_NAME, "Nashua"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Babblib Demo"),
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, "Servers"),
        x509.NameAttribute(NameOID.COMMON_NAME, hostname),
    ])
    
    # Subject Alternative Names for the server
    san_list = [x509.DNSName(hostname)]
    if hostname == "localhost":
        san_list.append(x509.IPAddress(ipaddress.ip_address("127.0.0.1")))
    
    cert = x509.CertificateBuilder().subject_name(
        subject
    ).issuer_name(
        ca_cert.subject
    ).public_key(
        private_key.public_key()
    ).serial_number(
        x509.random_serial_number()
    ).not_valid_before(
        datetime.utcnow()
    ).not_valid_after(
        datetime.utcnow() + timedelta(days=365)
    ).add_extension(
        x509.BasicConstraints(ca=False, path_length=None),
        critical=True
    ).add_extension(
        x509.SubjectAlternativeName(san_list),
        critical=False
    ).add_extension(
        x509.KeyUsage(
            digital_signature=True,
            key_cert_sign=False,
            crl_sign=False,
            content_commitment=False,
            key_encipherment=True,
            data_encipherment=False,
            key_agreement=False,
            encipher_only=False,
            decipher_only=False
        ),
        critical=True
    ).add_extension(
        x509.ExtendedKeyUsage([
            x509.ExtendedKeyUsageOID.SERVER_AUTH
        ]),
        critical=False
    ).sign(ca_key, hashes.SHA256())
    
    # Save server certificate
    save_certificate(cert, os.path.join(output_dir, "server.crt"))
    save_private_key(private_key, os.path.join(output_dir, "server.key"))
    print(f"  ✓ Server certificate saved to {output_dir}/server.crt")
    
    return private_key, cert





if __name__ == '__main__':
    print("=" * 60)
    print("Babblib Certificate Generator")
    print("=" * 60)
    print()
    
    # Generate test certificates
    certs = generate_test_certificates()
    
    # Generate server certificate
    print("\nGenerating server certificate...")
    generate_server_certificate(
        certs['ca']['key'],
        certs['ca']['cert'],
        hostname="localhost",
        output_dir="certs"
    )
    
    print()
    print("=" * 60)
    print("Certificate Summary:")
    print("=" * 60)
    print(f"  CA Certificate:     certs/ca.crt")
    print(f"  Server Certificate: certs/server.crt")
    print(f"  User 1:             certs/user1.pem")
    print(f"  User 2:             certs/user2.pem")
    print(f"  User 3:             certs/user3.pem")
    print()
    print("Next steps:")
    print("  1. Import certs/ca.crt to your browser's trusted CAs")
    print("  2. Import certs/user1.pem to your browser's personal certs")
    print("  3. Run the Flask server: cd flask && python app.py")
    print("  4. Visit https://localhost:5443")
