import unittest
import sys
import os

# Configurar path base
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from clash_core import WinProbabilityEngine, SkillRadarEngine


class TestCRLAnalytics(unittest.TestCase):
    def setUp(self):
        self.sample_match_data = {
            "duration_seconds": 180.0,
            "player_crowns": 1,
            "opponent_crowns": 0,
            "player_elixir_leaked": 0.8,
            "events": [
                {"time": 15.0, "player": "user", "card": "Hog Rider", "cost": 4, "target_attacker": None},
                {"time": 45.0, "player": "opponent", "card": "Mini P.E.K.K.A.", "cost": 4},
                {"time": 130.0, "player": "user", "card": "Fireball", "cost": 4, "tower_damage": {"target": "opp_left", "amount": 650.0}},
                {"time": 175.0, "player": "opponent", "card": "Goblin Barrel", "cost": 3}
            ]
        }
        self.sample_analysis_dict = {
            "tactical_accuracy_pct": 86.4,
            "summary": {
                "total_decisiones": 14,
                "brilliant_moves": 2,
                "great_moves": 3,
                "best_moves": 6,
                "inaccuracies": 1,
                "mistakes": 1,
                "blunders": 1,
                "elixir_leaks": 1
            },
            "blunders": [
                {"time": 85.0, "type": "TRADE_BLUNDER", "card_played": "Knight", "lost_value": 2.6}
            ],
            "mistakes": [
                {"time": 40.0, "type": "MISTAKE", "card_played": "Archers", "lost_value": 1.6}
            ],
            "inaccuracies": [
                {"time": 110.0, "type": "INACCURACY", "card_played": "The Log", "lost_value": 0.9}
            ],
            "brilliant_moves": [
                {"time": 15.0, "card": "Hog Rider", "description": "Castigo fuera de ciclo del rival"},
                {"time": 140.0, "card": "Musketeer", "description": "Castigo por ventaja de elixir"}
            ],
            "great_moves": [
                {"time": 60.0, "card": "Cannon", "description": "Gran jugada defensiva"}
            ],
            "leaks": [
                {"time": 25.0, "seconds_at_cap": 2.2, "leaked_elixir": 0.8}
            ],
            "eval_timeline": [
                {"time": 15.0, "t": 15.0, "brilliant": True, "blunder": False, "delta_v": 2.0},
                {"time": 85.0, "t": 85.0, "brilliant": False, "blunder": True, "delta_v": -2.5},
                {"time": 130.0, "t": 130.0, "brilliant": False, "blunder": False, "delta_v": 1.0},
                {"time": 175.0, "t": 175.0, "brilliant": False, "blunder": False, "delta_v": 0.5}
            ]
        }

    def test_win_probability_bounds_and_symmetry(self):
        # Al inicio con HP igual y elixir igual, probabilidad cercana al 50%
        p_neutral = WinProbabilityEngine.calculate_win_probability(
            user_hp_total=10112.0,
            opp_hp_total=10112.0,
            user_elixir=5.0,
            opp_elixir=5.0,
            t=0.0,
            duration=180.0
        )
        self.assertAlmostEqual(p_neutral, 0.5, delta=0.05)

        # Condicion terminal de victoria (3 coronas a favor)
        p_win = WinProbabilityEngine.calculate_win_probability(
            user_hp_total=5000.0,
            opp_hp_total=0.0,
            user_elixir=5.0,
            opp_elixir=5.0,
            t=100.0,
            user_crowns=3,
            opp_crowns=0
        )
        self.assertEqual(p_win, 0.999)

        # Condicion terminal de derrota (3 coronas en contra)
        p_loss = WinProbabilityEngine.calculate_win_probability(
            user_hp_total=0.0,
            opp_hp_total=8000.0,
            user_elixir=2.0,
            opp_elixir=8.0,
            t=100.0,
            user_crowns=0,
            opp_crowns=3
        )
        self.assertEqual(p_loss, 0.001)

    def test_time_urgency_amplification(self):
        # Mismo diferencial de 1500 HP a los 10 segundos vs a los 175 segundos
        # A los 175 segundos la ventaja debe ser sustancialmente mas decisiva
        p_early = WinProbabilityEngine.calculate_win_probability(
            user_hp_total=9000.0,
            opp_hp_total=7500.0,
            user_elixir=5.0,
            opp_elixir=5.0,
            t=10.0,
            duration=180.0
        )
        p_late = WinProbabilityEngine.calculate_win_probability(
            user_hp_total=9000.0,
            opp_hp_total=7500.0,
            user_elixir=5.0,
            opp_elixir=5.0,
            t=175.0,
            duration=180.0
        )
        self.assertGreater(p_late, p_early)
        self.assertGreater(p_late, 0.70)

    def test_wpa_timeline_generation(self):
        wpa_tl = WinProbabilityEngine.generate_match_wpa_timeline(
            self.sample_match_data,
            self.sample_analysis_dict["eval_timeline"]
        )
        self.assertGreater(len(wpa_tl), 100)
        # Validar rangos porcentuales [0.5% a 99.5%]
        for point in wpa_tl:
            self.assertGreaterEqual(point["win_probability_pct"], 0.0)
            self.assertLessEqual(point["win_probability_pct"], 100.0)
            self.assertAlmostEqual(point["win_probability_pct"] + point["opp_win_probability_pct"], 100.0, delta=0.2)

        summary = WinProbabilityEngine.compute_wpa_summary(wpa_tl)
        self.assertIn("avg_win_probability_pct", summary)
        self.assertIn("control_dominance_pct", summary)
        self.assertIn("game_changers_count", summary)

    def test_skill_radar_evaluation(self):
        radar = SkillRadarEngine.evaluate_match_skills(
            self.sample_analysis_dict,
            self.sample_match_data,
            player_trophies=6500
        )
        scores = radar["player_scores"]
        self.assertIn("elixir_management", scores)
        self.assertIn("cycle_mastery", scores)
        self.assertIn("spatial_precision", scores)
        self.assertIn("spell_value", scores)
        self.assertIn("clutch_pressure", scores)

        # Todas las puntuaciones deben estar acotadas entre 0 y 100
        for dim, val in scores.items():
            self.assertGreaterEqual(val, 0.0)
            self.assertLessEqual(val, 100.0)

        # Validar benchmark asignado
        self.assertEqual(radar["benchmark_label"], "Ligas Challenger (4000-6999)")
        self.assertIn("strongest_pillar", radar)
        self.assertIn("weakest_pillar", radar)


if __name__ == "__main__":
    unittest.main()
