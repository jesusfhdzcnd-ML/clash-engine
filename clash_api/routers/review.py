from fastapi import APIRouter, HTTPException
from typing import Dict, Any

from clash_core import build_or_load_canonical_db, ClashPhysicsEngine, ClashMatchReviewer
from ..schemas import MatchReviewRequest, MatchReviewResponse

router = APIRouter(prefix="/api/v1/review", tags=["Match Review & Blunders"])

db = build_or_load_canonical_db()
physics = ClashPhysicsEngine(db)
reviewer = ClashMatchReviewer(physics)

@router.post("/analyze", response_model=MatchReviewResponse)
def analyze_match_endpoint(request: MatchReviewRequest):
    """
    Audits a match play-by-play in Chess.com Game Review style.
    Detects:
    - Trade Blunders: Sub-optimal trades when a better answer is in hand.
    - Placement Blunders: Defensive buildings placed outside 5.5-tile attraction range.
    - Elixir Leaks: Drops wasted at the 10-elixir cap.
    - CAPS2 Tactical Accuracy score (%).
    """
    match_dict = request.model_dump() if hasattr(request, "model_dump") else request.dict()
    report = reviewer.analyze_match(match_dict)
    
    return MatchReviewResponse(
        player_name=request.player_name,
        opponent_name=request.opponent_name,
        tactical_accuracy_pct=report["tactical_accuracy_pct"],
        summary=report["summary"],
        blunders=report["blunders"],
        mistakes=report["mistakes"],
        inaccuracies=report["inaccuracies"],
        brilliant_moves=report.get("brilliant_moves", []),
        leaks=report["leaks"]
    )
