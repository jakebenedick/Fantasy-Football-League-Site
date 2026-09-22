# FourthDahn Co-Manager Architecture Brief

**Status:** proposed architecture for review; no implementation or deployment authorized by this document.
**Audit date:** September 22, 2026. **Repository revision:** `9f117a88627f90a78ef053ccdf628d8a4a034176`.
**Product:** Know your league. Make the call.

Start with an evidence-backed manager trading profile inside the existing team view. Persist a small, reconciled history of transactions, assets, league seasons, and ownership observations. Show counts, windows, coverage, and source trades before introducing archetypes. Preserve the Python/FastAPI modular monolith, PostgreSQL, and statically exported Next.js frontend.

The architectural constraint is evidence quality. Existing history views supply useful material, but they do not establish historical ownership, historical player value, or complete transaction coverage. The privacy policy also explicitly promises no persistent Sleeper league database. Durable ingestion requires a deliberate product-policy change before activation.

## 1. Current-state architecture

### Verified implementation

| Area | What the code currently does | Source |
|---|---|---|
| Frontend | Next.js 14.2.21, React 18, TypeScript; feature-organized services/components; Vitest and Testing Library | [package.json](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/apps/web/package.json>), [feature hook](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/apps/web/src/features/league-shell/hooks/useLeagueDashboardData.ts>) |
| Production | Root Docker build exports Next.js; FastAPI serves static output and same-origin API; one Uvicorn process | [Dockerfile](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/Dockerfile>), [main.py](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/apps/api/app/main.py>), [Next config](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/apps/web/next.config.mjs>) |
| HTTP boundary | Pydantic response models; request-scoped HTTPX client; GET endpoints and mapped provider errors | [routes.py](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/apps/api/app/api/routes.py>), [client.py](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/apps/api/app/integrations/sleeper/client.py>) |
| Provider/domain separation | Separate Sleeper payload models and internal API models; provider models ignore unrecognized fields | [provider models](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/apps/api/app/integrations/sleeper/models.py>), [domain models](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/apps/api/app/domain/models.py>) |
| Shared history | `LeagueHistoryRepository` follows `previous_league_id`, fetches season resources, deduplicates transactions within a season, and caches snapshots for 300 seconds | [history_repository.py](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/apps/api/app/services/history_repository.py>) |
| Existing analytics | Activity counts, trade pairs, team records, trade histories, pick lineage, player movements, weekly starter/bench scoring | [activity](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/apps/api/app/services/league_activity.py>), [team history](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/apps/api/app/services/team_history.py>), [matchups](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/apps/api/app/services/matchup_history.py>) |
| NFL statistics | nflverse statistics, DynastyProcess identity mapping and latest FantasyPros rankings; optional PostgreSQL storage for weekly NFL statistics; memory caches and fallback reads | [scoring_audit.py](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/apps/api/app/services/scoring_audit.py>), [nfl_stats.py](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/apps/api/app/repositories/nfl_stats.py>) |
| Persistence | Two NFL-statistics tables created lazily by repository code; no league event database or migration framework found | [nfl_stats.py](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/apps/api/app/repositories/nfl_stats.py>) |
| Deployment declaration | Render web service plus PostgreSQL, both declared free; local Compose defines API and web only | [render.yaml](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/render.yaml>), [Compose](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/docker-compose.yml>) |
| Identity and preferences | Public username selects a roster; no authenticated user account. Saved league contains only username, league ID, season, version | [storage.ts](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/apps/web/src/features/onboarding/storage.ts>), [privacy](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/apps/web/app/privacy/page.tsx>) |

No co-manager feature pipeline, ruleset registry, learned model, LLM client, durable job runner, or migration directory was found in tracked application code. This is a source audit, not verification of the live Render deployment, production data, traffic, or billing.

### Partial capabilities and correctness boundaries

- History is a reusable ingestion seam, but its snapshots still contain provider models and exist only in process memory. They are not a durable normalized analytical dataset.
- History loading scans at most ten linked seasons and fixed weeks 1–18 for transactions and matchups. It has no explicit visited-ID cycle check or persisted completeness ledger. The query league is called the root, but is not a canonical dynasty-family identity.
- Season ownership is a single fetched roster-to-user map. Team history, trade pairs, draft attribution, and player history reuse that map for earlier events. A midseason replacement can therefore inherit another person's apparent behavior.
- Current player age, injury, position and eligibility are available. Historical matchup display also enriches with the current player catalog. These are not event-time snapshots.
- Transactions preserve players and picks but discard FAAB transfers, bid settings, and status-update timestamps. A transaction's `created` timestamp is not proof of completion time.
- Activity counts filter completed transactions. `PlayerHistoryService` and `original_players()` do not apply the same completed-status filter. A manager feature must use one explicit eligibility rule rather than inherit these view-specific differences.
- Activity ignores nonpositive matchup points to avoid future placeholders; legitimate zero or negative scores are possible. Matchup display converts missing player points to zero. Neither convention is safe for analytical completeness.
- Bench-point totals exist; an optimal legal lineup solver does not. A high-scoring bench player may be ineligible for the vacant slot.
- League finish position combines bracket placements with a wins/points fallback. Team-history championship fallback can use the latest bracket round. Distinguish confirmed outcomes from reconstructed estimates.
- `replace_season()` actually skips already-imported NFL seasons. It does not revise corrected statistics or incrementally update a previously imported current season. Several NFL/ranking memory caches have no expiry.
- History cache TTL controls reuse, not deletion: expired entries and per-league lock entries are not proactively evicted. The policy's statement that caches expire needs this distinction addressed.

### Documentation drift

[README](</Users/jakebenedick/Documents/ChatGPT/Fourth Dahn/README.md>) says no runtime database and PostgreSQL is deferred; both conflict with the NFL-statistics repository and Render blueprint. Its API list omits history, activity, matchups, statistics, and warming endpoints. Its proposed next step centers projections/lineup allocation rather than the requested league-behavior product.

The privacy policy accurately distinguishes no persistent **league** database from available NFL data, but does not clearly disclose the existing durable NFL cache. It says the app already uses AI/ML; no model invocation was found. Clarify present deterministic statistics versus planned AI. Its no-persistent-league statements appear in the hero, summary, collection table, storage, and user choices; all require coordinated updates if Phase 0 is enabled.

