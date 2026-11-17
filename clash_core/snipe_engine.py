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
        """
        target_deck = target_profile.get("currentDeck", ["Knight", "Musketeer", "Hog Rider", "The Log", "Fireball", "Cannon", "Skeletons", "Ice Spirit"])
        scouting = self.analyze_target_vulnerabilities(target_deck, target_battles)
        vuln_tags = set(scouting["vulnerability_tags"])
        target_arch = scouting["primary_archetype"]

        # Identificar condicion de victoria y cartas clave del objetivo
        target_win_con = target_deck[0]
        best_wc_val = -1.0
        for c in target_deck:
            v = Card2VecEngine.get_card_vector(c)
            if v[0] > best_wc_val:
                best_wc_val = float(v[0])
                target_win_con = c

        ranked_counters = []
        for candidate in self.META_SNIPE_CATALOG:
            cand_cards = candidate["cards"]
            cand_id = candidate["id"]

            # 1. Base matchup score (50% paridad)
            score = 52.0
            reasons = []

            # 2. Bonificaciones por explotar vulnerabilidades estructurales del objetivo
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
                    reasons.append("Mortero defensivo desvía a su condición de victoria mientras Minero + Veneno desgasta su torre.")

            # 3. Simulacion Fisica Directa de Interacciones Clave (1c1 & Hechizos)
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

            # Cap y redondeo realista de Win Rate competitivo (54% a 78.5%)
            win_rate_est = round(min(78.5, max(53.5, score)), 1)

            if win_rate_est >= 70.0:
                grade = "HARD COUNTER ABSOLUTO (SNIPE OPTIMO)"
            elif win_rate_est >= 62.0:
                grade = "VENTAJA CLARA DE ARQUETIPO"
            else:
                grade = "MATCHUP FAVORABLE"

            if not reasons:
                reasons.append(f"Estructura equilibrada con respuestas positivas frente a {target_win_con}.")

            # Construir plan tactico especifico contra este jugador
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
                    # Buscar la carta mas reemplazable del mazo del usuario (misma categoria o coste similar)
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

        return {
            "target_name": target_profile.get("name", "Jugador Objetivo"),
            "target_tag": target_profile.get("tag", "#TAG"),
            "target_trophies": target_profile.get("trophies", 9000),
            "target_tower_troop": target_profile.get("towerTroop", "Princess Tower"),
            "scouting_report": scouting,
            "top_snipe_decks": ranked_counters[:4],
            "tech_card_swaps": tech_swaps
        }
