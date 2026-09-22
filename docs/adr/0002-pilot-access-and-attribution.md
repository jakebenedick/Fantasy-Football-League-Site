# ADR 0002: Allowlisted pilot and conservative attribution

- Status: accepted
- Date: 2026-09-22

## Decision

Co-manager persistence will begin with an operator-controlled allowlist of
approximately three to five Sleeper dynasty leagues. Public username lookup is
not authentication and will not be described as member verification.

Managers are identified by immutable Sleeper user ID within a league family,
not by username or display name. Rosters remain season-specific identities.
FourthDahn will record timestamped ownership observations and derive ownership
intervals only to the precision supported by those observations.

A change from owner A at one observation to owner B at a later observation
establishes a handoff window, not an exact handoff time. An event is attributed
to a manager only when event-specific evidence or a supported ownership interval
places it outside an ambiguous window. Otherwise it remains roster-level
history and is excluded from manager tendencies.

## Consequences

Historical imports may contain roster activity that cannot be assigned to a
person. The UI and APIs must represent uncertain attribution explicitly rather
than favoring higher apparent coverage.