### Audit validation

Working tree was initially clean. Frontend baseline: **22 test files, 29 tests passed** with `npm test --prefix apps/web -- --reporter=dot`. Backend tests were inspected but execution via `python3 -m pytest apps/api/tests -q` failed because that interpreter lacks pytest. No backend pass claim, live API check, database integration check, or production build claim is made. Existing backend fixtures use HTTPX mock transports, in-code payloads and monkeypatching. No PostgreSQL reconciliation, ownership-transfer, or inference evaluation suite was found. This change adds planning documentation only.

## 2. Existing data that can support manager analysis

| Input | Immediate analytical use | Qualification |
|---|---|---|
| Linked season IDs and settings | Group league history; define scoring and roster context | Chain must be validated; historical setting changes are not captured |
| User IDs and roster owners | Associate observed teams with public accounts | Names are presentation only; event-time ownership remains uncertain |
| Completed trade transactions | Count participation, identify counterparties, player receipts and pick flows | Preserve every side, including three-way trades; FAAB is currently lost |
| Waivers, adds, drops | Completed move counts and observed churn | Failed/absent claims do not establish interest or inactivity |
| Drafts, picks, traded-pick inventories | Pick lineage, draft selections, current pick exposure | Separate original roster, current holder, draft slot and eventual selection |
| Weekly matchups | Actual lineups, team scores and player contributions | Missing scores, slot eligibility, locked rosters, corrections and completion need validation |
| Records and brackets | Results and competitive context | Final outcomes cannot explain what was knowable at an earlier trade |
| NFL production and scoring functions | Production-based context under explicit league scoring | Require source revisions, publication times and correct historical settings |
| Latest rankings/catalog | Present-day roster context | Never historical trade value, age or injury evidence by default |
| Existing counterpart trade UI | Evidence drill-down and profile placement | Selected user is an unverified viewing perspective, not a logged-in identity |

Sleeper's current documentation describes read-only access without a token, mutable usernames, status timestamps, FAAB trade transfers and waiver bids. The adapter should preserve the necessary fields explicitly. Documentation does not establish complete ownership history or point-in-time player valuation. Commercial API use requires discussing licensing with Sleeper. These are provider facts to account for, not inferred capabilities. [Sleeper API documentation](https://docs.sleeper.com/)

## 3. Important missing or ephemeral data

**Foundational gaps:** durable league-family mapping, ingestion manifests, transaction revisions, event-time ownership, full asset legs, provider corrections, coverage by endpoint/period, source hashes, and analytical versions.

**Historical context gaps:** verified birth dates; historical position/eligibility; injuries with observation/publication times; value/rank snapshots by league format; per-week settings changes; pre-lock available rosters and restrictions; production known before each event. Backfilling today's API cannot recreate observations that were never captured. Mark unavailable rather than manufacturing history.

**Coverage questions to resolve with fixtures and a bounded pilot:** offseason transaction buckets, old-season week conventions, league rollover, malformed/cyclic chains, deleted/corrected transactions, startup versus supplemental drafts, co-managers and orphan rosters, and commissioner adjustments. Do not label a fixed 1–18 scan “all time.”

**Opportunity is not visible:** public completed trades do not contain the full offer/rejection/negotiation history. No acceptance probability, responsiveness, willingness to trade, or preference strength can be estimated merely from completed deals. Low activity is not disengagement.

## 4. Recommended first-release product definition

**“How this manager trades in this league.”** Add a profile panel to an opponent's team page, with the same information available for the selected team.

The first release shows:

1. Completed trade participation by season and selected time window.
2. Picks received, sent and net acquired, broken down by target season and round.
3. Player assets received/sent, without unsupported value grades.
4. Trades involving the selected viewing manager, distinguishing shared participation from direct asset exchange in multi-party trades.
5. Source trade lists, coverage gaps, ownership-attribution status and freshness.

Default to current plus two previous league seasons, with per-season views and a visible end date. Do not pool across unrelated leagues. If ownership cannot be established, show **roster history with uncertain manager attribution**, not a confident personal profile. Users can still learn which assets moved without misassigning those decisions.

No free-form chat is required. Templates can explain the counts. Phase 2 may add nonexclusive, time-bounded tendencies such as “higher trade activity” and “net pick acquisition.” Recommendations arrive only after profile reliability is demonstrated. Defer veteran/youth preference, injury buying, consolidation value, lineup inefficiency, rebuild/contend intent and risk labels.

## 5. Proposed canonical data model

This is a logical schema for review, not an executable migration. Implement only the Phase 0/1 subset first. Use PostgreSQL schemas `ingest` for restricted provider observations, `league` for normalized facts, and `analysis` for derived results. Keep the current NFL tables separate until migrated safely.

```mermaid
flowchart LR
  P[Sleeper public reads] --> R[Restricted observations and coverage]
  R --> E[Normalized event revisions and snapshots]
  E --> F[Versioned deterministic features]
  F --> I[Optional versioned tendencies]
  F --> X[Evidence-bound explanation]
  I --> X
  X --> U[Manager profile and evidence views]
  E --> U
```

### Identity and snapshots

