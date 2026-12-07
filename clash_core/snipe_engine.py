from itertools import combinations
from typing import Dict, List, Optional, Any, Tuple
import numpy as np

from .embeddings import Card2VecEngine
from .physics import ClashPhysicsEngine
from .data_loader import get_card


class TacticalSnipeRecommender:
    """
    Competitive Intelligence, Player Scouting, and Hard-Counter Snipe Engine.

    Combines Card2VecEngine 16D latent space with the deterministic ClashPhysicsEngine
    simulator to:
    1. Audit a specific target player's deck and card rotation habits.
    2. Detect structural deck vulnerabilities (weak anti-air, no reset, slow cycle, etc.).
    3. Rank top Hard-Counter decks and archetypes with expected win rates and gameplans.
    4. Recommend surgical single-card Tech Swaps for the user's current deck.
    """

    META_SNIPE_CATALOG: List[Dict[str, Any]] = [
        {
            "id": "lavaloon_lightning",
            "name": "LavaLoon Lightning (Air Dominance)",
            "archetype": "Air Beatdown",
            "tower_troop": "Dagger Duchess",
            "cards": ["Lava Hound", "Balloon", "Mega Minion", "Skeleton Dragons", "Barbarians", "Lightning", "Zap", "Tombstone"],
            "win_condition": "Balloon",
            "primary_strengths": ["100% air offense", "Lightning destroys defensive buildings and glass anti-air", "Immune to pure ground attacks"]
        },
        {
            "id": "splashyard_bowler",
            "name": "Splashyard Bowler Control (Anti-Ground & Anti-Bait)",
            "archetype": "Graveyard Control",
            "tower_troop": "Cannoneer",
            "cards": ["Graveyard", "Bowler", "Baby Dragon", "Knight", "Tornado", "Poison", "Tombstone", "Barbarian Barrel"],
            "win_condition": "Graveyard",
            "primary_strengths": ["Triple splash shuts down any swarm or bridge push", "Bowler shuts down Hog Rider and Battle Ram", "Poison + Tornado clears support troops"]
        },
        {
            "id": "logbait_inferno_rocket",
            "name": "Classic Log Bait Inferno Rocket (Cycle Punish & Anti-Tank)",
            "archetype": "Log Bait / Spell Bait",
            "tower_troop": "Princess Tower",
            "cards": ["Goblin Barrel", "Princess", "Knight", "Goblin Gang", "Inferno Tower", "Rocket", "The Log", "Ice Spirit"],
            "win_condition": "Goblin Barrel",
            "primary_strengths": ["Inferno Tower melts Golem, Giant, and P.E.K.K.A", "Overwhelms single-small-spell decks", "Guaranteed Rocket cycle finish"]
        },
        {
            "id": "pekka_bridgespam_poison",
            "name": "P.E.K.K.A Bridge Spam Poison (Anti-Beatdown & Dual Pressure)",
            "archetype": "Bridge Spam",
            "tower_troop": "Dagger Duchess",
            "cards": ["P.E.K.K.A", "Battle Ram", "Bandit", "Royal Ghost", "Electro Wizard", "Magic Archer", "Poison", "Zap"],
            "win_condition": "Battle Ram",
            "primary_strengths": ["P.E.K.K.A annihilates ground tanks and Mega Knight", "Lethal opposite-lane punish whenever opponent invests in back", "Double electric reset"]
        },
        {
            "id": "hog_eq_firecracker",
            "name": "Hog Earthquake Tesla 2.8 (Anti-Building & Ultra-Fast Cycle)",
            "archetype": "Fast Cycle",
            "tower_troop": "Princess Tower",
            "cards": ["Hog Rider", "Earthquake", "Tesla", "Firecracker", "Knight", "The Log", "Skeletons", "Ice Spirit"],
            "win_condition": "Hog Rider",
            "primary_strengths": ["Out-cycles any heavy beatdown deck", "Earthquake demolishes Cannon, Tesla, and Huts", "Low-cost elastic defense"]
        },
        {
            "id": "recruits_hogs_split",
            "name": "Royal Recruits & Royal Hogs Split (Dual-Lane Overload)",
            "archetype": "Split-Lane",
            "tower_troop": "Princess Tower",
            "cards": ["Royal Hogs", "Royal Recruits", "Flying Machine", "Goblin Cage", "Barbarian Barrel", "Fireball", "Electro Spirit", "Archers"],
            "win_condition": "Royal Hogs",
            "primary_strengths": ["Forces simultaneous defense on both lanes", "Punishes decks lacking heavy splash damage", "Flying Machine snipes center buildings"]
        },
        {
            "id": "golem_edragon_beatdown",
            "name": "Golem Electro Dragon Tornado (Double-Elixir Crush)",
            "archetype": "Heavy Beatdown",
            "archetype_tag": "Beatdown",
            "tower_troop": "Cannoneer",
            "cards": ["Golem", "Electro Dragon", "Baby Dragon", "Mini P.E.K.K.A.", "Lumberjack", "Tornado", "Lightning", "Barbarian Barrel"],
            "win_condition": "Golem",
            "primary_strengths": ["Electro Dragon + Tornado neutralizes entire defensive clusters", "Unstoppable against cycle decks without Inferno Tower", "Lightning clears defensive structures"]
        },
        {
            "id": "mortar_miner_poison",
            "name": "Mortar Miner Poison Control (Defensive Siege)",
            "archetype": "Siege / Control",
            "tower_troop": "Princess Tower",
            "cards": ["Mortar", "Miner", "Poison", "Musketeer", "Knight", "The Log", "Skeletons", "Bats"],
            "win_condition": "Mortar",
            "primary_strengths": ["Applies tower pressure without crossing the bridge", "Hard-counters Hog Rider and Spell Bait with double defense", "Reliable Miner + Poison chip"]
        }
    ]

    DUEL_VARIANT_CATALOG: List[Dict[str, Any]] = [
        {
            "id": "xbow_tesla_cycle",
            "name": "X-Bow 3.0 Siege Cycle (Precision Siege)",
            "archetype": "Siege",
            "tower_troop": "Princess Tower",
            "cards": ["X-Bow", "Tesla", "Archers", "Knight", "Fireball", "The Log", "Skeletons", "Ice Spirit"],
            "win_condition": "X-Bow",
            "primary_strengths": ["Full bridge lock with Tesla + X-Bow", "Fireball cycle closing power", "Cheap continuous defense"]
        },
        {
            "id": "giant_double_prince",
            "name": "Giant Double Prince Beatdown (Dual Ground Pressure)",
            "archetype": "Beatdown",
            "tower_troop": "Dagger Duchess",
            "cards": ["Giant", "Prince", "Dark Prince", "Mega Minion", "Electro Wizard", "Zap", "Fireball", "Miner"],
            "win_condition": "Giant",
            "primary_strengths": ["Double charge crushes light cycle structures", "Electro Wizard resets Inferno Towers", "Miner punishes Collectors and backline support"]
        },
        {
            "id": "elixir_golem_edrag_tornado",
            "name": "Elixir Golem E-Dragon Tornado (Chain Avalanche)",
            "archetype": "Beatdown",
            "tower_troop": "Cannoneer",
            "cards": ["Elixir Golem", "Electro Dragon", "Baby Dragon", "Lumberjack", "Tornado", "Arrows", "Bats", "Goblin Cage"],
            "win_condition": "Elixir Golem",
            "primary_strengths": ["Massive 3-elixir beatdown push with chain stun", "Arrows + Tornado sweeps swarm defenses", "Goblin Cage generates immediate counter-push"]
        },
        {
            "id": "ram_rider_mk_snowball",
            "name": "Ram Rider Mega Knight Bridge Spam (Air/Ground Control)",
            "archetype": "Bridge Spam",
            "tower_troop": "Dagger Duchess",
            "cards": ["Ram Rider", "Mega Knight", "Bandit", "Royal Ghost", "Inferno Dragon", "Magic Archer", "Giant Snowball", "Arrows"],
            "win_condition": "Ram Rider",
            "primary_strengths": ["Mega Knight halts split pushes", "Giant Snowball + Ram Rider guarantees tower connections", "Inferno Dragon melts tanks"]
        }
    ]

    def __init__(self, db: Dict[str, Any], physics: ClashPhysicsEngine):
        self.db = db
        self.physics = physics

    def analyze_target_vulnerabilities(
        self,
        target_deck: List[str],
        target_battles: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Analyzes the target player's deck and recent battle history to identify tactical blind spots.
        """
        clean_deck = [c.replace("Hero ", "").strip() for c in target_deck[:8]]
        if not clean_deck:
            clean_deck = ["Knight", "Musketeer", "Hog Rider", "The Log", "Fireball", "Cannon", "Skeletons", "Ice Spirit"]

        arch_info = Card2VecEngine.classify_deck_archetype(clean_deck)
        synergy_info = Card2VecEngine.evaluate_deck_synergy(clean_deck)
        matrix = np.array([Card2VecEngine.get_card_vector(c) for c in clean_deck])

        # Compute average elixir cost
        costs = []
        for c in clean_deck:
            c_obj = get_card(self.db, c)
            costs.append(float(c_obj.get("elixir", 3.5)) if c_obj else 3.5)
        avg_elixir = round(sum(costs) / max(1, len(costs)), 2)

        # Measure target defensive capabilities in latent space
        air_def_sum = float(np.sum(matrix[:, 9]))
        splash_sum = float(np.sum(matrix[:, 5]))
        building_max = float(np.max(matrix[:, 6]))
        small_spell_sum = float(np.sum(matrix[:, 7]))
        heavy_spell_max = float(np.max(matrix[:, 8]))
        tank_killer_max = float(np.max(matrix[:, 2]))
        swarm_sum = float(np.sum(matrix[:, 4]))
        reset_stun_sum = float(np.sum(matrix[:, 14]))

        weaknesses = []
        vulnerability_tags = []

        if air_def_sum < 1.15:
            weaknesses.append({
                "vector": "Deficient Air Defense",
                "severity": "CRITICAL",
                "detail": "Very few reliable anti-air units. Highly vulnerable to LavaLoon or Balloon + Lightning/Rage."
            })
            vulnerability_tags.append("WEAK_AIR_DEFENSE")

        if building_max < 0.35:
            weaknesses.append({
                "vector": "No Defensive Building",
                "severity": "HIGH",
                "detail": "Lacks a defensive structure to kite tanks, Hog Rider, or Royal Hogs."
            })
            vulnerability_tags.append("NO_BUILDING")
        else:
            weaknesses.append({
                "vector": "Central Building Dependency",
                "severity": "MEDIUM",
                "detail": "Defense relies on a static structure; vulnerable to Earthquake or Lightning."
            })
            vulnerability_tags.append("BUILDING_DEPENDENT")

        if splash_sum < 1.10:
            weaknesses.append({
                "vector": "Low Splash Damage",
                "severity": "HIGH",
                "detail": "Struggles to clear split pushes (Recruits + Royal Hogs) or swarm stacking (Graveyard / Bait)."
            })
            vulnerability_tags.append("LOW_SPLASH")

        if tank_killer_max < 0.45:
            weaknesses.append({
                "vector": "Lack of Tank Killer (Pure DPS)",
                "severity": "HIGH",
                "detail": "Missing P.E.K.K.A, Mini P.E.K.K.A., or Inferno Tower to halt heavy Golem or Giant pushes."
            })
            vulnerability_tags.append("LOW_TANK_DPS")

        if small_spell_sum < 0.45:
            weaknesses.append({
                "vector": "Light Spell Scarcity",
                "severity": "HIGH",
                "detail": "Vulnerable to Goblin Barrel, Princess, and Spell Bait pressure."
            })
            vulnerability_tags.append("WEAK_VS_BAIT")

        if avg_elixir >= 3.9:
            weaknesses.append({
                "vector": "Slow Cycle & High Cost",
                "severity": "MEDIUM",
                "detail": f"Average elixir cost of {avg_elixir}; easy to out-cycle in single elixir."
            })
            vulnerability_tags.append("SLOW_CYCLE")

        if reset_stun_sum < 0.45:
            weaknesses.append({
                "vector": "No Reliable Electric Reset",
                "severity": "MEDIUM",
                "detail": "Enemy Inferno Tower or Inferno Dragon can melt troops without interruption."
            })
            vulnerability_tags.append("NO_RESET")

        # Evaluate historical deck consistency (One-Trick Index)
        one_trick_pct = 100.0
        if target_battles and len(target_battles) >= 2:
            same_deck_cnt = 0
            base_set = set(clean_deck)
            for b in target_battles:
                b_deck = b.get("player_deck", [])
                if not b_deck or len(set(b_deck).intersection(base_set)) >= 6:
                    same_deck_cnt += 1
            one_trick_pct = round((same_deck_cnt / len(target_battles)) * 100.0, 1)

        return {
            "target_deck": clean_deck,
            "avg_elixir": avg_elixir,
            "primary_archetype": arch_info["primary_archetype"],
            "archetype_confidence_pct": arch_info["confidence_pct"],
            "synergy_score": synergy_info["synergy_score"],
            "one_trick_predictability_pct": one_trick_pct,
            "weaknesses": weaknesses,
            "vulnerability_tags": vulnerability_tags,
            "defense_metrics": {
                "air_defense_index": round(air_def_sum, 2),
                "splash_control_index": round(splash_sum, 2),
                "tank_dps_index": round(tank_killer_max, 2),
                "building_presence": round(building_max, 2)
            }
        }

    def _evaluate_catalog_against_target(
        self,
        catalog: List[Dict[str, Any]],
        target_deck: List[str],
        scouting: Dict[str, Any],
        target_win_con: str
    ) -> List[Dict[str, Any]]:
        vuln_tags = set(scouting["vulnerability_tags"])
        target_arch = scouting["primary_archetype"]
        ranked_counters = []

        for candidate in catalog:
            cand_cards = candidate["cards"]
            cand_id = candidate["id"]

            score = 52.0
            reasons = []

            if cand_id == "lavaloon_lightning":
                if "WEAK_AIR_DEFENSE" in vuln_tags:
                    score += 16.5
                    reasons.append("Critically exploits target's weak air defense with Lava Hound + Balloon.")
                if "BUILDING_DEPENDENT" in vuln_tags:
                    score += 5.5
                    reasons.append("Lightning removes defensive building and anti-air support simultaneously.")

            if cand_id == "splashyard_bowler":
                if "Hog Rider" in target_deck or "Battle Ram" in target_deck or "Royal Hogs" in target_deck:
                    score += 14.0
                    reasons.append(f"Bowler + Tombstone completely neutralize their win condition ({target_win_con}) while generating counter-push.")
                if "Log Bait" in target_arch or "Fast Cycle" in target_arch:
                    score += 7.5
                    reasons.append("Triple splash (Bowler, Baby Dragon, Tornado) shuts down cycle chip damage.")

            if cand_id == "logbait_inferno_rocket":
                if "NO_RESET" in vuln_tags or "Beatdown" in target_arch:
                    score += 13.5
                    reasons.append("Inferno Tower melts heavy tanks unopposed without reliable reset spells.")
                if "WEAK_VS_BAIT" in vuln_tags or "SLOW_CYCLE" in target_arch:
                    score += 9.0
                    reasons.append("Out-cycles their sole small spell answer with repeated Goblin Barrels.")

            if cand_id == "pekka_bridgespam_poison":
                if "Golem" in target_deck or "Giant" in target_deck or "Mega Knight" in target_deck or "Goblin Giant" in target_deck:
                    score += 15.0
                    reasons.append("P.E.K.K.A shreds their main tank on defense and forces massive elixir responses.")
                if "SLOW_CYCLE" in vuln_tags:
                    score += 6.5
                    reasons.append("Punishes opposite lane with Bandit / Battle Ram whenever elixir is invested in back.")

            if cand_id == "hog_eq_firecracker":
                if "BUILDING_DEPENDENT" in vuln_tags:
                    score += 13.0
                    reasons.append("Earthquake demolishes defensive buildings guaranteeing Hog Rider hits.")
                if scouting["avg_elixir"] >= 3.6:
                    score += 8.0
                    reasons.append(f"2.8 rotation cleanly out-cycles opponent's {scouting['avg_elixir']} average elixir.")

            if cand_id == "recruits_hogs_split":
                if "LOW_SPLASH" in vuln_tags or "NO_BUILDING" in vuln_tags:
                    score += 14.5
                    reasons.append("Dual-lane split attack overwhelms defenses lacking splash damage or buildings.")
                if "Control" in target_arch or "Siege" in target_arch:
                    score += 7.0
                    reasons.append("Royal Recruits block Siege setups and pressure both towers simultaneously.")

            if cand_id == "golem_edragon_beatdown":
                if "LOW_TANK_DPS" in vuln_tags:
                    score += 15.5
                    reasons.append("Target lacks sufficient single-target DPS to stop a Golem + Electro Dragon push.")
                if "Fast Cycle" in target_arch and "Inferno Tower" not in target_deck:
                    score += 6.0
                    reasons.append("Absorbs early chip and overwhelms in 2x elixir with Tornado + Lightning.")

            if cand_id == "mortar_miner_poison":
                if "Hog Rider" in target_deck or "Log Bait" in target_arch:
                    score += 12.5
                    reasons.append("Defensive Mortar pulls their win condition while Miner + Poison chips tower.")

            if cand_id == "xbow_tesla_cycle":
                if "NO_BUILDING" in vuln_tags or "Log Bait" in target_arch:
                    score += 11.5
                    reasons.append("X-Bow + Tesla punishes lack of distraction tanks and finishes via Fireball cycle.")

            if cand_id == "giant_double_prince":
                if "LOW_SPLASH" in vuln_tags or "BUILDING_DEPENDENT" in vuln_tags:
                    score += 12.0
                    reasons.append("Double Prince smashes light ground defenses while Electro Wizard resets Inferno Tower.")

            if cand_id == "elixir_golem_edrag_tornado":
                if "LOW_TANK_DPS" in vuln_tags or "WEAK_AIR_DEFENSE" in vuln_tags:
                    score += 13.0
                    reasons.append("Elixir Golem + Electro Dragon snowball collapses low-DPS defenses.")

            if cand_id == "ram_rider_mk_snowball":
                if "WEAK_VS_BAIT" in vuln_tags or "Hog Rider" in target_deck or "Royal Hogs" in target_deck:
                    score += 12.5
                    reasons.append("Mega Knight crushes bridge pushes while Ram Rider + Giant Snowball break through relentlessly.")

            favorable_duels = []
            for cand_c in cand_cards:
                for tgt_c in target_deck[:5]:
                    sim = self.physics.simulate_troop_combat(cand_c, tgt_c, with_tower_for_b=True)
                    if sim and sim["winner"] == cand_c and sim["elixir_advantage_for_a"] >= 1.5:
                        favorable_duels.append(
                            f"{cand_c} wins 1v1 duel vs {tgt_c} (+{sim['elixir_advantage_for_a']} elixir advantage)"
                        )
                        score += 0.6
                        break

            win_rate_est = round(min(78.5, max(53.5, score)), 1)
            if win_rate_est >= 70.0:
                grade = "ABSOLUTE HARD COUNTER (OPTIMAL SNIPE)"
            elif win_rate_est >= 62.0:
                grade = "CLEAR ARCHETYPE ADVANTAGE"
            else:
                grade = "FAVORABLE MATCHUP"

            if not reasons:
                reasons.append(f"Balanced structure with favorable defensive answers against {target_win_con}.")

            gameplan = {
                "single_elixir_plan": (
                    f"Play passively in 1x to map their {target_win_con} rotation. "
                    f"Hold your primary defensive card exclusively as a direct counter to build elixir leads."
                ),
                "double_elixir_plan": (
                    f"Launch sustained pressure with {candidate['win_condition']}. "
                    f"Exploit how their archetype ({target_arch}) breaks down against {candidate['primary_strengths'][0].lower()}."
                ),
                "key_card_to_track": f"Track their {target_win_con} and primary counter spell before committing elixir at the bridge."
            }

            ranked_counters.append({
                "id": cand_id,
                "name": candidate["name"],
                "archetype": candidate["archetype"],
                "tower_troop": candidate["tower_troop"],
                "cards": cand_cards,
                "win_condition": candidate["win_condition"],
                "expected_win_rate_pct": win_rate_est,
                "dominance_grade": grade,
                "snipe_reasons": reasons[:3],
                "favorable_physical_duels": favorable_duels[:3],
                "tactical_gameplan": gameplan
            })

        ranked_counters.sort(key=lambda x: x["expected_win_rate_pct"], reverse=True)
        return ranked_counters

    def recommend_target_bans(
        self,
        target_deck: List[str],
        target_battles: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Computes which target card yields maximum ban impact in CRL / Tournament formats:
        Simulates synergy collapse upon removal, weights structural role criticality,
        and checks replacement scarcity via Card2VecEngine.
        """
        clean_deck = [c.replace("Hero ", "").strip() for c in target_deck[:8]]
        if not clean_deck:
            clean_deck = ["Knight", "Musketeer", "Hog Rider", "The Log", "Fireball", "Cannon", "Skeletons", "Ice Spirit"]

        base_synergy = Card2VecEngine.evaluate_deck_synergy(clean_deck)["synergy_score"]
        ban_impacts = []

        for card in clean_deck:
            reduced_deck = [x for x in clean_deck if x != card]
            reduced_synergy = Card2VecEngine.evaluate_deck_synergy(reduced_deck)["synergy_score"]
            synergy_drop = round(max(0.0, base_synergy - reduced_synergy), 1)

            vec = Card2VecEngine.get_card_vector(card)
            wc_weight = float(vec[0]) * 42.0
            tk_weight = float(vec[2]) * 16.0
            air_weight = float(vec[9]) * 14.0
            bld_weight = float(vec[6]) * 16.0
            role_criticality = wc_weight + max(tk_weight, air_weight, bld_weight)

            subs = Card2VecEngine.find_substitutes(card, top_k=3, exclude_cards=clean_deck)
            best_sim = subs[0]["similarity_score"] if subs else 0.5
            replacement_difficulty = max(0.0, (1.0 - best_sim) * 32.0)

            priority_score = round(min(99.0, 22.0 + synergy_drop * 1.4 + role_criticality + replacement_difficulty), 1)

            if float(vec[0]) >= 0.65:
                role_tag = "Primary Win Condition"
            elif float(vec[6]) >= 0.70:
                role_tag = "Anchor Defensive Building"
            elif float(vec[9]) >= 0.70:
                role_tag = "Sole Air Defense"
            elif float(vec[2]) >= 0.75:
                role_tag = "Tank Killer (DPS)"
            else:
                role_tag = "Support / Cycle Spell"

            sub_names = [f"{s['card']} ({s['similarity_pct']}%)" for s in subs[:2]]
            ban_reason = (
                f"Banning '{card}' ({role_tag}) drops deck synergy by {synergy_drop:.1f} pts; "
                f"forced inferior substitutes: {', '.join(sub_names) if sub_names else 'no direct replacement'}."
            )

            ban_impacts.append({
                "card": card,
                "ban_priority_score": priority_score,
                "role_label": role_tag,
                "synergy_drop_pts": synergy_drop,
                "forced_substitutes": sub_names,
                "ban_reason": ban_reason
            })

        ban_impacts.sort(key=lambda x: x["ban_priority_score"], reverse=True)
        return {
            "base_synergy_score": base_synergy,
            "primary_keystone_ban": ban_impacts[0] if ban_impacts else None,
            "top_bans": ban_impacts[:3],
            "all_card_impacts": ban_impacts
        }

    def build_duel_snipe_lineup(
        self,
        target_profile: Dict[str, Any],
        target_battles: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Builds a CRL Best-of-3 Duel Lineup with 3 disjoint hard-counter decks
        sharing zero cards (strictly 24 unique cards).
        """
        target_deck = target_profile.get("currentDeck", ["Knight", "Musketeer", "Hog Rider", "The Log", "Fireball", "Cannon", "Skeletons", "Ice Spirit"])
        scouting = self.analyze_target_vulnerabilities(target_deck, target_battles)

        target_win_con = target_deck[0]
        best_wc_val = -1.0
        for c in target_deck:
            v = Card2VecEngine.get_card_vector(c)
            if v[0] > best_wc_val:
                best_wc_val = float(v[0])
                target_win_con = c

        full_catalog = self.META_SNIPE_CATALOG + self.DUEL_VARIANT_CATALOG
        all_scored = self._evaluate_catalog_against_target(full_catalog, target_deck, scouting, target_win_con)

        best_combo: Optional[Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]] = None
        best_sum_wr = -1.0
        for d1, d2, d3 in combinations(all_scored, 3):
            s1, s2, s3 = set(d1["cards"]), set(d2["cards"]), set(d3["cards"])
            if s1.isdisjoint(s2) and s1.isdisjoint(s3) and s2.isdisjoint(s3):
                tot = d1["expected_win_rate_pct"] + d2["expected_win_rate_pct"] + d3["expected_win_rate_pct"]
                if tot > best_sum_wr:
                    best_sum_wr = tot
                    best_combo = (d1, d2, d3)

        duel_decks = list(best_combo) if best_combo else all_scored[:3]
        unique_cards = {c for d in duel_decks for c in d["cards"]}
        is_disjoint = (len(duel_decks) == 3 and len(unique_cards) == 24)

        p1 = duel_decks[0]["expected_win_rate_pct"] / 100.0
        p2 = duel_decks[1]["expected_win_rate_pct"] / 100.0
        p3 = duel_decks[2]["expected_win_rate_pct"] / 100.0
        series_wr = (p1 * p2) + (p1 * (1.0 - p2) * p3) + ((1.0 - p1) * p2 * p3)

        return {
            "format": "CRL Best-of-3 Duel (24 Unique Cards / 0 Duplicates)",
            "is_strictly_disjoint": is_disjoint,
            "unique_card_count": len(unique_cards),
            "series_win_probability_pct": round(series_wr * 100.0, 1),
            "duel_decks": duel_decks
        }

    def generate_snipe_recommendations(
        self,
        target_profile: Dict[str, Any],
        target_battles: Optional[List[Dict[str, Any]]] = None,
        user_current_deck: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Generates a complete competitive Snipe report against a target player:
        - Structural vulnerability profile.
        - Top 3 Hard-Counter archetypes/decks with estimated win rate and tactical gameplan.
        - Single-card Tech Swap recommendations for the user's active deck.
        - Optimal CRL Ban (Keystone Ban) and 24-card disjoint CRL Bo3 Duel Lineup.
        """
        target_deck = target_profile.get("currentDeck", ["Knight", "Musketeer", "Hog Rider", "The Log", "Fireball", "Cannon", "Skeletons", "Ice Spirit"])
        scouting = self.analyze_target_vulnerabilities(target_deck, target_battles)
        vuln_tags = set(scouting["vulnerability_tags"])

        target_win_con = target_deck[0]
        best_wc_val = -1.0
        for c in target_deck:
            v = Card2VecEngine.get_card_vector(c)
            if v[0] > best_wc_val:
                best_wc_val = float(v[0])
                target_win_con = c

        ranked_counters = self._evaluate_catalog_against_target(
            self.META_SNIPE_CATALOG, target_deck, scouting, target_win_con
        )

        # 4. Single-card Tech Swap recommendations for user's active deck
        tech_swaps = []
        if user_current_deck and len(user_current_deck) >= 4:
            tech_candidates = [
                ("Earthquake", "BUILDING_DEPENDENT", "Destroys target's defensive structures and accelerates tower chip."),
                ("Lightning", "WEAK_AIR_DEFENSE", "Eliminates support troops (Musketeer, Wizard) and buildings in one strike."),
                ("Inferno Tower", "LOW_TANK_DPS", "Hard-stops any heavy tank or ground win condition."),
                ("Bowler", "LOW_SPLASH", "Shuts down ground swarm pushes and Hog Rider with knockback."),
                ("The Log", "WEAK_VS_BAIT", "Guarantees positive elixir trades vs Goblin Barrel and swarms."),
                ("Poison", "LOW_SPLASH", "Controls wide zones and melts support units behind tanks.")
            ]
            for tech_card, req_tag, reason_txt in tech_candidates:
                if tech_card not in user_current_deck:
                    subs = Card2VecEngine.find_substitutes(tech_card, top_k=8)
                    card_to_replace = user_current_deck[-1]
                    for s in subs:
                        if s["card"] in user_current_deck:
                            card_to_replace = s["card"]
                            break
                    bonus_wr = 6.5 if req_tag in vuln_tags else 3.5
                    tech_swaps.append({
                        "remove_card": card_to_replace,
                        "add_tech_card": tech_card,
                        "win_rate_boost": f"+{bonus_wr:.1f}%",
                        "tactical_reason": reason_txt
                    })
                    if len(tech_swaps) >= 3:
                        break

        ban_recs = self.recommend_target_bans(target_deck, target_battles)
        duel_lineup = self.build_duel_snipe_lineup(target_profile, target_battles)

        return {
            "target_name": target_profile.get("name", "Target Player"),
            "target_tag": target_profile.get("tag", "#TAG"),
            "target_trophies": target_profile.get("trophies", 9000),
            "target_tower_troop": target_profile.get("towerTroop", "Princess Tower"),
            "scouting_report": scouting,
            "top_snipe_decks": ranked_counters[:4],
            "tech_card_swaps": tech_swaps,
            "target_ban_recommendations": ban_recs,
            "crl_duel_lineup": duel_lineup
        }
