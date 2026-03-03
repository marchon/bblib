# Babblib - PKI-Based Encrypted Attribute Access

A complete implementation demonstrating **restricted access to encrypted data attributes using PKI (Public Key Infrastructure)**. Data is encrypted using envelope encryption (AES-256-GCM for data, RSA-OAEP for key encryption), and only users with valid client certificates can decrypt the attributes intended for them.

## Features

- 🔐 **Real Encryption**: AES-256-GCM + RSA-OAEP (not simulated)
- 🎫 **Mutual TLS (mTLS)**: Client certificate authentication
- 📦 **Envelope Encryption**: Per-user encrypted AES keys
- 🎭 **Obfuscation**: Padding entries to hide data structure
- 🌐 **Web Interface**: Interactive demo with Flask
- 🧪 **Test Client**: Command-line testing tool

## Architecture

```
┌─────────────────┐                    ┌─────────────────┐
│   Data Owner    │                    │  User Browser   │
│  ┌───────────┐  │    Encrypted       │  ┌───────────┐  │
│  │  Data +   │──┼───────────────────>│  │  Private  │  │
│  │  AES Key  │  │    Data Block      │  │    Key    │  │
│  └─────┬─────┘  │                    │  └─────┬─────┘  │
│        │        │                    │        │        │
│        ▼        │                    │        ▼        │
│  ┌───────────┐  │                    │  ┌───────────┐  │
│  │  Encrypt  │  │                    │  │  Decrypt  │  │
│  │  AES Key  │  │                    │  │  Envelope │  │
│  │ with User │  │                    │  │  Get AES  │  │
│  │   PubKey  │  │                    │  │    Key    │  │
│  └─────┬─────┘  │                    │  └─────┬─────┘  │
│        │        │                    │        │        │
│        ▼        │                    │        ▼        │
│  ┌───────────┐  │                    │  ┌───────────┐  │
│  │ Envelopes │  │                    │  │  Decrypt  │  │
│  │  (1 per   │  │                    │  │    Data   │  │
│  │   user)   │  │                    │  │           │  │
│  └───────────┘  │                    │  └───────────┘  │
└─────────────────┘                    └─────────────────┘
```

## Quick Start

### 1. Install Dependencies

```bash
# Install Python dependencies
pip install cryptography flask

# Or use the requirements file
cd flask && pip install -r requirements.txt
```

### 2. Generate Certificates

```bash
# Generate CA, server, and client certificates
python cert_generator.py
```

This creates:
- `certs/ca.crt` - Certificate Authority
- `certs/server.crt/key` - Server certificate
- `certs/user{1,2,3}.crt/key/pem` - Client certificates

### 3. Test the Crypto Engine

```bash
# Run the standalone crypto test
python crypto_engine.py
```

Expected output:
```
[2] Original data: Secret message: Age=51, Gender=SISMALE, State=NH
[3] Encrypting for User1 and User2 (NOT User3)...
[4] Decrypting with User1...
    ✓ SUCCESS: Secret message: Age=51, Gender=SISMALE, State=NH
[5] Decrypting with User2...
    ✓ SUCCESS: Secret message: Age=51, Gender=SISMALE, State=NH
[6] Decrypting with User3 (unauthorized)...
    ✓ CORRECTLY DENIED ACCESS
```

### 4. Start the Flask Server

```bash
cd flask
python app.py
```

The server will start on `https://localhost:5443`

### 5. Test with Command-Line Client

In another terminal:

```bash
# Test as User 1 (authorized)
python test_client.py --user user1

# Test as User 2 (authorized)
python test_client.py --user user2

# Test as User 3 (not authorized - should fail)
python test_client.py --user user3
```

### 6. Test with Browser

1. Import the CA certificate:
   - Chrome: Settings → Privacy → Security → Manage certificates → Authorities → Import `certs/ca.crt`
   - Firefox: Settings → Privacy → Certificates → View → Authorities → Import `certs/ca.crt`

2. Import a user certificate:
   - Chrome: Personal → Import `certs/user1.pem`
   - Firefox: Your Certificates → Import `certs/user1.pem`

3. Visit `https://localhost:5443`

## Project Structure

