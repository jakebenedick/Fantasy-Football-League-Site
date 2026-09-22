# ADR 0005: Evidence, inference, and explanation boundaries

- Status: accepted
- Date: 2026-09-22

## Decision

Co-manager functionality has three separate layers:

1. deterministic evidence derived from normalized events and snapshots;
2. versioned inference with visible samples, coverage, exclusions, and
   abstention;
3. human-readable explanations restricted to approved structured claims.

Phase 1 uses deterministic facts and templates. Later tendencies must be
nonexclusive, time-bounded, league-relative, and neutral. An LLM may eventually
render validated claims, but it will not ingest raw histories to calculate
features or invent manager types.

## Consequences

Every displayed insight must retain its input revision, calculation version,
window, sample size, coverage, and evidence references. Sparse or unstable data
must produce an explicit insufficient-evidence result.
