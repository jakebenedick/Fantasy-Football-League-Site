# FourthDahn

Read-only Sleeper MVP foundation with Next.js and a typed FastAPI provider boundary.

## Implemented

- Username lookup, season league listing, league/roster/member import
- Cached Sleeper NFL player catalog with normalized names, positions, teams, status,
  injuries, eligibility, and player headshots (the upstream catalog is fetched at
  most once per day)
- Internal normalized league context and selected-roster identification
- Source timestamps, stable upstream error handling, and fixture-based tests
- Responsive frontend flow for username lookup, league selection, roster display,
  league-wide team browsing, league settings, refresh state, and
  mobile/tablet/desktop layouts
- On-demand dynasty context with manager avatars, reconstructed future draft-pick
  ownership, prior-season records, and head-to-head trade history
- Draft-status-aware pick inventory that removes a season's picks after its league
  draft is complete
- Clickable draft-pick provenance timelines reconstructed from completed trades
  across the dynasty league chain
- Separate starter, bench, taxi-squad, and injured-reserve roster groups
- Responsive team grid and season-switchable future draft-capital board
- League-history archive with per-season standings and playoff-bracket champions
- Collapsible season reports, direct column sorting, user-keyed finish charts, and
  on-demand player ownership timelines across drafts and transactions
- Repeatable Docker definitions

## Run locally

Requires Python 3.11+ and Node 20+.

```bash
cp .env.example .env
python3 -m venv .venv
source .venv/bin/activate
pip install -e 'apps/api[dev]'
uvicorn app.main:app --app-dir apps/api --reload
```

Then run `npm install && npm run dev` in `apps/web`. API docs: `http://localhost:8000/docs`; web: `http://localhost:3000`. With Docker installed, use `docker compose up --build`.

## Verification

Run the same checks used by the GitHub Actions Verification workflow before opening a pull request.

```bash
(cd apps/api && python -m pip install -c constraints-ci.txt '.[dev]' && python -m pip check && python -m ruff check app tests && python -m mypy app && python -m pytest -q)
(cd apps/web && npm ci --ignore-scripts && npm run lint && npm run typecheck && npm run test && STATIC_EXPORT=1 NEXT_TELEMETRY_DISABLED=1 npm run build)
```

CI runs fixture-based tests and a static production build with no production credentials.
It does not deploy. Require both **API checks** and **Web checks and production build** in
GitHub branch protection before relying on CI as a merge gate.

## Deploy for league feedback

The repository includes a root `Dockerfile` and `render.yaml` for a single-service
Render deployment. Next.js is exported during the Docker build and FastAPI serves
those static assets and the same-origin `/api/*` routes from one public process.
No Node server is used at runtime. An optional PostgreSQL statistics cache is configured by
`DATABASE_URL`; the Render blueprint provisions a database for it. This is reference-data
storage, not yet a private account or tenant database.

1. Push this directory to its dedicated GitHub repository.
2. In Render, choose **New → Blueprint** and select the repository.
3. Review the `fourth-down` free web service and deploy it.
4. Share the generated `https://fourth-down-….onrender.com` URL.

The free service may sleep after 15 minutes without traffic and can take about a
minute to wake. Move to a paid instance or another production platform before
using the application for latency-sensitive workloads.

Only `.env.example` is committed. Local environment files, dependency folders,
build output, caches, and generated metadata are excluded by `.gitignore` and
`.dockerignore`.

## API

- `GET /health`
- `GET /api/v1/sleeper/users/{username}`
- `GET /api/v1/sleeper/users/{username}/leagues?season=2025`
- `GET /api/v1/sleeper/users/{username}/leagues/{league_id}`
- `GET /api/v1/sleeper/players/{player_id}`
- `GET /api/v1/sleeper/leagues/{league_id}/team-history/{owner_id}`
- `GET /api/v1/sleeper/leagues/{league_id}/pick-history`

## Decisions, risks, and next increment

The MVP is a modular monolith. Sleeper payloads are validated at the adapter boundary and normalized before exposure. Fetching is on demand; an optional PostgreSQL cache stores NFL statistics. Private account persistence and authorization are not yet implemented. Docker definitions are present.

Current gaps are authentication, persistent player caching, projections, and lineup construction. The current in-process player cache respects Sleeper's once-daily guidance but resets when the API process restarts; production should persist this catalog. Next, add a fixture-backed projection interface and deterministic standard/FLEX/SUPER_FLEX slot allocator. AI explanations should consume only that structured result and remain optional.


## API resource controls

The public Sleeper API has process-local sliding-window rate limits, request admission
limits, and a bounded in-memory league history cache. Requests rejected by admission
controls return 429 or 503 JSON responses with a Retry-After header. Health checks and
static assets are unaffected.

| Environment variable | Default |
| --- | ---: |
| API_GLOBAL_REQUESTS_PER_MINUTE | 240 |
| API_PEER_REQUESTS_PER_MINUTE | 120 |
| API_MAX_INFLIGHT | 8 |
| API_HEAVY_MAX_INFLIGHT | 4 |
| SLEEPER_MAX_CONNECTIONS | 8 |

The peer limit uses the ASGI server's resolved client address; the application does not
parse forwarding headers. Verify trusted proxy configuration and load-test real UI flows
in staging before production. These are single-process controls, not a distributed
quota or a guarantee of upstream request-rate compliance. For multi-worker or replica
operation, add shared edge/gateway quotas, metrics and a coordinated upstream limiter.

League history retains at most 16 cached snapshots for five minutes. In-progress loads
for the same league share a lock, and locks are reclaimed when no caller remains.
The unauthenticated /api/v1/sleeper/nfl-statistics/warm route has been removed; stats
imports currently occur through existing bounded analysis reads. Reintroduce prewarming
only through an authenticated internal job with licensing, scheduling, and resource
controls. No live provider calls are required by the fixture tests.

## Release controls

The Render Blueprint proposes deploying only after CI checks pass. Verify the actual
Render service and linked branch before merging; its dashboard configuration may differ.
During rollout, disable production auto-deployment until staging verification is complete.
Require GitHub pull requests and the API checks and Web checks and production build
status checks on main, enforce restrictions on bypass and force pushes, and confirm
rollback instructions. The workflow does not deploy or alter provider-side settings.
