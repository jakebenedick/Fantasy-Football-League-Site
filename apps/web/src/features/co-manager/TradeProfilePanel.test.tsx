import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TradeProfilePanel } from "./TradeProfilePanel";

describe("TradeProfilePanel", () => {
  it("renders aggregate facts and the ownership limitation", () => {
    render(
      <TradeProfilePanel
        loading={false}
        error=""
        catalog={{}}
        rosters={[]}
        onRefresh={vi.fn()}
        onClose={vi.fn()}
        profile={{
          status: "ready",
          league_id: "league-1",
          owner_id: "owner-1",
          seasons: [2026, 2025, 2024],
          trade_count: 21,
          players_received: 17,
          players_sent: 23,
          picks_received: 19,
          picks_sent: 16,
          faab_received: 150,
          faab_sent: 0,
          pick_flow: [],
          counterparties: [],
          evidence: [],
          trade_outcomes: [],
          transaction_count: 12,
          waiver_claims: 5,
          free_agent_moves: 7,
          players_added: 12,
          players_dropped: 9,
          faab_spent: 42,
          transaction_evidence: [],
          acquisition_outcomes: [{
            event_id: "event-1",
            player_id: "player-1",
            player_name: "Resolved Player",
            position: "WR",
            event_type: "waiver",
            season: 2026,
            acquired_week: 2,
            faab_spent: 10,
            weeks_rostered: 4,
            starts: 3,
            start_rate: 0.75,
            started_points: 42.5,
            rostered_points: 50,
            bench_points: 7.5,
            started_points_four_weeks: 42.5,
            started_points_eight_weeks: 42.5,
            points_four_weeks: 50,
            points_eight_weeks: 50,
            points_rest_of_season: 50,
            lineup_par: 18.5,
            lineup_par_four_weeks: 18.5,
            lineup_par_eight_weeks: 18.5,
            average_replacement_points: 8,
            started_points_per_faab: 4.25,
          }],
          coverage_state: "complete",
          attribution_notice: "Archived ownership snapshots are not proof of who acted.",
          refreshed_at: "2026-09-22T21:00:00Z",
        }}
      />
    );

    expect(screen.getByRole("heading", { name: "The Read: trade tendencies" })).toBeInTheDocument();
    expect(screen.getByText("21")).toBeInTheDocument();
    expect(screen.getByText(/not proof of who acted/i)).toBeInTheDocument();

    const tradesMetric = screen.getByRole("button", { name: /Trades 21/i });
    expect(tradesMetric).toHaveAttribute("aria-pressed", "false");
    expect(screen.queryByText("Trade history")).not.toBeInTheDocument();
    expect(screen.getByText("Acquisition outcomes")).toBeInTheDocument();
    expect(screen.getByText("Resolved Player")).toBeInTheDocument();
    expect(screen.getByText("3/4")).toBeInTheDocument();
    const lineupPointsHeader = screen.getByRole("button", { name: /Lineup pts/i });
    fireEvent.click(lineupPointsHeader);
    expect(lineupPointsHeader.closest("th")).toHaveAttribute("aria-sort", "descending");
    fireEvent.click(lineupPointsHeader);
    expect(lineupPointsHeader.closest("th")).toHaveAttribute("aria-sort", "ascending");
    fireEvent.click(tradesMetric);
    expect(tradesMetric).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText("Trade activity")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });
});
