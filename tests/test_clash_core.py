import unittest
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from clash_core import (
    build_or_load_canonical_db, get_card, ClashPhysicsEngine,
    MultiCardPatchSimulator, AutonomousBalanceOptimizer, ClashMatchReviewer,
    CHAMPIONS_LIST, HEROES_REGISTRY, EVOLUTIONS_REGISTRY,
    CardCycleTracker, ServerConstrainedMatchSimulator
)

class TestClashCore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = build_or_load_canonical_db()
        cls.physics = ClashPhysicsEngine(cls.db)
        cls.meta_weights = {
            "Knight": 0.32, "Mini P.E.K.K.A.": 0.18, "Musketeer": 0.20,
            "Valkyrie": 0.22, "The Log": 0.45, "Fireball": 0.28,
            "Hog Rider": 0.22, "P.E.K.K.A": 0.15, "Cannon": 0.15
        }

    def test_canonical_catalog_integrity(self):
        self.assertEqual(len(CHAMPIONS_LIST), 8)
        self.assertEqual(len(HEROES_REGISTRY), 17)
        self.assertEqual(len(EVOLUTIONS_REGISTRY), 42)

        bandit = get_card(self.db, "Boss Bandit")
        self.assertIsNotNone(bandit)
        self.assertEqual(bandit["active_ability"]["max_uses_per_deployment"], 2)

        goblinstein = get_card(self.db, "Goblinstein")
        self.assertIsNotNone(goblinstein)

        for t in ["Princess Tower", "Cannoneer", "Dagger Duchess", "Royal Chef", "King Tower"]:
            self.assertIsNotNone(get_card(self.db, t))

    def test_rarity_indexing_and_spell_damage(self):
        musk = get_card(self.db, "Musketeer")
        wiz = get_card(self.db, "Wizard")
        self.assertEqual(musk["stats_by_level"]["11"]["hp"], 721)
        self.assertEqual(wiz["stats_by_level"]["11"]["hp"], 755)

        fb = get_card(self.db, "Fireball")
        self.assertEqual(fb["stats_by_level"]["11"]["damage_per_hit"], 689)

    def test_spell_interaction_breakpoints(self):
        res = self.physics.simulate_spell("Fireball", "Musketeer")
        self.assertIsNotNone(res)
        self.assertFalse(res["kills_outright"])
        self.assertTrue(res["leaves_at_one_tower_shot"])
        self.assertEqual(res["remaining_hp"], 32)

    def test_swarm_vs_aoe_physics(self):
        res_valk = self.physics.simulate_troop_combat("Valkyrie", "Skeleton Army", with_tower_for_b=False)
        self.assertIsNotNone(res_valk)
        self.assertEqual(res_valk["winner"], "Valkyrie")
        self.assertLess(res_valk["duration_sec"], 1.0)
        self.assertEqual(res_valk["residual_hp_pct"], 100.0)

    def test_multi_card_patch_simulator(self):
        simulator = MultiCardPatchSimulator(self.physics)
        patch = {
            "Knight": {"damage_per_hit": 8.0},
            "Musketeer": {"hp": -5.0}
        }
        roster = ["Knight", "Musketeer", "Valkyrie", "P.E.K.K.A"]
        report = simulator.simulate_balance_patch(patch, roster, self.meta_weights, with_tower=True)

        self.assertIn("Knight", report)
        self.assertTrue(report["Knight"]["is_directly_patched"])
        self.assertGreater(report["Knight"]["weighted_elixir_shift"], 0.0)

        self.assertIn("Valkyrie", report)
        self.assertFalse(report["Valkyrie"]["is_directly_patched"])
        self.assertLess(report["Valkyrie"]["weighted_elixir_shift"], 0.0)

    def test_autonomous_balance_optimizer(self):
        optimizer = AutonomousBalanceOptimizer(self.physics, self.meta_weights)
        roster = ["Knight", "Mini P.E.K.K.A.", "Musketeer", "Valkyrie", "P.E.K.K.A"]
        watchlist, proposals = optimizer.generate_automated_patch_proposal(roster)
        self.assertGreater(len(watchlist), 0)
        self.assertIn("z_score", watchlist[0])

    def test_match_reviewer_blunder_detection(self):
        reviewer = ClashMatchReviewer(self.physics)
        match_test = {
            "player_name": "TestUser", "opponent_name": "Rival",
            "player_trophies": 9000,  # Nivel élite: skill_factor=1.15 → penalizaciones más estrictas
            "events": [
                {"time": 25.0, "player": "user", "card": "Wizard", "hand": ["Wizard", "The Log", "Knight", "Cannon"], "target_attacker": "Goblin Barrel"},
                {"time": 80.0, "player": "user", "card": "Cannon", "tile": (12.0, 10.0), "enemy_lane_x": 3.5, "hand": ["Cannon", "Knight", "The Log", "Musketeer"], "target_attacker": "Hog Rider"},
                {"time": 120.0, "player": "user", "card": "Knight", "hand": ["Knight", "The Log", "Cannon", "Musketeer"], "seconds_at_cap": 3.0}
            ]
        }
        report = reviewer.analyze_match(match_test)
        self.assertLess(report["tactical_accuracy_pct"], 80.0)
        self.assertGreater(len(report["blunders"]), 0)
        self.assertGreater(len(report["leaks"]), 0)



    def test_shared_entity_dependency_graph(self):
        """Verifica que el grafo de entidades compartidas detecte la familia Goblin y su exposición."""
        from clash_core.balance import SharedEntityDependencyGraph
        weights = {"Goblins": 0.22, "Goblin Barrel": 0.18, "Goblin Gang": 0.14, "Goblin Drill": 0.10}
        graph = SharedEntityDependencyGraph(self.db, weights)
        res = graph.audit_shared_entity_ripple("Goblin Barrel", "damage_per_hit", 3.0)
        self.assertTrue(res["is_shared"])
        self.assertEqual(res["subunit_name"], "Goblin")
        self.assertAlmostEqual(res["total_meta_exposure_pct"], 64.0, places=1)
        self.assertIsNotNone(res["isolated_tuning_option"])

    def test_five_towers_and_cannoneer_air_targeting(self):
        """Verifica que el Cañonero ataque tanto a tierra como a aire y que existan las 5 torres."""
        from clash_core.data_loader import get_card
        cannoneer = get_card(self.db, "Cannoneer")
        self.assertIsNotNone(cannoneer)
        self.assertTrue(cannoneer["attacks_ground"])
        self.assertTrue(cannoneer["attacks_air"])

    def test_sqlite_storage_and_defensive_collapse_penalty(self):
        """Verifica la penalización macro por derrota 0-3 y el guardado en SQLite."""
        import tempfile
        from clash_core.storage import ClashStorageManager
        collapse_match = {
            "battle_id": "test_0_3",
            "player_tag": "#CR_CHUY",
            "player_name": "QLS CHUY",
            "opponent": {"name": "IcE"},
            "result": "DERROTA (0 - 3)",
            "player_crowns": 0,
            "opponent_crowns": 3,
            "duration_seconds": 110.0,
            "events": [
                {"time": 25.0, "player": "user", "card": "Knight", "tile": (14.0, 10.0), "seconds_at_cap": 12.0, "enemy_lane_x": 3.5, "target_attacker": "Hog Rider"}
            ]
        }
        reviewer = ClashMatchReviewer(self.physics)
        rep = reviewer.analyze_match(collapse_match)
        self.assertLessEqual(rep["tactical_accuracy_pct"], 30.0)
        self.assertGreaterEqual(rep["summary"]["blunders"], 2)

        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp_name = tmp.name
        tmp.close()  # Liberar el lock de Windows antes de que SQLite abra el archivo
        try:
            store = ClashStorageManager(db_path=tmp_name)
            row_id = store.save_match_review(collapse_match, rep)
            self.assertGreater(row_id, 0)
            history = store.get_recent_reviews(limit=5)
            self.assertEqual(len(history), 1)
            self.assertEqual(history[0]["battle_id"], "test_0_3")
        finally:
            import gc
            del store
            gc.collect()  # Forzar el cierre de conexiones SQLite en Windows
            for suffix in ("", "-wal", "-shm"):
                path = tmp_name + suffix
                if os.path.exists(path):
                    try:
                        os.unlink(path)
                    except OSError:
                        pass


    def test_player_search_by_name_and_tag(self):
        """Verifica que search_players busque tanto por nombre (con o sin tilde) como por tag (con o sin #)."""
        from clash_core.tracker import ClashPlayerTracker
        
        # 1. Búsqueda por nombre
        results_mohamed = ClashPlayerTracker.search_players("Mohamed")
        self.assertGreaterEqual(len(results_mohamed), 1)
        self.assertEqual(results_mohamed[0]["name"], "Mohamed Light")
        self.assertEqual(results_mohamed[0]["tag"], "#2PP")

        # 2. Búsqueda por nombre de Pedro / tag #8V920P
        results_pedro = ClashPlayerTracker.search_players("Pedro")
        self.assertGreaterEqual(len(results_pedro), 1)
        self.assertEqual(results_pedro[0]["name"], "Pedro")
        self.assertEqual(results_pedro[0]["tag"], "#8V920P")

        # 2b. Búsqueda de QLS CHUY por tag (#2CQUR982) y por nombre (QLS / Chuy)
        results_qls = ClashPlayerTracker.search_players("#2CQUR982")
        self.assertGreaterEqual(len(results_qls), 1)
        self.assertEqual(results_qls[0]["name"], "QLS CHUY")
        self.assertEqual(results_qls[0]["tag"], "#2CQUR982")
        self.assertTrue(bool(results_qls[0]["clan"]["name"]))

        results_by_tag_clean = ClashPlayerTracker.search_players("2CQUR982")
        self.assertGreaterEqual(len(results_by_tag_clean), 1)
        self.assertEqual(results_by_tag_clean[0]["name"], "QLS CHUY")

        results_by_name = ClashPlayerTracker.search_players("QLS")
        self.assertGreaterEqual(len(results_by_name), 1)
        self.assertEqual(results_by_name[0]["name"], "QLS CHUY")

        # 3. Búsqueda por tag sin '#'
        results_tag = ClashPlayerTracker.search_players("2PP")
        self.assertGreaterEqual(len(results_tag), 1)
        self.assertEqual(results_tag[0]["tag"], "#2PP")

        # 4. Búsqueda insensible a tildes (Ruben -> Rubén, chuy -> QLS CHUY)
        results_ruben = ClashPlayerTracker.search_players("ruben")
        self.assertGreaterEqual(len(results_ruben), 1)
        self.assertEqual(results_ruben[0]["name"], "Rubén")

        results_chuy = ClashPlayerTracker.search_players("chuy")
        self.assertGreaterEqual(len(results_chuy), 1)
        self.assertIn("QLS CHUY", [p["name"] for p in results_chuy])

        # 5. Múltiples coincidencias desplegadas por subcadena
        results_sub = ClashPlayerTracker.search_players("an")
        self.assertGreaterEqual(len(results_sub), 2)
        names = [p["name"] for p in results_sub]
        self.assertIn("Ian77", names)
        self.assertIn("Anaban", names)

        # 6. Búsqueda por '#' devuelve catálogo completo sin jugador dummy '#'
        results_hash = ClashPlayerTracker.search_players("#")
        self.assertGreaterEqual(len(results_hash), 15)
        self.assertNotIn("Jugador #", [p["name"] for p in results_hash])

    def test_per_player_battles_are_unique_and_dynamic(self):
        """Verifica que cada jugador consultado cargue partidas, rivales y métricas auténticas y distintas."""
        from clash_core.tracker import ClashPlayerTracker
        from clash_core import ClashMatchReviewer

        reviewer = ClashMatchReviewer(self.physics)

        # Batallas de QLS CHUY
        chuy_battles = ClashPlayerTracker.get_player_battles("#2CQUR982", player_name="QLS CHUY")
        self.assertGreaterEqual(len(chuy_battles), 3)
        self.assertTrue(len(chuy_battles[0]["opponent"]["name"]) > 0)
        chuy_rep = reviewer.analyze_match(chuy_battles[0])
        self.assertGreater(chuy_rep["tactical_accuracy_pct"], 50.0)

        # Batallas de Pedro
        pedro_battles = ClashPlayerTracker.get_player_battles("#8V920P", player_name="Pedro")
        self.assertEqual(len(pedro_battles), 3)
        self.assertEqual(pedro_battles[0]["opponent"]["name"], "Beto")
        pedro_rep = reviewer.analyze_match(pedro_battles[0])
        self.assertNotEqual(chuy_battles[0]["opponent"]["name"], pedro_battles[0]["opponent"]["name"])
        self.assertGreater(pedro_rep["tactical_accuracy_pct"], 90.0)

        # Batallas de Mohamed Light
        mohamed_battles = ClashPlayerTracker.get_player_battles("#2PP", player_name="Mohamed Light")
        self.assertEqual(len(mohamed_battles), 3)
        self.assertEqual(mohamed_battles[0]["opponent"]["name"], "LucasXGamer")
        mohamed_rep = reviewer.analyze_match(mohamed_battles[0])
        self.assertGreater(mohamed_rep["tactical_accuracy_pct"], 95.0)

        # Batallas de Ryley
        ryley_battles = ClashPlayerTracker.get_player_battles("#Y098V", player_name="Ryley")
        self.assertEqual(len(ryley_battles), 3)
        self.assertEqual(ryley_battles[0]["opponent"]["name"], "Ian77")

    def test_sqlite_player_profile_persistence(self):
        """Verifica que un perfil de jugador personalizado se guarde y recupere de SQLite."""
        import tempfile
        from clash_core.storage import ClashStorageManager

        temp_db = os.path.join(tempfile.gettempdir(), f"test_clash_prof_{os.getpid()}.db")
        if os.path.exists(temp_db):
            try:
                os.remove(temp_db)
            except Exception:
                pass

        try:
            sm = ClashStorageManager(db_path=temp_db)
            test_profile = {
                "name": "SuperChuy",
                "tag": "#TEST1234",
                "trophies": 8750,
                "bestTrophies": 8900,
                "league": "Arena Legendaria",
                "clan": {"name": "Mi Clan Real", "tag": "#CLAN1", "role": "Líder"},
                "wins": 3400,
                "losses": 1100,
                "battleCount": 4500,
                "threeCrownWins": 1200,
                "winRate": 75.5,
                "towerTroop": "Cannoneer",
                "currentDeck": ["Knight", "Musketeer", "The Log", "Fireball"],
                "source": "Guardado por el Usuario"
            }
            sm.save_player_profile(test_profile)
            loaded = sm.get_player_profile("#TEST1234")
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded["name"], "SuperChuy")
            self.assertEqual(loaded["trophies"], 8750)
            self.assertEqual(loaded["clan"]["name"], "Mi Clan Real")
        finally:
            if os.path.exists(temp_db):
                try:
                    os.remove(temp_db)
                except Exception:
                    pass


    def test_card_cycle_tracker_fifo_and_elixir_rates(self):
        """Verifica la rotacion FIFO de 4 cartas en mano + 4 en cola y tasas de elixir 1x, 2x y 3x."""
        user_deck = ["Knight", "Archers", "Cannon", "The Log", "Fireball", "Hog Rider", "Skeletons", "Ice Spirit"]
        opp_deck = ["P.E.K.K.A", "Wizard", "Zap", "Poison", "Valkyrie", "Musketeer", "Mini P.E.K.K.A.", "Tornado"]
        tracker = CardCycleTracker(user_deck, opp_deck)

        # 1. Estado inicial
        self.assertEqual(len(tracker.user_hand), 4)
        self.assertEqual(len(tracker.user_queue), 4)
        self.assertEqual(tracker.user_hand, user_deck[:4])
        self.assertEqual(tracker.user_queue, user_deck[4:])
        self.assertEqual(tracker.user_elixir, 5.0)

        # 2. Generacion 1x (0 a 10s: 1 gota cada 2.8s)
        tracker.advance_time(10.0)
        expected_elixir_10s = 5.0 + (10.0 / 2.8)
        self.assertAlmostEqual(tracker.user_elixir, expected_elixir_10s, places=2)

        # 3. Jugar una carta rota FIFO
        first_card = tracker.user_hand[0]
        tracker.play_card("user", first_card, cost=3.0)
        self.assertNotIn(first_card, tracker.user_hand)
        self.assertEqual(tracker.user_queue[-1], first_card)
        self.assertEqual(len(tracker.user_hand), 4)
        self.assertEqual(len(tracker.user_queue), 4)

        # 4. Transicion a 2x (120s - 180s) y 3x (180s+)
        tracker.advance_time(120.0)
        self.assertEqual(tracker.user_elixir, 10.0)  # Tope alcanzado
        self.assertGreater(tracker.user_leaked_elixir, 0.0)

        # Verificar tasas estaticas
        self.assertAlmostEqual(CardCycleTracker.get_elixir_rate(50.0), 1.0 / 2.8, places=4)
        self.assertAlmostEqual(CardCycleTracker.get_elixir_rate(150.0), 1.0 / 1.4, places=4)
        self.assertAlmostEqual(CardCycleTracker.get_elixir_rate(200.0), 1.0 / 0.9, places=4)

    def test_spell_value_blunder_spatial_detection(self):
        """Verifica la deteccion de SPELL_VALUE_BLUNDER a menos de 2.5 casillas de la Torre de la Princesa con hechizo pesado rival."""
        reviewer = ClashMatchReviewer(self.physics)

        # Caso 1: Posicion peligrosa (3.5, 5.0) -> Distancia a Torre Izquierda (3.5, 6.0) es 1.0 (< 2.5 casillas)
        match_blunder = {
            "player_name": "TestUser",
            "opponent_name": "Rival",
            "player_trophies": 8000,
            "events": [
                {
                    "time": 45.0,
                    "player": "user",
                    "card": "Wizard",
                    "cost": 5,
                    "tile": (3.5, 5.0),
                    "enemy_lane_x": 3.5,
                    "hand": ["Wizard", "Knight", "Cannon", "The Log"],
                    "opp_hand": ["Fireball", "Hog Rider", "Skeletons", "The Log"]
                }
            ]
        }
        rep_blunder = reviewer.analyze_match(match_blunder)
        spell_blunders = [b for b in rep_blunder["blunders"] if b.get("category") == "SPELL_VALUE_BLUNDER" or "Spell-Value" in b.get("reason", "")]
        self.assertGreaterEqual(len(spell_blunders), 1)
        self.assertIn("Torre de la Princesa", spell_blunders[0]["reason"])

        # Caso 2: Posicion segura (3.5, 9.0) -> Distancia a Torre Izquierda es 3.0 (>= 2.5 casillas)
        match_safe = {
            "player_name": "TestUser",
            "opponent_name": "Rival",
            "player_trophies": 8000,
            "events": [
                {
                    "time": 45.0,
                    "player": "user",
                    "card": "Wizard",
                    "cost": 5,
                    "tile": (3.5, 9.0),
                    "enemy_lane_x": 3.5,
                    "hand": ["Wizard", "Knight", "Cannon", "The Log"],
                    "opp_hand": ["Fireball", "Hog Rider", "Skeletons", "The Log"]
                }
            ]
        }
        rep_safe = reviewer.analyze_match(match_safe)
        spell_blunders_safe = [b for b in rep_safe["blunders"] if b.get("category") == "SPELL_VALUE_BLUNDER"]
        self.assertEqual(len(spell_blunders_safe), 0)

    def test_server_constrained_match_simulator_telemetry_convergence(self):
        """Verifica que ServerConstrainedMatchSimulator reconstruya eventos con las 8 cartas reales y telemetria oficial."""
        team_cards = ["Knight", "Archers", "Cannon", "The Log", "Fireball", "Hog Rider", "Skeletons", "Ice Spirit"]
        opp_cards = ["P.E.K.K.A", "Wizard", "Zap", "Poison", "Valkyrie", "Musketeer", "Mini P.E.K.K.A.", "Tornado"]

        events = ServerConstrainedMatchSimulator.generate_server_constrained_events(
            team_cards=team_cards,
            opp_cards=opp_cards,
            team_crowns=2,
            opp_crowns=1,
            player_elixir_leaked=1.8,
            duration_seconds=195.0,
            player_princess_hp=[3052, 1400],
            opp_princess_hp=[0, 0]
        )

        self.assertGreater(len(events), 15)

        # 1. Todas las cartas jugadas deben pertenecer a los mazos oficiales
        user_played = [e["card"] for e in events if e.get("player") == "user"]
        opp_played = [e["card"] for e in events if e.get("player") == "opponent"]

        for c in user_played:
            self.assertIn(c, team_cards)
        for c in opp_played:
            self.assertIn(c, opp_cards)

        # 2. Reconciliacion de elixir desperdiciado
        total_leaked = sum(e.get("leaked_elixir", 0.0) for e in events if e.get("player") == "user")
        self.assertAlmostEqual(total_leaked, 1.8, delta=0.2)

        # 3. Danio a torres presente en eventos
        tower_hits = [e for e in events if "tower_damage" in e]
        self.assertGreater(len(tower_hits), 0)

        # 4. Orden cronologico estricto
        times = [e["time"] for e in events]
        self.assertEqual(times, sorted(times))

    def test_caps2_exponential_accuracy_decay(self):
        """Verifica la formula matematica CAPS2, su decaimiento exponencial y multiplicador de criticidad."""
        import math

        # Formula analitica: Acc_i = max(0.0, 103.1668 * exp(-0.22 * dL) - 3.1669)
        def caps2_formula(dl):
            raw = 103.1668 * math.exp(-0.22 * dl) - 3.1669
            return max(0.0, min(100.0, raw))

        # 1. Propiedades de frontera
        self.assertAlmostEqual(caps2_formula(0.0), 100.0, places=1)
        self.assertLess(caps2_formula(3.0), caps2_formula(1.0))
        self.assertEqual(caps2_formula(20.0), 0.0)

        # 1b. Escala adaptativa por trofeos (trophy_multiplier)
        acc_low_trophies = ClashMatchReviewer.calculate_caps2_accuracy(2.0, trophy_multiplier=0.70)
        acc_mid_trophies = ClashMatchReviewer.calculate_caps2_accuracy(2.0, trophy_multiplier=1.00)
        acc_elite_trophies = ClashMatchReviewer.calculate_caps2_accuracy(2.0, trophy_multiplier=1.15)
        self.assertGreater(acc_low_trophies, acc_mid_trophies)
        self.assertGreater(acc_mid_trophies, acc_elite_trophies)

        # 2. Verificacion en ejecucion del reviewer
        reviewer = ClashMatchReviewer(self.physics)
        match_data = {
            "player_name": "TestPlayer",
            "opponent_name": "Rival",
            "player_trophies": 8500,
            "events": [
                {"time": 20.0, "player": "user", "card": "Knight", "cost": 3, "hand": ["Knight", "Archers", "Cannon", "The Log"]},
                {"time": 45.0, "player": "user", "card": "Fireball", "cost": 4, "hand": ["Fireball", "Cannon", "The Log", "Archers"]},
                {"time": 140.0, "player": "user", "card": "The Log", "cost": 2, "hand": ["The Log", "Knight", "Archers", "Cannon"]}
            ]
        }
        res = reviewer.analyze_match(match_data)

        self.assertIn("tactical_accuracy_pct", res)
        self.assertIn("caps2_accuracy", res)
        self.assertIn("eval_timeline", res)
        self.assertGreater(len(res["eval_timeline"]), 0)

        # Verificar que la linea de tiempo de evaluacion contenga timestamps y valores de ventaja
        t0 = res["eval_timeline"][0]
        self.assertIn("t", t0)
        self.assertIn("advantage", t0)

    def test_historical_patch_calibration_and_backtester(self):
        """Verifica la calibracion supervisada y el backtesting de parches historicos de Supercell."""
        from clash_core.balance import (
            AutonomousBalanceOptimizer, GameBalanceAuditSuite,
            HistoricalPatchBacktester, HISTORICAL_OFFICIAL_PATCHES
        )

        # 1. Integridad de los 3 parches historicos
        self.assertEqual(len(HISTORICAL_OFFICIAL_PATCHES), 3)
        patch_ids = [p["patch_id"] for p in HISTORICAL_OFFICIAL_PATCHES]
        self.assertIn("patch_2024_10_season64", patch_ids)
        self.assertIn("patch_2024_08_season62", patch_ids)
        self.assertIn("patch_2024_06_season60", patch_ids)

        # 2. Inicializacion del Backtester
        optimizer = AutonomousBalanceOptimizer(self.physics, self.meta_weights)
        audit_suite = GameBalanceAuditSuite(self.physics, self.meta_weights)
        backtester = HistoricalPatchBacktester(optimizer, audit_suite)

        # 3. Calculo de elasticidad empirica del metajuego
        elasticity_data = backtester.compute_empirical_elasticity()
        self.assertGreater(elasticity_data["mean_elasticity"], 0.5)
        self.assertGreater(len(elasticity_data["records"]), 5)

        # 4. Ejecucion de backtesting en parche individual (Temporada 64)
        roster = ["Knight", "Mini P.E.K.K.A.", "Musketeer", "Valkyrie", "Tesla", "Bomber"]
        res_oct = backtester.run_backtest_on_patch("patch_2024_10_season64", roster)
        self.assertIn("detection_accuracy_pct", res_oct)
        self.assertGreaterEqual(res_oct["detection_accuracy_pct"], 60.0)
        self.assertLess(res_oct["mean_calibration_error_pct"], 15.0)

        # 5. Calibracion global supervisada del sistema
        calib_summary = backtester.calibrate_system(roster)
        self.assertEqual(calib_summary["calibrated_status"], "SUPERVISED_CALIBRATION_COMPLETE")
        self.assertGreaterEqual(calib_summary["global_detection_accuracy_pct"], 65.0)
        self.assertGreater(calib_summary["mean_meta_elasticity"], 0.0)
        self.assertEqual(calib_summary["patches_analyzed"], 3)

    def test_ai_cheat_and_bot_integrity_detector(self):
        """Verifica que el detector forense distinga entre jugadores humanos, bots de IA y scripts de overlay."""
        from clash_core.anti_cheat import AICheatIntegrityDetector
        from clash_core.tracker import ClashPlayerTracker

        # 1. Evaluar perfil de Agente IA / Bot de Farmeo
        bot_case = AICheatIntegrityDetector.BENCHMARK_SUSPECT_PROFILES["RL_BOT_AGENT_V4"]
        bot_res = AICheatIntegrityDetector.analyze_player_integrity(
            bot_case["profile"],
            bot_case["battles"]
        )
        self.assertGreaterEqual(bot_res["bot_probability_pct"], 65.0)
        self.assertEqual(bot_res["risk_level"], "CRITICO")
        self.assertLess(bot_res["telemetry_metrics"]["cv_inter_arrival"], 0.20)

        # 2. Evaluar sospechoso de Overlay de Elixir y Auto-Punish
        ovr_case = AICheatIntegrityDetector.BENCHMARK_SUSPECT_PROFILES["OVERLAY_SCRIPT_SUSPECT"]
        ovr_res = AICheatIntegrityDetector.analyze_player_integrity(
            ovr_case["profile"],
            ovr_case["battles"]
        )
        self.assertGreaterEqual(ovr_res["telemetry_metrics"]["blind_punish_detections"], 1)
        self.assertLess(ovr_res["telemetry_metrics"]["min_reaction_time_ms"], 280)

        # 3. Evaluar jugador humano legitimo (QLS CHUY)
        human_prof, _ = ClashPlayerTracker.get_player_profile("#2CQUR982", api_key="")
        human_battles = ClashPlayerTracker._get_qls_chuy_battles("#2CQUR982", "QLS CHUY")
        human_res = AICheatIntegrityDetector.analyze_player_integrity(human_prof, human_battles)
        self.assertLess(human_res["bot_probability_pct"], 38.0)
        self.assertEqual(human_res["risk_level"], "LIMPIO")

    def test_tactical_snipe_recommender_and_tech_swaps(self):
        """Verifica el motor de Snipe, deteccion de vulnerabilidades y recomendacion de mazos Hard-Counter."""
        from clash_core.snipe_engine import TacticalSnipeRecommender

        snipe = TacticalSnipeRecommender(self.db, self.physics)
        target_profile = {
            "name": "Target_Hog_Cycle",
            "tag": "#SNIPE01",
            "trophies": 10000,
            "towerTroop": "Princess Tower",
            "currentDeck": ["Hog Rider", "Musketeer", "Knight", "Cannon", "Fireball", "The Log", "Skeletons", "Ice Spirit"]
        }
        user_deck = ["Giant", "Mini P.E.K.K.A.", "Musketeer", "Zap", "Fireball", "Archers", "Knight", "Goblins"]

        report = snipe.generate_snipe_recommendations(
            target_profile=target_profile,
            target_battles=[],
            user_current_deck=user_deck
        )

        self.assertEqual(report["target_name"], "Target_Hog_Cycle")
        self.assertIn("scouting_report", report)
        self.assertTrue(len(report["scouting_report"]["weaknesses"]) >= 1)
        self.assertTrue(len(report["top_snipe_decks"]) >= 3)

        best_counter = report["top_snipe_decks"][0]
        self.assertEqual(len(best_counter["cards"]), 8)
        self.assertGreaterEqual(best_counter["expected_win_rate_pct"], 60.0)
        self.assertIn("tactical_gameplan", best_counter)
        self.assertTrue(len(report["tech_card_swaps"]) >= 1)

    def test_anticheat_battletime_queue_cadence_and_single_match_audit(self):
        """Verifica analisis de cadencia de cola (battleTime), filtro de predicts y auditoria aislada de una sola partida."""
        from clash_core.anti_cheat import AICheatIntegrityDetector

        # 1. battleTime 24/7 Bot Grinding detection
        bot_case = AICheatIntegrityDetector.BENCHMARK_SUSPECT_PROFILES["RL_BOT_AGENT_V4"]
        session_tele = AICheatIntegrityDetector.analyze_session_queue_and_tilt(bot_case["battles"])
        self.assertTrue(session_tele["has_official_timestamps"])
        self.assertEqual(len(session_tele["queue_gaps_sec"]), 2)
        self.assertLessEqual(session_tele["avg_queue_sec"], 10.0)
        self.assertGreaterEqual(session_tele["queue_anomaly_score"], 75.0)

        # 2. Auditoria de una sola partida para ambos jugadores
        bot_battle = bot_case["battles"][0]
        single_both = AICheatIntegrityDetector.analyze_single_match_integrity(
            bot_battle, audit_target="both", player_name="AlphaRoyale_Bot_094"
        )
        self.assertEqual(single_both["audit_mode"], "SINGLE_MATCH_BOTH")
        self.assertIn("user_audit", single_both)
        self.assertIn("opponent_audit", single_both)
        self.assertGreaterEqual(single_both["user_audit"]["bot_probability_pct"], 65.0)
        self.assertTrue(len(single_both["event_forensic_log"]) > 0)

        # 3. Filtro de Predicts humanos en partida aislada (no penaliza hechizo de predict)
        human_predict_battle = {
            "battle_id": "human_predict_match",
            "game_mode": "Top Ladder",
            "result": "VICTORIA (1 - 0)",
            "player_elixir_leaked": 1.1,
            "opponent_elixir_leaked": 1.5,
            "events": [
                {"t": 5.0, "player": "user", "is_user": True, "card": "Hog Rider", "tile": (3.5, 14.0)},
                {"t": 7.5, "player": "opponent", "is_user": False, "card": "Skeleton Army", "tile": (3.5, 16.0), "opp_elixir": 4.0},
                {"t": 7.62, "player": "user", "is_user": True, "card": "The Log", "tile": (3.5, 16.5)},
                {"t": 15.0, "player": "opponent", "is_user": False, "card": "Musketeer", "tile": (14.5, 22.0), "opp_elixir": 5.0},
                {"t": 16.8, "player": "user", "is_user": True, "card": "Knight", "tile": (14.5, 10.0)},
                {"t": 22.5, "player": "user", "is_user": True, "card": "Cannon", "tile": (9.0, 9.0)},
                {"t": 34.0, "player": "user", "is_user": True, "card": "Fireball", "tile": (14.0, 24.0)}
            ]
        }
        single_user = AICheatIntegrityDetector.analyze_single_match_integrity(
            human_predict_battle, audit_target="user", player_name="ProPredictHuman"
        )
        self.assertGreaterEqual(single_user["telemetry_metrics"]["human_predicts_detected"], 1)
        self.assertEqual(single_user["telemetry_metrics"]["bot_packet_reactions_detected"], 0)
        self.assertLess(single_user["bot_probability_pct"], 38.0)

    def test_snipe_optimal_bans_and_disjoint_crl_duel_lineup(self):
        """Verifica la calculadora de Baneo Optimo CRL y el Lineup disjunto de 24 cartas unicas."""
        from clash_core.snipe_engine import TacticalSnipeRecommender

        snipe = TacticalSnipeRecommender(self.db, self.physics)
        target_profile = {
            "name": "Target_LogBait",
            "tag": "#BAIT99",
            "trophies": 10500,
            "towerTroop": "Princess Tower",
            "currentDeck": ["Goblin Barrel", "Princess", "Knight", "Goblin Gang", "Inferno Tower", "Rocket", "The Log", "Ice Spirit"]
        }
        report = snipe.generate_snipe_recommendations(target_profile=target_profile)

        ban_recs = report.get("target_ban_recommendations", {})
        self.assertIsNotNone(ban_recs.get("primary_keystone_ban"))
        self.assertEqual(len(ban_recs.get("top_bans", [])), 3)
        self.assertGreater(ban_recs["primary_keystone_ban"]["ban_priority_score"], 50.0)

        duel = report.get("crl_duel_lineup", {})
        self.assertTrue(duel.get("is_strictly_disjoint"))
        self.assertEqual(duel.get("unique_card_count"), 24)
        self.assertEqual(len(duel.get("duel_decks", [])), 3)
        all_duel_cards = [c for d in duel["duel_decks"] for c in d["cards"]]
        self.assertEqual(len(set(all_duel_cards)), 24)
        self.assertGreaterEqual(duel.get("series_win_probability_pct", 0.0), 55.0)

    def test_nash_equilibrium_replicator_dynamics_and_dossier(self):
        """Verifica la Dinamica del Replicador de Nash para parches y el Dossier Ejecutivo."""
        from clash_core.balance import MetagameNashEquilibriumSimulator
        from clash_core.dossier import ExecutiveDossierBuilder

        nash = MetagameNashEquilibriumSimulator.project_patch_nash_shift(
            target_card="Giant", stat_to_tune="hp", pct_adjustment=-5.0, days=14
        )
        total_post_share = sum(s["post_share_pct"] for s in nash["archetype_shifts"])
        self.assertAlmostEqual(total_post_share, 100.0, delta=0.5)
        self.assertEqual(len(nash["trajectory_by_day"]), 15)  # dia 0 a dia 14

        payload = ExecutiveDossierBuilder.build_dossier_payload(
            player_profile={"name": "QLS CHUY", "tag": "#2CQUR982", "trophies": 14000, "currentDeck": ["Knight", "Musketeer"]}
        )
        md_doc = ExecutiveDossierBuilder.render_markdown_dossier(payload)
        self.assertIn("QLS CHUY", md_doc)
        self.assertIn("#2CQUR982", md_doc)

    def test_global_leaderboard_ai_scanner_real_telemetry_and_exports(self):
        """Verifica el motor puro de temporada actual (IA en cuentas veteranas, auto-derank, win-trade y exportacion sin tope)."""
        import csv
        import tempfile
        from datetime import datetime, timedelta, timezone
        from clash_core.global_scanner import GlobalLeaderboardAIScanner

        season_id, s_start_ts = GlobalLeaderboardAIScanner._get_current_season_start_utc()
        base_dt = datetime.fromtimestamp(s_start_ts + 86400.0, tz=timezone.utc)

        def _bt(dt_obj):
            return dt_obj.strftime("%Y%m%dT%H%M%S.000Z")

        deck_a = [{"name": c} for c in ["Knight", "Musketeer", "Hog Rider", "Cannon", "Fireball", "The Log", "Skeletons", "Ice Spirit"]]
        deck_b = [{"name": c} for c in ["Miner", "Poison", "Wall Breakers", "Bomb Tower", "Bats", "Spear Goblins", "The Log", "Ice Spirit"]]

        # 1. Perfil Humano Organico Top 1000 en Temporada Actual
        human_rank = {"rank": 1, "tag": "#PROHUMAN", "name": "Luca_Human", "elo_rating": 3900}
        human_prof = {
            "tag": "#PROHUMAN", "name": "Luca_Human", "expLevel": 82, "battleCount": 35000,
            "totalDonations": 80000, "clan": {"name": "Top Clan"},
            "badges": [{"name": "YearsPlayed", "progress": 3600}] + [{"name": f"B{i}"} for i in range(120)],
            "currentPathOfLegendSeasonResult": {"leagueNumber": 7, "trophies": 3900, "rank": 1},
            "lastPathOfLegendSeasonResult": {"leagueNumber": 7, "trophies": 3820, "rank": 4},
            "bestPathOfLegendSeasonResult": {"leagueNumber": 7, "trophies": 3950, "rank": 1}
        }
        human_bl = [
            {
                "type": "pathOfLegend",
                "leagueNumber": 7,
                "battleTime": _bt(base_dt + timedelta(minutes=i * 35 + (90 if i % 4 == 0 else 0))),
                "team": [{"crowns": 1 if i % 2 == 0 else 0, "elixirLeaked": 2.2 + (i % 4) * 0.7, "cards": deck_a if i % 3 else deck_b}],
                "opponent": [{"tag": f"#OPP_{i}", "crowns": 0 if i % 2 == 0 else 1, "elixirLeaked": 2.6}]
            }
            for i in range(16)
        ]
        human_rec = GlobalLeaderboardAIScanner.evaluate_real_account_telemetry(human_rank, human_prof, human_bl)
        self.assertLess(human_rec["rule_risk_score"], 30.0)
        self.assertEqual(human_rec["detection_category"], "ORGANIC_HUMAN")

        # 2. Bot IA corriendo sobre cuenta MAXEADA VETERANA (85k donaciones, 160 insignias -> no debe ocultarse)
        # 28 partidas PoL back-to-back sin pausa (4 min entre partidas), leak ~0.40, 1 mazo, sin tilt, salto 0 -> 3400 Elo
        ai_vet_rank = {"rank": 196, "tag": "#VETAIBOT", "name": "Maxed_AI_Bot", "elo_rating": 3400}
        ai_vet_prof = {
            "tag": "#VETAIBOT", "name": "Maxed_AI_Bot", "expLevel": 75, "battleCount": 42000,
            "totalDonations": 85000, "warDayWins": 120, "challengeMaxWins": 20,
            "clan": {"name": "Top Veteran Clan"},
            "badges": [{"name": "YearsPlayed", "progress": 3400}] + [{"name": f"B{i}"} for i in range(160)],
            "currentPathOfLegendSeasonResult": {"leagueNumber": 7, "trophies": 3400, "rank": 196},
            "lastPathOfLegendSeasonResult": {"leagueNumber": 6, "trophies": 0, "rank": None},
            "bestPathOfLegendSeasonResult": {"leagueNumber": 6, "trophies": 0, "rank": None}
        }
        ai_vet_bl = [
            {
                "type": "pathOfLegend",
                "leagueNumber": 7,
                "battleTime": _bt(base_dt + timedelta(seconds=i * 240)),
                "team": [{"crowns": 1 if i % 5 != 0 else 0, "elixirLeaked": 0.0 if i % 2 == 0 else 0.75, "cards": deck_a}],
                "opponent": [{"tag": f"#AIVICTIM_{i}", "crowns": 0 if i % 5 != 0 else 1, "elixirLeaked": 2.9}]
            }
            for i in range(28)
        ]
        ai_bot_rec = GlobalLeaderboardAIScanner.evaluate_real_account_telemetry(ai_vet_rank, ai_vet_prof, ai_vet_bl)
        self.assertEqual(ai_bot_rec["detection_category"], "AI_BOT_CANDIDATE")
        self.assertEqual(ai_bot_rec["hard_violation_tag"], "ROBOTIC_AI_MULTI_SIGNAL")
        self.assertGreaterEqual(ai_bot_rec["longest_unbroken_chain"], 25)

        # 3. Aislamiento estricto de temporada actual + exclusion de clanMate:
        # Partidas viejas (antes de s_start_ts) y scrims clanMate no deben afectar el riesgo estacional
        prior_base_dt = datetime.fromtimestamp(s_start_ts - 86400.0, tz=timezone.utc)
        mixed_bl = [
            {
                "type": "pathOfLegend",
                "leagueNumber": 7,
                "battleTime": _bt(base_dt + timedelta(minutes=i * 40)),
                "team": [{"crowns": 1 if i % 2 == 0 else 0, "elixirLeaked": 2.8 + (i % 3) * 0.5, "cards": deck_a if i % 2 == 0 else deck_b}],
                "opponent": [{"tag": f"#CUR_OPP_{i}", "crowns": 0 if i % 2 == 0 else 1, "elixirLeaked": 2.4}]
            }
            for i in range(10)
        ] + [
            {
                "type": "pathOfLegend",
                "leagueNumber": 7,
                "battleTime": _bt(prior_base_dt - timedelta(minutes=i * 5)),
                "team": [{"crowns": 3, "elixirLeaked": 0.0, "cards": deck_a}],
                "opponent": [{"tag": "#OLD_FEEDER", "crowns": 0, "elixirLeaked": 16.0}]
            }
            for i in range(15)
        ] + [
            {
                "type": "clanMate",
                "gameMode": {"name": "Friendly"},
                "battleTime": _bt(base_dt + timedelta(hours=10, minutes=i * 4)),
                "team": [{"crowns": 3, "elixirLeaked": 1.5, "cards": deck_a}],
                "opponent": [{"tag": "#CLAN_SCRIM_PARTNER", "crowns": 0, "elixirLeaked": 16.0}]
            }
            for i in range(12)
        ]
        filter_rec = GlobalLeaderboardAIScanner.evaluate_real_account_telemetry(
            {"rank": 15, "tag": "#SEASONPURE", "name": "SeasonPurePro", "elo_rating": 3700},
            human_prof,
            mixed_bl
        )
        self.assertEqual(filter_rec["prior_season_ignored"], 15)
        self.assertEqual(filter_rec["non_pol_matches_ignored"], 12)
        self.assertEqual(filter_rec["season_pol_matches"], 10)
        self.assertLess(filter_rec["signals"]["season_wintrading_anomaly"], 15.0)
        self.assertEqual(filter_rec["hard_violation_tag"], "")

        # 4. Script Auto-Derank (derrotas 0-3 cada 70s en PoL actual)
        derank_bl = [
            {
                "type": "pathOfLegend",
                "leagueNumber": 7,
                "battleTime": _bt(base_dt + timedelta(seconds=i * 70)),
                "team": [{"crowns": 0, "elixirLeaked": 5.5, "cards": deck_a}],
                "opponent": [{"tag": f"#DERANK_OPP_{i}", "crowns": 3, "elixirLeaked": 0.4}]
            }
            for i in range(7)
        ]
        derank_rec = GlobalLeaderboardAIScanner.evaluate_real_account_telemetry(
            {"rank": 227, "tag": "#DERANK01", "name": "DerankScript", "elo_rating": 2600},
            human_prof,
            derank_bl
        )
        self.assertEqual(derank_rec["hard_violation_tag"], "AUTO_DERANK_SCRIPT")
        self.assertEqual(derank_rec["detection_category"], "AUTO_DERANK_OR_SCRIPT")

        # 5. Wintrader PoL (mismo rival 4 veces + rendiciones fantasma en temporada actual)
        wt_rank = {"rank": 88, "tag": "#WINTRADE1", "name": "SnipeRing", "elo_rating": 3400}
        wt_bl = [
            {
                "type": "pathOfLegend",
                "leagueNumber": 7,
                "battleTime": _bt(base_dt + timedelta(hours=i + 1)),
                "team": [{"crowns": 3, "elixirLeaked": 1.1, "cards": deck_a}],
                "opponent": [{"tag": "#FEEDER_TAG", "crowns": 0, "elixirLeaked": 16.0}]
            }
            for i in range(4)
        ]
        wt_rec = GlobalLeaderboardAIScanner.evaluate_real_account_telemetry(wt_rank, human_prof, wt_bl)
        self.assertGreaterEqual(wt_rec["signals"]["season_wintrading_anomaly"], 80.0)
        self.assertEqual(wt_rec["hard_violation_tag"], "PAIRWISE_WINTRADING_PROOF")
        self.assertEqual(wt_rec["detection_category"], "PAIRWISE_WINTRADING")

        # 6. Calibracion por cohorte y exportacion SIN TRUNCAR (>50 sospechosos)
        records = [human_rec, ai_bot_rec, filter_rec, derank_rec, wt_rec]
        cal = GlobalLeaderboardAIScanner.recalibrate_cohort_anomalies(records)
        self.assertEqual(cal["cohort_size"], 5)
        self.assertEqual(ai_bot_rec["risk_tier"], "CRITICO")
        self.assertEqual(derank_rec["risk_tier"], "CRITICO")
        self.assertEqual(wt_rec["risk_tier"], "CRITICO")
        self.assertEqual(human_rec["risk_tier"], "LIMPIO")
        self.assertEqual(filter_rec["risk_tier"], "LIMPIO")

        many_sospechosos = [
            {**ai_bot_rec, "tag": f"#SOSP_{k}", "rank": 500 + k, "risk_tier": "SOSPECHOSO", "hard_violation_tag": "", "final_ai_risk_score": 52.0}
            for k in range(60)
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            summary = {
                "scan_timestamp_utc": "2026-12-07T00:00:00Z",
                "season_id": season_id,
                "season_start_utc": "2026-11-02T09:00:00Z",
                "elapsed_seconds": 1.2,
                "cohort_size": 65,
                "tier_counts": {"CRITICO": 3, "SOSPECHOSO": 60, "MONITOREO": 0, "LIMPIO": 2},
                "category_counts": {"AI_BOT_CANDIDATE": 61},
                "baselines": cal["baselines"],
                "players": [ai_bot_rec, derank_rec, wt_rec] + many_sospechosos + [human_rec, filter_rec]
            }
            out_paths = GlobalLeaderboardAIScanner.export_supercell_reports(summary, output_dir=tmpdir)
            for p_val in out_paths.values():
                self.assertTrue(os.path.exists(p_val))
                self.assertGreater(os.path.getsize(p_val), 50)
            with open(out_paths["csv_escalation"], "r", encoding="utf-8-sig") as fc:
                csv_rows = list(csv.DictReader(fc))
            self.assertEqual(len(csv_rows), 63)
            with open(out_paths["markdown_report"], "r", encoding="utf-8") as fm:
                md_text = fm.read()
            self.assertIn("#SOSP_59", md_text)

    def test_season_long_top10k_tracker_deduplication_and_longitudinal_ai(self):
        """Verifica cero duplicados entre barridos, deteccion IA longitudinal (45+ PoL), maraton 48h y cierre de temporada."""
        import csv
        import tempfile
        from datetime import datetime, timedelta, timezone
        from clash_core.global_scanner import GlobalLeaderboardAIScanner
        from clash_core.season_tracker import SeasonLongAITracker

        season_id, s_start_ts = GlobalLeaderboardAIScanner._get_current_season_start_utc()
        base_dt = datetime.fromtimestamp(s_start_ts + 86400.0, tz=timezone.utc)
        deck_a = [{"name": c} for c in ["Knight", "Musketeer", "Hog Rider", "Cannon", "Fireball", "The Log", "Skeletons", "Ice Spirit"]]

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test_season_10k.db")
            tracker = SeasonLongAITracker(api_key="DUMMY_TOKEN", db_path=db_path)

            # 1. Ingestion duplicada + aislamiento temporal/clanMate
            batch_bl = [
                {
                    "type": "pathOfLegend",
                    "leagueNumber": 7,
                    "battleTime": (base_dt + timedelta(minutes=i * 5)).strftime("%Y%m%dT%H%M%S.000Z"),
                    "team": [{"crowns": 1, "elixirLeaked": 2.4, "startingTrophies": 3100 + i * 15, "cards": deck_a}],
                    "opponent": [{"tag": f"#DUP_OPP_{i}", "globalRank": 500 + i, "crowns": 0, "elixirLeaked": 2.7}]
                }
                for i in range(10)
            ] + [
                # Antes de temporada -> debe ignorarse
                {
                    "type": "pathOfLegend",
                    "leagueNumber": 7,
                    "battleTime": datetime.fromtimestamp(s_start_ts - 7200.0, tz=timezone.utc).strftime("%Y%m%dT%H%M%S.000Z"),
                    "team": [{"crowns": 3, "elixirLeaked": 0.0, "cards": deck_a}],
                    "opponent": [{"tag": "#PRIOR_OPP", "crowns": 0, "elixirLeaked": 16.0}]
                },
                # Amistosa clanMate -> debe ignorarse
                {
                    "type": "clanMate",
                    "gameMode": {"name": "Friendly"},
                    "battleTime": (base_dt + timedelta(hours=3)).strftime("%Y%m%dT%H%M%S.000Z"),
                    "team": [{"crowns": 3, "elixirLeaked": 0.5, "cards": deck_a}],
                    "opponent": [{"tag": "#CLAN_MATE", "crowns": 0, "elixirLeaked": 15.0}]
                }
            ]

            ins1, skip1, l7_opps = tracker.ingest_player_battlelog(season_id, s_start_ts, "#TEST_HUM", batch_bl)
            self.assertEqual(ins1, 10)
            self.assertEqual(skip1, 0)
            self.assertEqual(len(l7_opps), 10)

            # Re-ingestar exactamente lo mismo con milisegundos distintos en mismo segundo -> 0 nuevas, 10 bloqueadas
            batch_bl_dup_ms = [
                {**m, "battleTime": m["battleTime"].replace(".000Z", ".789Z")}
                for m in batch_bl
            ]
            ins2, skip2, _ = tracker.ingest_player_battlelog(season_id, s_start_ts, "#TEST_HUM", batch_bl_dup_ms)
            self.assertEqual(ins2, 0)
            self.assertEqual(skip2, 10)

            # 2. Maraton multidia 48h (60 partidas cubriendo >=38 horas en 48h, pausa <=2h) + IA sostenida 45 partidas
            marathon_bl = [
                {
                    "type": "pathOfLegend",
                    "leagueNumber": 7,
                    "battleTime": (base_dt + timedelta(minutes=i * 45)).strftime("%Y%m%dT%H%M%S.000Z"),
                    "team": [{"crowns": 1, "elixirLeaked": 2.1, "startingTrophies": 3400, "cards": deck_a}],
                    "opponent": [{"tag": f"#MAR_{i}", "crowns": 0, "elixirLeaked": 3.0}]
                }
                for i in range(60)
            ]
            sustained_ai_bl = [
                {
                    "type": "pathOfLegend",
                    "leagueNumber": 7,
                    "battleTime": (base_dt + timedelta(minutes=i * 5)).strftime("%Y%m%dT%H%M%S.000Z"),
                    "team": [{"crowns": 1, "elixirLeaked": 0.45 if i % 2 == 0 else 0.65, "startingTrophies": 3350, "cards": deck_a}],
                    "opponent": [{"tag": f"#SAI_{i}", "crowns": 0, "elixirLeaked": 3.4}]
                }
                for i in range(45)
            ]
            tracker.ingest_player_battlelog(season_id, s_start_ts, "#BOT_48H", marathon_bl)
            tracker.ingest_player_battlelog(season_id, s_start_ts, "#BOT_SUSTAIN", sustained_ai_bl)

            with tracker._connect() as conn:
                for idx_p, (ptg, pnm, prk, pelo) in enumerate([
                    ("#TEST_HUM", "NormalHuman", 50, 3400),
                    ("#BOT_48H", "Marathon48h", 210, 3450),
                    ("#BOT_SUSTAIN", "SustainedAI", 145, 3550),
                ]):
                    conn.execute(
                        """
                        INSERT INTO season_players (
                            season_id, tag, name, clan_name, current_rank, current_elo, peak_elo,
                            first_seen_elo, last_season_elo, best_season_elo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (season_id, ptg, pnm, "Clan", prk, pelo, pelo, pelo, 3300 if ptg == "#TEST_HUM" else 0, 3300 if ptg == "#TEST_HUM" else 0)
                    )
                conn.commit()

            rep = tracker.evaluate_season_cohort(season_id=season_id)
            by_tag = {p["tag"]: p for p in rep["players"]}
            self.assertEqual(by_tag["#TEST_HUM"]["unique_matches_tracked"], 10)
            self.assertEqual(by_tag["#BOT_48H"]["hard_violation_tag"], "MULTI_DAY_CIRCADIAN_BOT")
            self.assertEqual(by_tag["#BOT_48H"]["risk_tier"], "CRITICO")
            self.assertEqual(by_tag["#BOT_SUSTAIN"]["hard_violation_tag"], "SUSTAINED_ROBOTIC_LEAK_AI")
            self.assertEqual(by_tag["#BOT_SUSTAIN"]["detection_category"], "AI_BOT_CANDIDATE")
            self.assertEqual(by_tag["#BOT_SUSTAIN"]["risk_tier"], "CRITICO")

            pkg = tracker.export_end_of_season_package(season_id=season_id, output_dir=tmpdir, report=rep)
            for fp in pkg.values():
                self.assertTrue(os.path.exists(fp))
            with open(pkg["csv_path"], "r", encoding="utf-8-sig") as fcsv:
                rows_exp = list(csv.DictReader(fcsv))
            self.assertGreaterEqual(len(rows_exp), 2)

            # 3. Dia 1 tras reset: Liga 7 en +50s debe rechazarse (rezagada), Liga 2 en +50s aceptarse,
            # y discover_top_10k_players con rankings vacios debe sembrar desde temporada previa con elo=0 y rank=0
            next_start_ts = s_start_ts + 28 * 86400.0
            rollover_bl = [
                {
                    "type": "pathOfLegend",
                    "leagueNumber": 7,
                    "battleTime": datetime.fromtimestamp(next_start_ts + 50.0, tz=timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
                    "team": [{"crowns": 1, "elixirLeaked": 2.0, "cards": deck_a}],
                    "opponent": [{"tag": "#CARRYOVER_L7", "crowns": 0, "elixirLeaked": 2.5}]
                },
                {
                    "type": "pathOfLegend",
                    "leagueNumber": 2,
                    "battleTime": datetime.fromtimestamp(next_start_ts + 50.0, tz=timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
                    "team": [{"crowns": 3, "elixirLeaked": 1.1, "cards": deck_a}],
                    "opponent": [{"tag": "#NEWSEASON_L2", "crowns": 0, "elixirLeaked": 3.0}]
                }
            ]
            ins_roll, _, _ = tracker.ingest_player_battlelog("2099-01", next_start_ts, "#TEST_HUM", rollover_bl)
            self.assertEqual(ins_roll, 1)

            orig_api_get = tracker._api_get_json
            try:
                tracker._api_get_json = lambda ep, **kw: {"items": []}
                day1_seeds = tracker.discover_top_10k_players(max_players=10, workers=2, active_season_id="2099-01")
                self.assertEqual(len(day1_seeds), 3)
                self.assertTrue(all(s["elo_rating"] == 0 and s["rank"] == 0 for s in day1_seeds))
                avail = tracker.list_available_seasons()
                self.assertIn(season_id, avail)
            finally:
                tracker._api_get_json = orig_api_get


if __name__ == "__main__":
    unittest.main()

