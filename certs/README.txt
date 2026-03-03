Babblib Demo Certificates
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
