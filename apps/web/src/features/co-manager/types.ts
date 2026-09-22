export type TradeEvidence = {
  event_id: string;
  transaction_id: string;
  season: number;
  occurred_at: string | null;
  attribution_status: string;
  player_ids_received: string[];
  player_ids_sent: string[];
  picks_received: string[];
  picks_sent: string[];
  faab_received: number;
  faab_sent: number;
  counterpart_owner_ids: string[];
};

export type TradeProfile = {
  status: "pending" | "ready" | "insufficient_evidence" | "unavailable";
  league_id: string;
  owner_id: string;
  seasons: number[];
  trade_count: number;
  players_received: number;
  players_sent: number;
  picks_received: number;
  picks_sent: number;
  faab_received: number;
  faab_sent: number;
  pick_flow: Array<{ season: number; round: number; received: number; sent: number }>;
  counterparties: Array<{ owner_id: string; trades: number }>;
  evidence: TradeEvidence[];
  coverage_state: string;
  attribution_notice: string;
  refreshed_at: string | null;
};

export type ImportSummary = {
  league_id: string;
  seasons_imported: number[];
  completed_trades: number;
  new_event_revisions: number;
  ownership_observations: number;
  imported_at: string;
};
