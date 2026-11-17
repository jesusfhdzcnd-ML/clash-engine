import unittest
import sys
import os
import numpy as np

# Configurar path base
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from clash_core import Card2VecEngine


class TestCard2VecEngine(unittest.TestCase):
    def setUp(self):
        self.hog_26_deck = [
            "Hog Rider", "Cannon", "Musketeer", "Skeletons",
            "Ice Spirit", "The Log", "Fireball", "Knight"
        ]
        self.golem_beatdown_deck = [
            "Golem", "Baby Dragon", "Mega Minion", "Tornado",
            "Lightning", "Dark Prince", "Lumberjack", "Night Witch"
        ]
        self.classic_log_bait_deck = [
            "Goblin Barrel", "Princess", "Knight", "Goblin Gang",
            "The Log", "Rocket", "Ice Spirit", "Inferno Tower"
        ]
        self.unbalanced_all_spells = [
            "The Log", "Zap", "Arrows", "Fireball",
            "Poison", "Rocket", "Lightning", "Tornado"
        ]

    def test_vector_normalization_and_dimensions(self):
        v_hog = Card2VecEngine.get_card_vector("Hog Rider")
        self.assertEqual(len(v_hog), Card2VecEngine.DIMENSIONS)
        self.assertAlmostEqual(float(np.linalg.norm(v_hog)), 1.0, places=4)

        v_log = Card2VecEngine.get_card_vector("The Log")
        self.assertEqual(len(v_log), Card2VecEngine.DIMENSIONS)
        self.assertAlmostEqual(float(np.linalg.norm(v_log)), 1.0, places=4)

        # Carta desconocida o con prefijo Hero
        v_hero = Card2VecEngine.get_card_vector("Hero Bowler")
        self.assertEqual(len(v_hero), Card2VecEngine.DIMENSIONS)
        self.assertAlmostEqual(float(np.linalg.norm(v_hero)), 1.0, places=4)

    def test_semantic_cosine_similarity(self):
        # 1. The Log vs Barbarian Barrel debe ser alta
        sim_log_barb = Card2VecEngine.cosine_similarity("The Log", "Barbarian Barrel")
        # 2. Cannon vs Tesla (ambas estructuras defensivas antitanque)
        sim_cannon_tesla = Card2VecEngine.cosine_similarity("Cannon", "Tesla")
        # 3. Golem vs Skeletons (conceptualmente opuestos)
        sim_golem_skellies = Card2VecEngine.cosine_similarity("Golem", "Skeletons")

        self.assertGreater(sim_log_barb, 0.70)
        self.assertGreater(sim_cannon_tesla, 0.75)
        self.assertLess(sim_golem_skellies, 0.35)

    def test_find_substitutes(self):
        subs = Card2VecEngine.find_substitutes("The Log", top_k=3)
        self.assertEqual(len(subs), 3)
        sub_names = [s["card"] for s in subs]
        # Reemplazos logicos para The Log deben incluir hechizos ligeros o de reseteo
        self.assertTrue(any(c in sub_names for c in ["Barbarian Barrel", "Giant Snowball", "Zap", "Arrows"]))
        for s in subs:
            self.assertGreaterEqual(s["similarity_pct"], 50.0)

    def test_archetype_classification(self):
        # 2.6 Hog Cycle -> Fast Cycle
        res_cycle = Card2VecEngine.classify_deck_archetype(self.hog_26_deck)
        self.assertIn("Cycle", res_cycle["primary_archetype"])
        self.assertGreater(res_cycle["confidence_pct"], 25.0)

        # Golem Beatdown -> Beatdown
        res_beatdown = Card2VecEngine.classify_deck_archetype(self.golem_beatdown_deck)
        self.assertIn("Beatdown", res_beatdown["primary_archetype"])
        self.assertGreater(res_beatdown["confidence_pct"], 25.0)

        # Classic Log Bait -> Log Bait
        res_bait = Card2VecEngine.classify_deck_archetype(self.classic_log_bait_deck)
        self.assertIn("Bait", res_bait["primary_archetype"])
        self.assertGreater(res_bait["confidence_pct"], 25.0)

    def test_deck_synergy_evaluation(self):
        # Mazo 2.6 esta balanceado y cubre los roles fundamentales
        syn_26 = Card2VecEngine.evaluate_deck_synergy(self.hog_26_deck)
        self.assertGreater(syn_26["synergy_score"], 70.0)
        self.assertTrue(syn_26["is_balanced"])

        # Mazo de 8 hechizos debe reportar carencias criticas
        syn_spells = Card2VecEngine.evaluate_deck_synergy(self.unbalanced_all_spells)
        self.assertLess(syn_spells["synergy_score"], 60.0)
        missing_role_names = [m["role"] for m in syn_spells["missing_roles"]]
        self.assertIn("Condición de Victoria", missing_role_names)
        self.assertIn("Enjambre / Distracción", missing_role_names)

    def test_deck_2d_projection(self):
        x_26, y_26 = Card2VecEngine.project_deck_2d(self.hog_26_deck)
        x_golem, y_golem = Card2VecEngine.project_deck_2d(self.golem_beatdown_deck)

        # 2.6 es rapido (x negativo), Golem es pesado (x positivo)
        self.assertLess(x_26, 0.0)
        self.assertGreater(x_golem, 0.0)

        # Coordenadas acotadas en [-1.0, 1.0]
        for val in [x_26, y_26, x_golem, y_golem]:
            self.assertGreaterEqual(val, -1.0)
            self.assertLessEqual(val, 1.0)


if __name__ == "__main__":
    unittest.main()
