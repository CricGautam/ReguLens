# NovaCart Cryptography and Encryption Standard

**Document ID:** NC-POL-002  
**Version:** 2.1  
**Owner:** Platform Security Engineering  
**Effective date:** 2026-03-01  
**Review date:** 2027-03-01  
**Classification:** Internal — Confidential  
**Approval status:** Current and approved

## Control Requirements

### NC-ENC-001 Data-at-Rest Encryption
Production customer data, backups and portable storage shall use approved AES-256 encryption or an approved equivalent.

### NC-ENC-002 Data-in-Transit Encryption
External and internal production communications shall use TLS 1.2 or higher with approved certificate-management processes.

### NC-ENC-003 Key Management
Encryption keys shall be generated, stored, rotated and destroyed through a centralized approved key-management service.

### NC-ENC-004 Key Custody
NovaCart employees shall not export production keys or share key material through tickets, email or source code.

Evidence shall include configuration exports, certificate inventories, key-rotation reports and cryptographic standards exception records.

**Synthetic policy notice:** Fictional internal document for testing.
