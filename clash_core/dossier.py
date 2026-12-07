from datetime import datetime, timezone
from typing import Dict, Any, Optional


class ExecutiveDossierBuilder:
    """
    Competitive Intelligence Executive Dossier Builder (Scouting, Anti-Cheat, and Snipe)
    outputting structured JSON and clean Markdown ready for CRL analysts or coaches.
    """

    @classmethod
    def build_dossier_payload(
        cls,
        player_profile: Dict[str, Any],
        active_battle: Optional[Dict[str, Any]] = None,
        skill_radar: Optional[Dict[str, Any]] = None,
        anticheat_report: Optional[Dict[str, Any]] = None,
        single_match_ac: Optional[Dict[str, Any]] = None,
        snipe_report: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        generated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        raw_clan = player_profile.get("clan", {}).get("name")
        clean_clan = "No Clan" if (not raw_clan or raw_clan == "Sin Clan") else raw_clan
        return {
            "dossier_version": "2.0",
            "generated_at": generated_utc,
            "subject": {
                "name": player_profile.get("name", "Player"),
                "tag": player_profile.get("tag", "#TAG"),
                "trophies": player_profile.get("trophies", 0),
                "league": player_profile.get("league", "Legendary Arena"),
                "clan": clean_clan,
                "win_rate_pct": player_profile.get("winRate", 50.0),
                "tower_troop": player_profile.get("towerTroop", "Princess Tower"),
                "current_deck": player_profile.get("currentDeck", [])
            },
            "active_battle_context": {
                "battle_id": active_battle.get("battle_id") if active_battle else None,
                "game_mode": active_battle.get("game_mode") if active_battle else None,
                "result": active_battle.get("result") if active_battle else None,
                "opponent": active_battle.get("opponent", {}).get("name") if active_battle else None
            },
            "skill_radar": skill_radar,
            "anticheat_forensics": anticheat_report,
            "single_match_anticheat": single_match_ac,
            "snipe_and_bans": snipe_report
        }

    @classmethod
    def render_markdown_dossier(cls, payload: Dict[str, Any]) -> str:
        subj = payload.get("subject", {})
        lines = [
            f"# Tactical Intelligence Executive Dossier: {subj.get('name')} ({subj.get('tag')})",
            f"**Generated:** {payload.get('generated_at')} | **Engine:** Clash Analytics & Physics Core v2.0",
            "",
            "---",
            "",
            "## 1. Target Player Profile",
            f"- **Trophies:** {subj.get('trophies')} ({subj.get('league')})",
            f"- **Clan:** {subj.get('clan')}",
            f"- **Career Win Rate:** {subj.get('win_rate_pct')}%",
            f"- **Tower Troop:** {subj.get('tower_troop')}",
            f"- **Active Deck:** {', '.join(subj.get('current_deck', []))}",
            ""
        ]

        radar = payload.get("skill_radar")
        if radar and isinstance(radar, dict) and radar.get("axes"):
            lines.extend([
                "---",
                "",
                "## 2. Multidimensional Skill Evaluation (5D Radar)",
                f"- **Overall Score:** {radar.get('overall_skill_score', 'N/A')} / 100 | **Benchmark Tier:** {radar.get('benchmark_label', 'N/A')}"
            ])
            for axis_name, axis_val in radar.get("axes", {}).items():
                lines.append(f"  - **{axis_name}:** {axis_val}")
            lines.append("")

        ac = payload.get("anticheat_forensics")
        if ac and isinstance(ac, dict):
            lines.extend([
                "---",
                "",
                "## 3. Anti-Cheat & Fair Play Forensic Verdict (Full Profile)",
                f"- **Verdict:** {ac.get('verdict')}",
                f"- **Risk Level:** {ac.get('risk_level')} ({ac.get('bot_probability_pct')}% AI/Bot Probability)",
                "- **Biometric & Social Vector Breakdown:**"
            ])
            for v_name, v_val in ac.get("vectors", {}).items():
                lines.append(f"  - {v_name}: `{v_val}%`")
            tm = ac.get("telemetry_metrics", {})
            lines.append(
                f"- **Key Metrics:** CV=`{tm.get('cv_inter_arrival')}`, Entropy=`{tm.get('shannon_spatial_entropy_bits')} bits`, "
                f"Min Reaction=`{tm.get('min_reaction_time_ms')} ms`, Exempt Human Predicts=`{tm.get('human_predicts_detected', 0)}`"
            )
            for f_txt in ac.get("forensic_findings", []):
                lines.append(f"  - {f_txt}")
            lines.append("")

        sm_ac = payload.get("single_match_anticheat")
        if sm_ac and isinstance(sm_ac, dict):
            lines.extend([
                "---",
                "",
                "## 4. Isolated Single-Match Forensic Audit",
                f"- **Match:** `{sm_ac.get('battle_id')}` ({sm_ac.get('game_mode')}) -- Result: **{sm_ac.get('result')}**"
            ])
            if sm_ac.get("audit_mode") == "SINGLE_MATCH_BOTH":
                u_rep = sm_ac.get("user_audit", {})
                o_rep = sm_ac.get("opponent_audit", {})
                lines.append(f"- **Player ({u_rep.get('target_name')}):** {u_rep.get('verdict')} ({u_rep.get('bot_probability_pct')}%)")
                lines.append(f"- **Opponent ({o_rep.get('target_name')}):** {o_rep.get('verdict')} ({o_rep.get('bot_probability_pct')}%)")
            else:
                lines.append(f"- **Result:** {sm_ac.get('verdict')} ({sm_ac.get('bot_probability_pct')}%)")
            lines.append("")

        snipe = payload.get("snipe_and_bans")
        if snipe and isinstance(snipe, dict):
            scouting = snipe.get("scouting_report", {})
            bans = snipe.get("target_ban_recommendations", {})
            keystone = bans.get("primary_keystone_ban") or {}
            duel = snipe.get("crl_duel_lineup", {})

            lines.extend([
                "---",
                "",
                "## 5. Vulnerability Scouting, CRL Banning & Snipe Decks",
                f"- **Target Archetype:** {scouting.get('primary_archetype')} ({scouting.get('archetype_confidence_pct')}% confidence)",
                f"- **One-Trick Loyalty:** {scouting.get('one_trick_predictability_pct')}% | **Average Elixir:** {scouting.get('avg_elixir')}",
                f"- **Recommended Optimal Ban (Keystone Card):** `{keystone.get('card', 'N/A')}` (Priority: {keystone.get('ban_priority_score', 'N/A')}/100) -- {keystone.get('ban_reason', '')}",
                "",
                "### Top 1v1 Hard-Counter Decks:"
            ])
            for idx, d in enumerate(snipe.get("top_snipe_decks", [])[:3], 1):
                lines.append(f"{idx}. **{d['name']}** -- Estimated Win Rate: `{d['expected_win_rate_pct']}%` [{d['dominance_grade']}]")
                lines.append(f"   - Cards: {', '.join(d['cards'])}")

            if duel and duel.get("duel_decks"):
                lines.extend([
                    "",
                    f"### CRL Bo3 Duel Lineup ({duel.get('unique_card_count', 24)} Unique Cards -- Series Win Prob: `{duel.get('series_win_probability_pct')}%`):"
                ])
                for idx, d in enumerate(duel.get("duel_decks", []), 1):
                    lines.append(f"{idx}. **{d['name']}** ({d['expected_win_rate_pct']}%): {', '.join(d['cards'])}")
            lines.append("")

        return "\n".join(lines)
