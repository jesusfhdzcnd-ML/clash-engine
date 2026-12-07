import unittest
import sys
import os
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from clash_api.main import app

class TestClashAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_health_check(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "online")

    def test_list_cards(self):
        resp = self.client.get("/api/v1/cards/")
        self.assertEqual(resp.status_code, 200)
        cards = resp.json()
        self.assertGreater(len(cards), 20)
        card_names = [c["name"] for c in cards]
        self.assertIn("Knight", card_names)
        self.assertIn("Musketeer", card_names)

    def test_get_card_detail_and_breakpoints(self):
        resp = self.client.get("/api/v1/cards/Musketeer")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["name"], "Musketeer")
        self.assertEqual(data["hp"], 721, "Mosquetera N11 debe tener 721 HP")
        self.assertIn("spell_interactions", data)
        self.assertIn("Fireball", data["spell_interactions"])
        self.assertIn("1 TIRO DE TORRE", data["spell_interactions"]["Fireball"])

    def test_balance_watchlist(self):
        resp = self.client.get("/api/v1/balance/watchlist")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("watchlist", data)
        self.assertGreater(len(data["watchlist"]), 0)
        self.assertIn("automated_patch_proposals", data)

    def test_simulate_patch_endpoint(self):
        payload = {
            "modifications": {
                "Knight": {"damage_per_hit": 8.0},
                "Musketeer": {"hp": -5.0}
            },
            "with_tower": True
        }
        resp = self.client.post("/api/v1/balance/simulate-patch", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("cards_impacted", data)
        self.assertIn("Knight", data["cards_impacted"])
        self.assertTrue(data["cards_impacted"]['Knight']["is_directly_patched"])
        self.assertGreater(data["cards_impacted"]["Knight"]["weighted_elixir_shift"], 0.0)

    def test_analyze_match_endpoint(self):
        payload = {
            "player_name": "Chuy",
            "opponent_name": "Rival",
            "player_deck": ["Wizard", "The Log", "Knight", "Cannon"],
            "opponent_deck": ["Goblin Barrel", "Hog Rider"],
            "events": [
                {
                    "time": 25.0, "player": "user", "card": "Wizard",
                    "hand": ["Wizard", "The Log", "Knight", "Cannon"],
                    "target_attacker": "Goblin Barrel"
                },
                {
                    "time": 75.0, "player": "user", "card": "Cannon",
                    "tile": [12.0, 10.0], "enemy_lane_x": 3.5,
                    "hand": ["Cannon", "Knight", "The Log", "Wizard"],
                    "target_attacker": "Hog Rider"
                },
                {
                    "time": 110.0, "player": "user", "card": "Knight",
                    "seconds_at_cap": 2.5
                }
            ]
        }
        resp = self.client.post("/api/v1/review/analyze", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("tactical_accuracy_pct", data)
        self.assertIn("summary", data)
        self.assertGreater(len(data["blunders"]), 0)
        self.assertGreater(len(data["leaks"]), 0)

    def test_nash_equilibrium_endpoint(self):
        resp = self.client.post("/api/v1/balance/nash-equilibrium", json={
            "target_card": "Giant",
            "stat_to_tune": "hp",
            "pct_adjustment": -4.0,
            "days": 14
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["target_card"], "Giant")
        self.assertEqual(data["days_projected"], 14)
        self.assertEqual(len(data["archetype_shifts"]), 8)

    def test_anticheat_audit_and_single_match_endpoints(self):
        from clash_core.anti_cheat import AICheatIntegrityDetector
        bot_case = AICheatIntegrityDetector.BENCHMARK_SUSPECT_PROFILES["RL_BOT_AGENT_V4"]

        resp_full = self.client.post("/api/v1/anticheat/audit", json={
            "profile": bot_case["profile"],
            "battles": bot_case["battles"],
            "audit_target": "user"
        })
        self.assertEqual(resp_full.status_code, 200)
        self.assertGreaterEqual(resp_full.json()["bot_probability_pct"], 65.0)

        resp_single = self.client.post("/api/v1/anticheat/single-match", json={
            "battle": bot_case["battles"][0],
            "audit_target": "both",
            "player_name": "AlphaRoyale_Bot_094"
        })
        self.assertEqual(resp_single.status_code, 200)
        s_data = resp_single.json()
        self.assertEqual(s_data["audit_mode"], "SINGLE_MATCH_BOTH")
        self.assertIn("event_forensic_log", s_data)

    def test_snipe_recommend_endpoint(self):
        resp = self.client.post("/api/v1/snipe/recommend", json={
            "target_profile": {
                "name": "Target_Ryley",
                "tag": "#Y098V",
                "trophies": 10000,
                "towerTroop": "Princess Tower",
                "currentDeck": ["Goblin Barrel", "Princess", "Knight", "Goblin Gang", "Inferno Tower", "Rocket", "The Log", "Ice Spirit"]
            },
            "target_battles": [],
            "user_current_deck": ["Hog Rider", "Musketeer", "Knight", "Cannon", "Fireball", "The Log", "Skeletons", "Ice Spirit"]
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["crl_duel_lineup"]["is_strictly_disjoint"])
        self.assertEqual(data["crl_duel_lineup"]["unique_card_count"], 24)
        self.assertIsNotNone(data["target_ban_recommendations"]["primary_keystone_ban"])

    def test_wpa_radar_analytics_endpoint(self):
        resp = self.client.post("/api/v1/analytics/wpa-radar", json={
            "match_data": {
                "player_crowns": 1,
                "opponent_crowns": 0,
                "duration_seconds": 180.0,
                "player_elixir_leaked": 0.5,
                "player_deck": ["Hog Rider", "Musketeer", "Knight", "Cannon", "Fireball", "The Log", "Skeletons", "Ice Spirit"],
                "events": [
                    {"t": 15.0, "player": "user", "card": "Hog Rider", "hand": ["Hog Rider", "Knight", "The Log", "Cannon"], "tile": [3.5, 14.0]},
                    {"t": 45.0, "player": "opponent", "card": "Goblin Barrel", "tile": [3.5, 5.0]},
                    {"t": 46.2, "player": "user", "card": "The Log", "hand": ["The Log", "Knight", "Cannon", "Skeletons"], "target_attacker": "Goblin Barrel", "tile": [3.5, 4.0]}
                ]
            },
            "player_trophies": 9500
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("wpa_summary", data)
        self.assertIn("skill_radar", data)
        self.assertIn("card2vec_archetype", data)


if __name__ == "__main__":
    unittest.main()
