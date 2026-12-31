import type { LeagueHistory } from "../../types";

export type LeagueHistoryViewProps = {
  history: LeagueHistory | null;
  loading: boolean;
  error?: boolean;
};
