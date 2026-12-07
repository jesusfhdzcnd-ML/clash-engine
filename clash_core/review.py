import math
from typing import Dict, List, Optional, Tuple, Any
from .data_loader import get_card
from .physics import ClashPhysicsEngine


class CardCycleTracker:
    """
    8-Card Cycle Tracker (4 active hand + 4 FIFO rotation queue) and real-time Elixir Counter.
    Official elixir generation phases:
    - 1x (0 to 120s): 1 drop per 2.8s (~0.3571 drops/s)
    - 2x (120 to 180s): 1 drop per 1.4s (~0.7143 drops/s)
    - 3x (180s onward): 1 drop per 0.9s (~1.1111 drops/s)
    """
    def __init__(self, user_deck: List[str], opp_deck: List[str]):
        u_norm = list(user_deck[:8]) if user_deck else ["Knight", "Musketeer", "Hog Rider", "The Log", "Fireball", "Cannon", "Skeletons", "Archers"]
        o_norm = list(opp_deck[:8]) if opp_deck else ["Mini P.E.K.K.A.", "Hog Rider", "Dart Goblin", "Valkyrie", "Fireball", "The Log", "Tesla", "Goblins"]
        while len(u_norm) < 8:
            u_norm.append("Knight")
        while len(o_norm) < 8:
            o_norm.append("Goblins")

        self.user_hand = list(u_norm[:4])
        self.user_queue = list(u_norm[4:8])
        self.opp_hand = list(o_norm[:4])
        self.opp_queue = list(o_norm[4:8])

        self.user_elixir = 5.0
        self.opp_elixir = 5.0
        self.current_time = 0.0
        self.user_leaked_elixir = 0.0
        self.opp_leaked_elixir = 0.0

    @staticmethod
    def get_elixir_rate(t: float) -> float:
        if t < 120.0:
            return 1.0 / 2.8
        elif t < 180.0:
            return 1.0 / 1.4
        return 1.0 / 0.9

    def advance_time(self, new_t: float):
        if new_t <= self.current_time:
            return
        t_start = self.current_time
        t_end = new_t

        elixir_produced = 0.0
        milestones = [0.0, 120.0, 180.0, max(240.0, t_end)]
        for i in range(len(milestones) - 1):
            s0 = max(t_start, milestones[i])
            s1 = min(t_end, milestones[i+1])
            if s1 > s0:
                rate = self.get_elixir_rate(s0)
                elixir_produced += (s1 - s0) * rate

        self.user_elixir += elixir_produced
        if self.user_elixir > 10.0:
            self.user_leaked_elixir += (self.user_elixir - 10.0)
            self.user_elixir = 10.0

        self.opp_elixir += elixir_produced
        if self.opp_elixir > 10.0:
            self.opp_leaked_elixir += (self.opp_elixir - 10.0)
            self.opp_elixir = 10.0

        self.current_time = new_t

    def play_card(self, player: str, card_name: str, cost: float) -> List[str]:
        if player == "user":
            h = list(self.user_hand)
            self.user_elixir = max(0.0, self.user_elixir - cost)
            if card_name in self.user_hand:
                idx = self.user_hand.index(card_name)
                next_c = self.user_queue.pop(0) if self.user_queue else card_name
                self.user_hand[idx] = next_c
                self.user_queue.append(card_name)
            elif self.user_queue and card_name in self.user_queue:
                self.user_queue.remove(card_name)
                next_c = self.user_hand.pop(0) if self.user_hand else card_name
                self.user_hand.append(card_name)
                self.user_queue.append(next_c)
            return h
        else:
            h = list(self.opp_hand)
            self.opp_elixir = max(0.0, self.opp_elixir - cost)
            if card_name in self.opp_hand:
                idx = self.opp_hand.index(card_name)
                next_c = self.opp_queue.pop(0) if self.opp_queue else card_name
                self.opp_hand[idx] = next_c
                self.opp_queue.append(card_name)
            elif self.opp_queue and card_name in self.opp_queue:
                self.opp_queue.remove(card_name)
                next_c = self.opp_hand.pop(0) if self.opp_hand else card_name
                self.opp_hand.append(card_name)
                self.opp_queue.append(next_c)
            return h


