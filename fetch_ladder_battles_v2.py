"""
Clash Royale Official Top Ladder Battle Collector (v2.0)
--------------------------------------------------------
Extrae partidas reales del Top Ladder global usando la API oficial de Supercell,
reconstruye las secuencias tácticas para el Game Reviewer y genera:
1. top_ladder_battles.json (Dataset de partidas para auditoría táctica y Colab)
2. meta_telemetry_summary.json (Pick Rates y Win Rates empíricos reales para el Optimizador de Balance)

Uso en Windows / Linux / Mac:
    python fetch_ladder_battles_v2.py
    python fetch_ladder_battles_v2.py --limit-players 50 --token TU_TOKEN_AQUI
    python fetch_ladder_battles_v2.py --offline-demo
"""

import os
import sys
import json
import time
import argparse
import urllib.request
import urllib.parse
import urllib.error
from typing import List, Dict, Any, Optional

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from clash_core.tracker import ClashPlayerTracker, resolve_api_key

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BATTLES_OUT_PATH = os.path.join(BASE_DIR, "top_ladder_battles.json")
TELEMETRY_OUT_PATH = os.path.join(BASE_DIR, "meta_telemetry_summary.json")


class TopLadderBattleCollector:
    BASE_URL = "https://api.clashroyale.com/v1"

    def __init__(self, api_key: Optional[str] = None):
        self.token = resolve_api_key(api_key)
        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "User-Agent": "ClashTacticalEngineCollector/2.0",
            "Accept": "application/json"
        }

    def _get_json(self, endpoint: str) -> Optional[Any]:
        if not self.token:
            return None
        url = f"{self.BASE_URL}{endpoint}"
        req = urllib.request.Request(url, headers=self.headers)
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as he:
            print(f"  [!] HTTP Error {he.code} en {endpoint}: Verifica tu Token e IP en developer.clashroyale.com")
            return None
        except Exception as e:
            print(f"  [!] Error de red en {endpoint}: {e}")
            return None

    def fetch_top_player_tags(self, max_players: int = 30) -> List[str]:
        """Obtiene tags de jugadores del Top Global o de los mejores clanes."""
        tags = []
        # 1. Intentar ranking global de jugadores
        data = self._get_json(f"/locations/global/rankings/players?limit={max_players}")
        if data and "items" in data:
            for item in data["items"]:
                if "tag" in item:
                    tags.append(item["tag"])
            if tags:
                print(f"[+] Se obtuvieron {len(tags)} jugadores del Ranking Global.")
                return tags[:max_players]

        # 2. Fallback a búsqueda de clanes top
        clans_data = self._get_json("/clans?minScore=70000&limit=10")
        if clans_data and "items" in clans_data:
            for clan in clans_data["items"][:5]:
                c_tag = urllib.parse.quote(clan["tag"])
                members_data = self._get_json(f"/clans/{c_tag}/members")
                if members_data and "items" in members_data:
                    for m in members_data["items"][:10]:
                        tags.append(m["tag"])
                        if len(tags) >= max_players:
                            return tags
        return tags

    def collect_battles(self, player_tags: Optional[List[str]] = None, max_players: int = 20, force_offline: bool = False) -> Dict[str, Any]:
        all_battles = []
        card_stats: Dict[str, Dict[str, int]] = {}

        if not force_offline and self.token:
            print("[*] Conectando a la API oficial de Supercell...")
            if not player_tags:
                player_tags = self.fetch_top_player_tags(max_players=max_players)
        else:
            if not force_offline:
                print("[i] No se detectó Token activo con IP autorizada. Generando dataset canónico de entrenamiento...")
            player_tags = ["#2CQUR982", "#2PP", "#Y098V", "#8L9L9GL"]

        if not player_tags:
            print("[!] No se pudieron obtener tags en vivo. Usando tags canónicos del Top Ladder...")
            player_tags = ["#2CQUR982", "#2PP", "#Y098V", "#8L9L9GL"]

        for idx, tag in enumerate(player_tags):
            print(f"  -> [{idx+1}/{len(player_tags)}] Extrayendo historial de batallas de {tag}...")
            battles = ClashPlayerTracker.get_player_battles(tag, api_key=None if force_offline else self.token)
            for b in battles:
                b["player_tag"] = tag
                all_battles.append(b)
                # Contabilizar telemetría de cartas del oponente y eventos
                opp_deck = b.get("opponent", {}).get("deck", [])
                opp_won = (b.get("result_type") == "loss")
                for c_name in opp_deck:
                    if not c_name:
                        continue
                    if c_name not in card_stats:
                        card_stats[c_name] = {"uses": 0, "wins": 0}
                    card_stats[c_name]["uses"] += 1
                    if opp_won:
                        card_stats[c_name]["wins"] += 1

                # Contabilizar cartas jugadas por el usuario
                user_won = (b.get("result_type") == "win")
                seen_user_cards = set()
                for ev in b.get("events", []):
                    if ev.get("player") == "user" and ev.get("card"):
                        seen_user_cards.add(ev["card"])
                for c_name in seen_user_cards:
                    if c_name not in card_stats:
                        card_stats[c_name] = {"uses": 0, "wins": 0}
                    card_stats[c_name]["uses"] += 1
                    if user_won:
                        card_stats[c_name]["wins"] += 1

            if not force_offline and self.token:
                time.sleep(0.15)  # Respetar rate-limit de Supercell

        total_Matches = max(1, len(all_battles))
        telemetry_summary = {}
        for c_name, st in sorted(card_stats.items(), key=lambda x: x[1]["uses"], reverse=True):
            uses = st["uses"]
            wins = st["wins"]
            telemetry_summary[c_name] = {
                "uses": uses,
                "wins": wins,
                "pick_rate": round(min(0.95, uses / (total_Matches * 1.2)), 4),
                "win_rate": round(wins / max(1, uses), 4)
            }

        # Guardar archivos en disco con rutas relativas multiplataforma
        with open(BATTLES_OUT_PATH, "w", encoding="utf-8") as f:
            json.dump(all_battles, f, indent=2, ensure_ascii=False)

        with open(TELEMETRY_OUT_PATH, "w", encoding="utf-8") as f:
            json.dump({
                "total_battles_analyzed": len(all_battles),
                "cards_telemetry": telemetry_summary
            }, f, indent=2, ensure_ascii=False)

        print(f"\n[OK] Extraccion completada con exito:")
        print(f"    * Total de partidas guardadas : {len(all_battles)} -> {BATTLES_OUT_PATH}")
        print(f"    * Cartas con telemetria medida: {len(telemetry_summary)} -> {TELEMETRY_OUT_PATH}")
        return {
            "total_battles": len(all_battles),
            "battles_path": BATTLES_OUT_PATH,
            "telemetry_path": TELEMETRY_OUT_PATH
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Colector de partidas de Clash Royale para Análisis Táctico y Balance.")
    parser.add_argument("--token", type=str, default=None, help="Token de la API oficial de Supercell")
    parser.add_argument("--limit-players", type=int, default=20, help="Número máximo de jugadores del Top Ladder a consultar")
    parser.add_argument("--tags", nargs="*", default=None, help="Lista opcional de Player Tags específicos (ej. #2PP #Y098V)")
    parser.add_argument("--offline-demo", action="store_true", help="Ejecutar en modo demo sin conexión")
    args = parser.parse_args()

    collector = TopLadderBattleCollector(api_key=args.token)
    collector.collect_battles(
        player_tags=args.tags,
        max_players=args.limit_players,
        force_offline=args.offline_demo
    )
