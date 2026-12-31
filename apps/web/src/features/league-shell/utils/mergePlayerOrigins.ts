import type { LeagueContext } from "../types";
import type { LeagueActivity } from "@/features/transactions";

// Match the original owner against the current roster, rather than trusting
// historical roster IDs (which may change between seasons).
export function mergePlayerOrigins(
  context: LeagueContext,
  origins: LeagueActivity["player_origins"],
): LeagueContext["players"] {
  if (context.origins_included !== false || !origins) return context.players;

  const owners = new Map(context.rosters.flatMap((roster) =>
    roster.players.map((id) => [id, roster.owner_id] as const)
  ));
  return Object.fromEntries(Object.entries(context.players).map(([id, player]) => {
    const origin = origins[id];
    if (!origin || owners.get(id) !== origin.owner_id) return [id, player];
    return [id, {
      ...player,
      is_og: true,
      og_drafted_season: origin.drafted_season,
      og_pick_number: origin.pick_number,
    }];
  }));
}
