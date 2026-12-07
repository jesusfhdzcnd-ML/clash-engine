"""
Top Ladder Batch Match Analyzer & Tactical Blunder Auditor
----------------------------------------------------------
Processes competitive battles to compute:
1. Average Tactical Accuracy (%) Chess.com CAPS2-style.
2. Trade Blunder rate relative to cards available in hand.
3. Spatial Sight-Range Failures (5.5-tile attraction radius).
4. Cumulative Elixir Leaks.
5. Matchup Audit (Theoretical Advantage vs Actual Outcome / Execution Blunders).
"""

import os
import sys
import json
import math
import random
from typing import Dict, List, Tuple, Any

# Add root directory to import clash_core
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from clash_core import (
    build_or_load_canonical_db, get_card, ClashPhysicsEngine, ClashMatchReviewer
)

def generate_mock_ladder_battles(count: int = 50) -> List[dict]:
    """Generates a representative dataset with competitive scenarios and realistic errors."""
    random.seed(None)  # Each call yields varied battle scenarios

    archetypes = [
        {
            "name": "2.6 Hog Cycle",
            "deck": ["Hog Rider", "Cannon", "Musketeer", "Skeletons", "Ice Spirit", "The Log", "Fireball", "Knight"],
            "tower": "Princess Tower"
        },
        {
            "name": "Log Bait",
            "deck": ["Goblin Barrel", "Knight", "Princess", "Goblin Gang", "The Log", "Rocket", "Ice Spirit", "Dart Goblin"],
            "tower": "Princess Tower"
        },
        {
            "name": "Pekka Bridge Spam",
            "deck": ["P.E.K.K.A", "Bandit", "Royal Ghost", "Zap", "Poison", "Battle Ram", "Magic Archer", "Dark Prince"],
            "tower": "Cannoneer"
        },
        {
            "name": "Mega Knight Wall Breakers",
            "deck": ["Mega Knight", "Wall Breakers", "Miner", "Musketeer", "Bats", "Zap", "Barbarian Barrel", "Goblins"],
            "tower": "Dagger Duchess"
        },
        {
            "name": "Golem Beatdown",
            "deck": ["Golem", "Night Witch", "Baby Dragon", "Lightning", "Tornado", "Mega Minion", "Barbarian Barrel", "Lumberjack"],
            "tower": "Princess Tower"
        }
    ]

    battles = []
    for i in range(count):
        deck_a = archetypes[i % len(archetypes)]
        deck_b = archetypes[(i + 1) % len(archetypes)]

        events = []
        # Event 1: Defense against win condition
        t1 = random.uniform(20, 45)
        if i % 3 == 0:
            # Placement Blunder: Cannon placed outside 5.5-tile pull radius of Hog Rider's lane
            events.append({
                "time": t1, "player": "user",
                "card": "Cannon", "tile": (12.0, 10.0), "enemy_lane_x": 3.5,
                "hand": ["Cannon", "The Log", "Knight", "Musketeer"],
                "target_attacker": "Hog Rider"
            })
        else:
            # Sound defensive building placement
            events.append({
                "time": t1, "player": "user",
                "card": "Cannon" if "Cannon" in deck_a["deck"] else "Knight",
                "tile": (9.0, 14.0), "enemy_lane_x": 3.5,
                "hand": deck_a["deck"][:4],
                "target_attacker": "Hog Rider" if "Hog Rider" in deck_b["deck"] else deck_b["deck"][0]
            })

        # Event 2: Tactical response (intentional trade blunder in 25% of battles)
        t2 = random.uniform(55, 85)
        if i % 4 == 1:
            events.append({
                "time": t2, "player": "user",
                "card": "P.E.K.K.A",
                "hand": ["P.E.K.K.A", "The Log", "Knight", "Cannon"],
                "target_attacker": "Goblin Barrel"
            })
        else:
            events.append({
                "time": t2, "player": "user",
                "card": "The Log" if "The Log" in deck_a["deck"] else deck_a["deck"][1],
                "hand": deck_a["deck"][1:5],
                "target_attacker": "Goblin Barrel" if "Goblin Barrel" in deck_b["deck"] else deck_b["deck"][1]
            })

        # Event 3: Elixir leak with realistic variance
        t3 = random.uniform(105, 135)
        events.append({
            "time": t3, "player": "user",
            "card": deck_a["deck"][2],
            "hand": deck_a["deck"][2:6],
            "seconds_at_cap": random.uniform(0.2, 6.5)
        })

        # Balanced realistic outcome: 50% wins, 50% losses
        is_win = random.choice([True, False])
        if is_win:
            player_crowns = random.randint(1, 3)
            opponent_crowns = random.randint(0, 1)
        else:
            player_crowns = random.randint(0, 1)
            opponent_crowns = random.randint(1, 3)
        result = "WIN" if player_crowns > opponent_crowns else "LOSS"

        battles.append({
            "battle_id": f"battle_{i+1:04d}",
            "archetype_a": deck_a["name"],
            "archetype_b": deck_b["name"],
            "player_deck": deck_a["deck"],
            "player_tower": deck_a["tower"],
            "opponent_deck": deck_b["deck"],
            "opponent_tower": deck_b["tower"],
            "player_crowns": player_crowns,
            "opponent_crowns": opponent_crowns,
            "result": result,
            "events": events
        })

    return battles

