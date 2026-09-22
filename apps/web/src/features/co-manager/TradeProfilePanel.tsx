import type { Player, Roster } from "@/features/rosters";
import type { TradeEvidence, TradeProfile } from "./types";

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
  const managerName = (ownerId: string) =>
    rosters.find((roster) => roster.owner_id === ownerId)?.owner_display_name ?? ownerId;
  const playerName = (playerId: string) => catalog[playerId]?.full_name ?? playerId;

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
            <Metric label="Trades" value={profile.trade_count} />
            <Metric label="Players in / out" value={`${profile.players_received} / ${profile.players_sent}`} />
            <Metric label="Picks in / out" value={`${profile.picks_received} / ${profile.picks_sent}`} />
            <Metric label="FAAB in / out" value={`${profile.faab_received} / ${profile.faab_sent}`} />
          </div>
          {profile.counterparties.length > 0 ? (
            <div className="co-manager-block">
              <h3>Frequent trade partners</h3>
              <div className="co-manager-tags">
                {profile.counterparties.slice(0, 4).map((item) => (
                  <span key={item.owner_id}>{managerName(item.owner_id)} · {item.trades}</span>
                ))}
              </div>
            </div>
          ) : null}
          {profile.pick_flow.length > 0 ? (
            <div className="co-manager-block">
              <h3>Draft capital flow</h3>
              <div className="co-manager-pick-grid">
                {profile.pick_flow.map((pick) => (
                  <span key={`${pick.season}-${pick.round}`}>
                    <strong>{pick.season} R{pick.round}</strong>
                    +{pick.received} / −{pick.sent}
                  </span>
                ))}
              </div>
            </div>
          ) : null}
          <div className="co-manager-evidence">
            <h3>Evidence</h3>
            {profile.evidence.length ? profile.evidence.map((event) => (
              <Evidence key={event.event_id} event={event} playerName={playerName} managerName={managerName} />
            )) : <p>No attributable completed trades were found in the imported seasons.</p>}
          </div>
          <p className="co-manager-notice">
            Coverage: {profile.coverage_state}. {profile.attribution_notice}
          </p>
        </>
      ) : null}
    </section>
  );
}

function Metric({ label, value }: { label: string; value: string | number }) {
  return <div><span>{label}</span><strong>{value}</strong></div>;
}

function Evidence({ event, playerName, managerName }: {
  event: TradeEvidence;
  playerName: (id: string) => string;
  managerName: (id: string) => string;
}) {
  const received = [...event.player_ids_received.map(playerName), ...event.picks_received];
  const sent = [...event.player_ids_sent.map(playerName), ...event.picks_sent];
  if (event.faab_received) received.push(`${event.faab_received} FAAB`);
  if (event.faab_sent) sent.push(`${event.faab_sent} FAAB`);
  return (
    <details>
      <summary>
        <span>{event.season} · {event.occurred_at ? new Date(event.occurred_at).toLocaleDateString() : "Date unavailable"}</span>
        <strong>{event.counterpart_owner_ids.map(managerName).join(", ") || "Unknown counterparty"}</strong>
      </summary>
      <div className="co-manager-trade-sides">
        <p><b>Received</b>{received.join(", ") || "Nothing resolved"}</p>
        <p><b>Sent</b>{sent.join(", ") || "Nothing resolved"}</p>
      </div>
      <small>Attribution: archived roster snapshot ({event.attribution_status.replaceAll("_", " ")})</small>
    </details>
  );
}
