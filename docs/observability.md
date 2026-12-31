# Operational monitoring and availability

## Local telemetry (implemented)

Every 60 seconds (configurable) each running API process writes one aggregate
JSON event to the Uvicorn error logger, at INFO or WARNING depending on the
threshold results. A final window is emitted during normal application
shutdown. A window containing no traffic is still emitted as a heartbeat while
the process is awake.

| Setting | Default | Behavior |
| --- | --- | --- |
| TELEMETRY_ENABLED | true | Set false to disable collection and reporting |
| TELEMETRY_INTERVAL_SECONDS | 60 | Window duration, 15–3600 seconds |

Event `fourthdahn.telemetry.v1` contains:
- Window duration in seconds and API operations using an explicit route-template
  allowlist, with unrecognized/pre-routing requests grouped as `unmatched`.
- Completion counts by 2xx/3xx/4xx/429/5xx/cancelled/other; handling duration
  totals, maximums, slow completed requests (> 2 s) and fixed, noncumulative
  latency buckets (upper bounds in milliseconds plus overflow).
- Sleeper transport request counts, outcomes, and duration. Expected HTTP 404s
  are distinct from transport failures; model validation issues may be reflected
  in API 502s rather than the upstream transport result.
- History memory/archived season, player catalog, and defense-stat cache
  outcomes: hits, misses, coalesced reads, invalid data, writes, failures,
  and oversized entries where applicable. Archive read errors may also lead to
  miss counters (fallback to source).
- Rate and capacity admission rejections and triggered alert codes.

These measurements are bounded per process, reset after each window, and
do not retain individual requests, usernames, IDs, request paths/query strings,
client IP addresses, headers, credentials, or payloads. The container disables
Uvicorn's ordinary access log, which otherwise records parameterized URLs.
This is not a guarantee that host, proxy, third-party, or exception logs omit
sensitive information. Review their settings and retention independently.

## Initial alert thresholds

Each warning event includes fixed alert codes. Thresholds apply to a single
configured interval; cancelled requests are excluded from API and upstream
error/slow-rate denominators. These are provisional tuning values, not SLAs.

| Code | Condition |
| --- | --- |
| api_server_errors | >=20 completed API requests, >=5 5xx, >=10% 5xx |
| api_slow_requests | >=20 completed API requests, >=25% slower than 2 s |
| api_capacity | >=5 capacity rejections |
| api_rate_limited | >=10 rate-limited rejections |
| sleeper_failures | >=10 completed Sleeper requests, >=20% unexpected failures |
| archive_cache_degraded | Any archive read/write/maintenance error or invalid document |

When diagnosing warnings:
- First correlate with deployment timestamp, API operation, admission counts,
  and upstream errors. 5xx includes capacity responses; separate admission
  counts help distinguish local overload from failures.
- For latency, compare histogram distributions and cache outcomes for the
  affected operations, not only the maximum.
- For Sleeper failures, back off, inspect provider status/limits and avoid
  increasing traffic. For archive failure, keep the optional cache off or
  verify database availability, permissions and storage limits.
- For repeat capacity/latency warnings, perform a controlled staging load test
  before changing quotas or adding replicas. Existing admission is per-process.

## Optional external liveness monitoring

`.github/workflows/availability.yml` is a separate hourly (and manually
runnable) GitHub Actions workflow. The health job is skipped when the repository
variable `FOURTHDAHN_HEALTH_URL` is absent. Configure that variable only after
reviewing the deployment and possible hosting/Actions costs; for example,
`https://your-approved-service.example/health`. The probe requires a
credential-free HTTPS URL with an exact /health path, no query or fragment,
and does not follow redirects. It validates a small JSON response of
`{"status":"ok"}`, uses a ten-second request timeout and up to three attempts,
and reports a failing workflow without logging the configured URL or response.
The original /health endpoint remains a lightweight liveness check, not a
dependency readiness check.

After merging to the default branch, configure the approved URL, manually run
the workflow against staging, and deliberately verify the failure path using a
controlled unhealthy test target. Confirm repository Actions notification
preferences or connect a reviewed notification channel. No external alert
recipient, log drain, paid provider, repository variable, or deployment setting
is configured by this change. Scheduled runs can be delayed or dropped, and public-repository schedules may be disabled after extended inactivity. Repeat probes may
wake idle hosting services. Disable the variable if monitoring is unwanted.

## Limits and next steps

No new diagnostics endpoint is exposed. Runtime aggregates do not survive
restarts unless the hosting/log platform retains them. Windows are per
process, not a central multi-replica metric system; sleeping/stopped instances
emit no heartbeat. The external probe checks liveness, not NFL data, Sleeper
availability, database health, authentication, or billing. WARN logs provide
an automatic signal, not confirmed delivery of a page/email. No actual
production latency, cost, or availability data was collected in this change.

At staging, calibrate the thresholds with representative user flows, test
alert delivery, verify provider log retention and health monitoring, then
consider a shared metrics collector for replicas. Add explicit NFL-statistics
ingestion metrics and billing usage later; current counters quantify Sleeper
traffic, not spending. Continue to use fixture-only CI and the release runbook.
