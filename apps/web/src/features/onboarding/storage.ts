const SAVED_LEAGUE_KEY = "fourthdahn-saved-league";
const SAVED_LEAGUE_VERSION = 1;

export type SavedLeague = {
  version: typeof SAVED_LEAGUE_VERSION;
  username: string;
  leagueId: string;
  season: number;
};

export function readSavedLeague(): SavedLeague | null {
  if (typeof window === "undefined") return null;

  try {
    const value: unknown = JSON.parse(
      window.localStorage.getItem(SAVED_LEAGUE_KEY) ?? "null"
    );
    if (
      !value ||
      typeof value !== "object" ||
      !("version" in value) ||
      value.version !== SAVED_LEAGUE_VERSION ||
      !("username" in value) ||
      typeof value.username !== "string" ||
      !value.username.trim() ||
      !("leagueId" in value) ||
      typeof value.leagueId !== "string" ||
      !value.leagueId.trim() ||
      !("season" in value) ||
      typeof value.season !== "number" ||
      !Number.isInteger(value.season)
    ) {
      return null;
    }
    return value as SavedLeague;
  } catch {
    return null;
  }
}

export function saveLeague(
  username: string,
  leagueId: string,
  season: number
) {
  if (typeof window === "undefined") return;
  const value: SavedLeague = {
    version: SAVED_LEAGUE_VERSION,
    username: username.trim(),
    leagueId,
    season,
  };
  window.localStorage.setItem(SAVED_LEAGUE_KEY, JSON.stringify(value));
}

export function clearSavedLeague() {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(SAVED_LEAGUE_KEY);
}
