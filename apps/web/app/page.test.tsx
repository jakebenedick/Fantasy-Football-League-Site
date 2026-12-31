import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { LeagueContext } from "@/features/league-shell";
import { getJson } from "@/services";
import Home from "./page";

vi.mock("@/services", () => ({ getJson: vi.fn() }));

const league = { league_id: "league-1", name: "Dynasty League", season: "2026", status: "in_season", total_rosters: 0, roster_positions: [], taxi_slots: 0, avatar_url: null };
const context: LeagueContext = {
  league, selected_user: { user_id: "user-1", username: "jake", display_name: "Jake", avatar: null },
  selected_roster: null, rosters: [], players: {},
  source: { provider: "Sleeper", retrieved_at: "2026-10-01T12:00:00Z" },
};

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: Error) => void;
  const promise = new Promise<T>((res, rej) => { resolve = res; reject = rej; });
  return { promise, resolve, reject };
}

async function connect() {
  const user = userEvent.setup();
  render(<Home />);
  await user.type(screen.getByLabelText("Sleeper username"), "jake");
  await user.click(screen.getByRole("button", { name: /Connect with Sleeper/ }));
  await user.click(await screen.findByRole("button", { name: /Dynasty League/ }));
  return user;
}

describe("progressive league loading", () => {
  afterEach(cleanup);
  beforeEach(() => {
    window.localStorage.clear();
    vi.mocked(getJson).mockReset();
  });

  it("opens the real dashboard after core context without waiting on activity, statistics or warmup", async () => {
    const pendingContext = deferred<LeagueContext>();
    const pendingActivity = deferred<{ teams: []; trade_pairs: []; seasons_scanned: string[] }>();
    vi.mocked(getJson).mockImplementation((path) => {
      if (path.includes("/leagues?")) return Promise.resolve([league]) as never;
      if (path.includes("/users/") && path.endsWith("/league-1")) return pendingContext.promise as never;
      if (path.endsWith("/activity")) return pendingActivity.promise as never;
      if (path.endsWith("/history")) return Promise.resolve({ seasons: [] }) as never;
      return Promise.reject(new Error("Unexpected request: " + path));
    });
    await connect();
    expect(screen.getByRole("status")).toHaveTextContent("Loading league dashboard");
    await act(async () => pendingContext.resolve(context));
    expect(await screen.findByRole("navigation", { name: "League views" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Loading league activity");
    expect(screen.getByRole("heading", { name: "Live standings" })).toBeInTheDocument();
    expect(vi.mocked(getJson).mock.calls.some(([path]) => path.includes("/statistics") || path.includes("/warm"))).toBe(false);
    await act(async () => pendingActivity.resolve({ teams: [], trade_pairs: [], seasons_scanned: ["2026"] }));
    expect(await screen.findByRole("heading", { name: "Activity leaderboard" })).toBeInTheDocument();
    expect(screen.queryByText("Loading league activity")).not.toBeInTheDocument();
  });

  it("loads statistics only when requested and clears the skeleton on failure", async () => {
    const pendingStats = deferred<never>();
    vi.mocked(getJson).mockImplementation((path) => {
      if (path.includes("/leagues?")) return Promise.resolve([league]) as never;
      if (path.endsWith("/activity")) return Promise.resolve({ teams: [], trade_pairs: [], seasons_scanned: ["2026"] }) as never;
      if (path.endsWith("/history")) return Promise.resolve({ seasons: [] }) as never;
      if (path.includes("/statistics?")) return pendingStats.promise;
      return Promise.resolve(context) as never;
    });
    const user = await connect();
    await user.click(await screen.findByRole("button", { name: "Statistics" }));
    expect(screen.getByRole("status")).toHaveTextContent("Loading public player statistics");
    await act(async () => pendingStats.reject(new Error("Statistics unavailable")));
    expect(await screen.findByRole("alert")).toHaveTextContent("Statistics unavailable");
    expect(screen.queryByText("Loading public player statistics")).not.toBeInTheDocument();
  });

  it("clears the initial skeleton and shows an actionable error on failed context", async () => {
    const pendingContext = deferred<LeagueContext>();
    vi.mocked(getJson).mockImplementation((path) =>
      path.includes("/leagues?") ? Promise.resolve([league]) as never : pendingContext.promise as never
    );
    await connect();
    expect(screen.getByRole("status")).toHaveTextContent("Loading league dashboard");
    await act(async () => pendingContext.reject(new Error("Unable to load league.")));
    expect(await screen.findByRole("alert")).toHaveTextContent("Unable to load league.");
    expect(screen.queryByText("Loading league dashboard")).not.toBeInTheDocument();
  });

  it("replaces a failed activity skeleton with an error while keeping standings available", async () => {
    const pendingActivity = deferred<never>();
    vi.mocked(getJson).mockImplementation((path) => {
      if (path.includes("/leagues?")) return Promise.resolve([league]) as never;
      if (path.endsWith("/activity")) return pendingActivity.promise;
      if (path.endsWith("/history")) return Promise.resolve({ seasons: [] }) as never;
      return Promise.resolve(context) as never;
    });
    await connect();
    await screen.findByText("Loading league activity");
    await act(async () => pendingActivity.reject(new Error("Unavailable")));
    expect(await screen.findByRole("alert")).toHaveTextContent("League activity unavailable");
    expect(screen.getByRole("heading", { name: "Live standings" })).toBeInTheDocument();
    expect(screen.queryByText("Loading league activity")).not.toBeInTheDocument();
  });
});
