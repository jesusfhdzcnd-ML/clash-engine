"""
Módulo de Persistencia Relacional SQLite (clash_core/storage.py)
----------------------------------------------------------------
Almacena localmente perfiles de jugadores, auditorías tácticas de partidas (Game Review)
y simulaciones de parches de balance sin requerir servidores externos.

Tablas:
  - match_reviews         : Auditorías individuales de partidas (estilo Chess.com)
  - patch_simulations     : Simulaciones de parches de balance del Balance Studio
  - battle_audit_history  : Sesiones de recolección en lote (Tab 4 - historial agregado)
"""

import os
import json
import sqlite3
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clash_analytics.db")


class ClashStorageManager:
    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        self._init_schema()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self):
        with self._get_conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS match_reviews (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    battle_id TEXT,
                    player_tag TEXT,
                    player_name TEXT,
                    opponent_name TEXT,
                    result TEXT,
                    tactical_accuracy REAL,
                    blunders_count INTEGER,
                    leaks_count INTEGER,
                    report_json TEXT,
                    created_at TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS patch_simulations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    card_name TEXT,
                    stat_modified TEXT,
                    pct_change REAL,
                    original_val REAL,
                    new_val REAL,
                    audit_json TEXT,
                    created_at TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS battle_audit_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_label TEXT,
                    total_battles INTEGER,
                    avg_tactical_accuracy REAL,
                    total_blunders INTEGER,
                    total_leaks INTEGER,
                    total_elixir_wasted REAL,
                    avg_leaks_per_match REAL,
                    report_json TEXT,
                    created_at TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS player_profiles (
                    tag TEXT PRIMARY KEY,
                    name TEXT,
                    trophies INTEGER,
                    best_trophies INTEGER,
                    league TEXT,
                    clan_name TEXT,
                    clan_tag TEXT,
                    clan_role TEXT,
                    wins INTEGER,
                    losses INTEGER,
                    battle_count INTEGER,
                    three_crown_wins INTEGER,
                    win_rate REAL,
                    tower_troop TEXT,
                    current_deck_json TEXT,
                    source TEXT,
                    updated_at TEXT
                )
            """)
            conn.commit()

    # ------------------------------------------------------------------
    # match_reviews
    # ------------------------------------------------------------------
    def save_match_review(self, battle_data: dict, review_report: dict) -> int:
        with self._get_conn() as conn:
            cur = conn.execute("""
                INSERT INTO match_reviews (
                    battle_id, player_tag, player_name, opponent_name, result,
                    tactical_accuracy, blunders_count, leaks_count, report_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                battle_data.get("battle_id", "unknown"),
                battle_data.get("player_tag", "#UNKNOWN"),
                battle_data.get("player_name", "Jugador"),
                battle_data.get("opponent", {}).get("name", battle_data.get("opponent_name", "Rival")),
                battle_data.get("result", "N/A"),
                review_report.get("tactical_accuracy_pct", 0.0),
                review_report.get("summary", {}).get("blunders", 0),
                review_report.get("summary", {}).get("elixir_leaks", 0),
                json.dumps(review_report, ensure_ascii=False),
                datetime.now(timezone.utc).isoformat()
            ))
            conn.commit()
            return cur.lastrowid

    def get_recent_reviews(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM match_reviews ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # patch_simulations
    # ------------------------------------------------------------------
    def save_patch_simulation(self, audit_res: dict) -> int:
        with self._get_conn() as conn:
            cur = conn.execute("""
                INSERT INTO patch_simulations (
                    card_name, stat_modified, pct_change, original_val, new_val, audit_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                audit_res.get("card", "Unknown"),
                audit_res.get("stat_modified", "hp"),
                audit_res.get("pct_change", 0.0),
                audit_res.get("original_value", 0.0),
                audit_res.get("new_value", 0.0),
                json.dumps(audit_res, ensure_ascii=False),
                datetime.now(timezone.utc).isoformat()
            ))
            conn.commit()
            return cur.lastrowid

    # ------------------------------------------------------------------
    # battle_audit_history  (Tab 4 – Historial de Recolección en Lote)
    # ------------------------------------------------------------------
    def save_audit_session(self, report: dict, session_label: Optional[str] = None) -> int:
        """Guarda el resumen de una sesión de auditoría en lote en clash_analytics.db."""
        label = session_label or f"Sesión {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')}"
        with self._get_conn() as conn:
            cur = conn.execute("""
                INSERT INTO battle_audit_history (
                    session_label, total_battles, avg_tactical_accuracy,
                    total_blunders, total_leaks, total_elixir_wasted,
                    avg_leaks_per_match, report_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                label,
                report.get("total_matches_analyzed", 0),
                report.get("average_tactical_accuracy", 0.0),
                report.get("total_blunders_detected", 0),
                report.get("total_elixir_leaks", 0),
                report.get("total_elixir_wasted_in_leaks", 0.0),
                report.get("average_leaks_per_match", 0.0),
                json.dumps(report, ensure_ascii=False),
                datetime.now(timezone.utc).isoformat()
            ))
            conn.commit()
            return cur.lastrowid

    def get_audit_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Devuelve las últimas N sesiones de auditoría en lote, ordenadas cronológicamente."""
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM battle_audit_history ORDER BY id ASC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # player_profiles (Perfiles Reales de Jugador Persistentes)
    # ------------------------------------------------------------------
    def save_player_profile(self, profile: dict) -> None:
        """Guarda o actualiza el perfil real de un jugador en SQLite."""
        tag = profile.get("tag", "").upper()
        if not tag:
            return
        clan = profile.get("clan", {})
        deck_json = json.dumps(profile.get("currentDeck", []), ensure_ascii=False)
        with self._get_conn() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO player_profiles (
                    tag, name, trophies, best_trophies, league,
                    clan_name, clan_tag, clan_role, wins, losses,
                    battle_count, three_crown_wins, win_rate,
                    tower_troop, current_deck_json, source, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                tag,
                profile.get("name", "Jugador"),
                int(profile.get("trophies", 0)),
                int(profile.get("bestTrophies", profile.get("trophies", 0))),
                profile.get("league", "Arena Personalizada"),
                clan.get("name", "Sin Clan"),
                clan.get("tag", "#"),
                clan.get("role", "Miembro"),
                int(profile.get("wins", 0)),
                int(profile.get("losses", 0)),
                int(profile.get("battleCount", 0)),
                int(profile.get("threeCrownWins", 0)),
                float(profile.get("winRate", 50.0)),
                profile.get("towerTroop", "Princess Tower"),
                deck_json,
                profile.get("source", "Guardado Localmente por el Usuario"),
                datetime.now(timezone.utc).isoformat()
            ))
            conn.commit()

    def get_player_profile(self, tag: str) -> Optional[Dict[str, Any]]:
        """Recupera el perfil guardado de un jugador por su tag."""
        clean_tag = tag.upper().strip()
        if not clean_tag.startswith("#"):
            clean_tag = "#" + clean_tag
        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM player_profiles WHERE tag = ?", (clean_tag,)).fetchone()
            if not row:
                return None
            d = dict(row)
            try:
                deck = json.loads(d.get("current_deck_json", "[]"))
            except Exception:
                deck = []
            return {
                "tag": d["tag"],
                "name": d["name"],
                "trophies": d["trophies"],
                "bestTrophies": d["best_trophies"],
                "league": d["league"],
                "clan": {
                    "name": d["clan_name"],
                    "tag": d["clan_tag"],
                    "role": d["clan_role"]
                },
                "wins": d["wins"],
                "losses": d["losses"],
                "battleCount": d["battle_count"],
                "threeCrownWins": d["three_crown_wins"],
                "winRate": d["win_rate"],
                "towerTroop": d["tower_troop"],
                "currentDeck": deck,
                "source": d["source"]
            }

    def get_all_custom_profiles(self) -> List[Dict[str, Any]]:
        """Devuelve todos los perfiles guardados por el usuario."""
        with self._get_conn() as conn:
            rows = conn.execute("SELECT * FROM player_profiles ORDER BY updated_at DESC").fetchall()
            res = []
            for r in rows:
                d = dict(r)
                try:
                    deck = json.loads(d.get("current_deck_json", "[]"))
                except Exception:
                    deck = []
                res.append({
                    "tag": d["tag"],
                    "name": d["name"],
                    "trophies": d["trophies"],
                    "bestTrophies": d["best_trophies"],
                    "league": d["league"],
                    "clan": {
                        "name": d["clan_name"],
                        "tag": d["clan_tag"],
                        "role": d["clan_role"]
                    },
                    "wins": d["wins"],
                    "losses": d["losses"],
                    "battleCount": d["battle_count"],
                    "threeCrownWins": d["three_crown_wins"],
                    "winRate": d["win_rate"],
                    "towerTroop": d["tower_troop"],
                    "currentDeck": deck,
                    "source": d["source"]
                })
            return res