class LadderBatchAnalyzer:
    def __init__(self, db: dict):
        self.db = db
        self.physics = ClashPhysicsEngine(db)
        self.reviewer = ClashMatchReviewer(self.physics)

    def evaluate_matchup_advantage(self, deck_a: list, deck_b: list) -> float:
        """Computes pairwise theoretical elixir advantage between two 8-card decks."""
        total_trade = 0.0
        comparisons = 0
        for ca in deck_a:
            for cb in deck_b:
                card_obj_a = get_card(self.db, ca)
                card_obj_b = get_card(self.db, cb)
                if not card_obj_a or not card_obj_b: continue
                # Troops
                if card_obj_a.get("type") in ["troop", "hero", "champion"] and card_obj_b.get("type") in ["troop", "hero", "champion"]:
                    res = self.physics.simulate_two_way_interaction(ca, cb)
                    if res:
                        total_trade += res["net_elixir_advantage"]
                        comparisons += 1
                # Spells vs Troops
                elif card_obj_a.get("type") == "spell" and card_obj_b.get("type") in ["troop", "hero", "champion"]:
                    sp = self.physics.simulate_spell(ca, cb)
                    if sp:
                        total_trade += sp["elixir_trade"]
                        comparisons += 1
        return round(total_trade / max(1, comparisons), 3)

    def process_dataset(self, battles: List[dict]) -> dict:
        total_matches = len(battles)
        accuracies = []
        all_blunders = []
        all_mistakes = []
        all_leaks = []
        
        execution_blunders = []
        outplays = []
        
        blunders_by_type = {}
        blunders_by_card = {}

        for b in battles:
            # 1. Micro Audit (Event-level Game Review)
            review = self.reviewer.analyze_match(b)
            acc = review["tactical_accuracy_pct"]
            accuracies.append(acc)

            for bl in review["blunders"]:
                all_blunders.append(bl)
                btype = bl.get("type", "UNKNOWN")
                blunders_by_type[btype] = blunders_by_type.get(btype, 0) + 1
                cname = bl.get("card_played", "Unknown")
                blunders_by_card[cname] = blunders_by_card.get(cname, 0) + 1

            for m in review["mistakes"]:
                all_mistakes.append(m)

            for lk in review["leaks"]:
                all_leaks.append(lk)

            # 2. Macro Audit (Theoretical Matchup vs Actual Outcome)
            deck_a = b.get("player_deck", [])
            deck_b = b.get("opponent_deck", [])
            result = b.get("result", "WIN")
            adv = self.evaluate_matchup_advantage(deck_a, deck_b)

            # Clear theoretical advantage (+0.25 per pair) but lost: Execution Blunder
            if adv >= 0.25 and result == "LOSS":
                execution_blunders.append({
                    "battle_id": b.get("battle_id", "N/A"),
                    "theoretical_advantage": adv,
                    "deck": deck_a, "opponent_deck": deck_b
                })
            # Severe theoretical disadvantage (-0.25) but won: Outplay
            elif adv <= -0.25 and result == "WIN":
                outplays.append({
                    "battle_id": b.get("battle_id", "N/A"),
                    "theoretical_advantage": adv,
                    "deck": deck_a, "opponent_deck": deck_b
                })

        avg_accuracy = round(sum(accuracies) / max(1, len(accuracies)), 2)
        avg_leaks_per_match = round(len(all_leaks) / max(1, total_matches), 2)
        total_leaked_elixir = round(sum(l.get("leaked_elixir", 0.0) for l in all_leaks), 1)

        return {
            "total_matches_analyzed": total_matches,
            "average_tactical_accuracy": avg_accuracy,
            "total_blunders_detected": len(all_blunders),
            "total_mistakes_detected": len(all_mistakes),
            "total_elixir_leaks": len(all_leaks),
            "total_elixir_wasted_in_leaks": total_leaked_elixir,
            "average_leaks_per_match": avg_leaks_per_match,
            "blunders_by_category": blunders_by_type,
            "top_blunder_cards": sorted(blunders_by_card.items(), key=lambda x: x[1], reverse=True)[:5],
            "execution_blunders_count": len(execution_blunders),
            "outplay_wins_count": len(outplays),
            "sample_execution_blunders": execution_blunders[:3],
            "sample_outplays": outplays[:3]
        }

