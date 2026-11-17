import math
from typing import Dict, List, Optional, Any


class WinProbabilityEngine:
    """
    Motor Estadistico de Probabilidad de Victoria Continua (Win Probability Model) y
    Win Probability Added (WPA) de Grado Transmision CRL (Clash Royale League).

    Calcula la probabilidad instantanea de victoria W(t) en cada segundo t en [0.0, 1.0]
    en funcion de:
    1. Diferencial relativo de HP de torres (King y Princess Towers).
    2. Diferencial de elixir en mano (E_user - E_opp) ponderado por fase (1x, 2x, 3x).
    3. Tiempo restante de combate (t_rem) como factor de amplificacion sigmoidal.
    4. Ventaja de rotacion de cartas (Win condition activa vs hard-counter en mano rival).
    """

    BASE_PRINCESS_HP = 3052.0
    BASE_KING_HP = 4008.0

    @classmethod
    def calculate_win_probability(
        cls,
        user_hp_total: float,
        opp_hp_total: float,
        user_elixir: float,
        opp_elixir: float,
        t: float,
        duration: float = 180.0,
        user_crowns: int = 0,
        opp_crowns: int = 0,
        win_condition_advantage: float = 0.0
    ) -> float:
        """
        Calcula la probabilidad de victoria esperada W(t) para el jugador usuario.
        Retorna un valor flotante en el rango [0.001, 0.999].
        """
        # 1. Condiciones terminales absolutas
        if user_crowns >= 3:
            return 0.999
        if opp_crowns >= 3:
            return 0.001

        # Si el tiempo expiro y hay diferencia de coronas
        if t >= duration:
            if user_crowns > opp_crowns:
                return 0.999
            elif opp_crowns > user_crowns:
                return 0.001
            # Si estan empatados en coronas al final, gana quien tenga menor HP en una torre
            hp_diff = user_hp_total - opp_hp_total
            if hp_diff > 50:
                return 0.999
            elif hp_diff < -50:
                return 0.001
            return 0.500

        # 2. Factor temporal de urgencia (alpha_t)
        # Conforme t se acerca al final, las ventajas de HP se vuelven irreversibles
        time_progress = min(1.0, max(0.0, t / max(60.0, duration)))
        urgency_factor = 1.0 + 2.8 * (time_progress ** 2)

        # 3. Diferencial de HP normalizado
        max_theoretical_hp = (cls.BASE_PRINCESS_HP * 2) + cls.BASE_KING_HP
        hp_delta = (user_hp_total - opp_hp_total) / max_theoretical_hp
        
        # Penalizacion extra por perdida de torres (coronas concedidas)
        crown_delta = float(user_crowns - opp_crowns)
        effective_hp_component = (hp_delta * 3.2) + (crown_delta * 1.8)

        # 4. Diferencial de elixir normalizado
        # En elixir simple (1x) una gota vale mas que en triple (3x)
        if t < 120.0:
            elixir_weight = 0.28
        elif t < 180.0:
            elixir_weight = 0.20
        else:
            elixir_weight = 0.14

        elixir_delta = max(-10.0, min(10.0, user_elixir - opp_elixir))
        effective_elixir_component = elixir_delta * elixir_weight

        # 5. Factor tactico de ciclo (Win condition lista sin counter rival)
        effective_cycle_component = win_condition_advantage * 0.40

        # 6. Funcion Logit combinada
        logit = (
            (effective_hp_component * urgency_factor) +
            effective_elixir_component +
            effective_cycle_component
        )

        # Acotar logit para evitar overflow numerico
        logit = max(-6.0, min(6.0, logit))
        win_prob = 1.0 / (1.0 + math.exp(-logit))

        return max(0.005, min(0.995, win_prob))

    @classmethod
    def generate_match_wpa_timeline(
        cls,
        match_data: dict,
        eval_timeline: List[dict]
    ) -> List[dict]:
        """
        Genera la linea de tiempo continua de WPA segundo a segundo, integrando
        daños a torres, variaciones de elixir y eventos tacticos.
        """
        duration = float(match_data.get("duration_seconds", 180.0))
        player_crowns = int(match_data.get("player_crowns", 0))
        opp_crowns = int(match_data.get("opponent_crowns", 0))

        # HP iniciales
        user_p1_hp = cls.BASE_PRINCESS_HP
        user_p2_hp = cls.BASE_PRINCESS_HP
        user_king_hp = cls.BASE_KING_HP

        opp_p1_hp = cls.BASE_PRINCESS_HP
        opp_p2_hp = cls.BASE_PRINCESS_HP
        opp_king_hp = cls.BASE_KING_HP

        # Si match_data trae los HP finales oficiales del servidor, usarlos para calibrar
        final_server_king = match_data.get("server_king_tower_hp")
        if final_server_king is not None:
            user_king_hp = float(final_server_king)

        events = match_data.get("events", [])
        events_by_time = {}
        for ev in events:
            time_key = round(float(ev.get("time", ev.get("t", 0.0))), 1)
            events_by_time.setdefault(time_key, []).append(ev)

        # Mapear eval_timeline por tiempo
        eval_by_time = {}
        for ev in eval_timeline:
            time_key = round(float(ev.get("time", ev.get("t", 0.0))), 1)
            eval_by_time[time_key] = ev

        wpa_timeline = []
        prev_win_prob = 0.500
        user_elixir = 5.0
        opp_elixir = 5.0

        sample_rate = 1.0  # Muestra cada 1 segundo
        current_t = 0.0

        curr_user_crowns = 0
        curr_opp_crowns = 0

        while current_t <= duration + 0.1:
            # Tasa de regeneracion oficial
            if current_t < 120.0:
                regen = sample_rate / 2.8
            elif current_t < 180.0:
                regen = sample_rate / 1.4
            else:
                regen = sample_rate / 0.9

            user_elixir = min(10.0, user_elixir + regen)
            opp_elixir = min(10.0, opp_elixir + regen)

            # Procesar eventos en la ventana de tiempo
            matched_events = []
            for t_ev, ev_list in events_by_time.items():
                if abs(t_ev - current_t) < 0.6:
                    matched_events.extend(ev_list)

            cycle_adv = 0.0
            for ev in matched_events:
                is_user = ev.get("player") == "user" or ev.get("is_user", False)
                cost = float(ev.get("cost", 3))
                if is_user:
                    user_elixir = max(0.0, user_elixir - cost)
                else:
                    opp_elixir = max(0.0, opp_elixir - cost)

                # Dano a torres
                if "tower_damage" in ev:
                    td = ev["tower_damage"]
                    tgt = td.get("target", "")
                    amt = float(td.get("amount", 0))
                    if tgt == "user_left":
                        user_p1_hp = max(0.0, user_p1_hp - amt)
                        if user_p1_hp == 0.0 and curr_opp_crowns == 0:
                            curr_opp_crowns = 1
                    elif tgt == "user_right":
                        user_p2_hp = max(0.0, user_p2_hp - amt)
                        if user_p2_hp == 0.0 and curr_opp_crowns < 2:
                            curr_opp_crowns += 1
                    elif tgt == "user_king":
                        user_king_hp = max(0.0, user_king_hp - amt)
                        if user_king_hp == 0.0:
                            curr_opp_crowns = 3
                    elif tgt == "opp_left":
                        opp_p1_hp = max(0.0, opp_p1_hp - amt)
                        if opp_p1_hp == 0.0 and curr_user_crowns == 0:
                            curr_user_crowns = 1
                    elif tgt == "opp_right":
                        opp_p2_hp = max(0.0, opp_p2_hp - amt)
                        if opp_p2_hp == 0.0 and curr_user_crowns < 2:
                            curr_user_crowns += 1
                    elif tgt == "opp_king":
                        opp_king_hp = max(0.0, opp_king_hp - amt)
                        if opp_king_hp == 0.0:
                            curr_user_crowns = 3

            # Evaluar jugadas del eval_timeline en este punto
            eval_entry = eval_by_time.get(round(current_t, 1))
            if eval_entry:
                if eval_entry.get("brilliant"):
                    cycle_adv += 2.0
                elif eval_entry.get("blunder"):
                    cycle_adv -= 2.5

            user_tot_hp = user_p1_hp + user_p2_hp + user_king_hp
            opp_tot_hp = opp_p1_hp + opp_p2_hp + opp_king_hp

            win_prob = cls.calculate_win_probability(
                user_hp_total=user_tot_hp,
                opp_hp_total=opp_tot_hp,
                user_elixir=user_elixir,
                opp_elixir=opp_elixir,
                t=current_t,
                duration=duration,
                user_crowns=curr_user_crowns,
                opp_crowns=curr_opp_crowns,
                win_condition_advantage=cycle_adv
            )

            delta_wpa = round(win_prob - prev_win_prob, 4)
            is_game_changer = abs(delta_wpa) >= 0.12

            narrative = ""
            if delta_wpa >= 0.12:
                narrative = f"[GAME-CHANGER POSITIVO] Aumento de probabilidad de victoria (+{round(delta_wpa * 100, 1)}% WPA)."
            elif delta_wpa <= -0.12:
                narrative = f"[GAME-CHANGER NEGATIVO] Quiebre critico de partida ({round(delta_wpa * 100, 1)}% WPA)."

            wpa_timeline.append({
                "time": round(current_t, 1),
                "t": round(current_t, 1),
                "win_probability": round(win_prob, 4),
                "win_probability_pct": round(win_prob * 100.0, 1),
                "opp_win_probability_pct": round((1.0 - win_prob) * 100.0, 1),
                "delta_wpa": delta_wpa,
                "delta_wpa_pct": round(delta_wpa * 100.0, 1),
                "is_game_changer": is_game_changer,
                "user_hp_total": round(user_tot_hp, 0),
                "opp_hp_total": round(opp_tot_hp, 0),
                "user_elixir": round(user_elixir, 1),
                "opp_elixir": round(opp_elixir, 1),
                "narrative": narrative
            })

            prev_win_prob = win_prob
            current_t += sample_rate

        return wpa_timeline

    @classmethod
    def compute_wpa_summary(cls, wpa_timeline: List[dict]) -> dict:
        """
        Calcula resumen ejecutivo de impacto WPA:
        - MVP Decision (+ mayor WPA)
        - Worst Blunder (- mayor perdida de WPA)
        - Game Changers totales
        - Promedio de control de partida
        """
        if not wpa_timeline:
            return {
                "avg_win_probability_pct": 50.0,
                "game_changers_count": 0,
                "mvp_play": None,
                "fatal_blunder": None,
                "control_dominance_pct": 50.0
            }

        probs = [p["win_probability_pct"] for p in wpa_timeline]
        avg_prob = round(sum(probs) / len(probs), 1)

        # Tiempo que el jugador mantuvo >= 55% de probabilidad
        control_frames = sum(1 for p in probs if p >= 55.0)
        dominance_pct = round((control_frames / len(probs)) * 100.0, 1)

        mvp_item = max(wpa_timeline, key=lambda x: x["delta_wpa"])
        blunder_item = min(wpa_timeline, key=lambda x: x["delta_wpa"])

        mvp_play = None
        if mvp_item["delta_wpa"] > 0.05:
            mvp_play = {
                "time": mvp_item["time"],
                "gain_pct": mvp_item["delta_wpa_pct"],
                "resulting_prob": mvp_item["win_probability_pct"]
            }

        fatal_blunder = None
        if blunder_item["delta_wpa"] < -0.05:
            fatal_blunder = {
                "time": blunder_item["time"],
                "loss_pct": blunder_item["delta_wpa_pct"],
                "resulting_prob": blunder_item["win_probability_pct"]
            }

        game_changers = [p for p in wpa_timeline if p["is_game_changer"]]

        return {
            "avg_win_probability_pct": avg_prob,
            "control_dominance_pct": dominance_pct,
            "game_changers_count": len(game_changers),
            "mvp_play": mvp_play,
            "fatal_blunder": fatal_blunder
        }
