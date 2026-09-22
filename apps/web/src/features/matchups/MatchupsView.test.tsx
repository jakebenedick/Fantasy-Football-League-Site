import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { MatchupsView } from "./MatchupsView";

const { getMatchupWeek } = vi.hoisted(() => ({ getMatchupWeek: vi.fn() }));

vi.mock("./services", () => ({ getMatchupWeek }));

describe("MatchupsView", () => {
  it("renders a historical matchup with starter and bench scoring", async () => {
    const user = userEvent.setup();
    getMatchupWeek.mockResolvedValue({
      league_id: "league-2025",
      season: "2025",
      week: 4,
      current_season: "2026",
      current_week: 2,
      available_seasons: ["2026", "2025"],
      available_weeks: [1, 2, 3, 4],
      matchups: [
        {
          matchup_id: 1,
          winner_roster_id: 8,
          margin: 5,
          teams: [
            {
              roster_id: 8,
              owner_id: "owner-8",
              manager_name: "First Manager",
              team_name: "Alphabetically First",
              avatar_url: null,
              points: 105,
              starter_points: 105,
              bench_points: 0,
              players: [],
            },
            {
              roster_id: 9,
              owner_id: "owner-9",
              manager_name: "Second Manager",
              team_name: null,
              avatar_url: null,
              points: 100,
              starter_points: 100,
              bench_points: 0,
              players: [],
            },
          ],
        },
        {
          matchup_id: 2,
          winner_roster_id: 1,
          margin: 10,
          teams: [
            {
              roster_id: 1,
              owner_id: "owner-1",
              manager_name: "Jake",
              team_name: "Fourth Dahn",
              avatar_url: null,
              points: 120,
              starter_points: 120,
              bench_points: 25,
              players: [
                {
                  player_id: "p1",
                  player_name: "Starter Player",
                  position: "QB",
                  nfl_team: "BUF",
                  avatar_url: null,
                  points: 20,
                  starter: true,
                  lineup_slot: "QB",
                },
                {
                  player_id: "p2",
                  player_name: "Bench Player",
                  position: "RB",
                  nfl_team: "BAL",
                  avatar_url: null,
                  points: 25,
                  starter: false,
                  lineup_slot: null,
                },
              ],
            },
            {
              roster_id: 2,
              owner_id: "owner-2",
              manager_name: "Opponent",
              team_name: null,
              avatar_url: null,
              points: 110,
              starter_points: 110,
              bench_points: 0,
              players: [],
            },
          ],
        },
      ],
    });

    render(
      <MatchupsView leagueId="league-current" selectedOwnerId="owner-1" />
    );

    expect(await screen.findByText("2025 · Week 4")).toBeInTheDocument();
    expect(screen.getByText("Matchup 2")).toBeInTheDocument();
    expect(screen.getAllByText("Fourth Dahn").length).toBeGreaterThan(0);
    expect(screen.getByText("Starter Player")).toBeInTheDocument();
    expect(screen.getByText("Bench Player")).toBeInTheDocument();
    expect(screen.getByText("+5.00")).toBeInTheDocument();

    await user.click(
      screen.getByRole("button", { name: "Lock onto Alphabetically First" })
    );
    expect(screen.getByText("Matchup 1")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Clear team lock" })
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Previous week" }));
    await waitFor(() =>
      expect(getMatchupWeek).toHaveBeenLastCalledWith(
        "league-current",
        "2025",
        3
      )
    );
    expect(screen.getByText("Matchup 1")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Clear team lock" }));
    expect(screen.getByText("Matchup 2")).toBeInTheDocument();
  });
});
