import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

import psycopg
from psycopg.types.json import Jsonb

from app.domain.models import (
    CoManagerAcquisitionOutcome,
    CoManagerCounterparty,
    CoManagerImportSummary,
    CoManagerPickFlow,
    CoManagerTradeEvidence,
    CoManagerTradeOutcome,
    CoManagerTradePlayerOutcome,
    CoManagerTradeProfile,
    CoManagerTransactionEvidence,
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
    event_type: str
    week: int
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
    players: list["NormalizedPlayerReference"] = field(default_factory=list)
    player_weeks: list["NormalizedPlayerWeek"] = field(default_factory=list)
    coverage: list[tuple[str, int]] = field(default_factory=list)


@dataclass(frozen=True)
class NormalizedPlayerWeek:
    week: int
    roster_id: int
    player_id: str
    points: float
    starter: bool
    position: str | None = None


@dataclass(frozen=True)
class NormalizedPlayerReference:
    player_id: str
    full_name: str | None
    position: str | None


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
        observed_at = datetime.now(UTC)
        new_revisions = 0
        observations = 0
        completed_trades = sum(
            1 for season in seasons for event in season.trades if event.event_type == "trade"
        )
        completed_transactions = sum(len(season.trades) for season in seasons)

        with psycopg.connect(self._database_url) as connection, connection.cursor() as cursor:
            # Browser development mode and multiple workers can request the same
            # league import concurrently. Serialize one league family per
            # transaction so revision discovery and insertion remain atomic.
            cursor.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))",
                (root_league_id,),
            )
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

                # A league import is a complete snapshot of available matchup
                # scoring. Replacing these rows removes unplayed future weeks
                # that Sleeper can return with lineups but zero scores.
                cursor.execute(
                    "DELETE FROM league_data.player_week WHERE season_id = %s",
                    (season_id,),
                )
                for player in season.players:
                    cursor.execute(
                        """
                        INSERT INTO league_data.player_reference
                            (provider, player_id, full_name, position, observed_at)
                        VALUES ('sleeper', %s, %s, %s, %s)
                        ON CONFLICT (provider, player_id) DO UPDATE SET
                            full_name = COALESCE(EXCLUDED.full_name,
                                                 league_data.player_reference.full_name),
                            position = COALESCE(EXCLUDED.position,
                                                league_data.player_reference.position),
                            observed_at = EXCLUDED.observed_at
                        """,
                        (
                            player.player_id,
                            player.full_name,
                            player.position,
                            observed_at,
                        ),
                    )
                for player_week in season.player_weeks:
                    roster_row = roster_rows.get(player_week.roster_id)
                    if not roster_row:
                        continue
                    cursor.execute(
                        """
                        INSERT INTO league_data.player_week
                            (season_id, roster_season_id, week, player_id,
                             points, starter, position, observed_at)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (season_id, roster_season_id, week, player_id)
                        DO UPDATE SET
                            points = EXCLUDED.points,
                            starter = EXCLUDED.starter,
                            position = EXCLUDED.position,
                            observed_at = EXCLUDED.observed_at
                        """,
                        (
                            season_id,
                            roster_row[0],
                            player_week.week,
                            player_week.player_id,
                            player_week.points,
                            player_week.starter,
                            player_week.position,
                            observed_at,
                        ),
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
                        VALUES (%s, %s, 'sleeper', %s, %s)
                        ON CONFLICT (provider, season_id, provider_event_id) DO NOTHING
                        """,
                        (event_id, season_id, trade.transaction_id, trade.event_type),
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
                                (id, event_id, revision, status, occurred_at, time_basis, week,
                                 first_seen_at, observed_at, semantic_hash,
                                 normalizer_version, supersedes_revision_id)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'trade-v2', %s)
                            """,
                            (
                                revision_id,
                                event_id,
                                revision_number,
                                trade.status,
                                trade.occurred_at,
                                trade.time_basis,
                                trade.week,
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

            finished_at = datetime.now(UTC)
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
            completed_transactions=completed_transactions,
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
                SELECT e.id, e.provider_event_id, e.event_type, s.season, latest.id,
                       latest.occurred_at, ep.attribution_status,
                       ep.roster_season_id, latest.week, e.season_id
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
            trade_outcomes: list[CoManagerTradeOutcome] = []
            transaction_evidence: list[CoManagerTransactionEvidence] = []
            pick_counts: dict[tuple[int, int], list[int]] = defaultdict(lambda: [0, 0])
            counterparty_counts: Counter[str] = Counter()
            player_received = player_sent = pick_received = pick_sent = 0
            faab_received = faab_sent = 0.0
            waiver_claims = free_agent_moves = players_added = players_dropped = 0
            faab_spent = 0.0
            for event in events:
                event_id, transaction_id, event_type, season, revision_id = event[:5]
                occurred_at, attribution_status, subject_roster_id, event_week, season_id = event[5:]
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
                added_players: list[str] = []
                dropped_players: list[str] = []
                event_faab_spent = 0.0
                leg_rows = cursor.fetchall()
                for leg in leg_rows:
                    kind, player, pick_year, pick_round, faab, from_roster, to_roster = leg
                    received = to_roster == subject_roster_id
                    sent = from_roster == subject_roster_id
                    if kind == "player" and player:
                        if received:
                            received_players.append(str(player))
                            if event_type == "trade":
                                player_received += 1
                            else:
                                added_players.append(str(player))
                                players_added += 1
                        if sent:
                            sent_players.append(str(player))
                            if event_type == "trade":
                                player_sent += 1
                            else:
                                dropped_players.append(str(player))
                                players_dropped += 1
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
                            if event_type == "trade":
                                faab_received += amount
                        if sent:
                            event_faab_sent += amount
                            if event_type == "trade":
                                faab_sent += amount
                            else:
                                event_faab_spent += amount
                                faab_spent += amount
                if event_type != "trade":
                    if event_type == "waiver":
                        waiver_claims += 1
                    elif event_type == "free_agent":
                        free_agent_moves += 1
                    transaction_evidence.append(
                        CoManagerTransactionEvidence(
                            event_id=str(event_id),
                            transaction_id=str(transaction_id),
                            event_type=str(event_type),
                            season=int(season),
                            occurred_at=occurred_at,
                            attribution_status=str(attribution_status),
                            player_ids_added=added_players,
                            player_ids_dropped=dropped_players,
                            faab_spent=event_faab_spent,
                        )
                    )
                    continue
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
                trade_player_outcomes: list[CoManagerTradePlayerOutcome] = []
                for leg in leg_rows:
                    kind, player, _pick_year, _pick_round, _faab, from_roster, to_roster = leg
                    if kind != "player" or not player:
                        continue
                    if to_roster == subject_roster_id:
                        direction = "received"
                        outcome_roster = subject_roster_id
                    elif from_roster == subject_roster_id and to_roster:
                        direction = "sent"
                        outcome_roster = to_roster
                    else:
                        continue
                    cursor.execute(
                        """
                        WITH valued_weeks AS (
                            SELECT player_week.*,
                                   (
                                       SELECT percentile_cont(0.25) WITHIN GROUP (
                                           ORDER BY comparison.points
                                       )
                                       FROM league_data.player_week comparison
                                       WHERE comparison.season_id = player_week.season_id
                                         AND comparison.week = player_week.week
                                         AND comparison.position = player_week.position
                                         AND comparison.starter
                                   ) AS replacement_points
                            FROM league_data.player_week player_week
                            WHERE player_week.season_id = %s
                              AND player_week.roster_season_id = %s
                              AND player_week.player_id = %s
                              AND player_week.week >= %s
                        )
                        SELECT COUNT(*) FILTER (WHERE starter),
                               COALESCE(SUM(points) FILTER (WHERE starter), 0),
                               COALESCE(SUM(points - replacement_points) FILTER (
                                   WHERE starter AND replacement_points IS NOT NULL
                               ), 0),
                               reference.full_name,
                               reference.position
                        FROM league_data.player_reference reference
                        LEFT JOIN valued_weeks ON TRUE
                        WHERE reference.provider = 'sleeper'
                          AND reference.player_id = %s
                        GROUP BY reference.full_name, reference.position
                        """,
                        (
                            season_id,
                            outcome_roster,
                            player,
                            event_week or 1,
                            player,
                        ),
                    )
                    result = cursor.fetchone()
                    if not result:
                        continue
                    trade_player_outcomes.append(
                        CoManagerTradePlayerOutcome(
                            player_id=str(player),
                            player_name=str(result[3]) if result[3] else None,
                            position=str(result[4]) if result[4] else None,
                            direction=direction,
                            starts=int(result[0]),
                            lineup_points=round(float(result[1]), 2),
                            lineup_par=round(float(result[2]), 2),
                        )
                    )
                received_outcomes = [
                    outcome
                    for outcome in trade_player_outcomes
                    if outcome.direction == "received"
                ]
                sent_outcomes = [
                    outcome for outcome in trade_player_outcomes if outcome.direction == "sent"
                ]
                received_lineup_points = sum(
                    outcome.lineup_points for outcome in received_outcomes
                )
                sent_lineup_points = sum(
                    outcome.lineup_points for outcome in sent_outcomes
                )
                received_lineup_par = sum(outcome.lineup_par for outcome in received_outcomes)
                sent_lineup_par = sum(outcome.lineup_par for outcome in sent_outcomes)
                trade_outcomes.append(
                    CoManagerTradeOutcome(
                        event_id=str(event_id),
                        season=int(season),
                        week=int(event_week or 0),
                        occurred_at=occurred_at,
                        counterpart_owner_ids=counterparties,
                        player_outcomes=trade_player_outcomes,
                        picks_received=received_picks,
                        picks_sent=sent_picks,
                        faab_received=event_faab_received,
                        faab_sent=event_faab_sent,
                        received_starts=sum(outcome.starts for outcome in received_outcomes),
                        sent_starts=sum(outcome.starts for outcome in sent_outcomes),
                        received_lineup_points=round(received_lineup_points, 2),
                        sent_lineup_points=round(sent_lineup_points, 2),
                        received_lineup_par=round(received_lineup_par, 2),
                        sent_lineup_par=round(sent_lineup_par, 2),
                        net_lineup_points=round(
                            received_lineup_points - sent_lineup_points, 2
                        ),
                        net_lineup_par=round(received_lineup_par - sent_lineup_par, 2),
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
            transaction_faab = {
                item.event_id: item.faab_spent for item in transaction_evidence
            }
            cursor.execute(
                """
                WITH latest AS (
                    SELECT DISTINCT ON (event_id) *
                    FROM league_data.event_revision
                    ORDER BY event_id, revision DESC
                )
                SELECT e.id, e.event_type, s.season, latest.week,
                       leg.player_id, ep.roster_season_id, e.season_id,
                       player.full_name, player.position
                FROM latest
                JOIN league_data.event e ON e.id = latest.event_id
                JOIN league_data.league_season s ON s.id = e.season_id
                JOIN league_data.event_party ep ON ep.revision_id = latest.id
                JOIN league_data.ownership_observation oo
                    ON oo.id = ep.ownership_observation_id
                JOIN league_data.asset_leg leg ON leg.revision_id = latest.id
                LEFT JOIN league_data.player_reference player
                  ON player.provider = 'sleeper' AND player.player_id = leg.player_id
                WHERE s.family_id = %s
                  AND oo.manager_id = %s
                  AND latest.status = 'complete'
                  AND latest.week BETWEEN 1 AND 18
                  AND e.event_type IN ('waiver', 'free_agent')
                  AND leg.kind = 'player'
                  AND leg.to_roster_season_id = ep.roster_season_id
                ORDER BY s.season DESC, latest.week DESC
                """,
                (family_id, manager_id),
            )
            acquisition_outcomes: list[CoManagerAcquisitionOutcome] = []
            for acquisition in cursor.fetchall():
                (
                    acquisition_event_id,
                    acquisition_type,
                    acquisition_season,
                    acquired_week,
                    acquired_player_id,
                    acquisition_roster_id,
                    acquisition_season_id,
                    acquired_player_name,
                    acquired_player_position,
                ) = acquisition
                cursor.execute(
                    """
                    WITH latest AS (
                        SELECT DISTINCT ON (event_id) *
                        FROM league_data.event_revision
                        ORDER BY event_id, revision DESC
                    )
                    SELECT MIN(latest.week)
                    FROM latest
                    JOIN league_data.event e ON e.id = latest.event_id
                    JOIN league_data.asset_leg leg ON leg.revision_id = latest.id
                    WHERE e.season_id = %s
                      AND e.id <> %s
                      AND latest.status = 'complete'
                      AND latest.week >= %s
                      AND leg.kind = 'player'
                      AND leg.player_id = %s
                      AND leg.from_roster_season_id = %s
                    """,
                    (
                        acquisition_season_id,
                        acquisition_event_id,
                        acquired_week,
                        acquired_player_id,
                        acquisition_roster_id,
                    ),
                )
                dropped = cursor.fetchone()
                final_week = int(dropped[0]) - 1 if dropped and dropped[0] else 18
                final_week = max(int(acquired_week), final_week)
                cursor.execute(
                    """
                    WITH valued_weeks AS (
                        SELECT player_week.*,
                               (
                                   SELECT percentile_cont(0.25) WITHIN GROUP (
                                       ORDER BY comparison.points
                                   )
                                   FROM league_data.player_week comparison
                                   WHERE comparison.season_id = player_week.season_id
                                     AND comparison.week = player_week.week
                                     AND comparison.position = player_week.position
                                     AND comparison.starter
                               ) AS replacement_points
                        FROM league_data.player_week player_week
                        WHERE player_week.season_id = %s
                          AND player_week.roster_season_id = %s
                          AND player_week.player_id = %s
                          AND player_week.week BETWEEN %s AND %s
                    )
                    SELECT COUNT(*),
                           COUNT(*) FILTER (WHERE starter),
                           COALESCE(SUM(points) FILTER (WHERE starter), 0),
                           COALESCE(SUM(points), 0),
                           COALESCE(SUM(points) FILTER (WHERE NOT starter), 0),
                           COALESCE(SUM(points) FILTER (
                               WHERE starter AND week < %s + 4
                           ), 0),
                           COALESCE(SUM(points) FILTER (
                               WHERE starter AND week < %s + 8
                           ), 0),
                           COALESCE(SUM(points) FILTER (WHERE week < %s + 4), 0),
                           COALESCE(SUM(points) FILTER (WHERE week < %s + 8), 0),
                           COALESCE(SUM(points - replacement_points) FILTER (
                               WHERE starter AND replacement_points IS NOT NULL
                           ), 0),
                           COALESCE(SUM(points - replacement_points) FILTER (
                               WHERE starter AND replacement_points IS NOT NULL
                                 AND week < %s + 4
                           ), 0),
                           COALESCE(SUM(points - replacement_points) FILTER (
                               WHERE starter AND replacement_points IS NOT NULL
                                 AND week < %s + 8
                           ), 0),
                           COALESCE(AVG(replacement_points) FILTER (
                               WHERE starter AND replacement_points IS NOT NULL
                           ), 0)
                    FROM valued_weeks
                    """,
                    (
                        acquisition_season_id,
                        acquisition_roster_id,
                        acquired_player_id,
                        acquired_week,
                        final_week,
                        acquired_week,
                        acquired_week,
                        acquired_week,
                        acquired_week,
                        acquired_week,
                        acquired_week,
                    ),
                )
                outcome = cursor.fetchone()
                weeks, starts = int(outcome[0]), int(outcome[1])
                started_points = float(outcome[2])
                spent = transaction_faab.get(str(acquisition_event_id), 0)
                acquisition_outcomes.append(
                    CoManagerAcquisitionOutcome(
                        event_id=str(acquisition_event_id),
                        player_id=str(acquired_player_id),
                        player_name=(
                            str(acquired_player_name) if acquired_player_name else None
                        ),
                        position=(
                            str(acquired_player_position)
                            if acquired_player_position
                            else None
                        ),
                        event_type=str(acquisition_type),
                        season=int(acquisition_season),
                        acquired_week=int(acquired_week),
                        faab_spent=spent,
                        weeks_rostered=weeks,
                        starts=starts,
                        start_rate=round(starts / weeks, 3) if weeks else 0,
                        started_points=round(started_points, 2),
                        rostered_points=round(float(outcome[3]), 2),
                        bench_points=round(float(outcome[4]), 2),
                        started_points_four_weeks=round(float(outcome[5]), 2),
                        started_points_eight_weeks=round(float(outcome[6]), 2),
                        points_four_weeks=round(float(outcome[7]), 2),
                        points_eight_weeks=round(float(outcome[8]), 2),
                        points_rest_of_season=round(float(outcome[3]), 2),
                        lineup_par=round(float(outcome[9]), 2),
                        lineup_par_four_weeks=round(float(outcome[10]), 2),
                        lineup_par_eight_weeks=round(float(outcome[11]), 2),
                        average_replacement_points=round(float(outcome[12]), 2),
                        started_points_per_faab=(
                            round(started_points / spent, 2) if spent else None
                        ),
                    )
                )

        return CoManagerTradeProfile(
            status=("ready" if evidence or transaction_evidence else "insufficient_evidence"),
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
            trade_outcomes=trade_outcomes,
            transaction_count=len(transaction_evidence),
            waiver_claims=waiver_claims,
            free_agent_moves=free_agent_moves,
            players_added=players_added,
            players_dropped=players_dropped,
            faab_spent=faab_spent,
            transaction_evidence=transaction_evidence,
            acquisition_outcomes=acquisition_outcomes,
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
