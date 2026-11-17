from typing import Dict, List, Optional, Any


class SkillRadarEngine:
    """
    Motor de Evaluacion Multidimensional de Habilidad para Clash Royale.
    Descompone el desempeno de una partida en 5 dimensiones fundamentales de maestria competitiva:

    1. Gestion de Elixir (Elixir Management): Eficiencia frente a fugas pasivas en 10 de elixir y castigo de sobrecostes.
    2. Dominio de Ciclo (Cycle Mastery): Velocidad y retencion tactica de win conditions y evoluciones.
    3. Precision Espacial (Spatial Precision): Posicionamiento milimetrico de defensas y radio de atraccion.
    4. Valor de Hechizo (Spell Value): Rendimiento de intercambios de elixir por hechizos y proteccion de torres aliadas.
    5. Presion y Clutch (Clutch & Pressure): Precision de toma de decisiones en el ultimo minuto o con torres criticas.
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
            "label": "Ligas Challenger (4000-6999)"
        },
        "master": {  # 7000 - 8999
            "elixir_management": 84.0,
            "cycle_mastery": 82.0,
            "spatial_precision": 83.0,
            "spell_value": 82.0,
            "clutch_pressure": 80.0,
            "label": "Ligas Master / Gran Campeon (7000-8999)"
        },
        "ultimate_champion": {  # 9000+
            "elixir_management": 94.0,
            "cycle_mastery": 92.0,
            "spatial_precision": 93.0,
            "spell_value": 91.0,
            "clutch_pressure": 90.0,
            "label": "Campeon Definitivo CRL (9000+)"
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
        Calcula las puntuaciones [0 - 100] en las 5 dimensiones y las compara
        con el benchmark de la arena del jugador.
        """
        summary = analysis_dict.get("summary", {})
        blunders = analysis_dict.get("blunders", [])
        mistakes = analysis_dict.get("mistakes", [])
        inaccuracies = analysis_dict.get("inaccuracies", [])
        brilliant_moves = analysis_dict.get("brilliant_moves", [])
        great_moves = analysis_dict.get("great_moves", [])
        leaks = analysis_dict.get("leaks", [])
        eval_timeline = analysis_dict.get("eval_timeline", [])

        total_decisions = max(1, summary.get("total_decisiones", len(eval_timeline)))
        official_leaked = float(match_data.get("player_elixir_leaked", 0.0) or 0.0)

        # 1. Gestion de Elixir
        # Base 100 menos penalizacion por fugas pasivas oficiales y tiempo a tope
        elixir_penalty = (official_leaked * 5.0) + (len(leaks) * 4.0)
        # Bonificacion por castigo cuando rival tenia <= 2 gotas
        elixir_punish_count = sum(1 for m in brilliant_moves if "ventaja de elixir" in m.get("description", ""))
        elixir_score = max(20.0, min(100.0, 100.0 - elixir_penalty + (elixir_punish_count * 6.0)))

        # 2. Dominio de Ciclo
        # Evalua uso de win conditions fuera de ciclo del rival y rotacion rapida
        out_of_cycle_punishes = sum(1 for m in brilliant_moves if "fuera de ciclo" in m.get("description", ""))
        cycle_base = 75.0
        cycle_bonus = (out_of_cycle_punishes * 8.0) + (len(great_moves) * 3.0)
        cycle_deduction = (len(mistakes) * 3.5) + (len(inaccuracies) * 1.5)
        cycle_score = max(25.0, min(100.0, cycle_base + cycle_bonus - cycle_deduction))

        # 3. Precision Espacial
        # Evalua blunders de colocacion (> 5.5 casillas) y carril opuesto
        placement_blunders = sum(1 for b in blunders if b.get("type") in ["PLACEMENT_BLUNDER", "LANE_BLUNDER"])
        spatial_base = 92.0
        spatial_deduction = (placement_blunders * 22.0)
        spatial_score = max(20.0, min(100.0, spatial_base - spatial_deduction))

        # 4. Valor de Hechizo
        # Evalua blunders de regalar valor de hechizo al rival (< 2.5 de torre)
        spell_blunders = sum(1 for b in blunders if b.get("type") == "SPELL_VALUE_BLUNDER")
        spell_base = 90.0
        spell_deduction = (spell_blunders * 25.0)
        spell_score = max(20.0, min(100.0, spell_base - spell_deduction))

        # 5. Presion y Clutch
        # Evalua decisiones en fase critica (t >= 120s o torres con < 1000 HP)
        critical_decisions = [e for e in eval_timeline if e.get("t", e.get("time", 0.0)) >= 120.0]
        if critical_decisions:
            crit_blunders = sum(1 for e in critical_decisions if e.get("blunder"))
            crit_brilliants = sum(1 for e in critical_decisions if e.get("brilliant"))
            crit_acc_ratio = 1.0 - (crit_blunders / max(1, len(critical_decisions)))
            clutch_score = max(25.0, min(100.0, (crit_acc_ratio * 80.0) + (crit_brilliants * 10.0)))
        else:
            clutch_score = analysis_dict.get("tactical_accuracy_pct", 75.0)

        # Empaquetar scores del jugador
        player_scores = {
            "elixir_management": round(elixir_score, 1),
            "cycle_mastery": round(cycle_score, 1),
            "spatial_precision": round(spatial_score, 1),
            "spell_value": round(spell_score, 1),
            "clutch_pressure": round(clutch_score, 1)
        }

        # Calcular media global del radar
        overall_mastery = round(sum(player_scores.values()) / 5.0, 1)

        # Obtener benchmark de trofeos
        benchmark = cls.get_benchmark(player_trophies)

        # Identificar fortaleza principal y punto critico de mejora
        labels_map = {
            "elixir_management": "Gestion de Elixir",
            "cycle_mastery": "Dominio de Ciclo",
            "spatial_precision": "Precision Espacial",
            "spell_value": "Valor de Hechizo",
            "clutch_pressure": "Presion y Clutch"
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
