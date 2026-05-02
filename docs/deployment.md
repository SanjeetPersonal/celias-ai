# Celias AI — Deployment Architecture (target, not deployed)

This is the deployment plan against which `/build/infra/` stubs are written. Nothing in this document is currently running in a customer environment. It describes the target stack, environment contracts, rollout sequencing, and rollback triggers for V1 production.

## 1. Target stack

| Layer | Choice | Why |
|---|---|---|
| Cloud | AWS (us-east-1, us-west-2 active-active) | HIPAA BAA available; broadest region availability for healthcare customers |
| Compute | ECS Fargate (API services), EKS for the audit log writer | Audit log writer benefits from finer-grained pod control; everything else is fine on Fargate |
| Edge | CloudFront + AWS WAF + AWS Shield Advanced | DDoS protection table stakes for healthcare-adjacent workloads |
| Data | Postgres 16 on RDS Multi-AZ + read replicas | Mature, well-understood, RLS support |
| Object storage | S3 with bucket-level encryption (KMS-managed CMKs) | Audit log exports, signed disclosure bundles |
| Secrets | AWS Secrets Manager + Parameter Store | Auto-rotation for DB passwords; manual for signing keys |
| Auth | Auth0 OIDC (enterprise SSO) | Faster than rolling our own; supports SAML for hospital procurement |
| Observability | Datadog (BAA in place) for metrics, traces, logs | Standard healthcare-tier choice |
| CI/CD | GitHub Actions → ECR → ECS deploy via blue/green | Familiar, integrates with ECS/EKS |

## 2. Environments

| Env | Purpose | Data | Customer access |
|---|---|---|---|
| local | Developer laptops | Synthetic only | None |
| staging | Pre-production validation | Synthetic + masked design-partner | Internal + design-partner UAT |
| prod-canary | First 5% of prod traffic | Real customer data | Subset of customers (opt-in) |
| prod | Full customer traffic | Real customer data | All customers |

No customer data flows to staging. Design-partner UAT runs on synthetic profiles drawn from `data/profiles/_*.json`.

## 3. Environment contract

Every service reads the same set of env variables. Stubs are in `/build/infra/env.sample`.

## 4. Networking

- All services in private VPC subnets; ALB in public subnet.
- VPC endpoints to S3, KMS, Secrets Manager (no traffic over public internet).
- Database subnets isolated from compute subnets; access via security-group rule, not by IP.
- Customer-facing API behind WAF rules: rate-limiting, geo-fencing for non-supported countries, OWASP top-10 managed rules.

## 5. Data residency

- All customer data resides in US regions.
- International expansion is explicitly out of V1 scope; V2 may add EU residency for an EU healthcare AI vendor segment, but that requires a separate compliance posture (GDPR + EU AI Act + EHDS).
- Audit log per-tenant tables can be moved to per-region partitions later without breaking the schema.

## 6. Rollout

V1 production launch sequence:

1. **Week 0:** Provision AWS account, set up Org SCPs (no public S3, no IMDSv1, etc.), enable GuardDuty + Security Hub.
2. **Week 1:** Stand up staging. Deploy API gateway + Living Regulatory Map service. Validate against synthetic profiles.
3. **Week 2:** Deploy Posture/Disclosure/Questionnaire engines + Audit Log writer. Run full verification suite (`queries/_verify_posture.py`) against staging environment.
4. **Week 3:** Deploy customer console (React replacement for V0 Streamlit app). Internal user testing.
5. **Week 4:** prod-canary for first design-partner customer (opt-in). Monitor for 1 week.
6. **Week 5+:** Roll to all customers as they migrate from V0 SDK.

## 7. Rollback triggers

A deploy is automatically rolled back on:

- Error rate >2% over 5 min on any production service.
- p99 latency >2x baseline over 5 min.
- Any audit-log chain-verification failure detected post-deploy.
- Any customer-data table schema migration that fails the dry-run.

Rollback is fully automated; on-call is paged. The rollback runbook is at `docs/runbooks/rollback.md`.

## 8. Disaster recovery

- RPO: 5 minutes (RDS continuous backups + transaction log shipping to read replicas in us-west-2).
- RTO: 1 hour for read-only (failover to replica), 4 hours for full read-write (region failover).
- Audit log chains are fully reconstructable from the source-of-truth Postgres tables; the hash chain itself acts as the integrity check.

## 9. Subprocessors (BAA required)

Every subprocessor below has a BAA in place before any production traffic touches PHI through any pathway. The vendor-check skill (see `celias-legal:vendor-check`) is the gating mechanism for adding new ones.

| Subprocessor | Role | BAA |
|---|---|---|
| AWS | Compute, storage, networking | Yes |
| Auth0 | Identity provider | Yes (Okta-tier) |
| Datadog | Observability | Yes |
| Anthropic / OpenAI / etc. | Model providers | Per-customer; Celias does NOT route customer PHI through model providers |
| (transactional email) | Customer notifications | Yes (Postmark or similar with BAA) |

## 10. Code stubs in /build/infra/

- `Dockerfile.api` — multi-stage build for the API services
- `Dockerfile.audit` — separate image for the audit-log writer (different runtime requirements)
- `terraform/` — module skeletons for VPC, RDS, ECS, CloudFront, Auth0
- `env.sample` — environment variable contract
- `migrations/` — Postgres migration scaffolding (Alembic)

These are deployment-ready scaffolds; they do not deploy to a real environment until V1 launch is approved.

## 11. Out of scope for V1

- Multi-region active-active read-write (write traffic stays in us-east-1; us-west-2 is read replica + DR target).
- Self-hosted on-prem deployment for hospitals (V2+ only).
- Customer-managed KMS keys (V2; V1 uses AWS-managed keys with key policies that allow only the audit log service).
- BYOC (bring-your-own-cloud) — explicitly out of scope; we are SaaS-only at V1.