| Table | Keys and important fields | Invariant |
|---|---|---|
| `league.family` | UUID PK, provider, created_at | Stable internal identity; discovering an earlier season does not change it |
| `league.season` | UUID PK, family_id FK, provider, provider_league_id, season, previous_provider_id | Unique `(provider, provider_league_id)`; validate links, branching and cycles before family merges |
| `league.manager` | UUID PK, provider, provider_user_id | Unique provider user ID, never username; no cross-platform person matching |
| `league.roster_season` | UUID PK, season_id FK, provider_roster_id | Unique `(season_id, provider_roster_id)`; roster number alone is not global identity |
| `league.franchise_link` | prior_roster_id, next_roster_id, basis, confidence, evidence_ref | Optional validated roster continuity, independent of owner continuity |
| `league.ownership_observation` | roster_id, manager_id nullable, observed_at, source_revision | Records what was fetched; does not backdate ownership |
| `league.ownership_interval` | roster_id, manager_id, valid_from/to nullable, time_precision, basis, attribution_status, revision | Known bounds distinct from estimates; unknown periods stay unknown; co-manager group supported without inventing individual action attribution |
| `league.settings_snapshot` | season_id, scoring JSONB, ordered slots, relevant settings, effective_at nullable, observed_at, hash | Revisions, not overwrites; unknown effective date explicit |
| `league.roster_snapshot` | roster_id, players/slots/taxi/IR, observed_at, effective_at nullable, source_revision | Present roster observations are not historical lock snapshots |
| `league.week_snapshot` | season_id, week, season_type, roster_id, revision, game completion, points, custom_points, settings_ref | Ordered starter slots and player scores in child rows; preserve missing versus zero |
| `league.outcome_snapshot` | roster_id, period, record, qualification, placement, champion, basis, observed_at | Explicit provider result versus reconstructed rank |
| `league.player_context` | player_id, context_type, effective_at, published_at nullable, observed_at, format, source, revision, payload | NFL context, not a manager profile; historical eligibility only when supported |

Observing owner A on date X and owner B on date Y identifies a **change window**, not an exact transfer date. A historical end-of-season owner map is snapshot-level attribution only. Exact attribution requires event-specific evidence or validated ownership intervals. Manual corrections must be controlled, sourced assertions with revisions, not edits to upstream facts. Without authenticated administration, operator-reviewed corrections are the initial mechanism.

### Events, assets and provider observations

| Table | Keys and important fields | Invariant |
|---|---|---|
| `ingest.run` | UUID, family_id, trigger, started/finished_at, status, code_version | A failed attempt cannot masquerade as a complete import |
| `ingest.observation` | UUID, run_id, endpoint/resource/bucket, fetched_at, HTTP status, payload hash, redacted payload, redaction_version, expires_at | Separate provider-shaped observation from normalized facts; no arbitrary metadata retention |
| `ingest.coverage` | run_id, season_id, resource, expected scope, received scope, state, reason | States include complete-for-scope, partial, unavailable and unknown; empty success differs from failed fetch |
| `league.event` | UUID, provider, season_id, provider_event_id, event_type | Transaction unique `(provider, season_id, provider_event_id)`; draft event key includes draft ID and pick number |
| `league.event_revision` | event_id, revision, status, created_at, completed_at nullable, occurred_at, time_basis, first_seen_at, observed_at, semantic_hash, normalizer_version, supersedes | Immutable revisions; no duplicate revision on unchanged semantic content |
| `league.event_source` | revision_id, observation_id, JSON pointer, retained_source_excerpt | Multiple observations can attest to one revision; minimal excerpt remains auditable after raw expiry |
| `league.event_party` | revision_id, roster_season_id, ownership_ref nullable, attribution_status | Preserve all parties, including parties without modeled asset legs |
| `league.asset_leg` | revision_id, stable leg_key, kind, player_id or pick_id or currency, quantity, from_roster nullable, to_roster nullable, resolution_status | Free agency endpoints explicit; unknown endpoint distinct from free-agent pool; exactly one asset identity per leg |
| `league.pick_asset` | UUID, family_id, target_season, round, original_franchise_ref nullable, draft_scope, resolution_status | Never identify by current owner; unresolved cross-season origin remains provisional |
| `league.pick_alias` | pick_id, season_id, provider original_roster_id, target_season, round, draft_scope | Provider observation maps to stable asset; avoid collisions across supplemental drafts |
| `league.draft_selection` | draft_id, pick_no, round, slot, receiving_roster, player_id, pick_id nullable, selected_at nullable, observed_at | Unique `(provider, draft_id, pick_no)`; eventual selection not knowable before draft |

A trade is one event with all transfer legs, not one event per side. Link a player sender from an explicit matching drop when present; an absent sender in a multi-party trade remains unresolved unless another source proves it. Do not assume every other participant directly exchanged assets. Validate asset conservation where endpoints are known. Store waiver bids separately from FAAB traded amounts and preserve native units; never compare different leagues' budget units directly.

Temporal contract: **event/effective time** says when something happened; **observed time** says when FourthDahn saw it; **publication time** says when external context became available. Record timestamp precision and basis. `created` may serve as a visibly marked fallback, not silently become `completed_at`. Draft start time is not individual pick time.

Historical reconstruction as of event date and “what FourthDahn knew then” are different query modes. Use the latter for prospective evaluations. Backfilled events may appear in reconstructed history, but backfilled context is not automatically admissible for a historical recommendation. Require `published_at <= decision_cutoff`; where publication cannot be established, require observation before cutoff or mark unavailable. Corrections after cutoff must remain distinguishable.

### Features, inference and explanations

| Table | Essential fields |
|---|---|
| `analysis.feature_run` | family, manager/roster subject, window, cutoff, input revision manifest/hash, feature_set_version, identity_version, settings_refs, created_at |
| `analysis.feature_value` | run_id, feature_key/version, value nullable, numerator, denominator, units, eligibility/exclusions, coverage, sample_size, evidence_strength, unavailable_reason |
| `analysis.feature_evidence` | feature_value_id, event_revision or snapshot_revision FK, contribution, inclusion/exclusion reason |
| `analysis.inference_run` | feature_run_id, method, ruleset/model version, cohort manifest, score vector, thresholds, sensitivity result, abstentions |
| `analysis.explanation` | feature/inference refs, claims JSON, cited evidence refs, renderer/prompt/model version, validation result, text, expires_at |
| `analysis.job` | kind, family_id, dedupe_key, state, attempt, due_at, lease_until, last_error, input/output revision |

Index events by season/time, parties by roster/event, ownership by roster/time, snapshots by subject/time, and feature runs by subject/window/version. Use database uniqueness constraints and FKs; test exclusive asset-kind checks and valid interval bounds. Numeric scores retain precision until display. Keep provider IDs as text.

### Ingestion, reconciliation and migrations

