import { LoadingSkeleton } from "@/components/ui/LoadingSkeleton";
/* eslint-disable @next/next/no-img-element -- Sleeper avatars are CDN-sized. */
import { useEffect, useMemo, useState } from "react";
import { getMatchupWeek } from "./services";
import type { MatchupPair, MatchupPlayer, MatchupTeam, MatchupWeek } from "./types";

type MatchupsViewProps = {
  leagueId: string;
  selectedOwnerId: string;
};

type LockedTeam = {
  ownerId: string | null;
  rosterId: number;
  label: string;
};

function isLockedTeam(team: MatchupTeam, lockedTeam: LockedTeam | null) {
  if (!lockedTeam) return false;
  return lockedTeam.ownerId
    ? team.owner_id === lockedTeam.ownerId
    : team.roster_id === lockedTeam.rosterId;
}

function PlayerRow({ player }: { player: MatchupPlayer }) {
  return (
    <div className="matchup-player-row">
      <span className="matchup-slot">{player.lineup_slot ?? "BN"}</span>
      {player.avatar_url ? (
        <img
          src={player.avatar_url}
          alt=""
          onError={(event) => {
            event.currentTarget.style.display = "none";
          }}
        />
      ) : (
        <span className="matchup-player-fallback">
          {player.player_name.slice(0, 2).toUpperCase()}
        </span>
      )}
      <span className="matchup-player-name">
        <strong>{player.player_name}</strong>
        <small>
          {[player.position, player.nfl_team].filter(Boolean).join(" · ") ||
            "Player"}
        </small>
      </span>
      <b>{player.points.toFixed(2)}</b>
    </div>
  );
}

function TeamLineup({ team, won }: { team: MatchupTeam; won: boolean }) {
  const starters = team.players.filter((player) => player.starter);
  const bench = team.players
    .filter((player) => !player.starter)
    .sort((left, right) => right.points - left.points);
  const lowestStarter = Math.min(...starters.map((player) => player.points));
  const highestBench = Math.max(...bench.map((player) => player.points));
  const benchGap =
    Number.isFinite(lowestStarter) && Number.isFinite(highestBench)
      ? highestBench - lowestStarter
      : 0;
  return (
    <section className={`matchup-lineup ${won ? "winner" : ""}`}>
      <header>
        <div>
          {team.avatar_url ? (
            <img src={team.avatar_url} alt="" />
          ) : (
            <span>{team.manager_name.slice(0, 2).toUpperCase()}</span>
          )}
          <div>
            <strong>{team.team_name || team.manager_name}</strong>
            <small>{team.manager_name}</small>
          </div>
        </div>
        <b>{team.points.toFixed(2)}</b>
      </header>
      <div className="matchup-lineup-summary">
        <span>
          Starters <strong>{team.starter_points.toFixed(2)}</strong>
        </span>
        <span>
          Bench <strong>{team.bench_points.toFixed(2)}</strong>
        </span>
        {benchGap > 0 && (
          <span className="bench-gap" title="Does not account for lineup eligibility">
            Bench gap <strong>+{benchGap.toFixed(2)}</strong>
          </span>
        )}
      </div>
      <div className="matchup-lineup-section">
        <h4>Starters</h4>
        {starters.length ? (
          starters.map((player) => <PlayerRow key={player.player_id} player={player} />)
        ) : (
          <p>No starter data was recorded for this matchup.</p>
        )}
      </div>
      <details className="matchup-bench" open>
        <summary>Bench · {bench.length} players</summary>
        {bench.length ? (
          bench.map((player) => <PlayerRow key={player.player_id} player={player} />)
        ) : (
          <p>No bench data was recorded.</p>
        )}
      </details>
    </section>
  );
}

function MatchupButton({
  matchup,
  selected,
  lockedTeam,
  onSelect,
}: {
  matchup: MatchupPair;
  selected: boolean;
  lockedTeam: LockedTeam | null;
  onSelect: (team: MatchupTeam) => void;
}) {
  return (
    <article
      className={`matchup-summary-card ${selected ? "selected" : ""}`}
    >
      {matchup.teams.map((team, index) => (
        <button
          type="button"
          key={team.roster_id}
          className={`${matchup.winner_roster_id === team.roster_id ? "won" : ""} ${isLockedTeam(team, lockedTeam) ? "locked" : ""}`}
          aria-label={`Lock onto ${team.team_name || team.manager_name}`}
          aria-pressed={isLockedTeam(team, lockedTeam)}
          onClick={() => onSelect(team)}
        >
          <span>{team.team_name || team.manager_name}</span>
          {isLockedTeam(team, lockedTeam) && <small>Locked</small>}
          <strong>{team.points.toFixed(2)}</strong>
          {index === 0 && matchup.teams.length > 1 && <i>vs</i>}
        </button>
      ))}
    </article>
  );
}

