# Celias AI — Security Whitepaper (v0.1)

This is the document Celias hands to a customer's security team or hospital governance committee when they ask "is your platform safe to use with our PHI?". It is intentionally honest about what V0/V1 covers and what is in V2/V3 backlog.

## 1. Scope of this document

Celias AI is a regulatory-intelligence and compliance-workflow platform for healthcare AI vendors. This whitepaper describes Celias's security posture as architected for V1 production deployment. Where a control is a target (not yet implemented in V0), it is marked **(V1 target)**. Where a control is a future commitment, it is marked **(V2)** or **(V3)**.

## 2. Data classification

| Data class | Stored where | Encrypted at rest | Encrypted in transit |
|---|---|---|---|
| Regulatory research records | Postgres + git | Yes (KMS) | Yes (TLS 1.3) |
| Disclosure templates | Postgres + npm package | Yes (KMS) | Yes (TLS 1.3) |
| Customer profile (no PHI) | Postgres | Yes (KMS) | Yes (TLS 1.3) |
| Audit log entries (hashed PHI refs only) | Postgres per-tenant tables | Yes (KMS, per-tenant) | Yes (TLS 1.3) |
| **Raw PHI** | **Never on Celias systems** | N/A | N/A |

Celias does not store PHI in clear. Customer PHI lives in the customer's PHI store; Celias holds salted SHA-256 references in the audit log only.

## 3. Identity and access (V1 target)

- Customer authentication: OIDC via Auth0 (SSO, including SAML for enterprise tier).
- Service-to-service: mTLS, short-lived JWT tokens.
- Internal Celias staff: SSO + mandatory MFA + role-based access. Production database access requires JIT approval logged to a separate admin audit log.
- Customer audit logs are not accessible to Celias internal staff under normal operations; access requires formal customer-issued debugging request and is logged.

## 4. Audit log integrity

Every model interaction in a customer deployment can be recorded in the Celias Tamper-Evident Audit Log:
- Append-only; no edit, delete, or reorder operations.
- Hash-chained: each entry includes a SHA-256 of the prior entry. Tampering with entry N requires recomputing entries N..end-of-chain.
- Verifiable in O(n) time via `verify_chain(entries)`.
- Per-tenant Postgres tables with row-level security further restricting access.
- Subject identifiers are salted SHA-256 hashes; raw PHI never appears.

Schema: `/build/schema/audit_log.md`. Verification suite: `queries/_verify_posture.py` FIX 15.

## 5. Cryptography

| Use | Algorithm | Key management |
|---|---|---|
| At-rest encryption | AES-256-GCM via AWS KMS | AWS-managed CMKs (V1); customer-managed CMKs (V2 target) |
| In-transit | TLS 1.3 | ALB + CloudFront managed |
| Audit log entry hash | SHA-256 | Stateless |
| Audit log subject hash | HMAC-SHA-256 | Per-customer, per-epoch salt; rotated annually |
| Audit log signing key | HMAC (V1); Ed25519 (V2 target) | Stored in KMS; rotated quarterly |
| Disclosure SDK templates | Bundled snapshot validated against Python schema at SDK build time | N/A |

## 6. Network security (V1 target)

- All services in private VPC subnets; ALB in public subnet only.
- VPC endpoints to S3, KMS, Secrets Manager — no traffic over public internet for AWS service calls.
- AWS WAF in front of customer API: rate limits, geo-fencing (US-only V1), OWASP top-10 managed rules.
- AWS Shield Advanced for DDoS protection.

## 7. Vulnerability management

- Container images rebuilt weekly to pull base-image security patches.
- Dependency scanning via GitHub Dependabot + Snyk on every PR.
- SAST via CodeQL on every PR.
- DAST via OWASP ZAP weekly against staging environment.
- Penetration test annually by an independent third party (V1 target; first test scheduled within 90 days of V1 launch).

## 8. Incident response

See `docs/runbooks/incident_response.md` for the detailed runbook. Summary:
- 24/7 on-call rotation with paging via PagerDuty (V1 target).
- Severity-based response SLAs: SEV1 = 15 min ack, SEV2 = 1 hr, SEV3 = 4 hr.
- Customer notification of any security incident affecting their data: within 24 hours of confirmation, regardless of severity.
- HIPAA breach notification: within statutory timelines (60 days; many state laws shorter); customer engaged through their Business Associate Agreement.

## 9. Compliance

- **HIPAA Security Rule:** addressable safeguards covered (access controls, audit controls via Audit Log, integrity controls via hash chain, transmission security via TLS 1.3).
- **HIPAA Privacy Rule:** minimum-necessary respected; de-identification via hashed subject references.
- **HIPAA Breach Notification Rule:** customer-side BAA covers Celias's notification obligations.
- **State AI laws** (TX TRAIGA, NV AB 406, UT AIPA, IL WOPR, CA AB 3030): surfaced via Posture Engine and Disclosure Library.
- **ONC HTI-1:** source attributes covered via the Model Card generator.
- **SOC 2 Type II:** in-scope as V2 deliverable; not yet attested.
- **HITRUST:** not in V1 scope; reassessed when first hospital customer requires it.

## 10. Subprocessors

| Subprocessor | Role | BAA | Region |
|---|---|---|---|
| AWS | Cloud infrastructure | Yes | us-east-1, us-west-2 |
| Auth0 (Okta) | Identity provider | Yes | us-east |
| Datadog | Observability | Yes | us-east |
| Postmark (or equivalent) | Transactional email | Yes (BAA-eligible vendor) | us-east |

Celias does NOT route customer PHI through model providers (Anthropic, OpenAI, etc.). Customer-product model-provider relationships are between customer and provider directly.

The full subprocessor list is maintained at `docs/architecture.md` §9 and included in every governance pack.

## 11. What Celias is not

- Celias is not legal counsel. Outputs ship pending-outside-counsel and require customer engagement of qualified outside counsel.
- Celias is not a clinical validator. Performance metrics in model cards and bias reports are customer-supplied; Celias does not independently verify them.
- Celias is not a regulatory submission service. Customers remain the legally responsible party for any submission to FDA, CMS, ONC, or a state regulator.

## 12. Document version + review

- Version: 0.1 (V0 prototype)
- Authored: 2026-05-01
- Counsel review status: `pending-outside-counsel`
- Next review due: 90 days from authorship, or upon V1 launch, whichever first
