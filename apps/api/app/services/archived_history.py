"""Versioned JSON encoding of normalized historical season data."""
from pydantic import BaseModel, ConfigDict

from app.integrations.sleeper.models import (
    SleeperBracketMatch,
    SleeperDraft,
    SleeperDraftPick,
    SleeperLeague,
    SleeperLeagueMember,
    SleeperMatchup,
    SleeperRoster,
    SleeperTransaction,
)


class ArchivedSeasonDocument(BaseModel):
    # Keep the serialized key tuples as rows rather than ambiguous JSON keys.
    model_config = ConfigDict(extra="forbid")
    league: SleeperLeague
    rosters: list[SleeperRoster]
    members: list[SleeperLeagueMember]
    transactions: list[SleeperTransaction]
    drafts: list[SleeperDraft]
    draft_picks: list[SleeperDraftPick]
    bracket: list[SleeperBracketMatch]
    weekly_matchups: list[tuple[int, SleeperMatchup]]
    roster_names: dict[int, str]
    owners_by_roster: dict[int, str]
    pick_number_rows: list[tuple[str, int, int, int]]
