import { useEffect, useMemo, useState } from "react";
import { getLeagueActivity, getLeagueHistory } from "@/features/dashboard/services";
import { getTeamHistory } from "@/features/rosters/services";
import type { LeagueHistory } from "@/features/dashboard";
import type { LeagueActivity, TeamHistory } from "@/features/transactions";

export type LeagueDashboardView = "overview" | "matchups" | "teams" | "scoring";

type DashboardDataOptions = {
  leagueId: string;
  selectedUserId: string;
  rosterOwnerId?: string | null;
  isMyTeam: boolean;
  view: LeagueDashboardView;
};

export function useLeagueDashboardData({
  leagueId,
  selectedUserId,
  rosterOwnerId,
  isMyTeam,
  view,
}: DashboardDataOptions) {
  type Result<T> = { key: string; value: T | null; error: boolean };
  const [activityResult, setActivityResult] = useState<Result<LeagueActivity> | null>(null);
  const [historyResult, setHistoryResult] = useState<Result<LeagueHistory> | null>(null);
  const [teamResult, setTeamResult] = useState<Result<TeamHistory> | null>(null);
  const teamKey = view === "teams" && rosterOwnerId && !isMyTeam
    ? JSON.stringify([leagueId, rosterOwnerId, selectedUserId])
    : null;

  // Keyed results avoid an empty-state flash or stale data when switching leagues.
  const activity = activityResult?.key === leagueId ? activityResult.value : null;
  const activityLoading = activityResult?.key !== leagueId;
  const leagueHistory = historyResult?.key === leagueId ? historyResult.value : null;
  const leagueHistoryLoading = historyResult?.key !== leagueId;
  const leagueHistoryError = historyResult?.key === leagueId && historyResult.error;
  const teamHistory = teamKey && teamResult?.key === teamKey ? teamResult.value : null;
  const teamHistoryLoading = Boolean(teamKey && teamResult?.key !== teamKey);
  const teamHistoryError = Boolean(teamKey && teamResult?.key === teamKey && teamResult.error);

  useEffect(() => {
    let active = true;
    getLeagueHistory(leagueId)
      .then((value) => { if (active) setHistoryResult({ key: leagueId, value, error: false }); })
      .catch(() => { if (active) setHistoryResult({ key: leagueId, value: null, error: true }); });
    return () => { active = false; };
  }, [leagueId]);

  // Started once on entering the league; preserved across navigation.
  useEffect(() => {
    let active = true;
    getLeagueActivity(leagueId)
      .then((value) => { if (active) setActivityResult({ key: leagueId, value, error: false }); })
      .catch(() => { if (active) setActivityResult({ key: leagueId, value: null, error: true }); });
    return () => { active = false; };
  }, [leagueId]);

  useEffect(() => {
    if (!teamKey || !rosterOwnerId) return;
    let active = true;
    getTeamHistory(leagueId, rosterOwnerId, selectedUserId)
      .then((value) => { if (active) setTeamResult({ key: teamKey, value, error: false }); })
      .catch(() => { if (active) setTeamResult({ key: teamKey, value: null, error: true }); });
    return () => { active = false; };
  }, [leagueId, rosterOwnerId, selectedUserId, teamKey]);

  const reigningChampion = useMemo(
    () => leagueHistory?.seasons
      .flatMap((season) => season.teams
        .filter((team) => team.champion)
        .map((team) => ({ season: season.season, team })))
      .sort((a, b) => Number(b.season) - Number(a.season))[0] ?? null,
    [leagueHistory]
  );

  const championActivity = useMemo(() => {
    const championOwnerId = reigningChampion?.team.owner_id;
    if (!activity || !championOwnerId) return activity;
    const championName = activity.teams.find((team) => team.owner_id === championOwnerId)?.manager_name;
    const mark = (name: string) => name.endsWith(" 🏆") ? name : `${name} 🏆`;
    return {
      ...activity,
      teams: activity.teams.map((team) => team.owner_id === championOwnerId
        ? { ...team, manager_name: mark(team.manager_name) } : team),
      trade_pairs: activity.trade_pairs.map((pair) => ({
        ...pair,
        manager_names: pair.manager_names.map((name, index) =>
          pair.owner_ids[index] === championOwnerId ? mark(name) : name),
        trade_history: pair.trade_history.map((trade) => ({
          ...trade,
          sides: trade.sides.map((side) => championName && side.manager_name === championName
            ? { ...side, manager_name: mark(side.manager_name) } : side),
        })),
      })),
    };
  }, [activity, reigningChampion?.team.owner_id]);

  return {
    activity,
    activityLoading,
    leagueHistory,
    leagueHistoryLoading,
    leagueHistoryError,
    teamHistory,
    teamHistoryLoading,
    teamHistoryError,
    reigningChampion,
    championActivity,
  };
}
