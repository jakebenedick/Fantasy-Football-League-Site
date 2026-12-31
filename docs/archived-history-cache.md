# Archived history cache (proposed, disabled by default)

This is a demand-driven cache, not a warehouse, account database, scheduled data
harvester or source of truth. It reuses the PostgreSQL connection already
configured for reference statistics. No new hosted service or paid plan is
necessary to test it. Keep `ARCHIVED_HISTORY_CACHE_ENABLED=false` until the
activation checklist is approved.

## Behavior
- The root season always follows the existing five-minute process-local snapshot
  cache. On a miss it is fetched from Sleeper.
- On a linked previous-season cache miss, pull normalized upstream data.
  Persist a season only when Sleeper reports its status as `complete`.
  On a hit, validate the versioned document and verify league ID and status.
- The database TTL is 24 hours from insertion; reading does not extend it.
  The five-minute in-process snapshot may outlast the database TTL by up to
  five minutes. Expired rows are deleted on archive reads/writes and at startup
  and hourly while the process is running. No scheduled crawling or polling
  of Sleeper is introduced.
- The versioned table `sleeper_archived_history_v1` is capped at 64 rows and
  2 MiB per serialized payload (128 MiB maximum logical payload, not total
  PostgreSQL disk usage). Oversized seasons are served without persistence.
  Oldest-expiring rows are evicted. Unused manager metadata is discarded.
- SQL parameters are bound; transaction-level advisory locks serialize cache
  maintenance across replicas. They are never held during upstream calls.
  Connection, SQL statement and lock timeouts are set. A database failure
  bypasses the archive for the remainder of that history load.
- Neither credentials nor new private/account/billing data are collected.
  Cache content remains league data containing public identifiers and history.
  Never use this table as an authorization boundary or for private leagues.
- Cache reads are reusable across instances, but simultaneous misses in
  separate API workers can still issue duplicate upstream requests.
  Distributed admission and upstream coalescing are separate work.
- No TLS or backup settings are changed by this patch. Verify the provider's
  database security and secret handling before enabling.

## Activation checklist

1. Keep the flag disabled in production. Review the proposed privacy disclosure
   and obtain approval for storage, retention, source terms, removal process,
   backups and hosting costs. Do not treat existing API access as a
   commercialization license.
2. Review database permissions, private network/TLS configuration, backups,
   restore behavior and capacity. Use isolated staging and fixture-only data
   before importing a permitted test league. Ensure the operator can delete
   cached rows by league ID on request; public data may be fetched again.
3. Verify the real PostgreSQL CI integration test and run a staging restart
   and load test. Confirm cache misses, hits, expiry, fallback, and cleanup.
4. Ensure an hourly cleanup schedule remains effective even when the host is
   idle or suspended. The application maintenance loop only runs while awake.
   If strict deletion deadlines are required, configure independent maintenance
   before enabling; no such external job is provisioned here.
5. After privacy and release approval, enable the flag using hosting
   configuration and review errors and capacity. Verify the privacy page
   reflects the deployed behavior.

## Rollback and removal

Disable `ARCHIVED_HISTORY_CACHE_ENABLED` and restart all API instances to clear
memory. Disabling does not delete existing database records. An authorized
operator must clear the disposable archive table (and assess backup retention)
if rolling back persistence. For targeted removal use a parameterized DELETE
by league ID; for complete cache removal use `TRUNCATE sleeper_archived_history_v1`
in the correct database after approval. Never truncate the NFL statistics tables.
Without the optional archive, the ordinary Sleeper history path remains functional.

## Verification

Local fixture tests use an in-memory store and a mocked provider. A dedicated
PostgreSQL test runs in GitHub Actions against a disposable local test database
named `fourthdahn_cache_test`, with no production credentials. It exercises
schema creation, writes, new store instances, expiry, eviction and oversized
payload rejection. To run locally, provide an isolated database of that exact
name in `FOURTHDAHN_TEST_DATABASE_URL` (the integration test resets the archive
table).