1. Register only selected pilot league families. Fetch provider resources with bounded concurrency, timeouts, retries with backoff/jitter and a shared request budget. Resume per resource/bucket from durable job state.
2. Validate at the existing provider boundary; allowlist stored fields before persistence. Capture unknown schema counts without logging entire payloads.
3. Stage normalized revisions and coverage. Duplicate bucket responses must yield one event. Identical retries add observations, not feature counts. Canonicalize unordered maps/legs for hashing while preserving ordered lineup slots.
4. Publish a consistent data revision transactionally for the available scope. Partial imports remain explicit; use last good results with staleness labels where possible. Do not hold DB transactions while awaiting network calls.
5. Rescan active/current and neighboring transaction buckets, including rollover; reconcile older periods less frequently. Missing data in one response is not deletion. Quarantine apparent removals until repeated complete fetches or explicit provider state resolve them.
6. Reconcile pick transfers against observed pick inventory. Discrepancies become exceptions, never invented trades. Detect unexpected family branches and identity reassignment before publishing manager tendencies.
7. Recompute affected subject/windows after an event, identity, settings or context revision. Invalidate explanation caches through the complete input hash; retain superseded runs only within retention limits.

Use numbered SQL migrations with a checksum/version table and a single deployment lock, fitting the existing psycopg approach. Establish a migration baseline for the two existing NFL tables without dropping them. Phase 0 migration creates identity, events, minimal settings snapshots, provenance, coverage and jobs. Phase 1 creates feature/evidence results. Later migrations add weekly/context and inference tables as features require them. Move lazy schema creation out of request paths. Use expand/backfill/switch/contract deployment steps and test migrations against both empty and existing databases.

## 6. Candidate manager features and precise definitions

All metrics use a half-open UTC window `[start, end)`, explicit season IDs, a data cutoff and a feature version. Only completed, non-superseded event revisions count. A manager metric includes only attributable events; uncertain events remain visible as roster history and excluded counts. Zero means an observed zero in adequate coverage; unavailable means unknown. A partial-history count is labeled “observed,” with no implication of completeness.

Let `T` be distinct eligible trades involving the subject, `D` covered days of attributable ownership, and `A` relevant asset legs. “Covered” means successfully retrieved scope under a validated provider coverage contract, not merely no HTTP error. If that contract cannot be established, report observed counts only.

| Feature | Exact proposed definition | Eligibility and interpretation |
|---|---|---|
| Trade count | `count(distinct event_id in T)` | A three-team trade counts once per subject |
| Trade activity rate | `30 * count(T) / D` | Null if `D=0`; compare identical season phases; no propensity claim |
| Pick receipts/sends/net | Count pick legs to/from subject; net = received − sent; grouped by target season and round | Counts, not summed “value”; unresolved origins visible separately |
| Pick receipt share | Trades with ≥1 received pick / `count(T)` | Denominator zero → null; one trade with five picks counts once |
| Future-pick send share | Trades sending ≥1 pick whose target season exceeds event's league season / `count(T)` | Same-season predraft picks shown separately; no calendar-year shortcut |
| Player flow | Count player legs in and out, grouped by historical position if known | Repeated transfers are repeated movements, not distinct career players |
| Counterparty history | Count trades with both subjects; separately count direct resolved legs between them | Shared three-way participation is not necessarily direct exchange |
| Activity by phase | Trades or completed nontrade events / covered ownership days within each phase, multiplied by 30 | Versioned phase calendar: predraft, postdraft/preseason, regular, fantasy playoffs, post-season; unknown boundaries omitted |
| Waiver/free-agent activity | Distinct completed waiver events and free-agent events separately; add and drop legs separately | Never count a paired add/drop as two waiver claims |
| Short holding churn | Players added via nontrade then dropped via nontrade within 14 days / eligible nontrade player additions | Follow each acquisition episode; require full 14-day follow-up, resolved ownership and no intervening exit; exclude right-censored episodes |
| Age mix | Median age at acquisition and share age ≥27 among player receipts with verified DOB | Age = completed birthdays at event date; 27 is a proposed descriptive threshold, not universal veteran value; show by position and age coverage |
| Injury-status acquisition | Receipts with qualifying pre-event documented injury status / receipts with valid status snapshots | Define status set/version; missing injury status is not healthy; prospective snapshot freshness ≤24h proposed |
| Rank deterioration acquisition | Receipts whose format-matched rank worsened ≥20 places between comparable snapshots approximately 30 days apart before trade / receipts with both snapshots | Proposed research feature; latest snapshot ≤7 days old and both before cutoff; ranking change is not proof of a bargain |
| Consolidation/depth shape | Share of trades sending ≥2 players and receiving exactly 1; inverse for depth shape | Describe package shape only; show accompanying picks/FAAB; “elite” requires independent event-time value evidence |
| Hindsight lineup gap | `max legal lineup score − actual comparable starter score`, under the same historical slots and eligible available players | Constrained assignment, each player at most once; exclude unresolved eligibility, lock/IR/taxi availability or score adjustments; hindsight is not decision quality |
| Recurring material gap | Weeks with gap ≥10 points / eligible completed weeks; show median gap too | Provisional threshold; ≥8 eligible weeks and ≥80% coverage before tendency language; never infer intention |
| Results/context | Observed record, verified qualification, championship and actual draft position as of cutoff | Final finish cannot be fed into an earlier contention feature |

No initial “risk-seeking,” “conservative,” “rebuilder,” or “contender” classification. Pick-flow direction plus age/production shifts could later support a neutral “longer-horizon asset acquisition” description. Trade frequency does not measure risk appetite. Outcomes do not establish motives.

## 7. Recommended initial inference method

| Method | Strength | Why/when to use |
|---|---|---|
| Deterministic metrics/rules | Reproducible and directly auditable | Phase 1 baseline; simplest defensible answer to the first product question |
| Weighted behavioral scores | Transparent multi-axis tendencies | Phase 2 if individual dimensions improve understanding; weights/thresholds published and versioned |
| Unsupervised clustering | May discover recurring combinations | Offline exploration across enough comparable histories; sensitive to scaling, missingness and league rules; cluster membership is not ground truth |
| Supervised classification | Can learn adjudicated categories | Only after independent labels, temporal/league-separated evaluation and demonstrated benefit over rules; no circular training on rule-generated labels |
| Temporal/sequence models | Could distinguish changes over time | Only with reliable event times, adequate sequences and benefit beyond rolling windows; complexity currently unjustified |
| LLM explanation of structured results | Flexible language and question handling | Optional later rendering step; no event ingestion, feature computation or unsupervised manager labeling by the LLM |