export function MatchupsView({ leagueId, selectedOwnerId }: MatchupsViewProps) {
  const [data, setData] = useState<MatchupWeek | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedMatchupId, setSelectedMatchupId] = useState<number | null>(null);
  const [lockedTeam, setLockedTeam] = useState<LockedTeam | null>(null);

  async function load(season?: string, week?: number) {
    setLoading(true);
    setError("");
    try {
      const result = await getMatchupWeek(leagueId, season, week);
      setData(result);
      const preferredMatchup = result.matchups.find((matchup) =>
        matchup.teams.some((team) =>
          lockedTeam
            ? isLockedTeam(team, lockedTeam)
            : team.owner_id === selectedOwnerId
        )
      );
      setSelectedMatchupId(
        preferredMatchup?.matchup_id ?? result.matchups[0]?.matchup_id ?? null
      );
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to load matchups.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [leagueId, selectedOwnerId]);

  const selectedMatchup = useMemo(
    () =>
      data?.matchups.find((matchup) => matchup.matchup_id === selectedMatchupId) ??
      data?.matchups[0] ??
      null,
    [data, selectedMatchupId]
  );
  const weekIndex = data?.available_weeks.indexOf(data.week) ?? -1;
  const previousWeek =
    data && weekIndex > 0 ? data.available_weeks[weekIndex - 1] : null;
  const nextWeek =
    data && weekIndex >= 0 && weekIndex < data.available_weeks.length - 1
      ? data.available_weeks[weekIndex + 1]
      : null;

  function lockTeam(team: MatchupTeam, matchupId: number) {
    setLockedTeam({
      ownerId: team.owner_id,
      rosterId: team.roster_id,
      label: team.team_name || team.manager_name,
    });
    setSelectedMatchupId(matchupId);
  }

  function clearTeamLock() {
    setLockedTeam(null);
    const userMatchup = data?.matchups.find((matchup) =>
      matchup.teams.some((team) => team.owner_id === selectedOwnerId)
    );
    setSelectedMatchupId(
      userMatchup?.matchup_id ?? data?.matchups[0]?.matchup_id ?? null
    );
  }

  return (
    <section className="matchups-view">
      <header className="matchups-heading">
        <div>
          <span className="eyebrow">League archive</span>
          <h2>Matchups</h2>
          <p>
            Review every weekly result, starting lineup, bench score, and individual
            player contribution across the league&apos;s history.
          </p>
        </div>
        {data && (
          <div className="matchup-controls">
            <label>
              Season
              <select
                value={data.season}
                onChange={(event) => void load(event.target.value)}
                disabled={loading}
              >
                {data.available_seasons.map((season) => (
                  <option key={season} value={season}>
                    {season}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Week
              <span className="matchup-week-control">
                <button
                  type="button"
                  aria-label="Previous week"
                  disabled={loading || previousWeek === null}
                  onClick={() => previousWeek && void load(data.season, previousWeek)}
                >
                  ‹
                </button>
                <select
                  value={data.week}
                  onChange={(event) =>
                    void load(data.season, Number(event.target.value))
                  }
                  disabled={loading}
                >
                  {data.available_weeks.map((week) => (
                    <option key={week} value={week}>
                      Week {week}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  aria-label="Next week"
                  disabled={loading || nextWeek === null}
                  onClick={() => nextWeek && void load(data.season, nextWeek)}
                >
                  ›
                </button>
              </span>
            </label>
          </div>
        )}
      </header>
      {error && <div className="alert">{error}</div>}
      {loading && !data ? (
        <LoadingSkeleton variant="matchups" label="Loading league matchup history" />
      ) : data ? (
        <>
          <div className="matchup-period-heading">
            <strong>{data.season} · Week {data.week}</strong>
            <span>{data.matchups.length} matchups</span>
          </div>
          {lockedTeam && (
            <div className="matchup-team-lock-bar">
              <span>
                Following <strong>{lockedTeam.label}</strong> as you change weeks
              </span>
              <button type="button" onClick={clearTeamLock}>
                Clear team lock
              </button>
            </div>
          )}
          {loading && <div className="matchup-refreshing" role="status">Updating matchup…</div>}
          <div className="matchup-summary-grid">
            {data.matchups.map((matchup) => (
              <MatchupButton
                key={matchup.matchup_id}
                matchup={matchup}
                selected={selectedMatchup?.matchup_id === matchup.matchup_id}
                lockedTeam={lockedTeam}
                onSelect={(team) => lockTeam(team, matchup.matchup_id)}
              />
            ))}
          </div>
          {selectedMatchup?.teams.length ? (
            <div className="matchup-detail">
              <header>
                <span>Matchup {selectedMatchup.matchup_id}</span>
                <strong>Final margin · {selectedMatchup.margin.toFixed(2)}</strong>
              </header>
              <div className="matchup-lineups">
                {selectedMatchup.teams.map((team) => (
                  <TeamLineup
                    key={team.roster_id}
                    team={team}
                    won={selectedMatchup.winner_roster_id === team.roster_id}
                  />
                ))}
              </div>
              <p className="matchup-analysis-note">
                Bench gap compares the highest bench score with the lowest starter
                score. It is an investigative signal only and does not account for
                position eligibility.
              </p>
            </div>
          ) : (
            <div className="matchups-empty">No matchups were recorded for this week.</div>
          )}
        </>
      ) : null}
    </section>
  );
}
