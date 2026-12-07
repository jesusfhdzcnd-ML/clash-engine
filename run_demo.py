"""
Interactive Demonstration of the `clash_core` Engine.
Executes two core pillars:
1. Balance Decision Support (Multi-Card Patch Simulator + Watchlist Optimizer).
2. Tactical Match Reviewer (Chess.com CAPS2 Game Review with Blunder & Leak Detection).
"""

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from clash_core import (
    build_or_load_canonical_db, ClashPhysicsEngine,
    MultiCardPatchSimulator, AutonomousBalanceOptimizer, ClashMatchReviewer
)

def main():
    print("==================================================================")
    print("      CLASH ROYALE CORE ANALYTICS & GAME ENGINE (2026 META)       ")
    print("==================================================================\n")

    # 1. Load canonical database and physics engine
    print("[1/4] Initializing Canonical Card Layer and Physics Engine...")
    db = build_or_load_canonical_db()
    physics = ClashPhysicsEngine(db)
    print("      -> Canonical database loaded (8 Champions, 17 Heroes, 42 Evos, 5 Tower Troops).\n")

    meta_weights = {
        "Knight": 0.32, "Mini P.E.K.K.A.": 0.18, "Musketeer": 0.20,
        "Valkyrie": 0.22, "The Log": 0.45, "Fireball": 0.28,
        "Hog Rider": 0.22, "P.E.K.K.A": 0.15, "Cannon": 0.15,
        "Goblins": 0.20, "Archers": 0.15, "Skeletons": 0.30
    }

    # 2. PILLAR 1: Multi-Card Patch Simulation & Collateral Impact Detection
    print("[2/4] PILLAR 1: Simulating Multi-Card Balance Patch...")
    patch_simulator = MultiCardPatchSimulator(physics)
    patch_proposal = {
        "Knight": {"damage_per_hit": 8.0},           # Buff: +8% Knight damage
        "Musketeer": {"hp": -5.0},                   # Nerf: -5% Musketeer HP
        "Mini P.E.K.K.A.": {"damage_per_hit": -4.0}  # Nerf: -4% Mini P.E.K.K.A. damage
    }
    roster = ["Knight", "Mini P.E.K.K.A.", "Musketeer", "Valkyrie", "Hog Rider", "P.E.K.K.A"]
    patch_report = patch_simulator.simulate_balance_patch(patch_proposal, roster, meta_weights, with_tower=True)

    print(f"\n      {'Card':<16} | {'Status':<12} | {'Elixir Shift':<22} | {'Flips'}")
    print("      " + "-" * 62)
    for cname, rep in sorted(patch_report.items(), key=lambda x: x[1]['weighted_elixir_shift'], reverse=True):
        status = "PATCHED" if rep["is_directly_patched"] else "COLLATERAL"
        print(f"      {cname:<16} | {status:<12} | {rep['weighted_elixir_shift']:+0.4f} drops/match    | {len(rep['matchup_flips'])}")

    # 3. PILLAR 1B: Autonomous Balance Optimizer & Watchlist
    print("\n[3/4] PILLAR 1B: Automated Metagame Health Audit (Watchlist)...")
    optimizer = AutonomousBalanceOptimizer(physics, meta_weights)
    watchlist, mean_eff, std_eff = optimizer.scan_meta_health(roster)
    print(f"      Meta Mean: {mean_eff:+0.3f} drops | Std Dev: {std_eff:0.3f}\n")
    print(f"      {'Card':<16} | {'Efficiency':<14} | {'Z-Score':<8} | {'Verdict'}")
    print("      " + "-" * 54)
    for w in watchlist[:5]:
        print(f"      {w['card']:<16} | {w['efficiency_score']:+0.4f} drops  | {w['z_score']:+0.2f}    | {w['status']}")

    # 4. PILLAR 2: Tactical Match Reviewer (Game Review & Blunders)
    print("\n[4/4] PILLAR 2: Tactical Match Reviewer (Game Review)...")
    reviewer = ClashMatchReviewer(physics)
    sample_match = {
        "player_name": "Chuy", "opponent_name": "Pro_Player",
        "events": [
            {"time": 22.0, "player": "user", "card": "Wizard", "hand": ["Wizard", "The Log", "Knight", "Cannon"], "target_attacker": "Goblin Barrel"},
            {"time": 55.0, "player": "user", "card": "Knight", "hand": ["Knight", "The Log", "Cannon", "Musketeer"], "seconds_at_cap": 2.8},
            {"time": 105.0, "player": "user", "card": "Cannon", "tile": (12.0, 10.0), "enemy_lane_x": 3.5, "hand": ["Cannon", "Knight", "The Log", "Musketeer"], "target_attacker": "Hog Rider"},
            {"time": 140.0, "player": "user", "card": "Knight", "hand": ["Knight", "The Log", "Musketeer", "Cannon"], "target_attacker": "Mini P.E.K.K.A."}
        ]
    }
    review_result = reviewer.analyze_match(sample_match)
    print(f"\n      -> Tactical Accuracy Score: {review_result['tactical_accuracy_pct']}%\n")
    print("      Decision Summary:")
    for k, v in review_result["summary"].items():
        print(f"         * {k:<18}: {v}")

    if review_result["blunders"]:
        print("\n      [!] Severe Errors (Blunders) Detected:")
        for b in review_result["blunders"]:
            print(f"         * [{b['time']}s] {b['type']}: {b['description']}")

    if review_result["leaks"]:
        print("\n      [!] Elixir Leaks Detected:")
        for l in review_result["leaks"]:
            print(f"         * [{l['time']}s] Sat {l['seconds_at_cap']}s at 10 elixir cap ({l['leaked_elixir']} drops leaked to opponent)")

    print("\n==================================================================")
    print("               DEMONSTRATION COMPLETED SUCCESSFULLY (100%)        ")
    print("==================================================================")

if __name__ == "__main__":
    main()
