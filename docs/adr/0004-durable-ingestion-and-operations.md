# ADR 0004: Durable ingestion in the modular monolith

- Status: accepted
- Date: 2026-09-22

## Decision

FourthDahn will keep its FastAPI/PostgreSQL modular monolith. Durable league
history will use normalized, revisioned relational records, explicit coverage,
and idempotent jobs. Numbered SQL migrations will replace request-time schema
creation and will baseline the existing NFL statistics tables without dropping
data.

Development and verification will occur locally before production collection is
enabled. Production activation requires a durable database with backups and a
separately approved operating budget. Ingestion is disabled by default and
limited to configured pilot league IDs.

## Consequences

No message broker, vector database, feature-store product, Kubernetes cluster,
or separate ML service is required for the pilot. Scheduled ingestion may use
the same application image once local replay and reconciliation tests pass.
