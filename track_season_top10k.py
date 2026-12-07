"""
Continuous Season-Long Top 10,000 Deduplicated AI/Bot Tracker CLI
-----------------------------------------------------------------
Rastrea de forma continua e incremental hasta el Top 10,000 Mundial de Path of Legends
durante toda la temporada activa (y reinicia automaticamente al cambiar de temporada),
evitando cualquier partida duplicada mediante llave primaria compuesta en SQLite WAL.

Uso:
    python -u track_season_top10k.py --once --max-players 10000
    python -u track_season_top10k.py --daemon --max-players 10000 --interval-hours 3
    python -u track_season_top10k.py --priority-only --once
    python -u track_season_top10k.py --export-only
"""

import argparse
import os
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from clash_core.season_tracker import SeasonLongAITracker


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _run_and_export(tracker: SeasonLongAITracker, base_dir: str, max_players: int, workers: int, priority_only: bool) -> bool:
    t0 = time.time()
    mode_label = "PRIORITARIO (Top 1000 + Sospechosos)" if priority_only else f"COMPLETO (Top {max_players})"
    print(f"[{_utc_now()}] Iniciando barrido {mode_label} | workers={workers}...")

    def _on_prog(done: int, total: int, new_cnt: int, dup_cnt: int) -> None:
        if done % 250 == 0 or done == total:
            elapsed = max(0.1, time.time() - t0)
            rate = done / elapsed
            eta_sec = int((total - done) / max(0.1, rate))
            print(
                f"  -> [{done}/{total}] Jugadores={rate:.1f}/s | "
                f"Nuevas PoL={new_cnt} | Duplicadas bloqueadas={dup_cnt} | ETA ~{eta_sec}s"
            )

    rep = tracker.run_sweep(
        max_players=max_players,
        workers=workers,
        priority_only=priority_only,
        progress_callback=_on_prog
    )
    if rep.get("error"):
        print(f"[ERROR] {rep['error']}")
        return False

    out_dir = os.path.join(base_dir, "season_reports", str(rep.get("season_id", "current")))
    paths = tracker.export_end_of_season_package(season_id=rep.get("season_id"), output_dir=out_dir, report=rep)
    tc = rep.get("tier_counts", {})
    cc = rep.get("category_counts", {})
    print(
        f"[{_utc_now()}] Barrido finalizado ({round(time.time() - t0, 1)}s) | Temp={rep.get('season_id')} | "
        f"Cohorte={rep.get('cohort_size', 0)} | Unicas={rep.get('total_unique_matches', 0)} | "
        f"CRITICO={tc.get('CRITICO', 0)} | SOSPECHOSO={tc.get('SOSPECHOSO', 0)} | AI_BOT={cc.get('AI_BOT_CANDIDATE', 0)} | "
        f"AUTO_DERANK={cc.get('AUTO_DERANK_OR_SCRIPT', 0)} | WINTRADE={cc.get('PAIRWISE_WINTRADING', 0)}"
    )
    print(f"    Paquete Supercell actualizado: {paths['csv_path']}")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Rastreador Continuo Temporada Top 10,000 Clash Royale")
    parser.add_argument("--max-players", type=int, default=10000, help="Objetivo de jugadores Top Mundial (default: 10000)")
    parser.add_argument("--workers", type=int, default=10, help="Hilos concurrentes (default: 10)")
    parser.add_argument("--rps", type=float, default=18.0, help="Peticiones por segundo a la API (default: 18.0)")
    parser.add_argument("--db-path", type=str, default=os.path.join(os.path.abspath(os.path.dirname(__file__)), "season_ai_tracker.db"))
    parser.add_argument("--once", action="store_true", help="Ejecutar un solo barrido y exportar")
    parser.add_argument("--daemon", action="store_true", help="Mantener ejecucion continua en segundo plano")
    parser.add_argument("--priority-only", action="store_true", help="Pollear solo Top 1000 + sospechosos previos")
    parser.add_argument("--interval-hours", type=float, default=3.0, help="Horas entre barridos completos Top 10,000 (default: 3.0)")
    parser.add_argument("--priority-interval-minutes", type=float, default=60.0, help="Minutos entre barridos prioritarios intermedios (default: 60)")
    parser.add_argument("--export-only", action="store_true", help="Solo exportar reporte final sin consultar API")
    parser.add_argument("--season-id", type=str, default=None, help="Temporada especifica para --export-only")
    args = parser.parse_args()

    base_dir = os.path.abspath(os.path.dirname(__file__))
    tracker = SeasonLongAITracker(db_path=args.db_path, requests_per_sec=args.rps)

    if args.export_only:
        rep = tracker.evaluate_season_cohort(season_id=args.season_id)
        out_dir = os.path.join(base_dir, "season_reports", str(rep.get("season_id", "current")))
        paths = tracker.export_end_of_season_package(season_id=rep.get("season_id"), output_dir=out_dir, report=rep)
        print(f"[OK] Paquete exportado para temporada {rep.get('season_id')}:")
        print(f"    CSV  : {paths['csv_path']}")
        print(f"    MD   : {paths['markdown_path']}")
        print(f"    JSON : {paths['json_path']}")
        return

    if not tracker.token:
        print("[ERROR] No se encontro token valido de Supercell en clash_api_key.txt o tracker.py.")
        sys.exit(1)

    if not args.daemon or args.once:
        ok = _run_and_export(tracker, base_dir, args.max_players, args.workers, args.priority_only)
        sys.exit(0 if ok else 1)

    full_interval_sec = max(1800.0, float(args.interval_hours) * 3600.0)
    prio_interval_sec = max(600.0, float(args.priority_interval_minutes) * 60.0)
    last_full_ts = 0.0
    last_prio_ts = 0.0

    print(
        f"[*] Daemon Top 10,000 activo | full_cada={args.interval_hours}h "
        f"| prioritario_cada={args.priority_interval_minutes}m | db={args.db_path}"
    )
    while True:
        now = time.time()
        run_full = (last_full_ts == 0.0) or ((now - last_full_ts) >= full_interval_sec)
        if run_full and not args.priority_only:
            ok = _run_and_export(tracker, base_dir, args.max_players, args.workers, priority_only=False)
            last_full_ts = time.time()
            last_prio_ts = last_full_ts
            if not ok and tracker._auth_blocked:
                print("[PAUSA] API devolvio HTTP 403. Reintentando en 15 minutos por si se actualiza el token/IP...")
                tracker._auth_blocked = False
                time.sleep(900)
                continue
        elif (now - last_prio_ts) >= prio_interval_sec:
            ok = _run_and_export(tracker, base_dir, args.max_players, args.workers, priority_only=True)
            last_prio_ts = time.time()
            if not ok and tracker._auth_blocked:
                tracker._auth_blocked = False
                time.sleep(900)
                continue

        time.sleep(30)


if __name__ == "__main__":
    main()
