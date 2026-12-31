import { LoadingSkeleton, SkeletonBlock } from "@/components/ui/LoadingSkeleton";
import type { LeagueLoadingScreenProps } from "./types";

export function LeagueLoadingScreen({ league }: LeagueLoadingScreenProps) {
  return (
    <section className="content dashboard fd-skeleton-shell">
      <div className="dashboard-head">
        <div>
          <span className="kicker">{league.season} season</span>
          <div className="league-title-row">
            <SkeletonBlock width={54} height={54} round />
            <div>
              <h1>{league.name}</h1>
              <p className="league-summary">Connecting to Sleeper…</p>
            </div>
          </div>
        </div>
        <SkeletonBlock width={110} height={40} />
      </div>
      <div className="league-nav fd-skeleton-nav" aria-hidden="true">
        {["League dashboard", "Matchups", "Rosters", "Statistics"].map((view) =>
          <SkeletonBlock key={view} height={34} />
        )}
      </div>
      <LoadingSkeleton variant="overview" label="Loading league dashboard" rows={league.total_rosters} />
      <div className="panel fd-skeleton-archive" aria-hidden="true">
        <div className="fd-skeleton-stack"><SkeletonBlock width={90} height={10} /><SkeletonBlock width="80%" height={20} /></div>
      </div>
    </section>
  );
}
