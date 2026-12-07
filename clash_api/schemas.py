from pydantic import BaseModel, Field
from typing import Dict, List, Optional, Tuple, Any

class MatchEventInput(BaseModel):
    time: float = Field(..., description="Deployment timestamp in seconds")
    player: str = Field("user", description="Acting side ('user' or 'opponent')")
    card: str = Field(..., description="Played card name")
    hand: List[str] = Field(default_factory=list, description="4 active cards available in hand when played")
    target_attacker: Optional[str] = Field(None, description="Incoming enemy threat being countered")
    tile: Tuple[float, float] = Field((9.0, 14.0), description="Arena (x, y) tile coordinates")
    enemy_lane_x: float = Field(3.5, description="X lane coordinate of incoming enemy threat")
    seconds_at_cap: float = Field(0.0, description="Seconds accumulated at 10-elixir cap")

class MatchReviewRequest(BaseModel):
    player_name: str = Field("Chuy", description="Audited player name")
    opponent_name: str = Field("Opponent", description="Opponent name")
    player_deck: List[str] = Field(default_factory=list, description="8-card player deck")
    opponent_deck: List[str] = Field(default_factory=list, description="8-card opponent deck")
    events: List[MatchEventInput] = Field(..., description="Chronological match event timeline")

class MatchReviewResponse(BaseModel):
    player_name: str
    opponent_name: str
    tactical_accuracy_pct: float
    summary: Dict[str, int]
    blunders: List[Dict[str, Any]]
    mistakes: List[Dict[str, Any]]
    inaccuracies: List[Dict[str, Any]]
    brilliant_moves: List[Dict[str, Any]]
    leaks: List[Dict[str, Any]]

class PatchSimulationRequest(BaseModel):
    modifications: Dict[str, Dict[str, float]] = Field(
        ...,
        description="Mapping of card names and stat percentage changes. Ex: {'Knight': {'damage_per_hit': 8.0}}"
    )
    meta_roster: Optional[List[str]] = Field(
        None,
        description="Optional list of meta troops to evaluate. Defaults to canonical representative roster."
    )
    with_tower: bool = Field(True, description="Whether simulations include defensive Princess Tower support")

class CardImpactDetail(BaseModel):
    weighted_elixir_shift: float
    matchup_flips: List[Dict[str, Any]]
    is_directly_patched: bool

class PatchSimulationResponse(BaseModel):
    cards_impacted: Dict[str, CardImpactDetail]
    total_cards_evaluated: int
    summary_verdict: str

class WatchlistEntry(BaseModel):
    card: str
    efficiency_score: float
    z_score: float
    status: str

class WatchlistResponse(BaseModel):
    mean_meta_efficiency: float
    std_meta_efficiency: float
    watchlist: List[WatchlistEntry]
    automated_patch_proposals: List[Dict[str, Any]]

class CardStatsResponse(BaseModel):
    name: str
    type: str
    rarity: str
    elixir: int
    hp: int
    damage_per_hit: int
    dps: float
    hit_speed: float
    range: float
    speed: float
    aoe_shape: str
    is_champion: bool
    is_hero: bool
    has_evolution: bool
    spell_interactions: Optional[Dict[str, str]] = None


class NashEquilibriumRequest(BaseModel):
    target_card: str = Field(..., description="Tuned card name. Ex: Giant")
    stat_to_tune: str = Field("hp", description="Adjusted stat: hp, damage_per_hit, hit_speed")
    pct_adjustment: float = Field(..., description="Proposed percentage change (-10.0 to +10.0)")
    elasticity: float = Field(2.14, description="Empirical metagame elasticity")
    days: int = Field(14, description="Projection horizon in days")


class NashEquilibriumResponse(BaseModel):
    target_card: str
    stat_to_tune: str
    pct_adjustment: float
    days_projected: int
    entropy_pre: float
    entropy_post: float
    delta_entropy: float
    biggest_winner: Dict[str, Any]
    biggest_loser: Dict[str, Any]
    butterfly_warning: Optional[str] = None
    archetype_shifts: List[Dict[str, Any]]
    trajectory_by_day: List[Dict[str, Any]]


class AntiCheatAuditRequest(BaseModel):
    profile: Dict[str, Any] = Field(..., description="Player profile dictionary")
    battles: List[Dict[str, Any]] = Field(default_factory=list, description="Battle history with events and battle_time")
    audit_target: str = Field("user", description="Audit subject: 'user' or 'opponent'")


class SingleMatchAntiCheatRequest(BaseModel):
    battle: Dict[str, Any] = Field(..., description="Single battle object with chronological events")
    audit_target: str = Field("both", description="'user', 'opponent', or 'both'")
    player_name: Optional[str] = Field(None, description="Optional primary player display name")


class SnipeRecommendRequest(BaseModel):
    target_profile: Dict[str, Any] = Field(..., description="Target player profile including currentDeck")
    target_battles: List[Dict[str, Any]] = Field(default_factory=list, description="Optional battle history for One-Trick index")
    user_current_deck: List[str] = Field(default_factory=list, description="User's active deck for Tech Swap suggestions")


class WpaRadarRequest(BaseModel):
    match_data: Dict[str, Any] = Field(..., description="Match data payload to evaluate")
    player_trophies: int = Field(9000, description="Trophy count for Skill Radar benchmark calibration")
    deck: List[str] = Field(default_factory=list, description="8-card deck for Card2Vec classification")
