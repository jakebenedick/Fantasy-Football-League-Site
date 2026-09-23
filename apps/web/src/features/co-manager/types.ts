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

export type TransactionEvidence = {
  event_id: string;
  transaction_id: string;
  event_type: "waiver" | "free_agent" | string;
  season: number;
  occurred_at: string | null;
  attribution_status: string;
  player_ids_added: string[];
  player_ids_dropped: string[];
  faab_spent: number;
};

export type AcquisitionOutcome = {
  event_id: string;
  player_id: string;
  player_name: string | null;
  position: string | null;
  event_type: "waiver" | "free_agent" | string;
  season: number;
  acquired_week: number;
  faab_spent: number;
  weeks_rostered: number;
  starts: number;
  start_rate: number;
  started_points: number;
  rostered_points: number;
  bench_points: number;
  started_points_four_weeks: number;
  started_points_eight_weeks: number;
  points_four_weeks: number;
  points_eight_weeks: number;
  points_rest_of_season: number;
  lineup_par: number;
  lineup_par_four_weeks: number;
  lineup_par_eight_weeks: number;
  average_replacement_points: number;
  started_points_per_faab: number | null;
};

export type TradePlayerOutcome = {
  player_id: string;
  player_name: string | null;
  position: string | null;
  direction: "received" | "sent" | string;
  starts: number;
  lineup_points: number;
  lineup_par: number;
};

export type TradeOutcome = {
  event_id: string;
  season: number;
  week: number;
  occurred_at: string | null;
  counterpart_owner_ids: string[];
  player_outcomes: TradePlayerOutcome[];
  picks_received: string[];
  picks_sent: string[];
  faab_received: number;
  faab_sent: number;
  received_starts: number;
  sent_starts: number;
  received_lineup_points: number;
  sent_lineup_points: number;
  received_lineup_par: number;
  sent_lineup_par: number;
  net_lineup_points: number;
  net_lineup_par: number;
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
  trade_outcomes: TradeOutcome[];
  transaction_count: number;
  waiver_claims: number;
  free_agent_moves: number;
  players_added: number;
  players_dropped: number;
  faab_spent: number;
  transaction_evidence: TransactionEvidence[];
  acquisition_outcomes: AcquisitionOutcome[];
  coverage_state: string;
  attribution_notice: string;
  refreshed_at: string | null;
};

export type ImportSummary = {
  league_id: string;
  seasons_imported: number[];
  completed_trades: number;
  completed_transactions: number;
  new_event_revisions: number;
  ownership_observations: number;
  imported_at: string;
};