Start with facts and explicit abstention. Assess transparent scores after the first profile pilot rather than assuming archetypes are inherently useful.

For Phase 2, an initial proposal is a separate activity axis and pick-flow axis. Among comparable managers with adequate exposure, compute midrank percentile `100 * (number below + 0.5 * number tied) / cohort_size`. Store the cohort and ties; a one-person or uniform cohort cannot establish a meaningful distinction. Require at least six eligible managers for a league-relative tendency. Show raw values next to ranks.

Candidate labels: “higher trade activity” above the 75th percentile, “net pick acquisition” for positive net picks with supporting repeated trades. Keep score axes separate. Do not combine pick counts, age and win totals into one opaque “manager type.” Use current season and previous two seasons independently before any blended rolling result. Recency weights, if later used, must be fixed and displayed, with unweighted totals retained.

**Evidence strength is not a probability.** Proposed tendency gates: ≥5 eligible trades for trade-share language, ≥90% scoped coverage, no unresolved attribution in the supporting events, and adequate peer exposure. Smaller samples still show facts but say “insufficient evidence for a tendency.” Stronger language additionally requires agreement across at least two season windows and a leave-one-trade-out sensitivity check that preserves direction. These are unvalidated release policies to tune on fixtures/pilot data, not statistically calibrated confidence.

Rate comparisons need at least 90 covered ownership days in the same phases. A verified zero is reportable; a zero count alone does not support a permanent low-activity label. Bootstrap intervals, when useful, resample whole trades or time blocks rather than individual asset legs. Do not present a numeric classification confidence until a real labeled calibration study supports it.

## 8. Evidence and explanation design

Each insight is a claim object: subject, league, window, as-of cutoff, numeric finding, feature ID/version, input run/hash, ruleset version if any, numerator/denominator, sample size, coverage, exclusions, identity certainty, strength assessment, settings/cohort references, and evidence IDs. A count of zero cites a coverage manifest, not an empty unexplained list.

Illustrative template, **not an audited real manager result**:

> In the covered 2024–2025 seasons, this roster participated in 8 completed trades, receiving 6 picks and sending 3. Two trades also involved the selected manager. Historical manager attribution is uncertain for 2024; those events are excluded from manager tendencies. View trades and coverage.

Every count opens the relevant full trade, including all parties, player/pick/FAAB legs and timestamp basis. Separate eventual pick outcome from what was known when the pick moved. Show supporting and contrary evidence for tendencies; do not cherry-pick favorable trades.

Phase 1 uses deterministic templates. If LLM rendering is later added, send only approved claim objects and compact evidence excerpts with pseudonymous manager references. Treat league/team names as untrusted text. No raw transaction dump, unrestricted tools, or hidden profile enrichment. Require structured output with claim/evidence IDs; verify citations, numbers, allowed labels and dates. Unsupported or unsafe output falls back to templates. Version prompt, model identifier, sampling configuration, renderer and safety checks; key caches by the full evidence and version manifest. Changes to evidence invalidate generated text.

## 9. API and frontend implications

Keep existing routes intact. Add provider-neutral analytical routes backed by internal models; resolve a Sleeper league ID into the canonical family through a small context endpoint.

| Proposed endpoint | Contract |
|---|---|
| `GET /api/v1/co-manager/context?sleeper_league_id=…` | Family ID, roster/manager identities, available windows, import status, coverage |
| `GET /api/v1/co-manager/leagues/{family_id}/managers/{manager_id}/profile?window=…&as_of=…&perspective_manager_id=…` | Feature values, optional tendencies, explanation claims, source revision, freshness and exclusions |
| `GET /api/v1/co-manager/leagues/{family_id}/rosters/{roster_id}/profile?window=…` | Roster-level facts when personal attribution is unavailable |
| `GET /api/v1/co-manager/leagues/{family_id}/evidence/{event_id}?revision=…` | Safe normalized event details and provenance, not raw provider blobs |
| `GET /api/v1/co-manager/leagues/{family_id}/coverage` | Per-resource/season status and pending/failed import information |

Bound windows and pagination; validate that subjects and evidence belong to the requested family. Return profile `status=ready|partial|pending|unavailable`, typed null reasons and timestamps. Existing ready results can be stale while refresh runs. Unknown resource is 404, unsupported/invalid window 422, temporary infrastructure failure 503. Include immutable result IDs/ETags. Perspective is only a public viewing filter and never authorization.

Initially operator-enrolled imports run internally; GET profile reads should not launch unbounded historical jobs. If self-service enrollment is later approved, design a separately protected, rate-limited job endpoint and its notice flow. It writes FourthDahn job state only, with no Sleeper write capability. Do not copy the public NFL warming GET into an unrestricted league-backfill interface.

Add `features/co-manager` services/types/components. Reuse `OpponentHistoryPanels`, `TradeComparison`, pick-history navigation, team identity presentation, and existing loading patterns. Show facts first, period selector, “why this appears,” coverage/identity notices, and a paginated evidence drawer. Include accessible loading, stale, partial, error, and insufficient-evidence states. Keep analysis out of saved-league local storage. Call the counterpart “selected manager,” not “logged-in user.” No buttons for executing league actions or promised trade acceptance.

## 10. Infrastructure and deployment changes

Keep one codebase and deployment image. Add a scheduled batch entry point using the same service/domain code, PostgreSQL job leases and per-family locking. It is a separate process role, not a separate ML service. A short scheduled drain can handle pilot imports; a worker becomes warranted when queue latency targets cannot be met by scheduled batches. Do not depend on in-process FastAPI background work surviving restarts.

Proposed pilot schedule: once daily refresh for enrolled active leagues, recent-bucket reconciliation after refresh, weekly old-season reconciliation, daily cleanup. Keep history browsing on cached published revisions. Adopt 15–60 minute active refresh only if feedback shows daily freshness is insufficient. Persist the shared player catalog at most daily; do not repeatedly fetch it once per league. Instrument call counts before increasing cadence.

