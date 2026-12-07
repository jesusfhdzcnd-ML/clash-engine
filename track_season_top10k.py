"""
Continuous Season-Long Top 10,000 Deduplicated AI/Bot Tracker CLI
-----------------------------------------------------------------
Incrementally tracks up to the Global Top 10,000 Path of Legends cohort across
the entire active season (and resets automatically at the next season rollover),
preventing duplicate match counting via a composite SQLite WAL primary key.

Usage:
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
    mode_label = "PRIORITY (Top 1000 + Flagged)" if priority_only else f"FULL (Top {max_players})"
    print(f"[{_utc_now()}] Starting {mode_label} sweep | workers={workers}...")

    def _on_prog(done: int, total: int, new_cnt: int, dup_cnt: int) -> None:
        if done % 250 == 0 or done == total:
            elapsed = max(0.1, time.time() - t0)
            rate = done / elapsed
            eta_sec = int((total - done) / max(0.1, rate))
            print(
                f"  -> [{done}/{total}] Players={rate:.1f}/s | "
                f"New PoL={new_cnt} | Duplicates blocked={dup_cnt} | ETA ~{eta_sec}s"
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
        f"[{_utc_now()}] Sweep finished ({round(time.time() - t0, 1)}s) | Season={rep.get('season_id')} | "
        f"Cohort={rep.get('cohort_size', 0)} | Unique={rep.get('total_unique_matches', 0)} | "
        f"CRITICAL={tc.get('CRITICAL', 0)} | SUSPICIOUS={tc.get('SUSPICIOUS', 0)} | AI_BOT={cc.get('AI_BOT_CANDIDATE', 0)} | "
        f"AUTO_DERANK={cc.get('AUTO_DERANK_OR_SCRIPT', 0)} | WINTRADE={cc.get('PAIRWISE_WINTRADING', 0)}"
    )
    print(f"    Supercell package updated: {paths['csv_path']}")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Continuous Top 10,000 Season AI/Bot Tracker for Clash Royale")
    parser.add_argument("--max-players", type=int, default=10000, help="Target Global Top players count (default: 10000)")
    parser.add_argument("--workers", type=int, default=10, help="Concurrent worker threads (default: 10)")
    parser.add_argument("--rps", type=float, default=18.0, help="API requests per second cap (default: 18.0)")
    parser.add_argument("--db-path", type=str, default=os.path.join(os.path.abspath(os.path.dirname(__file__)), "season_ai_tracker.db"))
    parser.add_argument("--once", action="store_true", help="Run a single sweep and export")
    parser.add_argument("--daemon", action="store_true", help="Keep running continuously in the background")
    parser.add_argument("--priority-only", action="store_true", help="Poll only Top 1000 + previously flagged players")
    parser.add_argument("--interval-hours", type=float, default=3.0, help="Hours between full Top 10,000 sweeps (default: 3.0)")
    parser.add_argument("--priority-interval-minutes", type=float, default=60.0, help="Minutes between intermediate priority sweeps (default: 60)")
    parser.add_argument("--export-only", action="store_true", help="Export season report directly from SQLite without calling API")
    parser.add_argument("--season-id", type=str, default=None, help="Specific season ID for --export-only")
    args = parser.parse_args()

    base_dir = os.path.abspath(os.path.dirname(__file__))
    tracker = SeasonLongAITracker(db_path=args.db_path, requests_per_sec=args.rps)

    if args.export_only:
        rep = tracker.evaluate_season_cohort(season_id=args.season_id)
        out_dir = os.path.join(base_dir, "season_reports", str(rep.get("season_id", "current")))
        paths = tracker.export_end_of_season_package(season_id=rep.get("season_id"), output_dir=out_dir, report=rep)
        print(f"[OK] Package exported for season {rep.get('season_id')}:")
        print(f"    CSV  : {paths['csv_path']}")
        print(f"    MD   : {paths['markdown_path']}")
        print(f"    JSON : {paths['json_path']}")
        return

    if not tracker.token:
        print("[ERROR] No valid Supercell API token found in clash_api_key.txt or tracker.py.")
        sys.exit(1)

    if not args.daemon or args.once:
        ok = _run_and_export(tracker, base_dir, args.max_players, args.workers, args.priority_only)
        sys.exit(0 if ok else 1)

    full_interval_sec = max(1800.0, float(args.interval_hours) * 3600.0)
    prio_interval_sec = max(600.0, float(args.priority_interval_minutes) * 60.0)
    last_full_ts = 0.0
    last_prio_ts = 0.0

    print(
        f"[*] Top 10,000 Daemon active | full_every={args.interval_hours}h "
        f"| priority_every={args.priority_interval_minutes}m | db={args.db_path}"
    )
    while True:
        now = time.time()
        run_full = (last_full_ts == 0.0) or ((now - last_full_ts) >= full_interval_sec)
        if run_full and not args.priority_only:
            ok = _run_and_export(tracker, base_dir, args.max_players, args.workers, priority_only=False)
            last_full_ts = time.time()
            last_prio_ts = last_full_ts
            if not ok and tracker._auth_blocked:
                print("[PAUSE] API returned HTTP 403. Retrying in 15 minutes in case token/IP updates...")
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
