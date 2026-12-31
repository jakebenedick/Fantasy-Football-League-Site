import type { ReactNode } from "react";

type Variant = "overview" | "matchups" | "statistics" | "history" | "player" | "chart" | "rows" | "trades";
type Props = {
  variant: Variant;
  label: string;
  rows?: number;
  /** Real standings may render alongside still-loading league activity. */
  standings?: ReactNode;
};

export function SkeletonBlock({ width = "100%", height = 12, round = false }: {
  width?: string | number;
  height?: number;
  round?: boolean;
}) {
  return <span aria-hidden="true" className={`fd-skeleton-block ${round ? "fd-skeleton-round" : ""}`} style={{ width, height }} />;
}

const range = (count: number) => Array.from({ length: count }, (_, index) => index);

function PlayerRow({ compact = false }: { compact?: boolean }) {
  return (
    <div className="fd-skeleton-row">
      {!compact && <SkeletonBlock width={28} height={28} round />}
      <div className="fd-skeleton-stack">
        <SkeletonBlock width="76%" height={12} />
        <SkeletonBlock width="48%" height={9} />
      </div>
      <SkeletonBlock width={44} height={14} />
      {!compact && <SkeletonBlock width={38} height={12} />}
    </div>
  );
}

function Rows({ count = 5, compact = false }: { count?: number; compact?: boolean }) {
  return <div className="fd-skeleton-rows">{range(count).map((index) => <PlayerRow key={index} compact={compact} />)}</div>;
}

function Heading() {
  return <div className="fd-skeleton-stack fd-skeleton-heading">
    <SkeletonBlock width={76} height={9} />
    <SkeletonBlock width="64%" height={21} />
  </div>;
}

function Chart() {
  return <div className="fd-skeleton-chart">
    <div className="fd-skeleton-chart-grid">
      {range(4).map((index) => <div key={index} />)}
    </div>
    <div className="fd-skeleton-axis">{range(6).map((index) => <SkeletonBlock key={index} width={24} height={8} />)}</div>
  </div>;
}

function Overview({ rows, standings }: { rows: number; standings?: ReactNode }) {
  return (
    <div className="activity-dashboard fd-skeleton-overview">
      <div className="hot-not-grid" aria-hidden="true">
        {range(4).map((index) => (
          <div className="hot-not-card fd-skeleton-card" key={index}>
            <header><SkeletonBlock width="65%" height={14} /></header>
            <div className="fd-skeleton-comparison">
              {range(2).map((side) => (
                <div className="fd-skeleton-comparison-side" key={side}>
                  <SkeletonBlock width={28} height={28} round />
                  <SkeletonBlock width="80%" height={10} />
                  <SkeletonBlock width="60%" height={19} />
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
      <div className="activity-grid">
        <section className="panel" aria-hidden="true"><Heading /><Rows count={rows} /></section>
        {standings ?? <section className="panel" aria-hidden="true"><Heading /><Rows count={rows} /></section>}
      </div>
      <section className="panel trade-partners-wide" aria-hidden="true"><Heading /><Rows count={3} compact /></section>
    </div>
  );
}

function Matchups({ rows }: { rows: number }) {
  return <>
    <div className="fd-skeleton-between"><SkeletonBlock width={140} height={17} /><SkeletonBlock width={75} /></div>
    <div className="matchup-summary-grid">
      {range(Math.max(2, Math.ceil(rows / 2))).map((index) => <div className="matchup-summary-card fd-skeleton-card" key={index}>
        {range(2).map((side) => <div key={side}><SkeletonBlock width="75%" /><SkeletonBlock width={32} /></div>)}
      </div>)}
    </div>
    <div className="matchup-detail">
      <header><SkeletonBlock width={115} /><SkeletonBlock width={92} /></header>
      <div className="matchup-lineups">
        {range(2).map((index) => <div className="fd-skeleton-lineup" key={index}><Heading /><Rows count={4} /></div>)}
      </div>
    </div>
  </>;
}

function Statistics() {
  return <>
    <div className="fd-skeleton-filters">
      {range(4).map((index) => <SkeletonBlock key={index} height={36} />)}
    </div>
    <div className="fd-skeleton-between"><SkeletonBlock width={170} /><SkeletonBlock width={80} /></div>
    <div className="scoring-table-wrap">
      <div className="fd-skeleton-stat-table">
        {range(7).map((index) => <div className="fd-skeleton-stat-row" key={index}>
          <SkeletonBlock width={24} height={index === 0 ? 10 : 18} />
          <div className="fd-skeleton-name"><SkeletonBlock width={36} height={36} round /><div className="fd-skeleton-stack"><SkeletonBlock width="95%" /><SkeletonBlock width="48%" height={9} /></div></div>
          {range(5).map((metric) => <SkeletonBlock key={metric} width="65%" height={index === 0 ? 10 : 14} />)}
        </div>)}
      </div>
    </div>
  </>;
}

function Trades() {
  return <div className="fd-skeleton-stack">{range(2).map((index) => <div key={index} className="fd-skeleton-trade"><SkeletonBlock width="48%" height={12} /><div className="fd-skeleton-two"><SkeletonBlock height={32} /><SkeletonBlock height={32} /></div></div>)}</div>;
}

export function LoadingSkeleton({ variant, label, rows = 6, standings }: Props) {
  const count = Math.max(2, Math.min(12, rows));
  return <div className={`fd-skeleton-region fd-skeleton-${variant}`}>
    <span className="fd-sr-only" role="status">{label}</span>
    {variant === "overview" ? <Overview rows={count} standings={standings} /> :
      <div className="fd-skeleton-content" aria-hidden="true">
        {variant === "matchups" ? <Matchups rows={count} /> :
          variant === "statistics" ? <Statistics /> :
          variant === "history" ? <><section className="panel"><Heading /><Chart /></section><section className="panel"><Heading /><Rows count={3} compact /></section></> :
          variant === "player" ? <div className="fd-skeleton-player"><Heading /><div className="fd-skeleton-filters">{range(3).map((index) => <SkeletonBlock key={index} height={52} />)}</div><Rows count={3} compact /></div> :
          variant === "chart" ? <Chart /> :
          variant === "trades" ? <Trades /> : <Rows count={count} compact />}
      </div>}
  </div>;
}