The current loader makes approximately `41 + completed_drafts` calls per season: league, rosters, members, 18 transaction buckets, 18 matchup buckets, drafts, bracket and draft-pick requests. Ten seasons with one draft each are about 420 calls, before catalog and other request work. Split resource loading so a trading profile need not fetch every matchup. Refresh cost must track changed scopes, not reread entire histories on every view.

Add database configuration to local setup, a migration command, retention/refresh configuration, feature flags, scheduler configuration and a DB-aware readiness endpoint. Keep `/health` as liveness. Use least-privilege roles for app reads/writes versus migrations. Verify backups with restore drills; a configured URL alone is not durability.

The declared Render free database is unsuitable as the sole durable store: Render documents 30-day expiry and no backups; free web services also sleep and lose local state. Change plans before enabling retention-dependent features. [Render free-service limits](https://render.com/docs/free)

**Cost planning assumptions, not a vendor quote:** budget roughly $30–$75/month for a small paid web/database/scheduled-job pilot, with a proposed $100 monthly review threshold. Verify actual selected tiers in Render before purchase; the pricing page did not expose usable tier amounts in this audit. [Render pricing](https://render.com/pricing) Existing NFL statistics may dominate memory/storage; measure them separately from new league data.

For capacity sizing, an illustrative 100 leagues × 3 seasons × 1,000 transactions × 2 KB normalized data is about 600 MB before asset rows, indexes, revisions and backups. Allow several multiples and measure actual pilot rows; this is not a volume forecast. Raw retention is capped separately. Report cost per imported league, refresh and profile request. Phase 1 incurs no model-token cost. Later model cost = explanation cache misses × input/output tokens × selected model rates; set quotas before enablement. Licensing costs are unknown and excluded.

Observability: import duration/errors/retries, provider calls and 429s, missing buckets, identity uncertainty, reconciliation exceptions, queue lag, stale profiles, DB growth, feature duration, abstention rate, explanation rejection rate and unit cost. Logs carry run IDs and error categories, not payloads/usernames or free-text prompts. Define pilot targets of warm profile p95 <1 second, daily refresh completed within 24 hours, and no silent partial-data publication; validate under measured load.

Technology thresholds:

- **Kafka:** only if independent consumers and measured durable fan-out/replay throughput exceed the PostgreSQL job/event approach.
- **Vector database:** only for a demonstrated semantic retrieval workload that structured evidence queries cannot serve. Manager metrics do not require embeddings.
- **Feature-store platform:** only when multiple production models/services need shared online/offline features that versioned SQL/Python cannot manage reliably.
- **Kubernetes:** only if independently scaled services and organizational operations needs justify its burden.
- **Separate ML service:** only for materially different runtime/GPU, scaling or security isolation needs. Offline training and batch inference fit the monolith initially.

## 11. Privacy, fairness and misuse risks

Durable public-data aggregation changes the product's privacy posture. Before enabling it, revise every no-persistence claim, disclose purposes/categories/retention/deletion, explain ownership uncertainty, and distinguish public lookup from authentication. A public username is not proof of consent or authority over league mates. Start with a small operator-enrolled pilot whose participants receive the revised notice; do not represent one manager's opt-in as everyone else's consent.

Proposed retention defaults for decision: current plus two prior seasons for normalized league events and required provenance, raw allowlisted observations for 30 days, superseded analytical outputs/explanations for 30 days, diagnostic logs for 14 days, and inactive pilot league purge after 90 days without renewal/use. Keep only minimal source excerpts needed for retained claims, with the same expiry as their normalized events. Advancing the season removes older analytical coverage; do not advertise unlimited history. Longer retention requires an explicit revised purpose and choice.

Delete dependency-linked features and explanations when source records expire. Include backups in the deletion timeline and prevent restored backups from resurrecting purged leagues through a suppression/replay process. Manager identifiers shared across leagues are deleted when no retained records require them. Offer a documented operator removal/correction channel while no authenticated account system exists; verify requests out of band and record minimal audit information. Publish actual removal/backup deadlines once infrastructure is chosen. Saved-league deletion remains browser-only and must not be mislabeled as deleting server data.

Exclude avatars, team-name histories and arbitrary metadata from analytical storage unless needed for display; keep display attributes separately and briefly. No cross-league public dossiers, bulk manager directory, protected-trait inference, real-world personality diagnosis or model training on league data in Phase 0–3. Robots/noindex and quotas reduce exposure but are not access control. If private/member-only analysis becomes a requirement, add real identity verification before claiming privacy; username lookup cannot provide it.

Never turn low activity, poor results or lineup gaps into tanking, collusion, disengagement or bad-faith assertions. League settings, schedule, ownership tenure and missingness can explain apparent differences. Label tendencies about observed fantasy behavior with uncertainty. Offer contradictory evidence and a correction path. Exclude accusatory labels even if users request them. Predictions must not masquerade as facts or acceptance guarantees.

External model processing remains optional and disabled initially. Before activation, select/configure the provider, document submitted fields and provider retention, and update disclosures. Training requires the separate notice already promised in the existing policy. Confirm permissions for commercial provider/dataset use before commercial release; public availability does not itself settle licensing.

## 12. Testing and evaluation plan

Create small synthetic, hand-calculated “known history” fixtures; do not treat current code outputs as the truth oracle. Fixture IDs and expected outputs become versioned review artifacts.

| Fixture/counterexample | Expected result |
|---|---|
| Same trade returned in three buckets, then replayed | One event and one participation count per manager; stable semantic hashes |
| Pending → complete → corrected transaction | Eligibility only after completion; revision trail; affected profiles/explanations invalidated |
| Three-way trade with players, picks and FAAB | All assets conserved where resolvable; shared participation distinct from direct exchange |
| Traded pick changes hands repeatedly and is drafted | Stable pick identity; eventual player hidden from pre-draft context |
| Owner replaced midseason; renamed user; same roster number elsewhere | No cross-person or cross-league conflation; uncertain window abstains |
| Co-managed/orphan roster | Team-level evidence; no invented acting individual |
| One trade acquiring five picks | Counts visible; insufficient evidence for persistent pick preference |
| Fully covered zero trades versus missing transaction bucket | True observed zero versus unavailable/partial, never identical outputs |
| Missing offseason coverage; chain >10 seasons; cycle/branch | Bounded traversal, explicit truncation/coverage, no inflated all-time claim |
| Injured today but healthy/unknown at past trade | No historical injured-asset label from current status |
| Current ranking or future championship attached to past decision | Leakage check rejects future context |
| Bench QB outscoring starter RB; negative/zero scores; IR/lock restrictions | Legal slot constraints enforced; incomplete eligibility abstains |
| Record changes from quiet season to active season | Time-specific profiles, no permanent class |
| Add near window end; immediate drop; intervening trade | Churn handles censoring and episode boundaries |
| Malicious team name or explanation with fabricated figure/accusation | Treated as data; unsupported text rejected; template fallback |

Evaluate at distinct levels:

- **Factual correctness:** exact expected event/leg counts, rates and rounding; property tests for conservation, deduplication and order independence. SQL integration tests cover FKs, concurrent jobs, lease recovery, revisions and rollback.
- **Reproducibility:** frozen input revisions/configuration yield identical feature results and input hashes. Generated prose need not be byte-identical; approved factual claims must be.
- **Temporal leakage:** time-cutoff tests physically remove post-cutoff observations and verify unchanged eligible outputs; test event, publication and observation clocks independently. Fit transforms only on training partitions.
- **Identity continuity:** zero false merges in adversarial fixtures; pilot reporting of attributable versus uncertain events with manual review of replacements. Do not improve coverage by guessing.
- **Stability and samples:** leave-one-trade-out tests, time-block resampling, adjacent-window and missing-data perturbations; measure label flips and score shifts. Legitimate regime changes should remain visible.
- **Calibration:** initially audit qualitative strength against evidence validity, not likelihood of future trades. Later probability models require a defined target, held-out reliability diagrams, Brier/log loss and abstention coverage. Abstained examples must remain in reports.
- **Faithfulness and harm:** 100% numeric/citation agreement and zero accusatory outputs in the release fixture suite; human review for subtler unsupported implications. A clean suite is not proof of zero production risk.
- **Usefulness:** proposed pilot of 3–5 dynasty leagues. Ask participants to find the source of an insight, distinguish evidence from inference and explain whether it improved a trade approach. Target ≥80% successful evidence-finding/comprehension and a median usefulness score ≥4/5; report sample sizes, disagreement and selection bias. Do not use trade acceptance as the sole success metric.
- **Version comparison:** run old/new rules on the same frozen corpus; diff metric values, labels, abstentions, coverage, runtime and costs. Review every material change before switching defaults; preserve rollback versions within retention.

Learned-model evaluation must hold out both future periods and whole league families. Group overlapping managers across train/test where evaluating generalization to unseen people, and account for reciprocal trades shared by two profiles. Labels need multiple human reviewers, an explicit rubric and adjudication; user self-description and league reputation are not unquestioned ground truth.

Release gates: all deterministic/identity/leakage fixtures pass; migration/restart/reconciliation and deletion tests pass; every displayed insight has retrievable retained evidence; pilot comprehension meets target; backend and frontend suites run in an equipped environment; no unexplained ruleset regressions. Roll out behind a feature flag and keep existing league views available.

## 13. Phased implementation roadmap

### Phase 0 — Instrumentation and durable historical data

- **User value:** dependable history, visible coverage and fewer repeated provider fetches; enables trustworthy later profiles.
- **Schema:** migrations baseline, league family/season/roster/identity observations, event revisions and player/pick/FAAB legs, minimal settings, provenance, coverage, retention and jobs.
- **Services/jobs:** bounded resumable ingestion, deduplication, ownership reconciliation, pick-inventory checks, purge and replay commands; daily pilot refresh.
- **API:** internal import status plus scoped coverage/context reads; existing history endpoints unchanged initially.
- **Frontend:** freshness, coverage and ownership-uncertainty components; revised disclosures before activation.
- **Tests/evals:** duplicate/correction/three-way trade fixtures, migration integration, concurrent jobs, restart recovery, removal and chain traversal tests.
- **Infrastructure:** durable backed-up PostgreSQL; scheduled same-image command, bounded database connections and monitored quotas; no model dependency.
- **Risks:** notice mismatch, incomplete historical ownership, overstated coverage, full-history request bursts.
- **Exit criteria:** pilot histories replay without duplicates; every published event has provenance and scope status; uncertainty preserved; restore and purge demonstrated; policy/data-model decision accepted.

### Phase 1 — Deterministic manager profiles

- **User value:** see how frequently a manager trades and how picks/players have moved, with supporting trades and selected-counterparty context.
- **Schema:** feature runs, values and evidence links; renderer/version metadata; no archetype tables required yet.
- **Services/jobs:** versioned trade/pick feature computation after data revisions; deterministic explanations; automatic invalidation.
- **API:** manager/roster profile and evidence endpoints with partial/unavailable states and bounded windows.
- **Frontend:** team-page profile panel, counts by season, evidence drawer and “insufficient evidence” presentation.
- **Tests/evals:** exact golden feature fixtures; identity exclusions; null/zero distinctions; component/accessibility tests and pilot comprehension.
- **Infrastructure:** existing Phase 0 resources; target warm p95 <1 second and daily freshness.
- **Risks:** implying intent from counts, confusing roster and manager history, users reading unknown as zero.
- **Exit criteria:** full provenance coverage for displayed metrics, all deterministic gates pass, useful pilot feedback and no misleading attribution found in reviewed profiles.

### Phase 2 — League-relative archetypes and confidence

- **User value:** interpret observed behavior relative to this league, with multiple tendencies that can change by season.
- **Schema:** cohort manifests, inference runs, versioned score definitions, evidence-strength and sensitivity results; add only justified historical context snapshots.
- **Services/jobs:** transparent score rules, cohort eligibility, leave-one-out sensitivity and abstention; clustering remains offline research.
- **API:** optional tendencies/axis scores with raw measures, threshold and cohort information.
- **Frontend:** neutral tendency labels, season comparisons, uncertainty and counterevidence; no forced archetype.
- **Tests/evals:** small/uniform cohorts, sample perturbation, season changes, league-setting differences, old/new version comparison and comprehension studies.
- **Infrastructure:** batch CPU in the same stack; no GPU or separate model serving.
- **Risks:** unstable percentiles, correlated features, false precision and league-specific bias.
- **Exit criteria:** score descriptions outperform raw facts in pilot usefulness without reducing comprehension; unstable/small cases abstain; every label can be explained from versioned rules.

### Phase 3 — Co-manager recommendations using profiles

- **User value:** evidence-backed trade approaches and alternatives that combine league behavior with the selected roster's current needs.
- **Schema:** recommendation input manifests, current-context freshness, approved claims and optional explanation/prompt/model versions; short retention for user scenario inputs.
- **Services/jobs:** deterministic candidate/context builder, recommendation constraints and evidence validator; optional LLM renderer behind quotas and fallback. No league action execution.
- **API:** bounded scenario-analysis contract using selected public perspective; explicit current decision time, context freshness and missing inputs. Introduce abuse controls for cost-incurring requests.
- **Frontend:** “consider this approach,” alternatives, counterarguments and cited history; no “will accept” language. Roster/lineup/waiver recommendations require their own validated context before inclusion.
- **Tests/evals:** scenario correctness, temporal freshness, explanation faithfulness, injection, harmful framing, outages and latency/cost; user decision-support studies.
- **Infrastructure:** optional configured model-provider access; token/cost ceilings and cache; update disclosures before sending data.
- **Risks:** stale value data, overpromising predictions, model fabrication, inappropriate persuasion, unnecessary external disclosure.
- **Exit criteria:** recommendations improve usefulness over profile-only control; every factual claim validates; templates work on provider failure; no execution capability; privacy notice matches actual behavior.

### Phase 4 — Learned models, only if justified

- **User value:** demonstrably better behavior summaries or future-pattern estimates than transparent baselines.
- **Schema:** consent/notice records as required by the approved program, dataset manifests, labeling/adjudication, split definitions, model artifacts/versions and evaluation reports. Training retention separately approved.
- **Services/jobs:** offline training and batch inference in the existing repository; deterministic baseline remains a fallback. Sequence models considered only against simpler temporal features.
- **API:** same profile contract with explicit model/version and validated uncertainty; no requirement to expose clusters as labels.
- **Frontend:** understandable reasons, change history, limitations and user feedback; no added complexity without proven value.
- **Tests/evals:** prospective and family-held-out comparisons, calibration, identity leakage, stability, fairness across supported league formats, drift and rollback.
- **Infrastructure:** separate training resources only when measured runtime demands; model serving stays in-process/batch until isolation is justified.
- **Risks:** insufficient labels, circular truth, leakage, overfitting to a few leagues and permanent profiling.
- **Exit criteria:** predeclared material gain over rules on held-out data, acceptable calibration/stability, reviewed harm metrics, reproducible training and explicit training-policy notice. If unmet, do not ship learned models.

## 14. Architecture decisions to record as ADRs

| Draft ADR | Recommended decision | Revisit trigger |
|---|---|---|
| 001: First product boundary | Evidence-backed league-specific trade/pick profiles | Pilot demonstrates another slice has greater value with adequate data |
| 002: Identity and time | Separate manager, season-roster, franchise and ownership evidence; keep event/observation/publication clocks | New provider evidence improves attribution |
| 003: Durable ingestion | Revisioned relational events plus snapshots and coverage in PostgreSQL | Measured workload exceeds relational approach |
| 004: Privacy and retention | Bounded pilot collection, published retention/removal; no cross-league dossiers or training | New use/retention requirements with notice |
| 005: Feature and inference boundary | Deterministic features first; nonexclusive transparent tendencies later; abstention required | Learned approach passes predefined evaluation |
| 006: Explanation boundary | Structured claims and deterministic templates; optional validated LLM rendering | Demonstrated utility gain from generation |
| 007: Operations and migration | Same-image scheduled jobs, durable leases, numbered migrations, backed-up DB | Queue latency or scale requires dedicated worker |
| 008: Evaluation and release | Identity, provenance, leakage and harmful-output gates; version diff and rollback | Expanded product scope needs new evaluation targets |
| 009: Historical external context | No current-as-historical substitution; format/time/source-specific context | Licensed historical sources become available |
| 010: Viewer identity/access | Public perspective is unverified; operator-enrolled pilot; no claimed member-only access | Private accounts, member access or self-service persistence requested |

These are ADR candidates, not accepted decisions. Record alternatives and consequences when the foundational scope is agreed; do not silently mark this brief as implementation approval.

## 15. Three highest-impact decisions to make next

1. **Approve the product slice and attribution standard.** Recommend trading/pick-flow profiles with evidence and roster-level fallback. This establishes a useful release without promising inferred motives or unsupported historical ownership.
2. **Approve the durable-data/privacy contract.** Recommend a notified, operator-enrolled pilot, current plus two prior seasons, bounded retention and an explicit removal process. Decide whether public perspective is sufficient or verified member access is required; that changes authentication scope and release sequencing materially.
3. **Approve the canonical identity/time model and durable operating budget.** Recommend separate season rosters and ownership evidence, immutable event revisions, coverage manifests and PostgreSQL migrations, with a $30–$75/month planning allowance subject to actual tier verification. Without this foundation, profile labels would rest on unreliable identity and disposable history.

## Recommended first vertical slice

Ship **“Trade and pick-flow profile with evidence”** for one enrolled Sleeper dynasty league across the current and two previous seasons: ingestion and coverage → full trade asset normalization → conservative owner attribution → deterministic counts and pick flow → a typed profile API → the existing opponent team panel with source-trade drill-down.

Its acceptance example is concrete: selecting a manager shows exactly which covered trades and pick transfers support the totals, identifies excluded ownership-uncertain events, survives a process restart, and produces the same counts after a repeated import. An upstream correction changes the relevant totals and invalidates the explanation. A sparse or incomplete history says so.

This answers a real league-specific question before a trade conversation while building the reusable identity, event, provenance, time and evaluation foundation for later modeling. It delivers value even when the correct inference is “insufficient evidence.”
