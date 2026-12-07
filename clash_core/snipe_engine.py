from itertools import combinations
from typing import Dict, List, Optional, Any, Tuple
import numpy as np

from .embeddings import Card2VecEngine
from .physics import ClashPhysicsEngine
from .data_loader import get_card


class TacticalSnipeRecommender:
    """
    Motor de Inteligencia Competitiva, Scouting de Jugadores y Recomendacion de Mazos Snipe (Hard-Counters).

    Combina el espacio vectorial de 16 dimensiones de Card2VecEngine con el simulador determinista
    ClashPhysicsEngine para:
    1. Auditar el mazo y habitos de rotacion de una persona especifica (Target Player).
    2. Detectar las vulnerabilidades estructurales de su mazo (defensa aerea, falta de reseteo, ciclo lento, etc.).
    3. Clasificar y ordenar el Top de Mazos y Arquetipos para hacerle Snipe con la mayor probabilidad de victoria.
    4. Recomendar sustituciones quirurgicas (Cartas Tech) sobre el propio mazo del usuario.
    """

    META_SNIPE_CATALOG: List[Dict[str, Any]] = [
        {
            "id": "lavaloon_lightning",
            "name": "LavaLoon Lightning (Dominio Aereo)",
            "archetype": "Beatdown Aereo",
            "tower_troop": "Dagger Duchess",
            "cards": ["Lava Hound", "Balloon", "Mega Minion", "Skeleton Dragons", "Barbarians", "Lightning", "Zap", "Tombstone"],
            "win_condition": "Balloon",
            "primary_strengths": ["Ataque 100% aereo", "Rayo anula estructuras y antiaereos de cristal", "Inmune a ataques terrestres puros"]
        },
        {
            "id": "splashyard_bowler",
            "name": "Splashyard Bowler Control (Anti-Terrestre & Anti-Bait)",
            "archetype": "Graveyard Control",
            "tower_troop": "Cannoneer",
            "cards": ["Graveyard", "Bowler", "Baby Dragon", "Knight", "Tornado", "Poison", "Tombstone", "Barbarian Barrel"],
            "win_condition": "Graveyard",
            "primary_strengths": ["Triple salpicadura neutraliza cualquier enjambre o puente", "Bowler detiene Montapuercos y Arietes", "Veneno + Tornado limpia soportes"]
        },
        {
            "id": "logbait_inferno_rocket",
            "name": "Log Bait Clasico Inferno Rocket (Castigo de Ciclo & Anti-Tanque)",
            "archetype": "Log Bait / Spell Bait",
            "tower_troop": "Princess Tower",
            "cards": ["Goblin Barrel", "Princess", "Knight", "Goblin Gang", "Inferno Tower", "Rocket", "The Log", "Ice Spirit"],
            "win_condition": "Goblin Barrel",
            "primary_strengths": ["Torre Infernal derrite Golem, Gigante y P.E.K.K.A", "Satura mazos con un solo hechizo ligero", "Cierre seguro de partida con Cohete"]
        },
        {
            "id": "pekka_bridgespam_poison",
            "name": "P.E.K.K.A Bridge Spam Poison (Anti-Beatdown & Presion Dual)",
            "archetype": "Bridge Spam",
            "tower_troop": "Dagger Duchess",
            "cards": ["P.E.K.K.A", "Battle Ram", "Bandit", "Royal Ghost", "Electro Wizard", "Magic Archer", "Poison", "Zap"],
            "win_condition": "Battle Ram",
            "primary_strengths": ["P.E.K.K.A aniquila tanques terrestres y Mega Caballero", "Castigo letal en ambos carriles al menor gasto rival", "Doble reseteo electrico"]
        },
        {
            "id": "hog_eq_firecracker",
            "name": "Hog Earthquake Tesla 2.8 (Anti-Estructuras & Ciclo Ultrarrapido)",
            "archetype": "Fast Cycle",
            "tower_troop": "Princess Tower",
            "cards": ["Hog Rider", "Earthquake", "Tesla", "Firecracker", "Knight", "The Log", "Skeletons", "Ice Spirit"],
            "win_condition": "Hog Rider",
            "primary_strengths": ["Supera en velocidad de rotacion a cualquier mazo pesado", "Terremoto destruye Canon, Tesla y Choza", "Defensa elastica de bajo coste"]
        },
        {
            "id": "recruits_hogs_split",
            "name": "Royal Recruits & Royal Hogs Split (Sobrecarga de Doble Carril)",
            "archetype": "Split-Lane",
            "tower_troop": "Princess Tower",
            "cards": ["Royal Hogs", "Royal Recruits", "Flying Machine", "Goblin Cage", "Barbarian Barrel", "Fireball", "Electro Spirit", "Archers"],
            "win_condition": "Royal Hogs",
            "primary_strengths": ["Fuerza a defender ambas lineas simultaneamente", "Castiga mazos sin dano de salpicadura pesado", "Maquina Voladora domina el centro"]
        },
        {
            "id": "golem_edragon_beatdown",
            "name": "Golem Electro Dragon Tornado (Aplastamiento en Doble Elixir)",
            "archetype": "Beatdown Pesado",
            "archetype_tag": "Beatdown",
            "tower_troop": "Cannoneer",
            "cards": ["Golem", "Electro Dragon", "Baby Dragon", "Mini P.E.K.K.A.", "Lumberjack", "Tornado", "Lightning", "Barbarian Barrel"],
            "win_condition": "Golem",
            "primary_strengths": ["Dragon Electrico + Tornado neutraliza defensas enteras", "Imparable contra mazos de ciclo sin Torre Infernal", "Rayo elimina estructuras defensivas"]
        },
        {
            "id": "mortar_miner_poison",
            "name": "Mortar Miner Poison Control (Asedio Defensivo)",
            "archetype": "Siege / Control",
            "tower_troop": "Princess Tower",
            "cards": ["Mortar", "Miner", "Poison", "Musketeer", "Knight", "The Log", "Skeletons", "Bats"],
            "win_condition": "Mortar",
            "primary_strengths": ["ataca desde tu propio lado de la arena sin cruzar el puente", "Anula Montapuercos y Cebo de Hechizos con doble defensa", "Desgaste garantizado con Minero + Veneno"]
        }
    ]

    DUEL_VARIANT_CATALOG: List[Dict[str, Any]] = [
        {
            "id": "xbow_tesla_cycle",
            "name": "X-Bow 3.0 Siege Cycle (Asedio de Precision)",
            "archetype": "Siege",
            "tower_troop": "Princess Tower",
            "cards": ["X-Bow", "Tesla", "Archers", "Knight", "Fireball", "The Log", "Skeletons", "Ice Spirit"],
            "win_condition": "X-Bow",
            "primary_strengths": ["Bloqueo total de puente con Tesla + Ballesta", "Cierre con ciclo de Bola de Fuego", "Defensa barata y continua"]
        },
        {
            "id": "giant_double_prince",
            "name": "Giant Double Prince Beatdown (Presion Dual Terrestre)",
            "archetype": "Beatdown",
            "tower_troop": "Dagger Duchess",
            "cards": ["Giant", "Prince", "Dark Prince", "Mega Minion", "Electro Wizard", "Zap", "Fireball", "Miner"],
            "win_condition": "Giant",
            "primary_strengths": ["Doble embestida aplasta estructuras de ciclo", "Mago Electrico reinicia Torres Infernales", "Minero castiga recolectores y soportes"]
        },
        {
            "id": "elixir_golem_edrag_tornado",
            "name": "Elixir Golem E-Dragon Tornado (Avalancha en Cadena)",
            "archetype": "Beatdown",
            "tower_troop": "Cannoneer",
            "cards": ["Elixir Golem", "Electro Dragon", "Baby Dragon", "Lumberjack", "Tornado", "Arrows", "Bats", "Goblin Cage"],
            "win_condition": "Elixir Golem",
            "primary_strengths": ["Push masivo de 3 de elixir con cadena electrica", "Flechas + Tornado barre defensas de enjambre", "Jaula de Duende genera contraataque"]
        },
        {
            "id": "ram_rider_mk_snowball",
            "name": "Ram Rider Mega Knight Bridge Spam (Control Aereo/Terrestre)",
            "archetype": "Bridge Spam",
            "tower_troop": "Dagger Duchess",
            "cards": ["Ram Rider", "Mega Knight", "Bandit", "Royal Ghost", "Inferno Dragon", "Magic Archer", "Giant Snowball", "Arrows"],
            "win_condition": "Ram Rider",
            "primary_strengths": ["Mega Caballero detiene pushes divididos", "Bola de Nieve + Montacarneros garantiza conexion", "Dragon Infernal funde tanques"]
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
        Analiza el mazo y el historial reciente del objetivo para identificar sus puntos ciegos tacticos.
        """
        clean_deck = [c.replace("Hero ", "").strip() for c in target_deck[:8]]
        if not clean_deck:
            clean_deck = ["Knight", "Musketeer", "Hog Rider", "The Log", "Fireball", "Cannon", "Skeletons", "Ice Spirit"]

        arch_info = Card2VecEngine.classify_deck_archetype(clean_deck)
        synergy_info = Card2VecEngine.evaluate_deck_synergy(clean_deck)
        matrix = np.array([Card2VecEngine.get_card_vector(c) for c in clean_deck])

        # Calcular coste promedio de elixir
        costs = []
        for c in clean_deck:
            c_obj = get_card(self.db, c)
            costs.append(float(c_obj.get("elixir", 3.5)) if c_obj else 3.5)
        avg_elixir = round(sum(costs) / max(1, len(costs)), 2)

        # Medir capacidades defensivas del objetivo en el espacio latente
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
                "vector": "Defensa Antiaerea Deficiente",
                "severity": "CRITICA",
                "detail": "Pocas unidades con ataque al aire solido. Altamente vulnerable a LavaLoon o Globo con Rayo/Furia."
            })
            vulnerability_tags.append("WEAK_AIR_DEFENSE")

        if building_max < 0.35:
            weaknesses.append({
                "vector": "Ausencia de Estructura Defensiva",
                "severity": "ALTA",
                "detail": "No dispone de edificio para distraer tanques ni Montapuercos o Cerdos Reales."
            })
            vulnerability_tags.append("NO_BUILDING")
        else:
            weaknesses.append({
                "vector": "Dependencia de Estructura Central",
                "severity": "MEDIA",
                "detail": "Su defensa gira en torno a una estructura fija; vulnerable a Terremoto o Rayo."
            })
            vulnerability_tags.append("BUILDING_DEPENDENT")

        if splash_sum < 1.10:
            weaknesses.append({
                "vector": "Bajo Dano de Salpicadura (Splash)",
                "severity": "ALTA",
                "detail": "Sufre para limpiar ataques divididos (Reclutas + Cerdos) o acumulacion de enjambres (Cementerio / Bait)."
            })
            vulnerability_tags.append("LOW_SPLASH")

        if tank_killer_max < 0.45:
            weaknesses.append({
                "vector": "Falta de Destructor de Tanques (DPS Puro)",
                "severity": "ALTA",
                "detail": "Carece de P.E.K.K.A, Mini P.E.K.K.A o Torre Infernal para frenar pushes pesados de Golem o Gigante."
            })
            vulnerability_tags.append("LOW_TANK_DPS")

        if small_spell_sum < 0.45:
            weaknesses.append({
                "vector": "Escasez de Hechizos Ligeros",
                "severity": "ALTA",
                "detail": "Vulnerable a Barril de Duendes, Princesa y mazos de Cebo (Spell Bait)."
            })
            vulnerability_tags.append("WEAK_VS_BAIT")

        if avg_elixir >= 3.9:
            weaknesses.append({
                "vector": "Ciclo Lento y Coste Elevado",
                "severity": "MEDIA",
                "detail": f"Coste medio de {avg_elixir} de elixir; facil de superar en rotacion (Out-Cycle) en el primer minuto."
            })
            vulnerability_tags.append("SLOW_CYCLE")

        if reset_stun_sum < 0.45:
            weaknesses.append({
                "vector": "Sin Reseteo Electrico Confiable",
                "severity": "MEDIA",
                "detail": "Torre Infernal o Dragon Infernal rival pueden derretir sus tropas sin ser reiniciados."
            })
            vulnerability_tags.append("NO_RESET")

        # Evaluar consistencia de mazo en el historial (One-Trick Index)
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
                    reasons.append("Explota criticamente la baja defensa antiaerea del objetivo con Sabueso + Globo.")
                if "BUILDING_DEPENDENT" in vuln_tags:
                    score += 5.5
                    reasons.append("Rayo destruye su estructura defensiva y tropa antiaerea al mismo tiempo.")

            if cand_id == "splashyard_bowler":
                if "Hog Rider" in target_deck or "Battle Ram" in target_deck or "Royal Hogs" in target_deck:
                    score += 14.0
                    reasons.append(f"Bowler + Lapida neutralizan por completo su condicion de victoria ({target_win_con}) generando contraataque.")
                if "Log Bait" in target_arch or "Fast Cycle" in target_arch:
                    score += 7.5
                    reasons.append("Triple salpicadura (Bowler, Baby Dragon, Tornado) anula su dano de ciclo.")

            if cand_id == "logbait_inferno_rocket":
                if "NO_RESET" in vuln_tags or "Beatdown" in target_arch:
                    score += 13.5
                    reasons.append("Torre Infernal derrite sus tanques sin oposicion al carecer de reseteo solido.")
                if "WEAK_VS_BAIT" in vuln_tags or "SLOW_CYCLE" in target_arch:
                    score += 9.0
                    reasons.append("Rota Barril de Duendes mas rapido que su unico hechizo de respuesta.")

            if cand_id == "pekka_bridgespam_poison":
                if "Golem" in target_deck or "Giant" in target_deck or "Mega Knight" in target_deck or "Goblin Giant" in target_deck:
                    score += 15.0
                    reasons.append("P.E.K.K.A destruye su tanque principal en defensa y obliga a gastar todo su elixir.")
                if "SLOW_CYCLE" in vuln_tags:
                    score += 6.5
                    reasons.append("Castiga en el carril opuesto con Bandida / Ariete cada vez que invierte elixir atras.")

            if cand_id == "hog_eq_firecracker":
                if "BUILDING_DEPENDENT" in vuln_tags:
                    score += 13.0
                    reasons.append("Terremoto demuele su estructura defensiva garantizando golpes de Montapuercos.")
                if scouting["avg_elixir"] >= 3.6:
                    score += 8.0
                    reasons.append(f"Ciclo de 2.8 supera la rotacion de {scouting['avg_elixir']} de elixir del objetivo (Out-Cycle constante).")

            if cand_id == "recruits_hogs_split":
                if "LOW_SPLASH" in vuln_tags or "NO_BUILDING" in vuln_tags:
                    score += 14.5
                    reasons.append("Ataque dividido en ambos carriles colapsa su defensa por falta de dano en area o estructura.")
                if "Control" in target_arch or "Siege" in target_arch:
                    score += 7.0
                    reasons.append("Reclutas Reales bloquean asedio y presionan ambas torres simultaneamente.")

            if cand_id == "golem_edragon_beatdown":
                if "LOW_TANK_DPS" in vuln_tags:
                    score += 15.5
                    reasons.append("El objetivo carece de DPS suficiente para detener un push de Golem + Dragon Electrico.")
                if "Fast Cycle" in target_arch and "Inferno Tower" not in target_deck:
                    score += 6.0
                    reasons.append("Absorbe el dano en simple elixir y arrolla en x2 con Tornado + Rayo.")

            if cand_id == "mortar_miner_poison":
                if "Hog Rider" in target_deck or "Log Bait" in target_arch:
                    score += 12.5
                    reasons.append("Mortero defensivo desvia a su condicion de victoria mientras Minero + Veneno desgasta su torre.")

            if cand_id == "xbow_tesla_cycle":
                if "NO_BUILDING" in vuln_tags or "Log Bait" in target_arch:
                    score += 11.5
                    reasons.append("Ballesta + Tesla castiga la falta de tanques distractores y cierra con Bola de Fuego.")

            if cand_id == "giant_double_prince":
                if "LOW_SPLASH" in vuln_tags or "BUILDING_DEPENDENT" in vuln_tags:
                    score += 12.0
                    reasons.append("Doble Principe arrasa defensas terrestres ligeras y Mago Electrico anula Torre Infernal.")

            if cand_id == "elixir_golem_edrag_tornado":
                if "LOW_TANK_DPS" in vuln_tags or "WEAK_AIR_DEFENSE" in vuln_tags:
                    score += 13.0
                    reasons.append("Avalancha de Golem de Elixir + Dragon Electrico colapsa defensas sin alto DPS.")

            if cand_id == "ram_rider_mk_snowball":
                if "WEAK_VS_BAIT" in vuln_tags or "Hog Rider" in target_deck or "Royal Hogs" in target_deck:
                    score += 12.5
                    reasons.append("Mega Caballero frena pushes en el puente mientras Montacarneros + Bola de Nieve castigan sin cesar.")

            favorable_duels = []
            for cand_c in cand_cards:
                for tgt_c in target_deck[:5]:
                    sim = self.physics.simulate_troop_combat(cand_c, tgt_c, with_tower_for_b=True)
                    if sim and sim["winner"] == cand_c and sim["elixir_advantage_for_a"] >= 1.5:
                        favorable_duels.append(
                            f"{cand_c} gana el duelo contra {tgt_c} (+{sim['elixir_advantage_for_a']} ventaja de elixir)"
                        )
                        score += 0.6
                        break

            win_rate_est = round(min(78.5, max(53.5, score)), 1)
            if win_rate_est >= 70.0:
                grade = "HARD COUNTER ABSOLUTO (SNIPE OPTIMO)"
            elif win_rate_est >= 62.0:
                grade = "VENTAJA CLARA DE ARQUETIPO"
            else:
                grade = "MATCHUP FAVORABLE"

            if not reasons:
                reasons.append(f"Estructura equilibrada con respuestas positivas frente a {target_win_con}.")

            gameplan = {
                "single_elixir_plan": (
                    f"Juega pasivo identificando la rotacion de {target_win_con}. "
                    f"Usa tu estructura o tropa defensiva principal solo en respuesta directa para acumular ventaja de elixir."
                ),
                "double_elixir_plan": (
                    f"Activa presion constante con {candidate['win_condition']}. "
                    f"Aprovecha que su mazo ({target_arch}) sufre ante {candidate['primary_strengths'][0].lower()}."
                ),
                "key_card_to_track": f"Rastrea siempre el ciclo de {target_win_con} y su hechizo principal antes de comprometer elixir en el puente."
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
        Calcula que carta del objetivo conviene banear en formato CRL / Torneo:
        Simula la caida de sinergia del mazo al retirar cada carta, pondera su rol estructural
        y evalua si existen sustitutos cercanos en Card2VecEngine.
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
                role_tag = "Condicion de Victoria Principal"
            elif float(vec[6]) >= 0.70:
                role_tag = "Estructura Defensiva Ancla"
            elif float(vec[9]) >= 0.70:
                role_tag = "Defensa Antiaerea Unica"
            elif float(vec[2]) >= 0.75:
                role_tag = "Destructor de Tanques (DPS)"
            else:
                role_tag = "Soporte / Hechizo de Ciclo"

            sub_names = [f"{s['card']} ({s['similarity_pct']}%)" for s in subs[:2]]
            ban_reason = (
                f"Al banear '{card}' ({role_tag}), la sinergia funcional del objetivo cae {synergy_drop:.1f} pts; "
                f"sustitutos inferiores forzados: {', '.join(sub_names) if sub_names else 'sin reemplazo directo'}."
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
        Construye un Lineup de Duelo CRL (Best-of-3) con 3 mazos hard-counter que no repiten
        ninguna carta entre si (24 cartas estrictamente unicas).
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
            "format": "CRL Best-of-3 Duel (24 Cartas Unicas / 0 Repetidas)",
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
        Genera el reporte completo de Snipe contra un jugador especifico:
        - Perfilado de vulnerabilidades.
        - Top 3 Arquetipos / Mazos Hard-Counter con probabilidad de victoria y plan de juego.
        - Recomendaciones de Cartas Tech para el mazo actual del usuario.
        - Baneo Optimo (Keystone Ban) y Lineup de Duelo CRL Bo3 de 24 cartas disjuntas.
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

        # 4. Recomendacion de Cartas Tech sobre el mazo actual del usuario
        tech_swaps = []
        if user_current_deck and len(user_current_deck) >= 4:
            tech_candidates = [
                ("Earthquake", "BUILDING_DEPENDENT", "Destruye estructuras defensivas del objetivo y acelera el dano a torre."),
                ("Lightning", "WEAK_AIR_DEFENSE", "Elimina tropas de soporte (Mosquetera, Mago) y estructuras de un impacto."),
                ("Inferno Tower", "LOW_TANK_DPS", "Frena en seco cualquier tanque pesado o condicion de victoria terrestre del objetivo."),
                ("Bowler", "LOW_SPLASH", "Neutraliza ataques terrestres y Montapuercos con empuje lineal."),
                ("The Log", "WEAK_VS_BAIT", "Garantiza intercambio positivo de elixir contra Barril de Duendes y enjambres."),
                ("Poison", "LOW_SPLASH", "Controla zonas amplias y elimina unidades de apoyo detras del tanque.")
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
            "target_name": target_profile.get("name", "Jugador Objetivo"),
            "target_tag": target_profile.get("tag", "#TAG"),
            "target_trophies": target_profile.get("trophies", 9000),
            "target_tower_troop": target_profile.get("towerTroop", "Princess Tower"),
            "scouting_report": scouting,
            "top_snipe_decks": ranked_counters[:4],
            "tech_card_swaps": tech_swaps,
            "target_ban_recommendations": ban_recs,
            "crl_duel_lineup": duel_lineup
        }
