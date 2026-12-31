import { describe, expect, it } from "vitest";
import type { LeagueContext } from "../types";
import { mergePlayerOrigins } from "./mergePlayerOrigins";

const context = {
  origins_included: false,
  rosters: [
    { owner_id: "u1", players: ["p1", "p2"] },
    { owner_id: "u2", players: ["p3"] },
  ],
  players: Object.fromEntries(["p1", "p2", "p3"].map((player_id) => [
    player_id, { player_id, is_og: false, og_pick_number: null, og_drafted_season: null },
  ])),
} as unknown as LeagueContext;

describe("mergePlayerOrigins", () => {
  it("marks only a player still on the original owner's roster without mutating the core", () => {
    const result = mergePlayerOrigins(context, {
      p1: { owner_id: "u1", drafted_season: "2025", pick_number: 12 },
      p3: { owner_id: "u1", drafted_season: "2024", pick_number: 3 },
      absent: { owner_id: "u1", drafted_season: "2024", pick_number: 4 },
    });
    expect(result.p1).toMatchObject({ is_og: true, og_drafted_season: "2025", og_pick_number: 12 });
    expect(result.p2.is_og).toBe(false);
    expect(result.p3.is_og).toBe(false);
    expect(result.absent).toBeUndefined();
    expect(context.players.p1.is_og).toBe(false);
  });

  it("preserves legacy results and unmodified core data while history loads", () => {
    expect(mergePlayerOrigins(context, undefined)).toBe(context.players);
    expect(mergePlayerOrigins({ ...context, origins_included: true }, {})).toBe(context.players);
  });
});
