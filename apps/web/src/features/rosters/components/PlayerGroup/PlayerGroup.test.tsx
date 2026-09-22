import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { PlayerGroup } from "./PlayerGroup";

const { getJson, getPlayerTrendHistory } = vi.hoisted(() => ({
  getJson: vi.fn(),
  getPlayerTrendHistory: vi.fn(),
}));

vi.mock("@/services", () => ({ getJson }));
vi.mock("@/features/statistics/services", () => ({ getPlayerTrendHistory }));
vi.mock("@/features/statistics", () => ({
  PlayerStatisticsCard: ({
    player,
    selectedSeason,
    availableSeasons,
    onSeasonChange,
  }: {
    player: { fantasy_points: number };
    selectedSeason: number;
    availableSeasons: number[];
    onSeasonChange: (season: number) => void;
  }) => (
    <div>
      <span>Season {selectedSeason}</span>
      <span>Points {player.fantasy_points}</span>
      <button onClick={() => onSeasonChange(2024)}>Choose 2024</button>
      <span>Available {availableSeasons.join(",")}</span>
    </div>
  ),
}));

const initialStatistics = {
  league_id: "league-1",
  season: 2025,
  week: null,
  eligible_positions: ["QB"],
  scoring_settings: { pass_td: 4 },
  supported_scoring_keys: ["pass_td"],
  unsupported_scoring_keys: [],
  total_players: 1,
  matched_players: 1,
  players_with_stats: 1,
  statistic_catalog: [],
  outlook_status: "unavailable",
  players: [
    {
      sleeper_player_id: "player-1",
      nflverse_player_id: "gsis-1",
      player_name: "Example Player",
      roster_id: 1,
      manager_name: "Manager",
      position: "QB",
      avatar_url: null,
      matched: true,
      fantasy_points: 300,
      games: 17,
      overall_rank: 1,
      position_rank: 1,
      statistics: { pass_td: 30 },
      value_outlook: null,
      breakdown: [],
    },
  ],
  source: { provider: "test", retrieved_at: "2026-01-01T00:00:00Z" },
};

describe("PlayerGroup", () => {
  beforeEach(() => {
    getJson.mockReset();
    getPlayerTrendHistory.mockReset();
  });

  it("renders an empty roster group without making API requests", () => {
    render(
      <PlayerGroup
        title="Taxi squad"
        group="taxi"
        playerIds={[]}
        catalog={{}}
        filter={null}
        leagueId="league-1"
        leagueSeason={2026}
      />
    );

    expect(screen.getByText("Taxi squad")).toBeInTheDocument();
    expect(screen.getByText("No players in this group.")).toBeInTheDocument();
  });

  it("switches seasons from the cached career response", async () => {
    const user = userEvent.setup();
    getJson.mockResolvedValue({
      player_id: "player-1",
      player_name: "Example Player",
      events: [],
    });
    getPlayerTrendHistory.mockResolvedValue({
      league_id: "league-1",
      player_id: "player-1",
      first_season: 2024,
      last_season: 2025,
      seasons_scanned: [2024, 2025],
      points: [
        {
          season: 2024,
          week: null,
          fantasy_points: 200,
          games: 15,
          statistics: { pass_td: 20 },
          breakdown: [],
        },
        {
          season: 2025,
          week: null,
          fantasy_points: 300,
          games: 17,
          statistics: { pass_td: 30 },
          breakdown: [],
        },
      ],
    });

    render(
      <PlayerGroup
        title="Starters"
        group="starters"
        playerIds={["player-1"]}
        catalog={{
          "player-1": {
            player_id: "player-1",
            full_name: "Example Player",
            position: "QB",
            eligible_positions: ["QB"],
            nfl_team: "BUF",
            status: "Active",
            injury_status: null,
            number: 1,
            avatar_url: null,
            is_og: false,
            og_drafted_season: null,
            og_pick_number: null,
          },
        }}
        filter={null}
        leagueId="league-1"
        leagueSeason={2026}
        initialStatistics={initialStatistics}
      />
    );

    await user.click(screen.getByText("Example Player"));
    await screen.findByText("Available 2025,2024");
    await user.click(screen.getByRole("button", { name: "Choose 2024" }));

    expect(screen.getByText("Season 2024")).toBeInTheDocument();
    expect(screen.getByText("Points 200")).toBeInTheDocument();
    await waitFor(() => expect(getJson).toHaveBeenCalledTimes(1));
    expect(getJson.mock.calls[0][0]).toContain("player-history/player-1");
  });
});
