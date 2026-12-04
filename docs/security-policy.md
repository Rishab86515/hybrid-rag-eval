# Information Security Policy

Kestrel Ridge Logistics (fictional company). Policy SEC-001. Owner: Security team.

## Passwords and multi-factor authentication

All accounts must use the company password manager (Vaultkeep). Passwords must be at least 14 characters and unique per service. Multi-factor authentication is mandatory for email, VPN, cloud consoles and source control; hardware keys (YubiKey) are required for production access.

## Device security

Laptops must have full-disk encryption enabled, automatic screen lock after 5 minutes, and the endpoint agent (Sentinel EDR) running. Operating system updates must be installed within 14 days of release. Lost or stolen devices must be reported to the Security team within 1 hour so the device can be remotely wiped.

## Data classification

Data is classified as Public, Internal, Confidential or Restricted. Customer shipment data and personal data are Confidential. Payment card data and credentials are Restricted and must never be stored in tickets, chat or shared drives.

## Reporting a security incident

Report suspected phishing, malware or data leaks immediately in the #sec-incidents Slack channel or by calling the security hotline on extension 4400. Do not investigate on your own and do not delete the suspicious email; use the "Report phish" button in the mail client.

## Access reviews

Access to production systems is reviewed every quarter by the system owner. Access is revoked within 24 hours when an employee leaves or changes role.