class ClashMatchReviewer:
    """
    Stockfish / CAPS2-Style Advanced Tactical Evaluation Engine for Clash Royale.
    Implements:
    1. State space S_t and CardCycleTracker (4-card active hand + 4-card FIFO rotation queue).
    2. Full Chess.com-style taxonomy (Brilliant !!, Great !, Best [BEST], Inaccuracy ?!, Mistake ?, Blunder ??).
    3. Four spatial tactical blunders (Placement Blunder, Spell-Value Blunder, Opposite-Lane Neglect, Critical Elixir Leak).
    4. CAPS2 exponential accuracy formula with criticality weighting (1.5x in 2x/3x or tower < 1000 HP).
    """
    WIN_CONDITIONS = {
        "Hog Rider", "Goblin Barrel", "Giant", "Golem", "Balloon", "Battle Ram", "Royal Hogs",
        "Graveyard", "Lava Hound", "Ram Rider", "Goblin Giant", "Wall Breakers", "Miner", "Mortar",
        "X-Bow", "Elixir Golem"
    }

    WIN_CONDITION_HARD_COUNTERS = {
        "Hog Rider": ["Cannon", "Tesla", "Tornado", "Mini P.E.K.K.A.", "Bomb Tower", "Hunter"],
        "Goblin Barrel": ["The Log", "Arrows", "Barbarian Barrel", "Zap", "Giant Snowball"],
        "Balloon": ["Rocket", "Hunter", "Musketeer", "Tesla", "Tornado", "Archers", "Inferno Tower"],
        "Giant": ["Inferno Tower", "Inferno Dragon", "Mini P.E.K.K.A.", "P.E.K.K.A", "Cannon"],
        "Golem": ["Inferno Tower", "Inferno Dragon", "P.E.K.K.A", "Mini P.E.K.K.A."],
        "Battle Ram": ["Cannon", "Tesla", "The Log", "Electro Wizard", "Mini P.E.K.K.A."],
        "Royal Hogs": ["Bomb Tower", "Fireball", "Mega Knight", "Valkyrie", "Wizard"],
        "Graveyard": ["Poison", "Archers", "Valkyrie", "Dart Goblin", "Mother Witch"]
    }

    HEAVY_SPELLS = {"Fireball", "Poison", "Rocket", "Lightning", "Void"}

    def __init__(self, physics_engine: ClashPhysicsEngine):
        self.engine = physics_engine
        self.db = physics_engine.db

    @staticmethod
    def calculate_caps2_accuracy(lost_value: float, trophy_multiplier: float = 1.0) -> float:
        """
        Chess.com CAPS2 Exponential Accuracy Formula:
        Acc_i = max(0.0, 103.1668 * exp(-0.22 * lost_value * trophy_multiplier) - 3.1669)
        """
        raw = 103.1668 * math.exp(-0.22 * max(0.0, lost_value) * trophy_multiplier) - 3.1669
        return max(0.0, min(100.0, raw))

    def analyze_match(self, match_data: dict, player_trophies: int = 6000) -> dict:
        events = match_data.get("events", [])
        player_crowns = match_data.get("player_crowns", 0)
        opponent_crowns = match_data.get("opponent_crowns", 0)
        duration = match_data.get("duration_seconds", 180.0)
        player_trophies = match_data.get("player_trophies", player_trophies)
        official_leaked = float(match_data.get("player_elixir_leaked", 0.0) or 0.0)

        # Trophy-based analytical rigor multiplier
        if player_trophies < 4000:
            skill_factor = 0.70
        elif player_trophies < 7000:
            skill_factor = 0.85
        elif player_trophies < 9000:
            skill_factor = 1.00
        else:
            skill_factor = 1.15

        # Configure initial card cycles
        user_deck = match_data.get("player_deck", [])
        opp_deck = match_data.get("opponent", {}).get("deck", []) if isinstance(match_data.get("opponent"), dict) else []
        cycle_tracker = CardCycleTracker(user_deck, opp_deck)

        leak_records = []
        blunders = []
        mistakes = []
        inaccuracies = []
        brilliant_moves = []
        great_moves = []
        best_moves = []
        eval_timeline = []

        total_decisions = 0
        weighted_acc_sum = 0.0
        total_weight = 0.0

        # Track allied Princess Towers
        user_left_hp = 3052
        user_right_hp = 3052

        # 1. Macro-analysis for extreme defeat
        is_hard_loss_3 = (player_crowns == 0 and opponent_crowns >= 3)
        is_hard_loss_2 = (player_crowns == 0 and opponent_crowns == 2)
        if is_hard_loss_3:
            blunders.append({
                "time": duration,
                "type": "DEFENSIVE_COLLAPSE",
                "card_played": "King Tower",
                "description": "Total Defensive Collapse (0 - 3 Defeat): All three towers lost without scoring a single crown."
            })
        elif is_hard_loss_2:
            blunders.append({
                "time": duration,
                "type": "DEFENSIVE_FAILURE",
                "card_played": "Princess Towers",
                "description": "Severe Defensive Failure (0 - 2 Defeat): Two towers conceded with zero counter-push crown response."
            })

        # Process events chronologically
        for ev in events:
            t = ev.get("time", ev.get("t", 0.0))
            cycle_tracker.advance_time(t)

            # Track tower damage for criticality weighting
            if ev.get("tower_damage"):
                td = ev["tower_damage"]
                if td.get("target") == "user_left":
                    user_left_hp = max(0, user_left_hp - td.get("amount", 0))
                elif td.get("target") == "user_right":
                    user_right_hp = max(0, user_right_hp - td.get("amount", 0))

            is_user = ev.get("player") == "user" or ev.get("is_user", False)
            card_name = ev.get("card", "")
            cost = ev.get("cost", 3)

            if not is_user:
                cycle_tracker.play_card("opponent", card_name, cost)
                continue

            # Player move
            total_decisions += 1
            hand = ev.get("hand") or list(cycle_tracker.user_hand)
            opp_hand = ev.get("opp_hand") or list(cycle_tracker.opp_hand)
            target_enemy = ev.get("target_attacker")
            tile = ev.get("tile", (9.0, 14.0))
            enemy_x = ev.get("enemy_lane_x", 3.5 if tile[0] < 9 else 14.5)

            cycle_tracker.play_card("user", card_name, cost)

            # Decision criticality
            is_critical = (t >= 120.0) or (min(user_left_hp, user_right_hp) < 1000)
            weight = 1.5 if is_critical else 1.0

            # 2. Elixir Leak
            time_at_cap = ev.get("seconds_at_cap", 0.0)
            leaked_elixir = ev.get("leaked_elixir", 0.0)
            if time_at_cap > 1.0 and leaked_elixir <= 0.0:
                rate = CardCycleTracker.get_elixir_rate(t)
                leaked_elixir = round(time_at_cap * rate, 2)

            is_critical_leak = (leaked_elixir >= 3.0 or time_at_cap >= 7.0)

            if time_at_cap > 1.0 or leaked_elixir > 0.0:
                leak_records.append({"time": t, "seconds_at_cap": time_at_cap, "leaked_elixir": leaked_elixir})
                if is_critical_leak:
                    blunders.append({
                        "time": t, "type": "ELIXIR_LEAK_BLUNDER", "card_played": "Elixir Bar",
                        "lost_value": 3.0,
                        "description": f"Massive Resource Leak ({leaked_elixir} drops wasted): Sat at 10.0 elixir cap for {time_at_cap}s without defending."
                    })
                elif leaked_elixir >= 1.5:
                    mistakes.append({
                        "time": t, "type": "MISTAKE", "card_played": "Elixir Bar",
                        "lost_value": round(leaked_elixir, 2),
                        "description": f"Severe Passive Leak: {leaked_elixir} drops wasted ({time_at_cap}s at max cap)."
                    })
                elif leaked_elixir >= 0.8:
                    inaccuracies.append({
                        "time": t, "type": "INACCURACY", "card_played": "Elixir Bar",
                        "lost_value": round(leaked_elixir, 2),
                        "description": f"Minor elixir leak: {leaked_elixir} drops wasted."
                    })

            # 3. Spatial Blunders
            # 3.1 Placement Blunder (> 5.5 tiles attraction radius)
            played_card_meta = get_card(self.db, card_name)
            is_building = played_card_meta and played_card_meta.get("type") == "building"
            dist_to_threat = math.hypot(tile[0] - enemy_x, tile[1] - 16.0)
            is_placement_blunder = is_building and target_enemy and (dist_to_threat > 5.5)

            # 3.2 Spell-Value Blunder (< 2.5 tiles from Princess Tower)
            # Left tower: (3.5, 6.0), Right tower: (14.5, 6.0)
            dist_left_tower = math.hypot(tile[0] - 3.5, tile[1] - 6.0)
            dist_right_tower = math.hypot(tile[0] - 14.5, tile[1] - 6.0)
            min_tower_dist = min(dist_left_tower, dist_right_tower)
            card_elixir = played_card_meta.get("elixir", cost) if played_card_meta else cost
            opp_heavy_spells = [sp for sp in opp_hand if sp in self.HEAVY_SPELLS]
            is_spell_value_blunder = (min_tower_dist < 2.5) and (card_elixir >= 3) and (len(opp_heavy_spells) > 0) and not is_building

            # 3.3 Lane Blunder
            wrong_lane = (enemy_x < 9 and tile[0] > 11) or (enemy_x > 9 and tile[0] < 7)
            is_lane_blunder = wrong_lane and target_enemy and (card_elixir >= 4) and not is_building

            # 4. Expected Value Evaluation vs In-Hand Alternatives
            is_win_condition = card_name in self.WIN_CONDITIONS
            is_out_of_cycle_punish = False
            is_elixir_punish = False

            if is_win_condition:
                counters = self.WIN_CONDITION_HARD_COUNTERS.get(card_name, [])
                counter_in_opp_hand = any(c in opp_hand for c in counters)
                if counters and not counter_in_opp_hand:
                    is_out_of_cycle_punish = True
                if cycle_tracker.opp_elixir <= 2.0:
                    is_elixir_punish = True

            lost_value = 0.0
            best_hand_card = card_name
            sim_actual = None

            if is_placement_blunder:
                lost_value = 2.8
                desc_text = f"Building placed {round(dist_to_threat, 1)} tiles away (outside 5.5-tile sight radius). Threat bypassed {card_name}."
                blunders.append({
                    "time": t, "type": "PLACEMENT_BLUNDER", "category": "PLACEMENT_BLUNDER", "card_played": card_name,
                    "distance": round(dist_to_threat, 1),
                    "description": desc_text, "reason": desc_text
                })
            elif is_spell_value_blunder:
                lost_value = 2.7
                sp_name = opp_heavy_spells[0]
                desc_text = f"Deployed '{card_name}' within {round(min_tower_dist, 1)} tiles of Princess Tower while opponent held '{sp_name}' in hand."
                blunders.append({
                    "time": t, "type": "SPELL_VALUE_BLUNDER", "category": "SPELL_VALUE_BLUNDER", "card_played": card_name,
                    "distance": round(min_tower_dist, 1), "spell": sp_name,
                    "description": desc_text, "reason": desc_text
                })
            elif is_lane_blunder:
                lost_value = 2.6
                desc_text = f"Opposite-lane deployment: spent {card_elixir} elixir on the wrong side while '{target_enemy}' pushed undefended."
                blunders.append({
                    "time": t, "type": "LANE_BLUNDER", "category": "LANE_BLUNDER", "card_played": card_name,
                    "enemy_troop": target_enemy,
                    "description": desc_text, "reason": desc_text
                })
            elif is_critical_leak:
                lost_value = 3.0
            elif leaked_elixir >= 1.5:
                lost_value = round(leaked_elixir, 2)
            elif leaked_elixir >= 0.8:
                lost_value = round(leaked_elixir, 2)
            elif target_enemy:
                target_meta = get_card(self.db, target_enemy)
                is_minor_target = target_meta and target_meta.get("elixir", 3) <= 2

                if is_win_condition and (is_minor_target or is_out_of_cycle_punish or is_elixir_punish):
                    adv_actual = 2.5
                    best_hand_adv = 2.5
                else:
                    sim_actual = self.engine.simulate_troop_combat(card_name, target_enemy, with_tower_for_b=True)
                    adv_actual = sim_actual["elixir_advantage_for_a"] if sim_actual else 0.0
                    best_hand_adv = adv_actual

                    for alt_card in hand:
                        if alt_card == card_name: continue
                        c_alt_meta = get_card(self.db, alt_card)
                        if not c_alt_meta: continue

                        if c_alt_meta.get("type") in ["troop", "hero", "champion"]:
                            sim_alt = self.engine.simulate_troop_combat(alt_card, target_enemy, with_tower_for_b=True)
                            if sim_alt and sim_alt["elixir_advantage_for_a"] > best_hand_adv:
                                best_hand_adv = sim_alt["elixir_advantage_for_a"]
                                best_hand_card = alt_card
                        elif c_alt_meta.get("type") == "spell":
                            spell_alt = self.engine.simulate_spell(alt_card, target_enemy)
                            if spell_alt:
                                # If a cheap spell eliminates the direct threat (e.g., The Log vs Goblin Barrel),
                                # spending an expensive troop counts as an elixir inefficiency
                                alt_trade = spell_alt["elixir_trade"]
                                if spell_alt.get("kills_outright") and card_elixir > c_alt_meta.get("elixir", 2):
                                    alt_trade += (card_elixir - c_alt_meta.get("elixir", 2))
                                if alt_trade > best_hand_adv:
                                    best_hand_adv = alt_trade
                                    best_hand_card = alt_card

                    lost_value = round(max(0.0, best_hand_adv - adv_actual), 2)

                # Tactical Classification
                if lost_value >= 2.5:
                    blunders.append({
                        "time": t, "type": "TRADE_BLUNDER", "card_played": card_name,
                        "optimal_card": best_hand_card, "against": target_enemy, "lost_value": lost_value,
                        "description": f"Played '{card_name}' losing {lost_value} drops of expected value. Optimal play in hand was '{best_hand_card}'."
                    })
                elif lost_value >= 1.5:
                    mistakes.append({
                        "time": t, "type": "MISTAKE", "card_played": card_name,
                        "optimal_card": best_hand_card, "against": target_enemy, "lost_value": lost_value,
                        "description": f"Unfavorable trade with '{card_name}' (-{lost_value} drops). '{best_hand_card}' offered tighter defense."
                    })
                elif lost_value >= 0.8:
                    inaccuracies.append({
                        "time": t, "type": "INACCURACY", "card_played": card_name,
                        "optimal_card": best_hand_card, "against": target_enemy, "lost_value": lost_value,
                        "description": f"Minor inaccuracy: '{best_hand_card}' saved {lost_value} elixir drops."
                    })
                elif is_out_of_cycle_punish or is_elixir_punish:
                    brilliant_moves.append({
                        "time": t, "card": card_name,
                        "description": f"Brilliant Play: Punished with '{card_name}' ({'out of cycle' if is_out_of_cycle_punish else 'elixir advantage'})."
                    })
                elif sim_actual and adv_actual >= 2.0 and sim_actual.get("residual_hp_pct", 0) >= 40.0:
                    great_moves.append({
                        "time": t, "card": card_name, "against": target_enemy,
                        "advantage": adv_actual, "residual_hp": sim_actual.get("residual_hp_pct", 0),
                        "description": f"Great Play (+{adv_actual} drops): Clean defense preserving a live counter-push."
                    })
                else:
                    best_moves.append({"time": t, "card": card_name})
            else:
                if is_out_of_cycle_punish or is_elixir_punish:
                    brilliant_moves.append({
                        "time": t, "card": card_name,
                        "description": f"Brilliant Play: Punished with '{card_name}' ({'opponent counter out of cycle' if is_out_of_cycle_punish else 'opponent <= 2 elixir'})."
                    })
                else:
                    best_moves.append({"time": t, "card": card_name})

            # Individual decision accuracy via CAPS2 formula
            decision_acc = self.calculate_caps2_accuracy(lost_value, trophy_multiplier=skill_factor)
            weighted_acc_sum += decision_acc * weight
            total_weight += weight

            # Tactical advantage delta_v for continuous timeline graph
            is_bld = any(b["time"] == t for b in blunders)
            is_brl = any(br["time"] == t for br in brilliant_moves)
            delta_v = round(min(5.0, max(-5.0, (cycle_tracker.user_elixir - cycle_tracker.opp_elixir) * 0.5 + (1.5 if is_brl else (-2.5 if is_bld else 0.0)))), 2)

            eval_timeline.append({
                "time": t,
                "t": t,
                "delta_v": delta_v,
                "advantage": delta_v,
                "blunder": is_bld,
                "brilliant": is_brl,
                "card": card_name,
                "lost_value": lost_value,
                "desc": f"{card_name} ({'BLUNDER' if is_bld else ('BRILLIANT' if is_brl else 'OK')})"
            })

        # 5. Final Weighted CAPS2 Accuracy
        if total_weight > 0.0:
            raw_acc = weighted_acc_sum / total_weight
        else:
            raw_acc = 88.0

        # Adaptive adjustment by trophy bracket and crowns
        if is_hard_loss_3:
            tactical_accuracy = round(max(15.0, min(28.0, raw_acc * 0.35)), 1)
        elif is_hard_loss_2:
            tactical_accuracy = round(max(25.0, min(52.0, raw_acc * 0.65)), 1)
        else:
            crown_adj = (player_crowns - opponent_crowns) * 2.0
            leak_penalty = min(8.0, official_leaked * 0.8)
            final_score = raw_acc + crown_adj - leak_penalty
            tactical_accuracy = round(max(20.0, min(99.0, final_score)), 1)

        return {
            "tactical_accuracy_pct": tactical_accuracy,
            "caps2_accuracy": round(raw_acc, 1),
            "summary": {
                "total_decisiones": total_decisions,
                "total_decisions": total_decisions,
                "brilliant_moves": len(brilliant_moves),
                "great_moves": len(great_moves),
                "best_moves": len(best_moves),
                "good_moves": len(best_moves) + len(great_moves),
                "inaccuracies": len(inaccuracies),
                "mistakes": len(mistakes),
                "blunders": len(blunders),
                "elixir_leaks": len(leak_records)
            },
            "blunders": blunders,
            "mistakes": mistakes,
            "inaccuracies": inaccuracies,
            "brilliant_moves": brilliant_moves,
            "great_moves": great_moves,
            "best_moves": best_moves,
            "leaks": leak_records,
            "eval_timeline": eval_timeline
        }

