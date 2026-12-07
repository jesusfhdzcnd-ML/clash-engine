"""
Global Top 1,000+ AI / Bot Forensic Scanner CLI
------------------------------------------------
Scans the official Path of Legends global leaderboard via the Supercell API,
audits strictly verified active-season server telemetry (elixirLeaked, battleTime,
seasonal Elo delta, Win-Trading, and deck rigidity) and exports executive
reports ready for escalation to the Supercell Fair Play team.

Usage:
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
    parser = argparse.ArgumentParser(description="Clash Royale Global Top AI/Bot Forensic Scanner")
    parser.add_argument("--max-players", type=int, default=1000, help="Target Global Top player count (default: 1000)")
    parser.add_argument("--workers", type=int, default=8, help="Concurrent API worker threads (default: 8)")
    parser.add_argument("--expand-opponents", action="store_true", help="Expand beyond 1,000 using active Path of Legends opponents")
    parser.add_argument("--no-resume", action="store_true", help="Ignore SQLite cache and scan from scratch")
    parser.add_argument("--output-dir", type=str, default=os.path.abspath(os.path.dirname(__file__)), help="Output directory")
    args = parser.parse_args()

    t0 = time.time()
    scanner = GlobalLeaderboardAIScanner(
        db_path=os.path.join(args.output_dir, "global_ai_scan.db"),
        requests_per_sec=16.0
    )

    print(f"[*] Starting live forensic scan of Global Top (target={args.max_players}, workers={args.workers})...")
    if not scanner.token:
        print("[ERROR] No valid Supercell API token found.")
        sys.exit(1)

    def _on_progress(done: int, total: int, tiers: dict) -> None:
        if done % 50 == 0 or done == total:
            elapsed = max(0.1, time.time() - t0)
            rate = done / elapsed
            print(
                f"  -> [{done}/{total}] Scanned | Prelim CRITICAL: {tiers.get('CRITICAL', 0)} "
                f"| Prelim SUSPICIOUS: {tiers.get('SUSPICIOUS', 0)} | Speed: {rate:.1f} players/s"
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

    print("\n[OK] Global Top Scan (ACTIVE SEASON) completed and cohort-calibrated:")
    print(f"    * Audited PoL Season          : {summary.get('season_id', 'Current')} (since {summary.get('season_start_utc', 'N/A')})")
    print(f"    * Players Analyzed            : {summary.get('cohort_size', 0)}")
    print(f"    * CRITICAL (Direct Escalation): {tc.get('CRITICAL', 0)}")
    print(f"    * SUSPICIOUS (Watchlist)      : {tc.get('SUSPICIOUS', 0)}")
    print(f"    * WATCHLIST (Minor Outlier)   : {tc.get('WATCHLIST', 0)}")
    print(f"    * CLEAN (Organic Human)       : {tc.get('CLEAN', 0)}")
    print(
        f"    * Category Breakdown          : AI_BOT={cc.get('AI_BOT_CANDIDATE', 0)} "
        f"| AUTO_DERANK={cc.get('AUTO_DERANK_OR_SCRIPT', 0)} "
        f"| WINTRADE={cc.get('PAIRWISE_WINTRADING', 0)} "
        f"| SPIKE={cc.get('SEASONAL_SPIKE_OUTLIER', 0)}"
    )
    print(f"    * Median PoL Elixir Leaked    : {bl.get('median_elixir_leaked')} drops")
    print(f"    * Median Unbroken B2B Chain   : {bl.get('median_unbroken_chain')} matches")
    print(f"    * Median <=360s Requeue Rate  : {bl.get('median_b2b_requeue_pct')}%")
    print(f"    * Median Seasonal Elo Jump    : {bl.get('median_elo_jump_vs_last')}")
    print("    * Generated Supercell Fair Play files:")
    print(f"      - Full JSON       : {paths['json_report']}")
    print(f"      - Escalation CSV  : {paths['csv_escalation']}")
    print(f"      - Report Markdown : {paths['markdown_report']}")


if __name__ == "__main__":
    main()
