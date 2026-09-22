import { getJson } from "@/services";
import type { MatchupWeek } from "./types";

const matchupRequests = new Map<string, Promise<MatchupWeek>>();

export function getMatchupWeek(
  leagueId: string,
  season?: string,
  week?: number
) {
  const query = new URLSearchParams();
  if (season) query.set("season", season);
  if (week) query.set("week", String(week));
  const key = `${leagueId}:${season ?? "current"}:${week ?? "current"}`;
  const cached = matchupRequests.get(key);
  if (cached) return cached;
  const suffix = query.size ? `?${query.toString()}` : "";
  const request = getJson<MatchupWeek>(
    `/api/v1/sleeper/leagues/${leagueId}/matchups${suffix}`
  ).catch((error) => {
    matchupRequests.delete(key);
    throw error;
  });
  matchupRequests.set(key, request);
  return request;
}
