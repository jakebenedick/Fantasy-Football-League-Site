import { getJson, postJson } from "@/services";
import type { ImportSummary, TradeProfile } from "./types";

const imports = new Map<string, Promise<ImportSummary>>();

export function importCoManagerHistory(leagueId: string, force = false) {
  if (force) imports.delete(leagueId);
  const existing = imports.get(leagueId);
  if (existing) return existing;
  const request = postJson<ImportSummary>(
    `/api/v1/co-manager/leagues/${encodeURIComponent(leagueId)}/import`
  ).catch((error) => {
    imports.delete(leagueId);
    throw error;
  });
  imports.set(leagueId, request);
  return request;
}

export function getTradeProfile(leagueId: string, ownerId: string) {
  return getJson<TradeProfile>(
    `/api/v1/co-manager/leagues/${encodeURIComponent(leagueId)}/managers/${encodeURIComponent(ownerId)}/trade-profile`
  );
}
