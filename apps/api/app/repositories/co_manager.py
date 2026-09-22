from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
import json
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

import psycopg
from psycopg.types.json import Jsonb

from app.domain.models import (
    CoManagerCounterparty,
    CoManagerImportSummary,
    CoManagerPickFlow,
    CoManagerTradeEvidence,
    CoManagerTradeProfile,
)


@dataclass(frozen=True)
class NormalizedRoster:
    roster_id: int
    owner_id: str | None


@dataclass(frozen=True)
class NormalizedAssetLeg:
    key: str
    kind: str
    from_roster_id: int | None = None
    to_roster_id: int | None = None
    player_id: str | None = None
    pick_season: int | None = None
    pick_round: int | None = None
    pick_original_roster_id: int | None = None
    faab_amount: float | None = None
    resolution_status: str = "resolved"


@dataclass(frozen=True)
class NormalizedTrade:
    transaction_id: str
    status: str
    occurred_at: datetime
    time_basis: str
    roster_ids: list[int]
    legs: list[NormalizedAssetLeg]
    semantic_hash: str
    source_excerpt: dict[str, Any]


@dataclass(frozen=True)
class NormalizedSeason:
    league_id: str
    season: int
    previous_league_id: str | None
    rosters: list[NormalizedRoster]
    trades: list[NormalizedTrade]
    coverage: list[tuple[str, int]] = field(default_factory=list)


