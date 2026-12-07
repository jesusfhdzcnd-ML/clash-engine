import math
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any, Tuple


class AICheatIntegrityDetector:
    """
    Competitive Integrity Forensics Engine for Bot/AI Agents and External Overlays.

    Evaluates orthogonal telemetry vectors across player profiles and battle logs:
    1. Deployment Temporal Regularity (Coefficient of Variation CV of inter-arrival times).
    2. Spatial Positioning Entropy across the Arena (2D Shannon Entropy over X, Y coordinates).
    3. Defensive Reaction Latency & Variance against incoming lane threats.
    4. Robotic Elixir Efficiency & Blind Punish Detection (Elixir-counting overlay detection).
    5. Organic Social & Account Progression Footprint (Donations, Clan, Badges vs Battle Volume).
    """

    # Reference profiles for forensic calibration and demonstration
    BENCHMARK_SUSPECT_PROFILES: Dict[str, Dict[str, Any]] = {
        "RL_BOT_AGENT_V4": {
            "profile": {
                "name": "AlphaRoyale_Bot_094",
                "tag": "#BOT9400IA",
                "trophies": 9000,
                "bestTrophies": 9000,
                "expLevel": 54,
                "wins": 8420,
                "losses": 8110,
                "battleCount": 16530,
                "threeCrownWins": 410,
                "winRate": 50.9,
                "totalDonations": 0,
                "badgesCount": 2,
                "hasClan": False,
                "clan": {"name": "No Clan", "tag": "#", "role": "None"},
                "towerTroop": "Princess Tower",
                "currentDeck": ["Giant", "Musketeer", "Mini P.E.K.K.A.", "Fireball", "Zap", "Archers", "Knight", "Minions"],
                "source": "Forensic Simulation: Autonomous AI Agent / Ladder Bot"
            },
            "battles": [
                {
                    "battle_id": "bot_sim_1",
                    "battle_time": "20261129T180000.000Z",
                    "result": "DEFEAT (0 - 1)",
                    "result_type": "loss",
                    "player_elixir_leaked": 0.0,
                    "opponent_elixir_leaked": 1.4,
                    "duration_seconds": 180.0,
                    "events": [
                        {"t": 8.0, "player": "opponent", "is_user": False, "card": "Hog Rider", "cost": 4, "tile": (3.5, 18.0), "opp_elixir": 6.0},
                        {"t": 8.15, "player": "user", "is_user": True, "card": "Mini P.E.K.K.A.", "cost": 4, "tile": (3.5, 12.0), "opp_elixir": 6.0},
                        {"t": 16.15, "player": "user", "is_user": True, "card": "Giant", "cost": 5, "tile": (3.5, 4.0), "opp_elixir": 5.0},
                        {"t": 24.15, "player": "opponent", "is_user": False, "card": "Cannon", "cost": 3, "tile": (8.5, 20.0), "opp_elixir": 4.0},
                        {"t": 24.30, "player": "user", "is_user": True, "card": "Musketeer", "cost": 4, "tile": (3.5, 12.0), "opp_elixir": 3.0},
                        {"t": 32.30, "player": "user", "is_user": True, "card": "Archers", "cost": 3, "tile": (3.5, 4.0), "opp_elixir": 4.0},
                        {"t": 40.30, "player": "opponent", "is_user": False, "card": "Valkyrie", "cost": 4, "tile": (14.5, 18.0), "opp_elixir": 3.0},
                        {"t": 40.45, "player": "user", "is_user": True, "card": "Knight", "cost": 3, "tile": (3.5, 12.0), "opp_elixir": 4.0},
                        {"t": 48.45, "player": "user", "is_user": True, "card": "Fireball", "cost": 4, "tile": (3.5, 12.0), "opp_elixir": 3.0},
                        {"t": 56.45, "player": "user", "is_user": True, "card": "Zap", "cost": 2, "tile": (3.5, 12.0), "opp_elixir": 4.0},
                        {"t": 64.45, "player": "user", "is_user": True, "card": "Minions", "cost": 3, "tile": (3.5, 4.0), "opp_elixir": 4.0}
                    ]
                },
                {
                    "battle_id": "bot_sim_2",
                    "battle_time": "20261129T180306.000Z",
                    "result": "VICTORY (1 - 0)",
                    "result_type": "win",
                    "player_elixir_leaked": 0.0,
                    "opponent_elixir_leaked": 2.1,
                    "duration_seconds": 180.0,
                    "events": [
                        {"t": 10.0, "player": "user", "is_user": True, "card": "Giant", "cost": 5, "tile": (3.5, 4.0), "opp_elixir": 8.0},
                        {"t": 18.0, "player": "user", "is_user": True, "card": "Musketeer", "cost": 4, "tile": (3.5, 12.0), "opp_elixir": 6.0},
                        {"t": 26.0, "player": "user", "is_user": True, "card": "Mini P.E.K.K.A.", "cost": 4, "tile": (3.5, 12.0), "opp_elixir": 5.0},
                        {"t": 34.0, "player": "user", "is_user": True, "card": "Archers", "cost": 3, "tile": (3.5, 4.0), "opp_elixir": 4.0}
                    ]
                },
                {
                    "battle_id": "bot_sim_3",
                    "battle_time": "20261129T180612.000Z",
                    "result": "VICTORY (1 - 0)",
                    "result_type": "win",
                    "player_elixir_leaked": 0.0,
                    "opponent_elixir_leaked": 1.9,
                    "duration_seconds": 180.0,
                    "events": [
                        {"t": 9.0, "player": "user", "is_user": True, "card": "Giant", "cost": 5, "tile": (3.5, 4.0), "opp_elixir": 7.0},
                        {"t": 17.0, "player": "user", "is_user": True, "card": "Musketeer", "cost": 4, "tile": (3.5, 12.0), "opp_elixir": 6.0},
                        {"t": 25.0, "player": "user", "is_user": True, "card": "Knight", "cost": 3, "tile": (3.5, 12.0), "opp_elixir": 5.0}
                    ]
                }
            ]
        },
        "OVERLAY_SCRIPT_SUSPECT": {
            "profile": {
                "name": "MacroPrecision_X",
                "tag": "#OVR8812X",
                "trophies": 11500,
                "bestTrophies": 11800,
                "expLevel": 62,
                "wins": 4120,
                "losses": 1890,
                "battleCount": 6010,
                "threeCrownWins": 1420,
                "winRate": 68.5,
                "totalDonations": 420,
                "badgesCount": 6,
                "hasClan": True,
                "clan": {"name": "Ladder Grinders", "tag": "#LGR99", "role": "Member"},
                "towerTroop": "Dagger Duchess",
                "currentDeck": ["Hog Rider", "Earthquake", "Firecracker", "Tesla", "The Log", "Skeletons", "Ice Spirit", "Knight"],
                "source": "Forensic Simulation: Elixir Overlay & Auto-Punish Suspect"
            },
            "battles": [
                {
                    "battle_id": "ovr_sim_1",
                    "battle_time": "20261129T180000.000Z",
                    "result": "VICTORY (2 - 0)",
                    "result_type": "win",
                    "player_elixir_leaked": 0.05,
                    "opponent_elixir_leaked": 1.8,
                    "duration_seconds": 180.0,
                    "events": [
                        {"t": 7.0, "player": "opponent", "is_user": False, "card": "Golem", "cost": 8, "tile": (14.5, 25.0), "opp_elixir": 0.5},
                        {"t": 7.12, "player": "user", "is_user": True, "card": "Hog Rider", "cost": 4, "tile": (3.5, 14.0), "opp_elixir": 0.5},
                        {"t": 7.25, "player": "user", "is_user": True, "card": "Ice Spirit", "cost": 1, "tile": (3.5, 14.0), "opp_elixir": 0.5},
                        {"t": 19.0, "player": "opponent", "is_user": False, "card": "Baby Dragon", "cost": 4, "tile": (14.5, 19.0), "opp_elixir": 1.0},
                        {"t": 19.14, "player": "user", "is_user": True, "card": "Tesla", "cost": 4, "tile": (9.0, 10.0), "opp_elixir": 1.0},
                        {"t": 31.0, "player": "opponent", "is_user": False, "card": "Lightning", "cost": 6, "tile": (9.0, 10.0), "opp_elixir": 0.2},
                        {"t": 31.11, "player": "user", "is_user": True, "card": "Hog Rider", "cost": 4, "tile": (3.5, 14.0), "opp_elixir": 0.2},
                        {"t": 42.0, "player": "user", "is_user": True, "card": "Knight", "cost": 3, "tile": (9.0, 10.0), "opp_elixir": 3.0},
                        {"t": 53.0, "player": "user", "is_user": True, "card": "Firecracker", "cost": 3, "tile": (3.5, 14.0), "opp_elixir": 4.0}
                    ]
                }
            ]
        }
    }

    PREDICT_CAPABLE_CARDS = {
        "The Log", "Arrows", "Fireball", "Earthquake", "Zap", "Giant Snowball",
        "Barbarian Barrel", "Poison", "Tornado", "Skeletons", "Ice Spirit",
        "Electro Spirit", "Fire Spirit"
    }
    OFFENSIVE_WINCON_CARDS = {
        "Hog Rider", "Battle Ram", "Royal Hogs", "Miner", "Goblin Barrel", "Balloon", "Ram Rider"
    }

    @classmethod
    def _parse_supercell_battle_time(cls, raw_ts: Optional[str]) -> Optional[float]:
        """Converts official Supercell timestamps ('%Y%m%dT%H%M%S.%fZ') to UTC epoch seconds."""
        if not raw_ts or not isinstance(raw_ts, str):
            return None
        ts = raw_ts.strip()
        for fmt in ("%Y%m%dT%H%M%S.%fZ", "%Y%m%dT%H%M%SZ", "%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ"):
            try:
                dt = datetime.strptime(ts, fmt).replace(tzinfo=timezone.utc)
                return dt.timestamp()
            except ValueError:
                continue
        return None

    @classmethod
    def analyze_session_queue_and_tilt(cls, battles: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Analyzes server timestamps ('battle_time' / 'battleTime') to detect:
        1. 24/7 farming bots (constant automated ~4-12s requeues with low variance).
        2. Marathon sessions without human rest gaps.
        3. Human Tilt / Cognitive Fatigue Index (performance degradation after losing streaks).
        """
        parsed_battles: List[Tuple[float, Dict[str, Any]]] = []
        for b in battles:
            ts = cls._parse_supercell_battle_time(b.get("battle_time") or b.get("battleTime"))
            if ts is not None:
                parsed_battles.append((ts, b))

        parsed_battles.sort(key=lambda x: x[0])
        queue_gaps: List[float] = []
        for idx in range(len(parsed_battles) - 1):
            t_curr, b_curr = parsed_battles[idx]
            t_next, _ = parsed_battles[idx + 1]
            dur = float(b_curr.get("duration_seconds", 180.0) or 180.0)
            gap = max(0.0, (t_next - t_curr) - dur)
            if gap <= 2700.0:  # Within the same active session (<= 45 min between matches)
                queue_gaps.append(round(gap, 1))

        # Evaluate Human Tilt / Fatigue over chronological match sequence
        ordered_list = [x[1] for x in parsed_battles] if parsed_battles else list(reversed(battles))
        loss_streak = 0
        max_loss_streak = 0
        post_loss_leaks: List[float] = []
        baseline_leaks: List[float] = []

        for b in ordered_list:
            leak_val = float(b.get("player_elixir_leaked", 0.8) or 0.0)
            res_low = str(b.get("result", "")).lower()
            is_loss = (b.get("result_type") == "loss") or ("defeat" in res_low) or ("derrota" in res_low)
            if loss_streak >= 2:
                post_loss_leaks.append(leak_val)
            else:
                baseline_leaks.append(leak_val)

            if is_loss:
                loss_streak += 1
                max_loss_streak = max(max_loss_streak, loss_streak)
            else:
                loss_streak = 0

        tilt_detected = False
        if max_loss_streak >= 2 and post_loss_leaks and baseline_leaks:
            if (sum(post_loss_leaks) / len(post_loss_leaks)) > (sum(baseline_leaks) / len(baseline_leaks)) + 0.35:
                tilt_detected = True

        has_official_ts = len(parsed_battles) >= 2
        if len(queue_gaps) >= 2:
            avg_gap = sum(queue_gaps) / len(queue_gaps)
            var_gap = sum((g - avg_gap) ** 2 for g in queue_gaps) / len(queue_gaps)
            std_gap = math.sqrt(var_gap)
            queue_cv = std_gap / max(0.5, avg_gap)
            rapid_requeues = sum(1 for g in queue_gaps if g <= 12.0)

            if avg_gap <= 12.0 and queue_cv < 0.20 and not tilt_detected:
                queue_anomaly_score = 88.0
                fatigue_note = f"Mechanical 24/7 requeue detected ({avg_gap:.1f}s avg, CV={queue_cv:.2f}) with no signs of human fatigue."
            elif avg_gap <= 22.0 and queue_cv < 0.32 and rapid_requeues >= 2:
                queue_anomaly_score = 58.0
                fatigue_note = f"Highly uniform queue intervals ({avg_gap:.1f}s, CV={queue_cv:.2f}); possible auto-queue macro."
            else:
                queue_anomaly_score = 14.0 if tilt_detected else 18.0
                fatigue_note = (
                    "Natural human fatigue / tilt detected after losing streak (rules out bot)."
                    if tilt_detected
                    else f"Organic session pace ({avg_gap:.1f}s average gap between matches, CV={queue_cv:.2f})."
                )
        else:
            avg_gap = 0.0
            queue_cv = 0.0
            rapid_requeues = 0
            queue_anomaly_score = 15.0
            fatigue_note = "Insufficient consecutive official timestamps in active session to measure queue cadence."

        return {
            "has_official_timestamps": has_official_ts,
            "battles_with_timestamps": len(parsed_battles),
            "queue_gaps_sec": queue_gaps,
            "avg_queue_sec": round(avg_gap, 1),
            "queue_cv": round(queue_cv, 3),
            "rapid_requeue_count": rapid_requeues,
            "max_loss_streak": max_loss_streak,
            "tilt_detected": tilt_detected,
            "queue_anomaly_score": round(queue_anomaly_score, 1),
            "session_fatigue_note": fatigue_note
        }

    @classmethod
    def _extract_and_score_in_match(
        cls,
        battles: List[Dict[str, Any]],
        is_opponent_audit: bool,
        actor_label: str = "user"
    ) -> Dict[str, Any]:
        """Extracts battle events, exempts human predicts, and computes the 4 pure match vectors."""
        inter_arrival_times: List[float] = []
        spatial_coords: List[Tuple[float, float]] = []
        reaction_latencies: List[float] = []
        human_predicts_count: int = 0
        bot_packet_reactions_count: int = 0
        blind_punish_hits: int = 0
        blind_punish_opportunities: int = 0
        leaked_values: List[float] = []
        event_forensic_log: List[Dict[str, Any]] = []

        for b in battles:
            if is_opponent_audit:
                leaked_values.append(float(b.get("opponent_elixir_leaked", 1.2) or 0.0))
            else:
                leaked_values.append(float(b.get("player_elixir_leaked", 0.8) or 0.0))

            evs = b.get("events", [])
            sorted_evs = sorted(evs, key=lambda x: float(x.get("t", x.get("time", 0.0))))

            last_target_t: Optional[float] = None
            last_target_card: str = ""
            last_enemy_t: Optional[float] = None
            last_enemy_elixir: float = 5.0

            for ev in sorted_evs:
                t = float(ev.get("t", ev.get("time", 0.0)))
                ev_is_user = bool(ev.get("is_user", ev.get("player") == "user"))
                belongs_to_audited = (not ev_is_user) if is_opponent_audit else ev_is_user
                c_played = str(ev.get("card", ""))
                tile = ev.get("tile", (9.0, 14.0))
                tile_norm = (round(float(tile[0]) * 2) / 2.0, round(float(tile[1]) * 2) / 2.0) if isinstance(tile, (list, tuple)) and len(tile) >= 2 else (9.0, 14.0)

                if belongs_to_audited:
                    if last_target_t is not None and t > last_target_t:
                        dt = t - last_target_t
                        if 0.05 <= dt <= 45.0:
                            inter_arrival_times.append(dt)

                    spatial_coords.append(tile_norm)
                    ev_react_ms: Optional[float] = None
                    ev_class = "NORMAL"

                    if last_enemy_t is not None and (t >= last_enemy_t):
                        react_dt = t - last_enemy_t
                        if 0.01 <= react_dt <= 6.0:
                            ev_react_ms = round(react_dt * 1000.0, 0)
                            is_proactive_predict = (
                                react_dt < 0.28 and (
                                    c_played in cls.PREDICT_CAPABLE_CARDS or
                                    (last_target_t is not None and (t - last_target_t) <= 4.5 and last_target_card in cls.OFFENSIVE_WINCON_CARDS)
                                )
                            )
                            if is_proactive_predict:
                                human_predicts_count += 1
                                ev_class = "HUMAN_PREDICT_EXEMPT"
                            else:
                                reaction_latencies.append(react_dt)
                                if react_dt < 0.28:
                                    bot_packet_reactions_count += 1
                                    ev_class = "BOT_PACKET_REACTION"

                            if last_enemy_elixir <= 1.5:
                                blind_punish_opportunities += 1
                                if react_dt <= 0.35 and not is_proactive_predict:
                                    blind_punish_hits += 1
                                    ev_class = "BLIND_ELIXIR_PUNISH"
                        last_enemy_t = None

                    event_forensic_log.append({
                        "t": round(t, 2),
                        "actor": actor_label,
                        "card": c_played,
                        "tile": tile_norm,
                        "reaction_ms": ev_react_ms,
                        "classification": ev_class
                    })
                    last_target_t = t
                    last_target_card = c_played
                else:
                    last_enemy_t = t
                    last_enemy_elixir = float(ev.get("opp_elixir", 4.0) if not is_opponent_audit else ev.get("user_elixir", 4.0))

        # VECTOR 1: TEMPORAL REGULARITY
        if len(inter_arrival_times) >= 3:
            mean_dt = sum(inter_arrival_times) / len(inter_arrival_times)
            var_dt = sum((x - mean_dt) ** 2 for x in inter_arrival_times) / len(inter_arrival_times)
            cv_dt = math.sqrt(var_dt) / max(0.1, mean_dt)
        else:
            mean_dt = 8.5
            cv_dt = 0.45

        if cv_dt < 0.12:
            cadence_anomaly_score = 92.0
        elif cv_dt < 0.22:
            cadence_anomaly_score = 72.0
        elif cv_dt < 0.30:
            cadence_anomaly_score = 42.0
        else:
            cadence_anomaly_score = max(5.0, round(30.0 * (1.0 - min(1.0, cv_dt / 0.65)), 1))

        # VECTOR 2: SPATIAL ENTROPY
        if len(spatial_coords) >= 4:
            counts: Dict[Tuple[float, float], int] = {}
            for pt in spatial_coords:
                counts[pt] = counts.get(pt, 0) + 1
            total_pts = len(spatial_coords)
            shannon_h = -sum((c / total_pts) * math.log2(c / total_pts) for c in counts.values())
            max_possible_h = math.log2(min(total_pts, 12))
            norm_entropy = min(1.0, shannon_h / max(0.1, max_possible_h))
            unique_tiles_ratio = len(counts) / total_pts
        else:
            shannon_h = 2.4
            norm_entropy = 0.78
            unique_tiles_ratio = 0.75

        if norm_entropy < 0.42:
            spatial_anomaly_score = 88.0
        elif norm_entropy < 0.58:
            spatial_anomaly_score = 64.0
        else:
            spatial_anomaly_score = max(8.0, round((1.0 - norm_entropy) * 45.0, 1))

        # VECTOR 3: MICRO-TACTICAL REACTION LATENCY
        if reaction_latencies:
            min_react = min(reaction_latencies)
            avg_react = sum(reaction_latencies) / len(reaction_latencies)
            sub_human_ratio = sum(1 for r in reaction_latencies if r < 0.28) / len(reaction_latencies)
        else:
            min_react = 1.15
            avg_react = 2.10
            sub_human_ratio = 0.0

        if sub_human_ratio >= 0.40 or min_react < 0.16:
            reaction_anomaly_score = 90.0
        elif sub_human_ratio >= 0.20 or min_react < 0.28:
            reaction_anomaly_score = 68.0
        else:
            reaction_anomaly_score = max(10.0, round(max(0.0, (1.8 - avg_react) / 1.8) * 32.0, 1))

        # VECTOR 4: ROBOTIC ELIXIR MANAGEMENT & OVERLAY PUNISH
        avg_leak = sum(leaked_values) / max(1, len(leaked_values))
        if avg_leak <= 0.05 and len(leaked_values) >= 1:
            elixir_anomaly_score = 78.0
        elif avg_leak <= 0.20:
            elixir_anomaly_score = 48.0
        else:
            elixir_anomaly_score = 12.0

        if blind_punish_hits >= 2:
            elixir_anomaly_score = min(96.0, elixir_anomaly_score + 28.0)
        elif blind_punish_hits == 1:
            elixir_anomaly_score = min(90.0, elixir_anomaly_score + 15.0)

        return {
            "cadence_anomaly_score": round(cadence_anomaly_score, 1),
            "spatial_anomaly_score": round(spatial_anomaly_score, 1),
            "reaction_anomaly_score": round(reaction_anomaly_score, 1),
            "elixir_anomaly_score": round(elixir_anomaly_score, 1),
            "telemetry_metrics": {
                "cv_inter_arrival": round(cv_dt, 3),
                "mean_inter_arrival_sec": round(mean_dt, 2),
                "shannon_spatial_entropy_bits": round(shannon_h, 2),
                "normalized_spatial_entropy": round(norm_entropy, 2),
                "unique_tiles_ratio": round(unique_tiles_ratio, 3),
                "min_reaction_time_ms": round(min_react * 1000.0, 0),
                "avg_reaction_time_sec": round(avg_react, 2),
                "avg_elixir_leaked": round(avg_leak, 2),
                "blind_punish_detections": blind_punish_hits,
                "human_predicts_detected": human_predicts_count,
                "bot_packet_reactions_detected": bot_packet_reactions_count
            },
            "event_forensic_log": event_forensic_log
        }

    @classmethod
    def _classify_verdict(cls, composite_score: float, spatial_score: float, social_score: float) -> Tuple[str, str, str]:
        if composite_score >= 65.0:
            return (
                "HIGH PROBABILITY OF AI AGENT / AUTOMATED BOT",
                "CRITICAL",
                "AI_BOT_AGENT" if (spatial_score >= 60 or social_score >= 50) else "EXTERNAL_OVERLAY_SCRIPT"
            )
        elif composite_score >= 38.0:
            return (
                "MODERATE SUSPICION (POSSIBLE OVERLAY OR ASSISTED MACRO)",
                "MODERATE",
                "SUSPECT_ASSISTED"
            )
        return (
            "VERIFIED HUMAN (ORGANIC BIOMETRIC AND SOCIAL PATTERN)",
            "CLEAN",
            "HUMAN_LEGITIMATE"
        )

    @classmethod
    def _build_in_match_findings(cls, tm: Dict[str, Any]) -> List[str]:
        findings: List[str] = []
        cv_dt = tm["cv_inter_arrival"]
        mean_dt = tm["mean_inter_arrival_sec"]
        shannon_h = tm["shannon_spatial_entropy_bits"]
        norm_entropy = tm["normalized_spatial_entropy"]
        unique_ratio = tm.get("unique_tiles_ratio", 0.75)
        min_react_ms = tm["min_reaction_time_ms"]
        avg_react = tm["avg_reaction_time_sec"]

        if cv_dt < 0.22:
            findings.append(f"Metronomic cadence detected: Inter-arrival Coefficient of Variation CV = {cv_dt:.2f} (human threshold >= 0.35).")
        else:
            findings.append(f"Natural human deployment timing variance (CV = {cv_dt:.2f}, mean = {mean_dt:.1f}s).")

        if norm_entropy < 0.58:
            findings.append(f"Low spatial entropy (H = {shannon_h:.2f} bits): mechanical repetition of identical deployment tiles.")
        else:
            findings.append(f"Healthy spatial entropy (H = {shannon_h:.2f} bits, {round(unique_ratio*100, 1)}% tile placement diversity).")

        if min_react_ms < 280:
            findings.append(f"Sub-human reaction latency recorded ({min_react_ms:.0f} ms < 280 ms physiological floor).")
        else:
            findings.append(f"Defensive reaction latency consistent with human reflexes ({avg_react:.2f}s average).")

        if tm["human_predicts_detected"] >= 1:
            findings.append(f"Human Predict Filter Active: {tm['human_predicts_detected']} anticipated play(s) (<280 ms spell/cycle) classified as legitimate Human Predict and exempted from penalty.")

        if tm["blind_punish_detections"] >= 1:
            findings.append(f"Overlay Alert: {tm['blind_punish_detections']} instant punish play(s) (<350 ms) triggered right as opponent dropped below 1.5 elixir.")
        return findings

    @classmethod
    def analyze_player_integrity(
        cls,
        profile: Dict[str, Any],
        battles: List[Dict[str, Any]],
        audit_target: str = "user"
    ) -> Dict[str, Any]:
        """
        Executes a multidimensional forensic audit across player profile and match history.
        Supports auditing both the primary player ('user') and the match opponent ('opponent').
        """
        is_opponent_audit = (audit_target == "opponent")
        sample_battles = battles[:5]

        match_metrics = cls._extract_and_score_in_match(sample_battles, is_opponent_audit, actor_label=audit_target)
        cadence_anomaly_score = match_metrics["cadence_anomaly_score"]
        spatial_anomaly_score = match_metrics["spatial_anomaly_score"]
        reaction_anomaly_score = match_metrics["reaction_anomaly_score"]
        elixir_anomaly_score = match_metrics["elixir_anomaly_score"]
        tm = match_metrics["telemetry_metrics"]

        # VECTOR 5: SOCIAL FOOTPRINT AND ORGANIC ACCOUNT PROGRESSION
        social_flags: List[str] = []
        if is_opponent_audit:
            opp_info = battles[0].get("opponent", {}) if battles else {}
            opp_clan = opp_info.get("clan", "Opponent Clan")
            has_clan = bool(opp_clan and opp_clan not in ["Sin Clan", "No Clan", "#", "Ninguno", "None"])
            social_anomaly_score = 18.0 if has_clan else 55.0
            if not has_clan:
                social_flags.append("Opponent account has no active clan affiliation.")
        else:
            donations = profile.get("totalDonations")
            battles_cnt = int(profile.get("battleCount", 5000) or 5000)
            clan_name = profile.get("clan", {}).get("name", "No Clan")
            has_clan = bool(clan_name and clan_name not in ["Sin Clan", "No Clan", "#", "Ninguno", "None"])
            badges_cnt = profile.get("badgesCount")

            social_anomaly_score = 10.0
            if not has_clan:
                social_anomaly_score += 32.0
                social_flags.append("No Clan affiliation (common pattern in automated farming accounts).")

            if donations is not None:
                if int(donations) == 0 and battles_cnt > 500:
                    social_anomaly_score += 48.0
                    social_flags.append(f"0 career donations across {battles_cnt} battles played (critical bot anomaly).")
                elif int(donations) < 250 and battles_cnt > 3000:
                    social_anomaly_score += 25.0
                    social_flags.append(f"Extremely low donation volume ({donations}) for {battles_cnt} battles played.")
            if badges_cnt is not None and int(badges_cnt) <= 3 and battles_cnt > 2000:
                social_anomaly_score += 18.0
                social_flags.append(f"Account holds only {badges_cnt} badges despite high battle volume.")

            social_anomaly_score = min(98.0, social_anomaly_score)

        # VECTOR 6: QUEUE CADENCE AND TILT DETECTION VIA battleTime
        session_info = cls.analyze_session_queue_and_tilt(battles)
        queue_anomaly_score = session_info["queue_anomaly_score"]

        if session_info["has_official_timestamps"] and len(session_info["queue_gaps_sec"]) >= 2:
            composite_score = round(
                0.22 * cadence_anomaly_score +
                0.19 * spatial_anomaly_score +
                0.21 * reaction_anomaly_score +
                0.13 * elixir_anomaly_score +
                0.13 * social_anomaly_score +
                0.12 * queue_anomaly_score,
                1
            )
        else:
            composite_score = round(
                0.25 * cadence_anomaly_score +
                0.22 * spatial_anomaly_score +
                0.23 * reaction_anomaly_score +
                0.15 * elixir_anomaly_score +
                0.15 * social_anomaly_score,
                1
            )

        verdict, risk_level, verdict_type = cls._classify_verdict(
            composite_score, spatial_anomaly_score, social_anomaly_score
        )

        findings: List[str] = list(social_flags) + cls._build_in_match_findings(tm)
        if session_info["has_official_timestamps"]:
            findings.append(f"Session Telemetry (battleTime): {session_info['session_fatigue_note']}")

        return {
            "target_name": (battles[0].get("opponent", {}).get("name", "Opponent") if (is_opponent_audit and battles) else profile.get("name", "Player")),
            "target_tag": (battles[0].get("opponent", {}).get("tag", "#OPP") if (is_opponent_audit and battles) else profile.get("tag", "#TAG")),
            "bot_probability_pct": composite_score,
            "verdict": verdict,
            "verdict_type": verdict_type,
            "risk_level": risk_level,
            "vectors": {
                "Cadence Regularity (Bot Loop)": cadence_anomaly_score,
                "Spatial Rigidity (Tile Script)": spatial_anomaly_score,
                "Sub-Human Reaction (Packet Read)": reaction_anomaly_score,
                "Elixir Reading (Overlay Punish)": elixir_anomaly_score,
                "Social Footprint Anomaly": round(social_anomaly_score, 1),
                "Queue Cadence (24/7 Bot)": queue_anomaly_score
            },
            "telemetry_metrics": tm,
            "session_queue_telemetry": session_info,
            "forensic_findings": findings
        }

    @classmethod
    def analyze_single_match_integrity(
        cls,
        battle: Dict[str, Any],
        audit_target: str = "both",
        player_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Isolated forensic audit of a SINGLE MATCH (without account-level social bias).
        Evaluates strictly in-match telemetry for 'user', 'opponent', or 'both'.
        """
        def _build_side_report(is_opp: bool) -> Dict[str, Any]:
            actor = "opponent" if is_opp else "user"
            m = cls._extract_and_score_in_match([battle], is_opp, actor_label=actor)
            c_score = round(
                0.29 * m["cadence_anomaly_score"] +
                0.25 * m["spatial_anomaly_score"] +
                0.28 * m["reaction_anomaly_score"] +
                0.18 * m["elixir_anomaly_score"],
                1
            )
            verdict, risk_level, verdict_type = cls._classify_verdict(
                c_score, m["spatial_anomaly_score"], 0.0
            )
            opp_info = battle.get("opponent", {}) if isinstance(battle.get("opponent"), dict) else {}
            t_name = opp_info.get("name", "Opponent") if is_opp else (player_name or battle.get("player_name", "Primary Player"))
            t_tag = opp_info.get("tag", "#OPP") if is_opp else "#USER"
            return {
                "battle_id": battle.get("battle_id", "single_match"),
                "audit_mode": "SINGLE_MATCH_ISOLATED",
                "target_side": actor,
                "target_name": t_name,
                "target_tag": t_tag,
                "bot_probability_pct": c_score,
                "verdict": verdict,
                "verdict_type": verdict_type,
                "risk_level": risk_level,
                "vectors": {
                    "Cadence Regularity (Bot Loop)": m["cadence_anomaly_score"],
                    "Spatial Rigidity (Tile Script)": m["spatial_anomaly_score"],
                    "Sub-Human Reaction (Packet Read)": m["reaction_anomaly_score"],
                    "Elixir Reading (Overlay Punish)": m["elixir_anomaly_score"]
                },
                "telemetry_metrics": m["telemetry_metrics"],
                "forensic_findings": cls._build_in_match_findings(m["telemetry_metrics"]),
                "event_forensic_log": m["event_forensic_log"]
            }

        if audit_target in ("user", "opponent"):
            return _build_side_report(audit_target == "opponent")

        user_rep = _build_side_report(False)
        opp_rep = _build_side_report(True)
        u_prob = user_rep["bot_probability_pct"]
        o_prob = opp_rep["bot_probability_pct"]
        if abs(u_prob - o_prob) < 1.0:
            higher = "tie"
        elif u_prob > o_prob:
            higher = "user"
        else:
            higher = "opponent"

        combined_log = sorted(
            user_rep["event_forensic_log"] + opp_rep["event_forensic_log"],
            key=lambda x: x["t"]
        )

        return {
            "battle_id": battle.get("battle_id", "single_match"),
            "game_mode": battle.get("game_mode", "1v1"),
            "result": battle.get("result", "N/A"),
            "audit_mode": "SINGLE_MATCH_BOTH",
            "user_audit": user_rep,
            "opponent_audit": opp_rep,
            "higher_risk_side": higher,
            "event_forensic_log": combined_log
        }
