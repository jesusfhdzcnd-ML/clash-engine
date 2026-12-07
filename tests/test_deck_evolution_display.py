import unittest
import sys
import os

# Configure path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import analyze_player_deck_and_evolutions, CARD_ICONS_AND_COSTS, EVO_CYCLES_MAP

class TestDeckEvolutionDisplay(unittest.TestCase):
    def setUp(self):
        # Deck with multiple evolvable cards (Knight, Archers, Firecracker, Tesla, Skeletons)
        self.sample_deck = [
            "Knight", "Archers", "Firecracker", "The Log",
            "Fireball", "Hog Rider", "Tesla", "Skeletons"
        ]
        self.champion_deck = [
            "Archer Queen", "Golden Knight", "Mighty Miner", "Monk",
            "Little Prince", "Skeleton King", "Goblinstein", "Boss Bandit"
        ]
        # Real user deck with Hero Bowler and 2 Evolutions (Snowball, Musketeer)
        self.live_user_cards = [
            {"name": "Giant Snowball", "evolutionLevel": 1, "rarity": "common"},
            {"name": "Bowler", "evolutionLevel": 2, "iconUrls": {"heroMedium": "http://example.com/hero.png"}, "rarity": "epic"},
            {"name": "Musketeer", "evolutionLevel": 1, "rarity": "rare"},
            {"name": "Night Witch", "rarity": "legendary"},
            {"name": "Arrows", "rarity": "common"},
            {"name": "Giant", "rarity": "rare"},
            {"name": "Graveyard", "rarity": "legendary"},
            {"name": "Guards", "rarity": "epic"}
        ]
        # Opponent deck with 6 evolvable cards but only 2 equipped (Bats, Skeleton Barrel)
        self.live_opp_cards = [
            {"name": "Bats", "evolutionLevel": 1, "rarity": "common"},
            {"name": "Bandit", "rarity": "legendary"},
            {"name": "Skeleton Barrel", "evolutionLevel": 1, "rarity": "common"},
            {"name": "Princess", "maxEvolutionLevel": 1, "rarity": "legendary"},
            {"name": "Mega Knight", "maxEvolutionLevel": 1, "rarity": "legendary"},
            {"name": "Wall Breakers", "maxEvolutionLevel": 1, "rarity": "epic"},
            {"name": "Goblin Gang", "rarity": "common"},
            {"name": "Dart Goblin", "maxEvolutionLevel": 1, "rarity": "rare"}
        ]

    def test_deck_completeness_and_avg_elixir(self):
        events = []
        stats = analyze_player_deck_and_evolutions(self.sample_deck, events, curr_t=0.0, is_user=True)
        self.assertEqual(len(stats["deck"]), 8)
        self.assertGreater(stats["avg_elixir"], 0.0)
        self.assertIsNone(stats["hero"])
        # Must not exceed the 2 official evolutions
        self.assertEqual(len(stats["evolutions"]), 2)

    def test_champion_detection(self):
        events = []
        stats = analyze_player_deck_and_evolutions(self.champion_deck, events, curr_t=0.0, is_user=True)
        self.assertIsNotNone(stats["hero"])
        self.assertEqual(stats["hero"]["name"], "Archer Queen")
        self.assertEqual(stats["hero"]["card_type"], "Champion")
        self.assertEqual(stats["hero"]["cost"], 5)
        self.assertEqual(stats["hero"]["ability_cost"], 1)

    def test_card_hero_bowler_detection(self):
        events = []
        stats = analyze_player_deck_and_evolutions(self.live_user_cards, events, curr_t=0.0, is_user=True)
        self.assertIsNotNone(stats["hero"])
        self.assertEqual(stats["hero"]["name"], "Hero Bowler")
        self.assertEqual(stats["hero"]["card_name"], "Bowler")
        self.assertEqual(stats["hero"]["card_type"], "Hero")
        self.assertEqual(stats["hero"]["cost"], 5)
        self.assertEqual(stats["hero"]["ability_name"], "Seismic Throw")
        self.assertEqual(stats["hero"]["ability_cost"], 2)

    def test_active_evolutions_strictly_max_2_slots(self):
        events = []
        # Opponent has 6 evolvable cards but only 2 with evolutionLevel == 1
        opp_stats = analyze_player_deck_and_evolutions(self.live_opp_cards, events, curr_t=0.0, is_user=False)
        self.assertEqual(len(opp_stats["evolutions"]), 2)
        evo_names = [e["card"] for e in opp_stats["evolutions"]]
        self.assertEqual(set(evo_names), {"Bats", "Skeleton Barrel"})
        self.assertNotIn("Princess", evo_names)
        self.assertNotIn("Mega Knight", evo_names)
        self.assertNotIn("Wall Breakers", evo_names)
        self.assertNotIn("Dart Goblin", evo_names)

        # For the user deck (Giant Snowball and Musketeer are evos, Bowler is Hero)
        user_stats = analyze_player_deck_and_evolutions(self.live_user_cards, events, curr_t=0.0, is_user=True)
        self.assertEqual(len(user_stats["evolutions"]), 2)
        user_evo_names = [e["card"] for e in user_stats["evolutions"]]
        self.assertEqual(set(user_evo_names), {"Giant Snowball", "Musketeer"})
        self.assertNotIn("Bowler", user_evo_names)

    def test_evolution_rotation_progression(self):
        # Knight and Archers are the first 2 evos in sample_deck
        events = [
            {"time": 10.0, "card": "Knight", "cost": 3, "is_user": True},
            {"time": 25.0, "card": "Knight", "cost": 3, "is_user": True},
            {"time": 40.0, "card": "Archers", "cost": 3, "is_user": True},
            {"time": 55.0, "card": "Archers", "cost": 3, "is_user": True},
        ]
        
        # At t = 5.0 (no deployments)
        st_t5 = analyze_player_deck_and_evolutions(self.sample_deck, events, curr_t=5.0, is_user=True)
        knight_t5 = next(e for e in st_t5["evolutions"] if e["card"] == "Knight")
        self.assertEqual(knight_t5["plays_so_far"], 0)
        self.assertFalse(knight_t5["is_ready"])

        # At t = 15.0 (Knight played once -> EVO READY)
        st_t15 = analyze_player_deck_and_evolutions(self.sample_deck, events, curr_t=15.0, is_user=True)
        knight_t15 = next(e for e in st_t15["evolutions"] if e["card"] == "Knight")
        self.assertEqual(knight_t15["plays_so_far"], 1)
        self.assertTrue(knight_t15["is_ready"])

        # At t = 30.0 (Knight played twice -> cycle resets)
        st_t30 = analyze_player_deck_and_evolutions(self.sample_deck, events, curr_t=30.0, is_user=True)
        knight_t30 = next(e for e in st_t30["evolutions"] if e["card"] == "Knight")
        self.assertEqual(knight_t30["plays_so_far"], 2)
        self.assertFalse(knight_t30["is_ready"])

        # Archers at t = 45.0 (once -> Cycle 1/2)
        st_t45 = analyze_player_deck_and_evolutions(self.sample_deck, events, curr_t=45.0, is_user=True)
        archers_t45 = next(e for e in st_t45["evolutions"] if e["card"] == "Archers")
        self.assertEqual(archers_t45["plays_so_far"], 1)
        self.assertFalse(archers_t45["is_ready"])
        self.assertEqual(archers_t45["current_cycle"], 1)

        # Archers at t = 60.0 (twice -> EVO READY)
        st_t60 = analyze_player_deck_and_evolutions(self.sample_deck, events, curr_t=60.0, is_user=True)
        archers_t60 = next(e for e in st_t60["evolutions"] if e["card"] == "Archers")
        self.assertEqual(archers_t60["plays_so_far"], 2)
        self.assertTrue(archers_t60["is_ready"])

    def test_triple_slot_concurrent_hero_champion_evolution(self):
        """Verifies that a deck with an Evolution (Musketeer), Hero (Dark Prince) and Champion (Monk) recognizes all 3 slots simultaneously."""
        rival_cards = [
            {"name": "Musketeer", "evolutionLevel": 1, "rarity": "rare"},
            {"name": "Dark Prince", "evolutionLevel": 2, "iconUrls": {"heroMedium": "http://example.com/hero.png"}, "rarity": "epic"},
            {"name": "Monk", "rarity": "champion"},
            {"name": "Barbarian Barrel", "rarity": "epic"},
            {"name": "Zap", "rarity": "common"},
            {"name": "Executioner", "rarity": "epic"},
            {"name": "Ronin", "rarity": "legendary"},
            {"name": "Rocket", "rarity": "rare"}
        ]
        stats = analyze_player_deck_and_evolutions(rival_cards, events=[], curr_t=0.0, is_user=False)
        
        # 1. Evolution slot
        self.assertEqual(len(stats["evolutions"]), 1)
        self.assertEqual(stats["evolutions"][0]["card"], "Musketeer")
        
        # 2. Hero slot and Champion slot (both active)
        self.assertEqual(len(stats["heroes_and_champions"]), 2)
        self.assertIn("Dark Prince", stats["hero_card_names"])
        self.assertIn("Monk", stats["hero_card_names"])
        
        # Verify individual types
        dp_info = stats["hero_cards_map"]["Dark Prince"]
        monk_info = stats["hero_cards_map"]["Monk"]
        
        self.assertEqual(dp_info["card_type"], "Hero")
        self.assertEqual(monk_info["card_type"], "Champion")
        self.assertEqual(monk_info["name"], "Monk")
        self.assertEqual(monk_info["cost"], 5)
        self.assertEqual(monk_info["ability_cost"], 1)

    def test_first_three_slots_strict_isolation_qls_and_rg4l(self):
        """Verifies that only the first 3 slots recognize evos/heroes/champs (Giant is not a hero, E-Barbs is an evo)."""
        # QLS CHUY deck
        qls_cards = [
            {"name": "Giant Snowball", "evolutionLevel": 1, "rarity": "common"},
            {"name": "Bowler", "evolutionLevel": 2, "iconUrls": {"heroMedium": "url"}, "rarity": "epic"},
            {"name": "Musketeer", "evolutionLevel": 1, "rarity": "rare"},
            {"name": "Night Witch", "rarity": "legendary"},
            {"name": "Arrows", "rarity": "common"},
            {"name": "Giant", "rarity": "rare"},
            {"name": "Graveyard", "rarity": "legendary"},
            {"name": "Guards", "rarity": "epic"}
        ]
        s_qls = analyze_player_deck_and_evolutions(qls_cards, [], curr_t=0.0, is_user=True)
        self.assertEqual(set(e["card"] for e in s_qls["evolutions"]), {"Giant Snowball", "Musketeer"})
        self.assertEqual(list(s_qls["hero_cards_map"].keys()), ["Bowler"])
        self.assertNotIn("Giant", s_qls["hero_cards_map"])

        # Mazo RG4L
        rg4l_cards = [
            {"name": "Elite Barbarians", "evolutionLevel": 1, "rarity": "common"},
            {"name": "Mega Minion", "evolutionLevel": 2, "iconUrls": {"heroMedium": "url"}, "rarity": "rare"},
            {"name": "Zap", "evolutionLevel": 1, "rarity": "common"},
            {"name": "Golem", "rarity": "epic"},
            {"name": "Fireball", "rarity": "rare"},
            {"name": "Night Witch", "rarity": "legendary"},
            {"name": "Bomber", "rarity": "common"},
            {"name": "Arrows", "rarity": "common"}
        ]
        s_rg4l = analyze_player_deck_and_evolutions(rg4l_cards, [], curr_t=0.0, is_user=False)
        self.assertEqual(set(e["card"] for e in s_rg4l["evolutions"]), {"Elite Barbarians", "Zap"})
        self.assertEqual(list(s_rg4l["hero_cards_map"].keys()), ["Mega Minion"])
        self.assertNotIn("Bomber", [e["card"] for e in s_rg4l["evolutions"]])

if __name__ == "__main__":
    unittest.main()