class CoManagerRepository:
    def __init__(self, database_url: str) -> None:
        self._database_url = database_url

    @staticmethod
    def _stable_id(*parts: object) -> UUID:
        return uuid5(NAMESPACE_URL, ":".join(str(part) for part in parts))

    def persist_import(
        self,
        root_league_id: str,
        seasons: list[NormalizedSeason],
        raw_retention_days: int,
        code_version: str = "co-manager-v1",
    ) -> CoManagerImportSummary:
        observed_at = datetime.now(timezone.utc)
        new_revisions = 0
        observations = 0
        completed_trades = sum(len(season.trades) for season in seasons)

        with psycopg.connect(self._database_url) as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT family_id
                FROM league_data.league_season
                WHERE provider = 'sleeper' AND provider_league_id = %s
                """,
                (root_league_id,),
            )
            row = cursor.fetchone()
            family_id = UUID(str(row[0])) if row else uuid4()
            cursor.execute(
                """
                INSERT INTO league_data.league_family (id, provider)
                VALUES (%s, 'sleeper')
                ON CONFLICT (id) DO NOTHING
                """,
                (family_id,),
            )
            run_id = uuid4()
            cursor.execute(
                """
                INSERT INTO ingest.import_run
                    (id, family_id, trigger_type, status, code_version)
                VALUES (%s, %s, 'manual', 'running', %s)
                """,
                (run_id, family_id, code_version),
            )

            for season in seasons:
                season_id = self._stable_id("season", season.league_id)
                cursor.execute(
                    """
                    INSERT INTO league_data.league_season
                        (id, family_id, provider, provider_league_id, season,
                         previous_provider_league_id)
                    VALUES (%s, %s, 'sleeper', %s, %s, %s)
                    ON CONFLICT (provider, provider_league_id) DO UPDATE SET
                        family_id = EXCLUDED.family_id,
                        season = EXCLUDED.season,
                        previous_provider_league_id = EXCLUDED.previous_provider_league_id
                    """,
                    (
                        season_id,
                        family_id,
                        season.league_id,
                        season.season,
                        season.previous_league_id,
                    ),
                )
                roster_rows: dict[int, tuple[UUID, UUID | None, UUID | None]] = {}
                for roster in season.rosters:
                    roster_id = self._stable_id("roster", season.league_id, roster.roster_id)
                    cursor.execute(
                        """
                        INSERT INTO league_data.roster_season
                            (id, season_id, provider_roster_id)
                        VALUES (%s, %s, %s)
                        ON CONFLICT (season_id, provider_roster_id) DO NOTHING
                        """,
                        (roster_id, season_id, roster.roster_id),
                    )
                    manager_id: UUID | None = None
                    observation_id: UUID | None = None
                    if roster.owner_id:
                        manager_id = self._stable_id("manager", "sleeper", roster.owner_id)
                        cursor.execute(
                            """
                            INSERT INTO league_data.manager
                                (id, provider, provider_user_id, first_observed_at,
                                 last_observed_at)
                            VALUES (%s, 'sleeper', %s, %s, %s)
                            ON CONFLICT (provider, provider_user_id) DO UPDATE SET
                                first_observed_at = LEAST(
                                    league_data.manager.first_observed_at,
                                    EXCLUDED.first_observed_at
                                ),
                                last_observed_at = GREATEST(
                                    league_data.manager.last_observed_at,
                                    EXCLUDED.last_observed_at
                                )
                            """,
                            (manager_id, roster.owner_id, observed_at, observed_at),
                        )
                        source_hash = hashlib.sha256(
                            f"{season.league_id}:{roster.roster_id}:{roster.owner_id}".encode()
                        ).hexdigest()
                        observation_id = uuid4()
                        cursor.execute(
                            """
                            INSERT INTO league_data.ownership_observation
                                (id, roster_season_id, manager_id, observed_at, source_hash)
                            VALUES (%s, %s, %s, %s, %s)
                            """,
                            (
                                observation_id,
                                roster_id,
                                manager_id,
                                observed_at,
                                source_hash,
                            ),
                        )
                        observations += 1
                    roster_rows[roster.roster_id] = (
                        roster_id,
                        manager_id,
                        observation_id,
                    )

                for scope_key, received_count in season.coverage:
                    cursor.execute(
                        """
                        INSERT INTO ingest.coverage
                            (id, run_id, season_id, resource, scope_key, state,
                             received_count, observed_at)
                        VALUES (%s, %s, %s, 'transactions', %s,
                                'complete_for_scope', %s, %s)
                        """,
                        (
                            uuid4(),
                            run_id,
                            season_id,
                            scope_key,
                            received_count,
                            observed_at,
                        ),
                    )

                for trade in season.trades:
                    event_id = self._stable_id(
                        "event", "sleeper", season.league_id, trade.transaction_id
                    )
                    cursor.execute(
                        """
                        INSERT INTO league_data.event
                            (id, season_id, provider, provider_event_id, event_type)
                        VALUES (%s, %s, 'sleeper', %s, 'trade')
                        ON CONFLICT (provider, season_id, provider_event_id) DO NOTHING
                        """,
                        (event_id, season_id, trade.transaction_id),
                    )
                    cursor.execute(
                        """
                        SELECT id, revision, semantic_hash
                        FROM league_data.event_revision
                        WHERE event_id = %s
                        ORDER BY revision DESC
                        LIMIT 1
                        """,
                        (event_id,),
                    )
                    prior = cursor.fetchone()
                    if prior and str(prior[2]) == trade.semantic_hash:
                        revision_id = UUID(str(prior[0]))
                    else:
                        revision_id = uuid4()
                        revision_number = int(prior[1]) + 1 if prior else 1
                        cursor.execute(
                            """
                            INSERT INTO league_data.event_revision
                                (id, event_id, revision, status, occurred_at, time_basis,
                                 first_seen_at, observed_at, semantic_hash,
                                 normalizer_version, supersedes_revision_id)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'trade-v1', %s)
                            """,
                            (
                                revision_id,
                                event_id,
                                revision_number,
                                trade.status,
                                trade.occurred_at,
                                trade.time_basis,
                                observed_at,
                                observed_at,
                                trade.semantic_hash,
                                UUID(str(prior[0])) if prior else None,
                            ),
                        )
                        new_revisions += 1
                        for provider_roster_id in sorted(set(trade.roster_ids)):
                            roster_row = roster_rows.get(provider_roster_id)
                            if not roster_row:
                                continue
                            internal_roster_id, manager_id, observation_id = roster_row
                            cursor.execute(
                                """
                                INSERT INTO league_data.event_party
                                    (revision_id, roster_season_id,
                                     ownership_observation_id, attribution_status)
                                VALUES (%s, %s, %s, %s)
                                """,
                                (
                                    revision_id,
                                    internal_roster_id,
                                    observation_id,
                                    "snapshot_supported" if manager_id else "roster_only",
                                ),
                            )
                        for leg in trade.legs:
                            from_roster = roster_rows.get(leg.from_roster_id or -1)
                            to_roster = roster_rows.get(leg.to_roster_id or -1)
                            cursor.execute(
                                """
                                INSERT INTO league_data.asset_leg
                                    (id, revision_id, stable_leg_key, kind, player_id,
                                     pick_season, pick_round, pick_original_roster_id,
                                     faab_amount, from_roster_season_id,
                                     to_roster_season_id, resolution_status)
                                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s,
                                        %s, %s, %s)
                                """,
                                (
                                    uuid4(),
                                    revision_id,
                                    leg.key,
                                    leg.kind,
                                    leg.player_id,
                                    leg.pick_season,
                                    leg.pick_round,
                                    leg.pick_original_roster_id,
                                    leg.faab_amount,
                                    from_roster[0] if from_roster else None,
                                    to_roster[0] if to_roster else None,
                                    leg.resolution_status,
                                ),
                            )
                    cursor.execute(
                        """
                        INSERT INTO ingest.event_source
                            (id, revision_id, run_id, resource, source_pointer,
                             retained_excerpt, observed_at, expires_at)
                        VALUES (%s, %s, %s, 'transactions', %s, %s, %s, %s)
                        """,
                        (
                            uuid4(),
                            revision_id,
                            run_id,
                            trade.transaction_id,
                            Jsonb(trade.source_excerpt),
                            observed_at,
                            observed_at + timedelta(days=raw_retention_days),
                        ),
                    )

            finished_at = datetime.now(timezone.utc)
            cursor.execute(
                """
                UPDATE ingest.import_run
                SET status = 'complete', finished_at = %s
                WHERE id = %s
                """,
                (finished_at, run_id),
            )

        return CoManagerImportSummary(
            league_id=root_league_id,
            seasons_imported=[season.season for season in seasons],
            completed_trades=completed_trades,
            new_event_revisions=new_revisions,
            ownership_observations=observations,
            imported_at=finished_at,
        )

    def get_profile(self, league_id: str, owner_id: str) -> CoManagerTradeProfile:
        with psycopg.connect(self._database_url) as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT family_id
                FROM league_data.league_season
                WHERE provider = 'sleeper' AND provider_league_id = %s
                """,
                (league_id,),
            )
            family = cursor.fetchone()
            if not family:
                return self._empty_profile(league_id, owner_id, "pending")
            family_id = family[0]
            cursor.execute(
                """
                SELECT id
                FROM league_data.manager
                WHERE provider = 'sleeper' AND provider_user_id = %s
                """,
                (owner_id,),
            )
            manager = cursor.fetchone()
            if not manager:
                return self._empty_profile(league_id, owner_id, "unavailable")
            manager_id = manager[0]
            cursor.execute(
                """
                WITH latest AS (
                    SELECT DISTINCT ON (event_id) *
                    FROM league_data.event_revision
                    ORDER BY event_id, revision DESC
                )
                SELECT e.id, e.provider_event_id, s.season, latest.id,
                       latest.occurred_at, ep.attribution_status,
                       ep.roster_season_id
                FROM latest
                JOIN league_data.event e ON e.id = latest.event_id
                JOIN league_data.league_season s ON s.id = e.season_id
                JOIN league_data.event_party ep ON ep.revision_id = latest.id
                JOIN league_data.ownership_observation oo
                    ON oo.id = ep.ownership_observation_id
                WHERE s.family_id = %s
                  AND oo.manager_id = %s
                  AND latest.status = 'complete'
                ORDER BY latest.occurred_at DESC NULLS LAST, e.provider_event_id
                """,
                (family_id, manager_id),
            )
            events = cursor.fetchall()
            evidence: list[CoManagerTradeEvidence] = []
            pick_counts: dict[tuple[int, int], list[int]] = defaultdict(lambda: [0, 0])
            counterparty_counts: Counter[str] = Counter()
            player_received = player_sent = pick_received = pick_sent = 0
            faab_received = faab_sent = 0.0
            for event in events:
                event_id, transaction_id, season, revision_id = event[:4]
                occurred_at, attribution_status, subject_roster_id = event[4:]
                cursor.execute(
                    """
                    SELECT kind, player_id, pick_season, pick_round, faab_amount,
                           from_roster_season_id, to_roster_season_id
                    FROM league_data.asset_leg
                    WHERE revision_id = %s
                    ORDER BY stable_leg_key
                    """,
                    (revision_id,),
                )
                received_players: list[str] = []
                sent_players: list[str] = []
                received_picks: list[str] = []
                sent_picks: list[str] = []
                event_faab_received = event_faab_sent = 0.0
                for leg in cursor.fetchall():
                    kind, player, pick_year, pick_round, faab, from_roster, to_roster = leg
                    received = to_roster == subject_roster_id
                    sent = from_roster == subject_roster_id
                    if kind == "player" and player:
                        if received:
                            received_players.append(str(player))
                            player_received += 1
                        if sent:
                            sent_players.append(str(player))
                            player_sent += 1
                    elif kind == "pick" and pick_year and pick_round:
                        label = f"{pick_year} Round {pick_round}"
                        counts = pick_counts[(int(pick_year), int(pick_round))]
                        if received:
                            received_picks.append(label)
                            pick_received += 1
                            counts[0] += 1
                        if sent:
                            sent_picks.append(label)
                            pick_sent += 1
                            counts[1] += 1
                    elif kind == "faab" and faab is not None:
                        amount = float(faab)
                        if received:
                            event_faab_received += amount
                            faab_received += amount
                        if sent:
                            event_faab_sent += amount
                            faab_sent += amount
                cursor.execute(
                    """
                    SELECT DISTINCT m.provider_user_id
                    FROM league_data.event_party other_party
                    JOIN league_data.ownership_observation oo
                        ON oo.id = other_party.ownership_observation_id
                    JOIN league_data.manager m ON m.id = oo.manager_id
                    WHERE other_party.revision_id = %s
                      AND m.id <> %s
                    """,
                    (revision_id, manager_id),
                )
                counterparties = sorted(str(row[0]) for row in cursor.fetchall())
                counterparty_counts.update(counterparties)
                evidence.append(
                    CoManagerTradeEvidence(
                        event_id=str(event_id),
                        transaction_id=str(transaction_id),
                        season=int(season),
                        occurred_at=occurred_at,
                        attribution_status=str(attribution_status),
                        player_ids_received=received_players,
                        player_ids_sent=sent_players,
                        picks_received=received_picks,
                        picks_sent=sent_picks,
                        faab_received=event_faab_received,
                        faab_sent=event_faab_sent,
                        counterpart_owner_ids=counterparties,
                    )
                )
            cursor.execute(
                """
                SELECT DISTINCT season
                FROM league_data.league_season
                WHERE family_id = %s
                ORDER BY season DESC
                """,
                (family_id,),
            )
            seasons = [int(row[0]) for row in cursor.fetchall()]
            cursor.execute(
                """
                SELECT
                    CASE WHEN bool_and(c.state = 'complete_for_scope')
                         THEN 'complete' ELSE 'partial' END,
                    MAX(r.finished_at)
                FROM ingest.coverage c
                JOIN ingest.import_run r ON r.id = c.run_id
                WHERE r.family_id = %s
                """,
                (family_id,),
            )
            coverage = cursor.fetchone()
            coverage_state = str(coverage[0]) if coverage and coverage[0] else "unknown"
            refreshed_at = coverage[1] if coverage else None

        return CoManagerTradeProfile(
            status="ready" if evidence else "insufficient_evidence",
            league_id=league_id,
            owner_id=owner_id,
            seasons=seasons,
            trade_count=len(evidence),
            players_received=player_received,
            players_sent=player_sent,
            picks_received=pick_received,
            picks_sent=pick_sent,
            faab_received=faab_received,
            faab_sent=faab_sent,
            pick_flow=[
                CoManagerPickFlow(
                    season=key[0], round=key[1], received=value[0], sent=value[1]
                )
                for key, value in sorted(pick_counts.items())
            ],
            counterparties=[
                CoManagerCounterparty(owner_id=key, trades=value)
                for key, value in counterparty_counts.most_common()
            ],
            evidence=evidence,
            coverage_state=coverage_state,
            attribution_notice=(
                "Historical attribution uses Sleeper's archived season ownership "
                "snapshots. Moves inside an unresolved ownership-change window are "
                "roster history, not proof of which manager acted."
            ),
            refreshed_at=refreshed_at,
        )

    @staticmethod
    def _empty_profile(
        league_id: str, owner_id: str, status: str
    ) -> CoManagerTradeProfile:
        return CoManagerTradeProfile(
            status=status,
            league_id=league_id,
            owner_id=owner_id,
            attribution_notice=(
                "No attributable imported trade history is available for this manager."
            ),
        )


def semantic_hash(value: dict[str, Any]) -> str:
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()
