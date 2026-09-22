import { render, screen } from "@testing-library/react";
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
          coverage_state: "complete",
          attribution_notice: "Archived ownership snapshots are not proof of who acted.",
          refreshed_at: "2026-09-22T21:00:00Z",
        }}
      />
    );

    expect(screen.getByRole("heading", { name: "The Read: trade tendencies" })).toBeInTheDocument();
    expect(screen.getByText("21")).toBeInTheDocument();
    expect(screen.getByText(/not proof of who acted/i)).toBeInTheDocument();
  });
});
