from typing import Dict, List, Optional, Any


class SkillRadarEngine:
    """
    Multidimensional Skill Evaluation Engine for Clash Royale.
    Decomposes match performance across 5 core competitive mastery dimensions:

    1. Elixir Management: Efficiency against passive leaks at 10 elixir and punishing opponent over-commitments.
    2. Cycle Mastery: Rotation speed and tactical retention of win conditions and evolutions.
    3. Spatial Precision: Millimetric defensive building placement and attraction radius.
    4. Spell Value: Spell trade efficiency and protecting allied towers from free spell value.
    5. Clutch & Pressure: Decision accuracy in overtime or when defending critical-HP towers.
    """

    BENCHMARKS_BY_TROPHIES = {
        "rookie": {  # < 4000
            "elixir_management": 58.0,
            "cycle_mastery": 52.0,
            "spatial_precision": 54.0,
            "spell_value": 55.0,
            "clutch_pressure": 50.0,
            "label": "Arena 1-13 (< 4000)"
        },
        "challenger": {  # 4000 - 6999
            "elixir_management": 72.0,
            "cycle_mastery": 68.0,
            "spatial_precision": 70.0,
            "spell_value": 71.0,
            "clutch_pressure": 66.0,
            "label": "Challenger Leagues (4000-6999)"
        },
        "master": {  # 7000 - 8999
            "elixir_management": 84.0,
            "cycle_mastery": 82.0,
            "spatial_precision": 83.0,
            "spell_value": 82.0,
            "clutch_pressure": 80.0,
            "label": "Master / Grand Champion Leagues (7000-8999)"
        },
        "ultimate_champion": {  # 9000+
            "elixir_management": 94.0,
            "cycle_mastery": 92.0,
            "spatial_precision": 93.0,
            "spell_value": 91.0,
            "clutch_pressure": 90.0,
            "label": "CRL Ultimate Champion (9000+)"
        }
    }

    @classmethod
    def get_benchmark(cls, trophies: int) -> dict:
        if trophies < 4000:
            return cls.BENCHMARKS_BY_TROPHIES["rookie"]
        elif trophies < 7000:
            return cls.BENCHMARKS_BY_TROPHIES["challenger"]
        elif trophies < 9000:
            return cls.BENCHMARKS_BY_TROPHIES["master"]
        return cls.BENCHMARKS_BY_TROPHIES["ultimate_champion"]

    @classmethod
    def evaluate_match_skills(
        cls,
        analysis_dict: dict,
        match_data: dict,
        player_trophies: int = 6000
    ) -> dict:
        """
        Computes scores [0 - 100] across the 5 dimensions and compares them
        against the player's competitive arena benchmark.
        """
        summary = analysis_dict.get("summary", {})
        blunders = analysis_dict.get("blunders", [])
        mistakes = analysis_dict.get("mistakes", [])
        inaccuracies = analysis_dict.get("inaccuracies", [])
        brilliant_moves = analysis_dict.get("brilliant_moves", [])
        great_moves = analysis_dict.get("great_moves", [])
        leaks = analysis_dict.get("leaks", [])
        eval_timeline = analysis_dict.get("eval_timeline", [])

        total_decisions = max(1, summary.get("total_decisiones", summary.get("total_decisions", len(eval_timeline))))
        official_leaked = float(match_data.get("player_elixir_leaked", 0.0) or 0.0)

        # 1. Elixir Management
        # Base 100 minus penalty for official passive leaks and capped-elixir duration
        elixir_penalty = (official_leaked * 5.0) + (len(leaks) * 4.0)
        # Bonus for punishing opponent when opponent held <= 2 drops
        elixir_punish_count = sum(
            1 for m in brilliant_moves
            if ("elixir advantage" in m.get("description", "").lower() or "ventaja de elixir" in m.get("description", "").lower())
        )
        elixir_score = max(20.0, min(100.0, 100.0 - elixir_penalty + (elixir_punish_count * 6.0)))

        # 2. Cycle Mastery
        # Evaluates out-of-cycle win-condition punishes and rapid deck rotation
        out_of_cycle_punishes = sum(
            1 for m in brilliant_moves
            if ("out of cycle" in m.get("description", "").lower() or "fuera de ciclo" in m.get("description", "").lower())
        )
        cycle_base = 75.0
        cycle_bonus = (out_of_cycle_punishes * 8.0) + (len(great_moves) * 3.0)
        cycle_deduction = (len(mistakes) * 3.5) + (len(inaccuracies) * 1.5)
        cycle_score = max(25.0, min(100.0, cycle_base + cycle_bonus - cycle_deduction))

        # 3. Spatial Precision
        # Evaluates placement blunders (> 5.5 tiles) and opposite-lane neglect
        placement_blunders = sum(1 for b in blunders if b.get("type") in ["PLACEMENT_BLUNDER", "LANE_BLUNDER"])
        spatial_base = 92.0
        spatial_deduction = (placement_blunders * 22.0)
        spatial_score = max(20.0, min(100.0, spatial_base - spatial_deduction))

        # 4. Spell Value
        # Evaluates blunders gifting opponent free spell value (< 2.5 tiles from tower)
        spell_blunders = sum(1 for b in blunders if b.get("type") == "SPELL_VALUE_BLUNDER")
        spell_base = 90.0
        spell_deduction = (spell_blunders * 25.0)
        spell_score = max(20.0, min(100.0, spell_base - spell_deduction))

        # 5. Clutch & Pressure
        # Evaluates decisions in critical late-game phases (t >= 120s or towers < 1000 HP)
        critical_decisions = [e for e in eval_timeline if e.get("t", e.get("time", 0.0)) >= 120.0]
        if critical_decisions:
            crit_blunders = sum(1 for e in critical_decisions if e.get("blunder"))
            crit_brilliants = sum(1 for e in critical_decisions if e.get("brilliant"))
            crit_acc_ratio = 1.0 - (crit_blunders / max(1, len(critical_decisions)))
            clutch_score = max(25.0, min(100.0, (crit_acc_ratio * 80.0) + (crit_brilliants * 10.0)))
        else:
            clutch_score = analysis_dict.get("tactical_accuracy_pct", 75.0)

        # Package player scores
        player_scores = {
            "elixir_management": round(elixir_score, 1),
            "cycle_mastery": round(cycle_score, 1),
            "spatial_precision": round(spatial_score, 1),
            "spell_value": round(spell_score, 1),
            "clutch_pressure": round(clutch_score, 1)
        }

        # Compute overall radar mean
        overall_mastery = round(sum(player_scores.values()) / 5.0, 1)

        # Retrieve trophy benchmark
        benchmark = cls.get_benchmark(player_trophies)

        # Identify primary strength and top priority improvement pillar
        labels_map = {
            "elixir_management": "Elixir Management",
            "cycle_mastery": "Cycle Mastery",
            "spatial_precision": "Spatial Precision",
            "spell_value": "Spell Value",
            "clutch_pressure": "Clutch & Pressure"
        }

        diffs = {k: player_scores[k] - benchmark[k] for k in player_scores}
        strongest_key = max(diffs, key=diffs.get)
        weakest_key = min(diffs, key=diffs.get)

        return {
            "player_scores": player_scores,
            "overall_mastery": overall_mastery,
            "benchmark_scores": {k: benchmark[k] for k in player_scores},
            "benchmark_label": benchmark["label"],
            "strongest_pillar": {
                "key": strongest_key,
                "label": labels_map[strongest_key],
                "score": player_scores[strongest_key],
                "diff_vs_benchmark": round(diffs[strongest_key], 1)
            },
            "weakest_pillar": {
                "key": weakest_key,
                "label": labels_map[weakest_key],
                "score": player_scores[weakest_key],
                "diff_vs_benchmark": round(diffs[weakest_key], 1)
            }
        }
