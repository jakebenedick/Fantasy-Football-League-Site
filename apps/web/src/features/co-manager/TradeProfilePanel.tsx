import { useEffect, useState } from "react";
import type { Player, Roster } from "@/features/rosters";
import type { AcquisitionOutcome, TradeOutcome, TradeProfile } from "./types";

type OutcomeSort =
  | "player"
  | "acquired"
  | "lineup_par"
  | "lineup_par_four_weeks"
  | "lineup_par_eight_weeks"
  | "started_points"
  | "starts"
  | "start_rate"
  | "started_points_four_weeks"
  | "started_points_eight_weeks"
  | "points_four_weeks"
  | "points_eight_weeks"
  | "points_rest_of_season"
  | "faab_spent"
  | "started_points_per_faab";

type ProfileView = "all" | "trades" | "waiver" | "free_agent" | "faab";

type Props = {
  profile: TradeProfile | null;
  loading: boolean;
  error: string;
  catalog: Record<string, Player>;
  rosters: Roster[];
  onRefresh: () => void;
  onClose: () => void;
};

export function TradeProfilePanel({
  profile,
  loading,
  error,
  catalog,
  rosters,
  onRefresh,
  onClose,
}: Props) {
  const [outcomeSort, setOutcomeSort] = useState<OutcomeSort>("lineup_par");
  const [outcomeSortDirection, setOutcomeSortDirection] = useState<"asc" | "desc">("desc");
  const [profileView, setProfileView] = useState<ProfileView>("all");
  const [showAllOutcomes, setShowAllOutcomes] = useState(false);
  useEffect(() => setShowAllOutcomes(false), [profileView, outcomeSort, outcomeSortDirection]);
  const playerName = (playerId: string) => catalog[playerId]?.full_name ?? playerId;
  const outcomeSortValue = (outcome: AcquisitionOutcome): number | string => {
    if (outcomeSort === "player") {
      return (outcome.player_name ?? catalogPlayerName(outcome.player_id, playerName) ?? "")
        .toLocaleLowerCase();
    }
    if (outcomeSort === "acquired") return outcome.season * 100 + outcome.acquired_week;
    return outcome[outcomeSort] ?? -1;
  };
  const filteredOutcomes = (profile?.acquisition_outcomes ?? []).filter((outcome) => {
    if (profileView === "waiver") return outcome.event_type === "waiver";
    if (profileView === "free_agent") return outcome.event_type === "free_agent";
    if (profileView === "faab") return outcome.event_type === "waiver" && outcome.faab_spent > 0;
    return profileView !== "trades";
  });
  const outcomes = [...filteredOutcomes].sort((left, right) => {
    const leftValue = outcomeSortValue(left);
    const rightValue = outcomeSortValue(right);
    const comparison = typeof leftValue === "string"
      ? leftValue.localeCompare(String(rightValue))
      : leftValue - Number(rightValue);
    return outcomeSortDirection === "asc" ? comparison : -comparison;
  });
  const sortOutcomes = (key: OutcomeSort) => {
    if (outcomeSort === key) {
      setOutcomeSortDirection((direction) => direction === "desc" ? "asc" : "desc");
      return;
    }
    setOutcomeSort(key);
    setOutcomeSortDirection(key === "player" ? "asc" : "desc");
  };
  const totalStarts = outcomes.reduce((total, outcome) => total + outcome.starts, 0);
  const totalStartedPoints = outcomes.reduce((total, outcome) => total + outcome.started_points, 0);
  const totalLineupPar = outcomes.reduce((total, outcome) => total + outcome.lineup_par, 0);
  const outcomeRows = showAllOutcomes ? outcomes : outcomes.slice(0, 5);
  const topOutcome = outcomes[0];
  const rankedTrades = [...(profile?.trade_outcomes ?? [])]
    .sort((left, right) => right.net_lineup_par - left.net_lineup_par);
  const tradeReceivedPar = rankedTrades.reduce(
    (total, trade) => total + trade.received_lineup_par, 0
  );
  const tradeSentPar = rankedTrades.reduce(
    (total, trade) => total + trade.sent_lineup_par, 0
  );
  const viewTitle = profileView === "trades"
    ? "Trade activity"
    : profileView === "waiver"
      ? "Waiver outcomes"
      : profileView === "free_agent"
        ? "Free-agent outcomes"
        : profileView === "faab"
          ? "FAAB outcomes"
          : "Acquisition outcomes";
  const selectView = (view: ProfileView) => {
    setProfileView((current) => current === view ? "all" : view);
  };

  return (
    <section id="co-manager-profile" className="panel co-manager-profile" aria-label="Co-manager trade profile">
      <div className="co-manager-heading">
        <div>
          <span className="eyebrow">FourthDahn intelligence · Co-manager pilot</span>
          <h2>The Read: trade tendencies</h2>
          <p className="co-manager-intro">
            A three-season, evidence-backed look at how this manager moves players,
            picks, and budget.
          </p>
        </div>
        <div className="co-manager-actions">
          <button type="button" className="co-manager-refresh" onClick={onRefresh} disabled={loading}>
            {loading ? "Syncing…" : "Sync history"}
          </button>
          <button type="button" className="co-manager-close" onClick={onClose} aria-label="Close co-manager profile">×</button>
        </div>
      </div>
      {loading && !profile ? <p>Building a three-season evidence trail…</p> : null}
      {error ? (
        <div className="co-manager-error" role="alert">
          <strong>Co-manager data couldn&apos;t be loaded.</strong>
          <span>{error === "Not Found" ? "The local pilot API is not connected. Restart the prototype using the pilot configuration, then try again." : error}</span>
          <button type="button" onClick={onRefresh}>Try again</button>
        </div>
      ) : null}
      {profile ? (
        <>
          <div className="co-manager-stats">
            <Metric label="Trades" value={profile.trade_count} active={profileView === "trades"} onClick={() => selectView("trades")} />
            <Metric label="Waiver claims" value={profile.waiver_claims} active={profileView === "waiver"} onClick={() => selectView("waiver")} />
            <Metric label="Free-agent moves" value={profile.free_agent_moves} active={profileView === "free_agent"} onClick={() => selectView("free_agent")} />
            <Metric label="FAAB spent" value={profile.faab_spent} active={profileView === "faab"} onClick={() => selectView("faab")} />
          </div>
          <section id="co-manager-outcomes" className="co-manager-outcomes-focus">
              <div className="co-manager-outcomes-heading">
                <span><strong>{viewTitle}</strong><small>{profileView === "trades" ? "Asset movement and trade behavior" : "What additions produced after joining this roster"}</small></span>
                <b>{profileView === "trades" ? `${profile.trade_count} completed trades` : `${totalStarts} starts · ${formatPoints(totalStartedPoints)} lineup pts`}</b>
              </div>
              <div className="co-manager-outcomes-body">
                <div className="co-manager-insights" aria-label="Co-manager insights">
                  {profileView === "trades" ? (
                    <>
                      <blockquote><strong>Realized trade impact</strong>Players received generated {formatSigned(tradeReceivedPar)} lineup PAR versus {formatSigned(tradeSentPar)} from players sent after those deals.</blockquote>
                      <blockquote><strong>Important context</strong>This measures realized lineup production only. Draft picks, injuries, future value, and players who were never started remain visible but are not forced into the PAR score.</blockquote>
                    </>
                  ) : topOutcome ? (
                    <>
                      <blockquote><strong>Best realized addition</strong>{topOutcome.player_name} delivered {formatSigned(topOutcome.lineup_par)} lineup PAR across {topOutcome.starts} starts.</blockquote>
                      <blockquote><strong>Actionable read</strong>{totalLineupPar > 0 ? `This group generated ${formatSigned(totalLineupPar)} points above replacement. Prioritize profiles that convert acquisitions into starts, not just roster churn.` : "These moves have not produced positive lineup value above replacement yet. Look for a more selective acquisition strategy."}</blockquote>
                    </>
                  ) : (
                    <blockquote><strong>Co-manager read</strong>No scored acquisitions match this filter yet.</blockquote>
                  )}
                </div>
                {profileView !== "trades" ? (
                  <>
                <div className="co-manager-outcome-summary">
                  <Metric label="Players evaluated" value={outcomes.length} />
                  <Metric label="Starts earned" value={totalStarts} />
                  <Metric label="Lineup points" value={formatPoints(totalStartedPoints)} />
                  <Metric label="Points above replacement" value={formatSigned(totalLineupPar)} />
                </div>
                <div className="co-manager-outcome-controls">
                  <label htmlFor="co-manager-outcome-sort">Rank additions by</label>
                  <select
                    id="co-manager-outcome-sort"
                    value={outcomeSort}
                    onChange={(event) => {
                      setOutcomeSort(event.target.value as OutcomeSort);
                      setOutcomeSortDirection("desc");
                    }}
                  >
                    <optgroup label="General">
                      <option value="player">Player name</option>
                      <option value="acquired">Acquisition date</option>
                    </optgroup>
                    <optgroup label="Lineup impact">
                      <option value="lineup_par">Points above replacement</option>
                      <option value="lineup_par_four_weeks">PAR in first 4 weeks</option>
                      <option value="lineup_par_eight_weeks">PAR in first 8 weeks</option>
                      <option value="started_points">Points scored in lineup</option>
                      <option value="starts">Starts for team</option>
                      <option value="start_rate">Start rate</option>
                      <option value="started_points_four_weeks">Lineup points in first 4 weeks</option>
                      <option value="started_points_eight_weeks">Lineup points in first 8 weeks</option>
                      <option value="started_points_per_faab">Lineup points per FAAB</option>
                    </optgroup>
                    <optgroup label="Rostered production">
                      <option value="points_four_weeks">All points in first 4 weeks</option>
                      <option value="points_eight_weeks">All points in first 8 weeks</option>
                      <option value="points_rest_of_season">All points while rostered</option>
                    </optgroup>
                    <option value="faab_spent">FAAB spent</option>
                  </select>
                </div>
                {outcomes.length ? (
                  <div className="co-manager-outcome-table-wrap">
                    <table className="co-manager-outcome-table">
                      <thead><tr>
                        <OutcomeSortHeader label="Player" sortKey="player" activeKey={outcomeSort} direction={outcomeSortDirection} onSort={sortOutcomes} />
                        <OutcomeSortHeader label="Added" sortKey="acquired" activeKey={outcomeSort} direction={outcomeSortDirection} onSort={sortOutcomes} />
                        <OutcomeSortHeader label="Lineup PAR" sortKey="lineup_par" activeKey={outcomeSort} direction={outcomeSortDirection} onSort={sortOutcomes} primary />
                        <OutcomeSortHeader label="Lineup pts" sortKey="started_points" activeKey={outcomeSort} direction={outcomeSortDirection} onSort={sortOutcomes} primary />
                        <OutcomeSortHeader label="Starts" sortKey="starts" activeKey={outcomeSort} direction={outcomeSortDirection} onSort={sortOutcomes} primary />
                        <OutcomeSortHeader label="Start rate" sortKey="start_rate" activeKey={outcomeSort} direction={outcomeSortDirection} onSort={sortOutcomes} primary />
                        <OutcomeSortHeader label="Lineup 4W" sortKey="started_points_four_weeks" activeKey={outcomeSort} direction={outcomeSortDirection} onSort={sortOutcomes} primary />
                        <OutcomeSortHeader label="Lineup 8W" sortKey="started_points_eight_weeks" activeKey={outcomeSort} direction={outcomeSortDirection} onSort={sortOutcomes} primary />
                        <OutcomeSortHeader label="PAR 4W" sortKey="lineup_par_four_weeks" activeKey={outcomeSort} direction={outcomeSortDirection} onSort={sortOutcomes} primary />
                        <OutcomeSortHeader label="PAR 8W" sortKey="lineup_par_eight_weeks" activeKey={outcomeSort} direction={outcomeSortDirection} onSort={sortOutcomes} primary />
                        <OutcomeSortHeader label="All pts 4W" sortKey="points_four_weeks" activeKey={outcomeSort} direction={outcomeSortDirection} onSort={sortOutcomes} />
                        <OutcomeSortHeader label="All pts 8W" sortKey="points_eight_weeks" activeKey={outcomeSort} direction={outcomeSortDirection} onSort={sortOutcomes} />
                        <OutcomeSortHeader label="Rostered pts" sortKey="points_rest_of_season" activeKey={outcomeSort} direction={outcomeSortDirection} onSort={sortOutcomes} />
                        <OutcomeSortHeader label="FAAB" sortKey="faab_spent" activeKey={outcomeSort} direction={outcomeSortDirection} onSort={sortOutcomes} />
                        <OutcomeSortHeader label="Pts/FAAB" sortKey="started_points_per_faab" activeKey={outcomeSort} direction={outcomeSortDirection} onSort={sortOutcomes} primary />
                      </tr></thead>
                      <tbody>
                        {outcomeRows.map((outcome) => (
                          <OutcomeRow key={`${outcome.event_id}-${outcome.player_id}`} outcome={outcome} playerName={playerName} />
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : <p className="co-manager-notice">No eligible waiver or free-agent additions have weekly scoring data yet.</p>}
                {outcomes.length > 5 ? (
                  <button type="button" className="co-manager-outcome-toggle" onClick={() => setShowAllOutcomes((value) => !value)}>
                    {showAllOutcomes ? "Show top 5" : `View all ${outcomes.length} outcomes`}
                  </button>
                ) : (
                  <TradeOutcomeWorkspace trades={rankedTrades} managerName={(ownerId) => rosters.find((roster) => roster.owner_id === ownerId)?.owner_display_name ?? ownerId} />
                )}
                <p className="co-manager-method-note"><strong>Lineup PAR is the primary measure.</strong> For each started week, it subtracts that week&apos;s lower-quartile starter score at the same position. It can be negative. All other production remains available as dynasty context, and every total stops when the player leaves this roster.</p>
                  </>
                ) : null}
                <p className="co-manager-method-note">{profile.attribution_notice}</p>
              </div>
          </section>
        </>
      ) : null}
    </section>
  );
}

function OutcomeSortHeader({ label, sortKey, activeKey, direction, onSort, primary = false }: {
  label: string;
  sortKey: OutcomeSort;
  activeKey: OutcomeSort;
  direction: "asc" | "desc";
  onSort: (key: OutcomeSort) => void;
  primary?: boolean;
}) {
  const active = activeKey === sortKey;
  return (
    <th
      className={primary ? "lineup-impact" : undefined}
      aria-sort={active ? (direction === "asc" ? "ascending" : "descending") : "none"}
    >
      <button type="button" onClick={() => onSort(sortKey)}>
        {label}<span aria-hidden="true">{active ? (direction === "asc" ? " ↑" : " ↓") : " ↕"}</span>
      </button>
    </th>
  );
}

function TradeOutcomeWorkspace({ trades, managerName }: {
  trades: TradeOutcome[];
  managerName: (ownerId: string) => string;
}) {
  const [expanded, setExpanded] = useState(false);
  const visibleTrades = expanded ? trades : trades.slice(0, 5);
  const receivedPoints = trades.reduce((total, trade) => total + trade.received_lineup_points, 0);
  const sentPoints = trades.reduce((total, trade) => total + trade.sent_lineup_points, 0);
  const netPar = trades.reduce((total, trade) => total + trade.net_lineup_par, 0);
  return (
    <div className="co-manager-trade-workspace">
      <div className="co-manager-outcome-summary">
        <Metric label="Trades evaluated" value={trades.length} />
        <Metric label="Lineup points received" value={formatPoints(receivedPoints)} />
        <Metric label="Lineup points sent" value={formatPoints(sentPoints)} />
        <Metric label="Net lineup PAR" value={formatSigned(netPar)} />
      </div>
      <div className="co-manager-trade-outcomes">
        {visibleTrades.map((trade) => (
          <article key={trade.event_id} className="co-manager-trade-outcome">
            <header>
              <span><strong>{trade.season} · Week {trade.week}</strong><small>{trade.counterpart_owner_ids.map(managerName).join(", ") || "Counterparty unavailable"}</small></span>
              <b className={trade.net_lineup_par >= 0 ? "positive" : "negative"}>{formatSigned(trade.net_lineup_par)} net PAR</b>
            </header>
            <div className="co-manager-trade-comparison">
              <TradeSide label="Received" direction="received" trade={trade} />
              <TradeSide label="Sent" direction="sent" trade={trade} />
            </div>
          </article>
        ))}
        {!trades.length ? <p className="co-manager-notice">No trade outcomes were available for this manager.</p> : null}
      </div>
      {trades.length > 5 ? (
        <button type="button" className="co-manager-outcome-toggle" onClick={() => setExpanded((value) => !value)}>
          {expanded ? "Show top 5" : `View all ${trades.length} trades`}
        </button>
      ) : null}
    </div>
  );
}

function TradeSide({ label, direction, trade }: {
  label: string;
  direction: "received" | "sent";
  trade: TradeOutcome;
}) {
  const players = trade.player_outcomes.filter((player) => player.direction === direction);
  const picks = direction === "received" ? trade.picks_received : trade.picks_sent;
  const faab = direction === "received" ? trade.faab_received : trade.faab_sent;
  const points = direction === "received" ? trade.received_lineup_points : trade.sent_lineup_points;
  const par = direction === "received" ? trade.received_lineup_par : trade.sent_lineup_par;
  return (
    <section>
      <h4>{label}<span>{formatPoints(points)} lineup pts · {formatSigned(par)} PAR</span></h4>
      {players.map((player) => (
        <p key={`${direction}-${player.player_id}`}><strong>{player.player_name ?? `Historical ${player.position ?? "fantasy"} player`}</strong><span>{player.starts} starts · {formatPoints(player.lineup_points)} pts · {formatSigned(player.lineup_par)} PAR</span></p>
      ))}
      {picks.map((pick) => <p key={`${direction}-${pick}`}><strong>{pick}</strong><span>Future value not yet scored</span></p>)}
      {faab ? <p><strong>{formatPoints(faab)} FAAB</strong><span>Budget value not included in PAR</span></p> : null}
      {!players.length && !picks.length && !faab ? <p><span>No resolved assets</span></p> : null}
    </section>
  );
}

function OutcomeRow({ outcome, playerName }: {
  outcome: AcquisitionOutcome;
  playerName: (id: string) => string;
}) {
  const resolvedName = outcome.player_name
    ?? catalogPlayerName(outcome.player_id, playerName)
    ?? `Historical ${outcome.position ?? "fantasy"} player`;
  return (
    <tr>
      <td><strong>{resolvedName}</strong><small>{outcome.event_type === "waiver" ? "Waiver" : "Free agent"}</small></td>
      <td>{outcome.season} W{outcome.acquired_week}</td>
      <td className="lineup-impact"><strong>{formatSigned(outcome.lineup_par)}</strong></td>
      <td className="lineup-impact"><strong>{formatPoints(outcome.started_points)}</strong></td>
      <td className="lineup-impact">{outcome.starts}/{outcome.weeks_rostered}</td>
      <td className="lineup-impact">{Math.round(outcome.start_rate * 100)}%</td>
      <td className="lineup-impact">{formatPoints(outcome.started_points_four_weeks)}</td>
      <td className="lineup-impact">{formatPoints(outcome.started_points_eight_weeks)}</td>
      <td className="lineup-impact">{formatSigned(outcome.lineup_par_four_weeks)}</td>
      <td className="lineup-impact">{formatSigned(outcome.lineup_par_eight_weeks)}</td>
      <td>{formatPoints(outcome.points_four_weeks)}</td>
      <td>{formatPoints(outcome.points_eight_weeks)}</td>
      <td>{formatPoints(outcome.points_rest_of_season)}</td>
      <td>{formatPoints(outcome.faab_spent)}</td>
      <td className="lineup-impact">{outcome.started_points_per_faab === null ? "—" : formatPoints(outcome.started_points_per_faab)}</td>
    </tr>
  );
}

function catalogPlayerName(playerId: string, playerName: (id: string) => string) {
  const name = playerName(playerId);
  return name === playerId ? null : name;
}

function formatPoints(value: number) {
  return Number.isInteger(value) ? String(value) : value.toFixed(1);
}

function formatSigned(value: number) {
  const formatted = formatPoints(Math.abs(value));
  return value > 0 ? `+${formatted}` : value < 0 ? `−${formatted}` : "0";
}

function Metric({ label, value, active, onClick }: {
  label: string;
  value: string | number;
  active?: boolean;
  onClick?: () => void;
}) {
  if (!onClick) return <div><span>{label}</span><strong>{value}</strong></div>;
  return <button type="button" className={active ? "active" : undefined} aria-pressed={active} onClick={onClick}><span>{label}</span><strong>{value}</strong></button>;
}
