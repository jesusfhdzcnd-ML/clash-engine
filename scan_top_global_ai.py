"""
Global Top 1,000+ AI / Bot Forensic Scanner CLI
------------------------------------------------
Escanea el ranking global oficial de Path of Legends en la API de Supercell,
audita exclusivamente telemetria real del servidor (elixirLeaked, battleTime,
antiguedad YearsPlayed, donaciones, Win-Trading y rigidez de mazo) y exporta
reportes ejecutivos listos para escalar al equipo de Fair Play de Supercell.

Uso:
    python scan_top_global_ai.py
    python scan_top_global_ai.py --max-players 1000 --workers 8
    python scan_top_global_ai.py --max-players 2000 --expand-opponents --workers 8
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from clash_core.global_scanner import GlobalLeaderboardAIScanner


def main() -> None:
    parser = argparse.ArgumentParser(description="Escaner Forense IA/Bots Top Mundial Clash Royale")
    parser.add_argument("--max-players", type=int, default=1000, help="Numero objetivo de jugadores del Top Mundial (default: 1000)")
    parser.add_argument("--workers", type=int, default=8, help="Hilos concurrentes para consultar la API (default: 8)")
    parser.add_argument("--expand-opponents", action="store_true", help="Expandir mas alla de 1000 usando rivales de Path of Legends")
    parser.add_argument("--no-resume", action="store_true", help="Ignorar cache SQLite y escanear todo desde cero")
    parser.add_argument("--output-dir", type=str, default=os.path.abspath(os.path.dirname(__file__)), help="Directorio de salida")
    args = parser.parse_args()

    t0 = time.time()
    scanner = GlobalLeaderboardAIScanner(
        db_path=os.path.join(args.output_dir, "global_ai_scan.db"),
        requests_per_sec=16.0
    )

    print(f"[*] Iniciando rastreo forense en vivo del Top Mundial (objetivo={args.max_players}, workers={args.workers})...")
    if not scanner.token:
        print("[ERROR] No se encontro token valido de la API de Supercell.")
        sys.exit(1)

    def _on_progress(done: int, total: int, tiers: dict) -> None:
        if done % 50 == 0 or done == total:
            elapsed = max(0.1, time.time() - t0)
            rate = done / elapsed
            print(
                f"  -> [{done}/{total}] Escaneados | Criticos prelim.: {tiers.get('CRITICO', 0)} "
                f"| Sospechosos prelim.: {tiers.get('SOSPECHOSO', 0)} | Velocidad: {rate:.1f} jug/s"
            )

    summary = scanner.scan_global_top(
        max_players=args.max_players,
        workers=args.workers,
        expand_opponents=args.expand_opponents,
        resume=(not args.no_resume),
        progress_callback=_on_progress
    )

    if summary.get("error"):
        print(f"[ERROR] {summary['error']}")
        sys.exit(1)

    paths = GlobalLeaderboardAIScanner.export_supercell_reports(summary, output_dir=args.output_dir)
    tc = summary.get("tier_counts", {})
    cc = summary.get("category_counts", {})
    bl = summary.get("baselines", {})

    print("\n[OK] Escaneo Top Mundial (TEMPORADA ACTUAL) completado y calibrado por cohorte:")
    print(f"    * Temporada PoL auditada      : {summary.get('season_id', 'Actual')} (desde {summary.get('season_start_utc', 'N/A')})")
    print(f"    * Jugadores analizados        : {summary.get('cohort_size', 0)}")
    print(f"    * CRITICO (Escalacion directa): {tc.get('CRITICO', 0)}")
    print(f"    * SOSPECHOSO (Watchlist)      : {tc.get('SOSPECHOSO', 0)}")
    print(f"    * MONITOREO (Outlier menor)   : {tc.get('MONITOREO', 0)}")
    print(f"    * LIMPIO (Humano organico)    : {tc.get('LIMPIO', 0)}")
    print(
        f"    * Desglose por categoria      : AI_BOT={cc.get('AI_BOT_CANDIDATE', 0)} "
        f"| AUTO_DERANK={cc.get('AUTO_DERANK_OR_SCRIPT', 0)} "
        f"| WINTRADE={cc.get('PAIRWISE_WINTRADING', 0)} "
        f"| SPIKE={cc.get('SEASONAL_SPIKE_OUTLIER', 0)}"
    )
    print(f"    * Mediana fuga elixir PoL     : {bl.get('median_elixir_leaked')} gotas")
    print(f"    * Mediana cadena B2B sin pausa: {bl.get('median_unbroken_chain')} partidas")
    print(f"    * Mediana tasa re-cola <=360s : {bl.get('median_b2b_requeue_pct')}%")
    print(f"    * Mediana salto Elo estacional: {bl.get('median_elo_jump_vs_last')}")
    print("    * Archivos generados para Supercell Fair Play:")
    print(f"      - JSON completo : {paths['json_report']}")
    print(f"      - CSV escalacion: {paths['csv_escalation']}")
    print(f"      - Reporte MD    : {paths['markdown_report']}")


if __name__ == "__main__":
    main()
