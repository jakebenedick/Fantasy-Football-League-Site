import { beforeEach, describe, expect, it } from "vitest";
import { clearSavedLeague, readSavedLeague, saveLeague } from "./storage";

const storedValues = new Map<string, string>();
const localStorageStub: Storage = {
  get length() {
    return storedValues.size;
  },
  clear: () => storedValues.clear(),
  getItem: (key) => storedValues.get(key) ?? null,
  key: (index) => [...storedValues.keys()][index] ?? null,
  removeItem: (key) => storedValues.delete(key),
  setItem: (key, value) => storedValues.set(key, value),
};
Object.defineProperty(window, "localStorage", {
  configurable: true,
  value: localStorageStub,
});

describe("saved league storage", () => {
  beforeEach(() => window.localStorage.clear());

  it("stores and retrieves only the league resume identifiers", () => {
    saveLeague(" jake ", "league-1", 2026);

    expect(readSavedLeague()).toEqual({
      version: 1,
      username: "jake",
      leagueId: "league-1",
      season: 2026,
    });

    clearSavedLeague();
    expect(readSavedLeague()).toBeNull();
  });

  it("ignores malformed or outdated browser data", () => {
    window.localStorage.setItem(
      "fourthdahn-saved-league",
      JSON.stringify({ version: 0, username: "jake" })
    );
    expect(readSavedLeague()).toBeNull();
  });
});
