# Babblib - Project Documentation for AI Agents

## Project Overview

**Babblib** is a proof-of-concept Python implementation demonstrating **restricted access to encrypted data attributes using PKI (Public Key Infrastructure)** principles. The project implements a mechanism where data attributes are encrypted and can only be decrypted if the receiver possesses the appropriate decryption keys in their keychain.

### Core Concept

The system allows data to be stored in a block where:
- Each attribute is associated with a public key hash
- Only users with the corresponding decryption key in their `PropertiesKeyChain` can access specific attributes
- The data block can be padded with invalid/random data to prevent information leakage about the number of valid attributes

### Key Components

1. **BlockWithRestrictedEncryptedAttributes**: A dictionary containing encrypted data blocks
   - Keys are public key hashes (e.g., `'0xabc-Age'`)
   - Values are encrypted attribute data (in this demo, plaintext like `'Age=51'`)
   - Contains padding entries (e.g., `'InvalidElement1'`) to obfuscate the block structure

2. **PropertiesKeyChain**: A dictionary mapping public key hashes to decryption keys
   - Only entries present in both the data block and keychain can be decrypted
   - Acts as the access control mechanism

3. **DecrytpWithPrivateKey()**: Function to decrypt data using a private key
   - Takes the data block, keychain, and public key as parameters
   - Returns the decrypted value for the specified public key

## Project Structure

```
babblib/
├── AGENTS.md                           # This file - AI agent documentation
├── Babblib-Description.pdf             # Detailed project description document
└── babbletest.py                       # Main demonstration script
```

## Technology Stack

- **Language**: Python 3
- **Dependencies**: None (uses only standard library)
- **Project Type**: Proof-of-concept / Demonstration script

## Build and Run Commands

### Running the Demonstration

```bash
# Navigate to project directory
cd /home/marchon/kimi-projects/babblib

# Run the demonstration script
python3 babbletest.py
```

### Expected Output

```
ReadableKeys
['0xabc-Age', '0xabc-Gender']
0xabc-Age
Age=51
0xabc-Gender
Gener=SISMALE
```

## Code Organization

### File: `babbletest.py`

The single-file implementation contains:

1. **Data Definitions** (lines 20-43):
   - `BlockWithRestrictedEncryptedAttributes`: Dictionary with encrypted data and padding
   - `PropertiesKeyChain`: Dictionary with decryption keys

2. **Decryption Function** (lines 45-46):
   - `DecrytpWithPrivateKey()`: Simulates decryption by direct dictionary lookup

3. **Access Logic** (lines 48-59):
   - Iterates through data block keys
   - Checks for intersection with keychain keys
   - Prints accessible attributes and their decrypted values

## Security Model

### Current Implementation (Demonstration)

The current code is a **simplified demonstration** where:
- Values are stored as plaintext (not actually encrypted)
- The "decryption" is a simple dictionary lookup
- This is intentional to demonstrate the concept without cryptographic complexity

### Production Considerations

For a production implementation, the following would be required:
- Actual encryption of values in `BlockWithRestrictedEncryptedAttributes`
- Proper PKI integration for key management
- Secure key storage for `PropertiesKeyChain`
- Padding with cryptographically random data

### Obfuscation Features

The data block includes:
- Invalid/padding entries to hide the true number of valid attributes
- Lorem ipsum-style text as placeholder data
- Duplicate key names (e.g., two `'InvalidElement9'` entries)

## Development Conventions

### Code Style

- Python comments use `#` for inline documentation
- Comments explain the security model and encryption concepts
- Variable names use CamelCase (e.g., `PropertiesKeyChain`)
- Function names use CamelCase with typos preserved (e.g., `DecrytpWithPrivateKey`)

### Data Format

- Public key hashes follow pattern: `0xabc-{AttributeName}`
- Attribute values follow pattern: `{Key}={Value}`
- Padding keys follow pattern: `InvalidElement{N}`

## Testing

### Manual Testing

The current project does not include automated tests. Testing is done by:

1. Running the script and verifying output
2. Modifying `PropertiesKeyChain` to test access control:
   - Add/remove keys to see which attributes become accessible
   - Add new entries to `BlockWithRestrictedEncryptedAttributes`

### Example Test Cases

```python
# Test 1: Add new accessible attribute
PropertiesKeyChain['0xabc-State'] = '0xabc-State-Key'
# Expected: State=NH should appear in output

# Test 2: Remove all keys
PropertiesKeyChain = {}
# Expected: ReadableKeys should be empty
```

## Security Considerations

### Limitations of Current Implementation

1. **No Actual Encryption**: Values are stored in plaintext
2. **No Key Verification**: No cryptographic validation of keys
3. **In-Memory Storage**: No persistence or secure storage mechanisms
4. **Information Leakage**: Key names reveal attribute types

### Recommended Improvements

1. Implement actual encryption (e.g., AES, RSA)
2. Use proper PKI certificate management
3. Implement secure key storage (e.g., hardware security modules)
4. Add authentication and authorization layers
5. Use constant-time comparison to prevent timing attacks

## Documentation

- **Babblib-Description.pdf**: Contains the original project specification with diagrams
  and detailed explanation of the PKI-based attribute restriction concept.

## Notes for AI Agents

- This is a conceptual demonstration, not production code
- When modifying, maintain the separation between data block and keychain
- Preserve the padding/invalid entries to maintain the security demonstration
- The typo in `DecrytpWithPrivateKey` is in the original code and may be intentional
- Comments describe the intended cryptographic behavior, not the current implementation