def main():
    print("==================================================================")
    print("      BATCH TACTICAL AUDITOR: TOP LADDER TELEMETRY & BLUNDERS     ")
    print("==================================================================\n")

    # 1. Load canonical database
    print("[1/3] Loading canonical card engine...")
    db = build_or_load_canonical_db()
    analyzer = LadderBatchAnalyzer(db)

    # 2. Load or generate battles dataset
    base_dir = os.path.dirname(os.path.abspath(__file__))
    dataset_file = os.path.join(base_dir, "top_ladder_battles.json")
    if os.path.exists(dataset_file):
        print(f"[2/3] Loading live dataset from '{dataset_file}'...")
        with open(dataset_file, "r", encoding="utf-8") as f:
            battles = json.load(f)
        print(f"      -> {len(battles)} battles loaded.")
    else:
        print("[2/3] Local 'top_ladder_battles.json' not found.")
        print("      Generating representative sample of 50 competitive battles...")
        battles = generate_mock_ladder_battles(count=50)

    # 3. Process dataset in batch
    print("\n[3/3] Processing and auditing battles via physics engine...")
    report = analyzer.process_dataset(battles)

    # Print executive report
    print("\n" + "=" * 66)
    print("                 EXECUTIVE TACTICAL AUDIT REPORT                  ")
    print("=" * 66)
    print(f"Matches Analyzed                  : {report['total_matches_analyzed']}")
    print(f"Average Tactical Accuracy (Meta)  : {report['average_tactical_accuracy']}%")
    print(f"Total Blunders Detected           : {report['total_blunders_detected']}")
    print(f"Total Mistakes Detected           : {report['total_mistakes_detected']}")
    print(f"Elixir Leaks Detected             : {report['total_elixir_leaks']} ({report['total_elixir_wasted_in_leaks']} total drops wasted)")
    print(f"Average Leaks per Match           : {report['average_leaks_per_match']} leaks/match")
    print(f"Matches with 'Execution Blunder'  : {report['execution_blunders_count']} (Favored matchups lost)")
    print(f"Wins via 'Outplay'                : {report['outplay_wins_count']} (Unfavored matchups won)")

    print("\n--- BLUNDER BREAKDOWN BY CATEGORY ---")
    for btype, cnt in report["blunders_by_category"].items():
        print(f"   * {btype:<25}: {cnt} occurrences")

    if report["top_blunder_cards"]:
        print("\n--- TOP CARDS ASSOCIATED WITH BLUNDERS ---")
        for cname, cnt in report["top_blunder_cards"]:
            print(f"   * {cname:<20}: {cnt} recorded failures")

    # Export JSON report
    output_report_file = os.path.join(base_dir, "ladder_tactical_audit_report.json")
    with open(output_report_file, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"\n[OK] Technical report exported successfully to '{output_report_file}'.")

if __name__ == "__main__":
    main()