```
babblib/
├── README.md                   # This file
├── crypto_engine.py            # Core encryption/decryption logic
├── cert_generator.py           # Certificate generation utility
├── test_client.py              # Command-line test client
├── babbletest.py               # Original Babblib demo
├── Babblib-Description.pdf     # Original project spec
├── certs/                      # Generated certificates (created by cert_generator.py)
│   ├── ca.crt
│   ├── server.crt/key
│   └── user{1,2,3}.crt/key/pem
└── flask/                      # Flask web application
    ├── app.py                  # Main Flask application
    ├── wsgi.py                 # WSGI entry point
    ├── requirements.txt        # Python dependencies
    ├── nginx.conf              # Nginx mTLS configuration
    └── templates/
        └── index.html          # Web interface
```

## How It Works

### 1. Data Encryption (Server-Side)

When data is stored:

```python
# 1. Generate random AES-256 key
dek = AESGCM.generate_key(bit_length=256)

# 2. Encrypt data with AES-GCM
encrypted_data = aesgcm.encrypt(nonce, plaintext, None)

# 3. For each authorized user, encrypt the AES key with their RSA public key
for user_cert in authorized_users:
    encrypted_key = rsa_public_key.encrypt(dek, ...)
    envelopes[user_fingerprint] = encrypted_key
```

### 2. Data Delivery

The server sends the encrypted data block containing:
- `encrypted_data` - AES-GCM encrypted content
- `nonce` - AES nonce
- `envelopes` - Map of user fingerprint → RSA-encrypted AES key
- `padding_entries` - Random data to obfuscate structure

### 3. Data Decryption (Client-Side)

When an authorized user receives data:

```python
# 1. Find envelope matching user's certificate fingerprint
encrypted_dek = envelopes[my_cert_fingerprint]

# 2. Decrypt the AES key with user's RSA private key
dek = private_key.decrypt(encrypted_dek, ...)

# 3. Decrypt the data
plaintext = aesgcm.decrypt(nonce, encrypted_data, None)
```

Unauthorized users receive the data block but cannot decrypt it because:
- No envelope exists for their certificate fingerprint
- Even if they modify the request, they can't forge an envelope without the CA's private key

## Production Deployment

### Using Nginx as Reverse Proxy

For full mTLS in production, use nginx as a reverse proxy:

```bash
# Edit nginx.conf paths, then:
sudo cp flask/nginx.conf /etc/nginx/sites-available/babblib
sudo ln -s /etc/nginx/sites-available/babblib /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

### Using Gunicorn

```bash
cd flask
gunicorn --bind 127.0.0.1:5000 --certfile=../certs/server.crt --keyfile=../certs/server.key wsgi:app
```

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `FLASK_ENV` | Flask environment | `production` |
| `FLASK_SECRET_KEY` | Session encryption key | Random |
| `CERTS_DIR` | Certificate directory | `certs` |

## Security Considerations

### Current Implementation

This is a **proof-of-concept** demonstrating the encryption architecture. For production use:

1. **Client-Side Decryption**: Move decryption to the browser using WebCrypto API
2. **Certificate Revocation**: Implement CRL or OCSP checking
3. **Secure Key Storage**: Use hardware security modules (HSMs) for CA keys
4. **Audit Logging**: Log all access attempts
5. **Rate Limiting**: Prevent brute-force attacks

### Certificate Management

- **Never share private keys** - The `.key` files should be kept secure
- **Rotate certificates regularly** - Set appropriate validity periods
- **Use a proper CA** - For production, use an established CA or internal PKI

## API Endpoints

| Endpoint | Method | Auth Required | Description |
|----------|--------|---------------|-------------|
| `/` | GET | No | Web interface |
| `/api/whoami` | GET | Yes | Get current user info |
| `/api/secure-data` | GET | Yes | Get encrypted data block |
| `/api/create-data` | POST | Yes | Create new encrypted data |
| `/api/admin/decrypt` | POST | Yes | Server-side decrypt (demo only) |

## Browser Compatibility

- **Chrome/Edge**: Full support for client certificates
- **Firefox**: Full support for client certificates
- **Safari**: Limited support for client certificate selection
- **WebCrypto API**: Supported in all modern browsers

## Troubleshooting

### Certificate Errors

```
SSL_CERTIFICATE_VERIFY_FAILED
```
- Ensure you've imported `certs/ca.crt` to your browser's trusted CAs
- Check that the server is using the correct certificate

### Access Denied

```
401 Unauthorized
```
- Ensure you've imported a user certificate (`user1.pem`, etc.)
- Check that the certificate hasn't expired

### Decryption Fails

```
Access denied or decryption failed
```
- The user may not be in the authorized list for that data block
- Check that the certificate matches one of the envelopes

## License

This project is for educational and demonstration purposes.

## Credits

Based on the original Babblib concept for PKI-based attribute restriction.
# bblib
