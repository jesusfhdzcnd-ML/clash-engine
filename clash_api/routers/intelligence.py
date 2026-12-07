from fastapi import APIRouter
from typing import Dict, Any

from clash_core import (
    build_or_load_canonical_db, ClashPhysicsEngine, ClashMatchReviewer,
    AICheatIntegrityDetector, TacticalSnipeRecommender,
    WinProbabilityEngine, SkillRadarEngine, Card2VecEngine
)
from ..schemas import (
    AntiCheatAuditRequest, SingleMatchAntiCheatRequest,
    SnipeRecommendRequest, WpaRadarRequest
)

router = APIRouter(prefix="/api/v1", tags=["Anti-Cheat, Snipe & Advanced Analytics"])

db = build_or_load_canonical_db()
physics = ClashPhysicsEngine(db)
reviewer = ClashMatchReviewer(physics)
snipe_recommender = TacticalSnipeRecommender(db, physics)


@router.post("/anticheat/audit")
def audit_player_anticheat_endpoint(request: AntiCheatAuditRequest) -> Dict[str, Any]:
    """
    Executes the full 6-vector forensic audit (cadence, spatial entropy,
    sub-human latency with predict exemption, elixir overlay punish, social footprint, and battleTime).
    """
    return AICheatIntegrityDetector.analyze_player_integrity(
        profile=request.profile,
        battles=request.battles,
        audit_target=request.audit_target
    )


@router.post("/anticheat/single-match")
def audit_single_match_anticheat_endpoint(request: SingleMatchAntiCheatRequest) -> Dict[str, Any]:
    """
    Performs an isolated single-match forensic audit for bots or scripts without account-level social bias.
    """
    return AICheatIntegrityDetector.analyze_single_match_integrity(
        battle=request.battle,
        audit_target=request.audit_target,
        player_name=request.player_name
    )


@router.post("/snipe/recommend")
def recommend_snipe_endpoint(request: SnipeRecommendRequest) -> Dict[str, Any]:
    """
    Scouts target deck vulnerabilities and returns top 1v1 Hard-Counter decks,
    optimal Keystone Ban card, and disjoint CRL Bo3 Duel Lineup (24 unique cards).
    """
    return snipe_recommender.generate_snipe_recommendations(
        target_profile=request.target_profile,
        target_battles=request.target_battles,
        user_current_deck=request.user_current_deck
    )


@router.post("/analytics/wpa-radar")
def analytics_wpa_radar_endpoint(request: WpaRadarRequest) -> Dict[str, Any]:
    """
    Computes the continuous Win Probability Added (WPA) timeline, 5D Skill Radar,
    and 16D Card2Vec archetype/synergy classification for a match and deck.
    """
    m_data = request.match_data
    review_report = reviewer.analyze_match(m_data)
    wpa_timeline = WinProbabilityEngine.generate_match_wpa_timeline(
        m_data, review_report.get("eval_timeline", [])
    )
    wpa_summary = WinProbabilityEngine.compute_wpa_summary(wpa_timeline)
    skill_radar = SkillRadarEngine.evaluate_match_skills(
        review_report, m_data, player_trophies=request.player_trophies
    )

    deck = request.deck or m_data.get("player_deck", [])
    deck_classification = Card2VecEngine.classify_deck_archetype(deck) if deck else None
    deck_synergy = Card2VecEngine.evaluate_deck_synergy(deck) if deck else None

    return {
        "tactical_accuracy_pct": review_report.get("tactical_accuracy_pct", 0.0),
        "wpa_summary": wpa_summary,
        "wpa_timeline_points": len(wpa_timeline),
        "wpa_timeline": wpa_timeline,
        "skill_radar": skill_radar,
        "card2vec_archetype": deck_classification,
        "card2vec_synergy": deck_synergy
    }
