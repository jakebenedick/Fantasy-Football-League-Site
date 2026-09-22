# ADR 0003: Co-manager retention and privacy contract

- Status: accepted
- Date: 2026-09-22

## Decision

For an enrolled pilot league, FourthDahn may retain normalized public Sleeper
league evidence for the current season and two previous seasons. The data is
used to provide league-specific history and decision support. Profiles will not
be combined into a cross-league manager directory.

Allowlisted raw provider observations may be retained for at most 30 days for
reconciliation and troubleshooting. Diagnostic logs should be retained for at
most 14 days and must not contain raw payloads or usernames. Superseded derived
results and explanations may be retained for at most 30 days. Active pilot
league evidence is retained while the league remains enrolled; removal must
cascade to dependent features and explanations.

No Sleeper credentials, private messages, arbitrary profile metadata, or league
action permissions are collected. Model training on league data is outside this
decision and requires a separate policy decision and notice.

## Consequences

Privacy disclosures and a documented correction/removal path must exist before
the persistence feature is enabled outside local development.
