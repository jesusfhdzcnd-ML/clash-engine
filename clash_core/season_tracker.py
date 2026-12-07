import csv
import json
import math
import os
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from .global_scanner import GlobalLeaderboardAIScanner, _ThreadSafeRateLimiter
from .tracker import resolve_api_key


PRIORITY_COUNTRY_CODES: List[str] = [
    "US", "CN", "JP", "BR", "MX", "KR", "DE", "FR", "ES", "TR",
    "GB", "RU", "IT", "CA", "AR", "CO", "CL", "PE", "VE", "SA",
    "EG", "IR", "IN", "ID", "TW", "HK", "PL", "NL", "UA", "AU",
    "PH", "VN", "TH", "MY", "SG", "SE", "PT", "CZ", "RO", "GR",
    "BE", "CH", "AT", "FI", "IL", "AE", "IQ", "MA", "DZ", "ZA"
]


class SeasonLongAITracker:
    """
    Full-Season Longitudinal Top 10,000 Global AI/Bot Tracker (Zero Duplicates).

    Accumulates all unique Path of Legends matches across an active season in SQLite WAL
    using a deterministic composite primary key:
        match_uid = "{season_id}|{player_tag}|{battle_time_sec_utc}|{opp_tag}"
    This ensures no repeated battle is ever double-counted across periodic sweeps,
    and no prior-season or friendly clanMate matches contaminate the cohort.
    """

    BASE_URL = GlobalLeaderboardAIScanner.BASE_URL

    def __init__(
        self,
        api_key: Optional[str] = None,
        db_path: str = "season_ai_tracker.db",
        requests_per_sec: float = 18.0
    ):
        self.token = resolve_api_key(api_key)
        self.db_path = db_path
        self.rate_limiter = _ThreadSafeRateLimiter(requests_per_sec=requests_per_sec)
        self._db_lock = threading.Lock()
        self._country_id_cache: Optional[Dict[str, int]] = None
        self._auth_blocked = False
        self._init_db()

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path, timeout=30.0, check_same_thread=False)
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA busy_timeout=30000")
            yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        parent = os.path.dirname(os.path.abspath(self.db_path))
        if parent and not os.path.exists(parent):
            os.makedirs(parent, exist_ok=True)
        with self._db_lock:
            with self._connect() as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS season_players (
                        season_id TEXT NOT NULL,
                        tag TEXT NOT NULL,
                        name TEXT,
                        clan_name TEXT,
                        current_rank INTEGER DEFAULT 0,
                        current_elo INTEGER DEFAULT 0,
                        peak_elo INTEGER DEFAULT 0,
                        first_seen_elo INTEGER DEFAULT 0,
                        last_season_elo INTEGER DEFAULT 0,
                        best_season_elo INTEGER DEFAULT 0,
                        last_season_rank INTEGER,
                        first_seen_utc TEXT,
                        last_polled_utc TEXT,
                        last_profile_refresh_ts REAL DEFAULT 0.0,
                        poll_count INTEGER DEFAULT 0,
                        is_priority_watch INTEGER DEFAULT 0,
                        PRIMARY KEY (season_id, tag)
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS pol_matches (
                        match_uid TEXT PRIMARY KEY,
                        season_id TEXT NOT NULL,
                        player_tag TEXT NOT NULL,
                        battle_time_utc TEXT NOT NULL,
                        battle_ts REAL NOT NULL,
                        opp_tag TEXT NOT NULL,
                        league_number INTEGER DEFAULT 7,
                        player_crowns INTEGER DEFAULT 0,
                        opp_crowns INTEGER DEFAULT 0,
                        is_win INTEGER DEFAULT 0,
                        player_elixir_leaked REAL,
                        opp_elixir_leaked REAL,
                        player_starting_elo INTEGER DEFAULT 0,
                        deck_hash TEXT,
                        game_mode TEXT,
                        recorded_at_utc TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_pol_matches_player ON pol_matches (season_id, player_tag, battle_ts)"
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS elo_snapshots (
                        season_id TEXT NOT NULL,
                        tag TEXT NOT NULL,
                        snapshot_hour_utc TEXT NOT NULL,
                        elo_rating INTEGER DEFAULT 0,
                        rank INTEGER DEFAULT 0,
                        captured_ts REAL NOT NULL,
                        PRIMARY KEY (season_id, tag, snapshot_hour_utc)
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS tracker_runs (
                        run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        season_id TEXT NOT NULL,
                        sweep_mode TEXT,
                        started_utc TEXT,
                        finished_utc TEXT,
                        players_discovered INTEGER DEFAULT 0,
                        players_polled INTEGER DEFAULT 0,
                        new_matches_inserted INTEGER DEFAULT 0,
                        duplicates_skipped INTEGER DEFAULT 0,
                        total_unique_matches INTEGER DEFAULT 0,
                        critical_count INTEGER DEFAULT 0,
                        suspicious_count INTEGER DEFAULT 0,
                        ai_bot_count INTEGER DEFAULT 0,
                        status TEXT,
                        notes TEXT
                    )
                    """
                )
                run_cols = {
                    r[1] for r in conn.execute("PRAGMA table_info(tracker_runs)").fetchall()
                }
                if "critico_count" in run_cols and "critical_count" not in run_cols:
                    conn.execute("ALTER TABLE tracker_runs RENAME COLUMN critico_count TO critical_count")
                if "sospechoso_count" in run_cols and "suspicious_count" not in run_cols:
                    conn.execute("ALTER TABLE tracker_runs RENAME COLUMN sospechoso_count TO suspicious_count")
                conn.commit()

    def _api_get_json(self, endpoint: str, max_retries: int = 4, timeout: int = 12) -> Optional[Any]:
        if not self.token or self._auth_blocked:
            return None
        url = f"{self.BASE_URL}{endpoint}"
        headers = {
            "Authorization": f"Bearer {self.token}",
            "User-Agent": "ClashSeasonTrackerTop10K/1.0",
            "Accept": "application/json"
        }
        for attempt in range(max_retries):
            self.rate_limiter.acquire()
            req = urllib.request.Request(url, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as he:
                if he.code == 403:
                    self._auth_blocked = True
                    return None
                if he.code in (429, 500, 502, 503, 504):
                    time.sleep(min(8.0, 0.75 * (2 ** attempt)))
                    continue
                return None
            except Exception:
                if attempt < max_retries - 1:
                    time.sleep(0.4 * (attempt + 1))
                    continue
                return None
        return None

    def _get_country_location_map(self) -> Dict[str, int]:
        if self._country_id_cache is not None:
            return self._country_id_cache
        data = self._api_get_json("/locations")
        mapping: Dict[str, int] = {}
        for it in (data or {}).get("items", []):
            if it.get("isCountry") and it.get("countryCode") and it.get("id"):
                mapping[str(it["countryCode"]).upper()] = int(it["id"])
        self._country_id_cache = mapping
        return mapping

    @staticmethod
    def _norm_clan_name(raw_clan: Any) -> str:
        c = str(raw_clan or "").strip()
        if not c or c == "Sin Clan":
            return "No Clan"
        return c

    def discover_top_10k_players(
        self,
        max_players: int = 10000,
        workers: int = 8,
        active_season_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Reconstructs up to 10,000 active players for the ACTIVE season by combining
        the official global ranking (1..1000) and country Path of Legends boards.
        On Day 1 after a monthly season reset (live rankings empty), falls back
        automatically to the prior SQLite cohort or Supercell's latest archived season
        with elo_rating=0 and rank=0 to track Day-1 climb matches without missing data.
        """
        players_by_tag: Dict[str, Dict[str, Any]] = {}
        cur_sid = active_season_id or GlobalLeaderboardAIScanner._get_current_season_start_utc()[0]

        g_data = self._api_get_json(f"/locations/global/pathoflegend/players?limit={min(1000, max_players)}")
        for idx, it in enumerate((g_data or {}).get("items", [])):
            tag = GlobalLeaderboardAIScanner._clean_tag(it.get("tag", ""))
            if not tag:
                continue
            rank = int(it.get("rank") or (idx + 1))
            elo = int(it.get("eloRating") or it.get("trophies") or 0)
            players_by_tag[tag] = {
                "tag": tag,
                "name": str(it.get("name") or "Player"),
                "clan_name": self._norm_clan_name((it.get("clan") or {}).get("name")),
                "rank": rank,
                "elo_rating": elo,
                "is_global_top1000": True,
                "is_early_season_seed": False
            }

        if len(players_by_tag) < max_players and not self._auth_blocked:
            country_map = self._get_country_location_map()
            target_lids = [country_map[cc] for cc in PRIORITY_COUNTRY_CODES if cc in country_map]

            def _fetch_country_board(lid: int) -> List[Dict[str, Any]]:
                d = self._api_get_json(f"/locations/{lid}/pathoflegend/players?limit=1000")
                return (d or {}).get("items", [])

            reg_lock = threading.Lock()
            with ThreadPoolExecutor(max_workers=max(1, min(8, workers))) as pool:
                futs = [pool.submit(_fetch_country_board, lid) for lid in target_lids]
                for fut in as_completed(futs):
                    try:
                        items = fut.result() or []
                    except Exception:
                        items = []
                    with reg_lock:
                        for it in items:
                            tag = GlobalLeaderboardAIScanner._clean_tag(it.get("tag", ""))
                            if not tag:
                                continue
                            elo = int(it.get("eloRating") or it.get("trophies") or 0)
                            existing = players_by_tag.get(tag)
                            if existing:
                                if elo > existing["elo_rating"] and not existing["is_global_top1000"]:
                                    existing["elo_rating"] = elo
                            else:
                                players_by_tag[tag] = {
                                    "tag": tag,
                                    "name": str(it.get("name") or "Player"),
                                    "clan_name": self._norm_clan_name((it.get("clan") or {}).get("name")),
                                    "rank": 0,
                                    "elo_rating": elo,
                                    "is_global_top1000": False,
                                    "is_early_season_seed": False
                                }

        # Fallback A (Day 1 after reset): seed from previous season stored in SQLite without copying old Elo
        if len(players_by_tag) < max_players:
            needed = max_players - len(players_by_tag)
            with self._db_lock:
                with self._connect() as conn:
                    prev_row = conn.execute(
                        "SELECT season_id FROM season_players WHERE season_id != ? ORDER BY season_id DESC LIMIT 1",
                        (cur_sid,)
                    ).fetchone()
                    if prev_row:
                        prev_sid = prev_row[0]
                        seed_rows = conn.execute(
                            """
                            SELECT tag, name, clan_name
                            FROM season_players
                            WHERE season_id = ?
                            ORDER BY is_priority_watch DESC,
                                     CASE WHEN current_rank > 0 THEN current_rank ELSE 999999 END ASC,
                                     peak_elo DESC
                            LIMIT ?
                            """,
                            (prev_sid, needed + len(players_by_tag))
                        ).fetchall()
                        for tg, nm, cn in seed_rows:
                            if tg not in players_by_tag:
                                players_by_tag[tg] = {
                                    "tag": tg,
                                    "name": str(nm or "Player"),
                                    "clan_name": self._norm_clan_name(cn),
                                    "rank": 0,
                                    "elo_rating": 0,
                                    "is_global_top1000": False,
                                    "is_early_season_seed": True
                                }
                                if len(players_by_tag) >= max_players:
                                    break

        # Fallback B (empty DB on Day 1): seed from latest Supercell archived global season
        if len(players_by_tag) < max_players and not self._auth_blocked:
            seasons_data = self._api_get_json("/locations/global/seasons")
            s_items = (seasons_data or {}).get("items", [])
            if s_items:
                latest_id = s_items[-1].get("id")
                if latest_id:
                    arch = self._api_get_json(
                        f"/locations/global/pathoflegend/{urllib.parse.quote(str(latest_id))}/rankings/players?limit=1000"
                    )
                    for it in (arch or {}).get("items", []):
                        tg = GlobalLeaderboardAIScanner._clean_tag(it.get("tag", ""))
                        if not tg or tg in players_by_tag:
                            continue
                        players_by_tag[tg] = {
                            "tag": tg,
                            "name": str(it.get("name") or "Player"),
                            "clan_name": self._norm_clan_name((it.get("clan") or {}).get("name")),
                            "rank": 0,
                            "elo_rating": 0,
                            "is_global_top1000": False,
                            "is_early_season_seed": True
                        }
                        if len(players_by_tag) >= max_players:
                            break

        global_entries = [p for p in players_by_tag.values() if p["is_global_top1000"]]
        global_entries.sort(key=lambda x: x["rank"])

        regional_entries = [
            p for p in players_by_tag.values()
            if not p["is_global_top1000"] and not p.get("is_early_season_seed")
        ]
        regional_entries.sort(key=lambda x: x["elo_rating"], reverse=True)
        start_reg_rank = (global_entries[-1]["rank"] + 1) if global_entries else 1
        for offset, ent in enumerate(regional_entries):
            ent["rank"] = start_reg_rank + offset

        early_entries = [p for p in players_by_tag.values() if p.get("is_early_season_seed")]

        combined = global_entries + regional_entries + early_entries
        return combined[:max_players]

    @classmethod
    def _build_canonical_match_rows(
        cls,
        season_id: str,
        season_start_ts: float,
        player_tag: str,
        battlelog: List[Dict[str, Any]]
    ) -> Tuple[List[Tuple[Any, ...]], List[Tuple[str, int]]]:
        """
        Converts raw /battlelog entries into unique rows strictly filtered to active-season 1v1 PoL,
        generating a deterministic UTC-second deduplication key.
        """
        clean_p_tag = GlobalLeaderboardAIScanner._clean_tag(player_tag)
        recorded_now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows: List[Tuple[Any, ...]] = []
        l7_opponents: List[Tuple[str, int]] = []

        for rb in battlelog or []:
            teams = rb.get("team", [])
            opps = rb.get("opponent", [])
            if len(teams) != 1 or len(opps) != 1:
                continue
            b_type = str(rb.get("type", "")).lower()
            gm_name = str((rb.get("gameMode") or {}).get("name") or "")
            gm_low = gm_name.lower()
            if (
                b_type != "pathoflegend"
                or "friendly" in gm_low
                or "2v2" in gm_low
                or "teamvsteam" in gm_low
                or "boat" in gm_low
            ):
                continue

            ts_parsed = GlobalLeaderboardAIScanner._parse_battle_time(rb.get("battleTime"))
            if ts_parsed is None or ts_parsed < season_start_ts:
                continue

            league_num = int(rb.get("leagueNumber") or 7)
            # Prevent delayed prior-season League 7 matches from leaking across the reset boundary within the first 15 min
            if league_num == 7 and (ts_parsed - season_start_ts) < 900.0:
                continue

            team = teams[0]
            opp = opps[0]
            opp_tag = GlobalLeaderboardAIScanner._clean_tag(opp.get("tag", ""))
            if not opp_tag:
                continue

            sec_iso = datetime.fromtimestamp(int(ts_parsed), tz=timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            match_uid = f"{season_id}|{clean_p_tag}|{sec_iso}|{opp_tag}"

            t_crowns = int(team.get("crowns", 0) or 0)
            o_crowns = int(opp.get("crowns", 0) or 0)
            is_win = 1 if t_crowns > o_crowns else 0
            t_leak = team.get("elixirLeaked")
            o_leak = opp.get("elixirLeaked")
            t_leak_v = float(t_leak) if t_leak is not None else None
            o_leak_v = float(o_leak) if o_leak is not None else None
            start_elo = int(team.get("startingTrophies") or 0)
            cards = sorted([str(c.get("name", "")) for c in team.get("cards", []) if c.get("name")])
            deck_hash = "|".join(cards)

            rows.append((
                match_uid,
                season_id,
                clean_p_tag,
                sec_iso,
                float(ts_parsed),
                opp_tag,
                league_num,
                t_crowns,
                o_crowns,
                is_win,
                t_leak_v,
                o_leak_v,
                start_elo,
                deck_hash,
                gm_name,
                recorded_now
            ))

            if league_num == 7:
                opp_rank = int(opp.get("globalRank") or 0)
                if 0 < opp_rank <= 10000:
                    l7_opponents.append((opp_tag, opp_rank))

        return rows, l7_opponents

    def ingest_player_battlelog(
        self,
        season_id: str,
        season_start_ts: float,
        player_tag: str,
        battlelog: List[Dict[str, Any]]
    ) -> Tuple[int, int, List[Tuple[str, int]]]:
        """
        Inserts unique PoL matches into SQLite with INSERT OR IGNORE.
        Returns (new_inserted, duplicates_skipped, discovered_l7_opponents).
        """
        rows, l7_opps = self._build_canonical_match_rows(
            season_id=season_id,
            season_start_ts=season_start_ts,
            player_tag=player_tag,
            battlelog=battlelog
        )
        if not rows:
            return 0, 0, l7_opps

        inserted = 0
        skipped = 0
        sql = """
            INSERT OR IGNORE INTO pol_matches (
                match_uid, season_id, player_tag, battle_time_utc, battle_ts,
                opp_tag, league_number, player_crowns, opp_crowns, is_win,
                player_elixir_leaked, opp_elixir_leaked, player_starting_elo,
                deck_hash, game_mode, recorded_at_utc
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        with self._db_lock:
            with self._connect() as conn:
                for row in rows:
                    cur = conn.execute(sql, row)
                    if cur.rowcount and cur.rowcount > 0:
                        inserted += 1
                    else:
                        skipped += 1
                conn.commit()
        return inserted, skipped, l7_opps

    @staticmethod
    def _sliding_window_circadian(timestamps: List[float], window_sec: float) -> Tuple[int, int, float, str]:
        """
        O(N) two-pointer sliding sweep to compute peak active UTC hours, match volume,
        and longest rest gap inside a deduplicated 24h or 48h window.
        """
        if len(timestamps) < 2:
            return (1 if timestamps else 0), len(timestamps), (24.0 if window_sec <= 86400.0 else 48.0), ""

        best_hrs = 0
        best_cnt = 0
        best_left = 0
        best_right = 0
        right = 0
        n = len(timestamps)

        for left in range(n):
            t_start = timestamps[left]
            cutoff = t_start + window_sec
            while right < n and timestamps[right] <= cutoff:
                right += 1
            win_slice = timestamps[left:right]
            distinct_hrs = len({int((t - t_start) // 3600) for t in win_slice})
            cnt = len(win_slice)
            if (distinct_hrs, cnt) > (best_hrs, best_cnt):
                best_hrs = distinct_hrs
                best_cnt = cnt
                best_left = left
                best_right = right

        best_slice = timestamps[best_left:best_right]
        start_utc = datetime.fromtimestamp(best_slice[0], tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if len(best_slice) >= 2:
            max_gap_hr = round(max(best_slice[i + 1] - best_slice[i] for i in range(len(best_slice) - 1)) / 3600.0, 2)
        else:
            max_gap_hr = 24.0
        return best_hrs, best_cnt, max_gap_hr, start_utc

    @classmethod
    def evaluate_player_ledger(
        cls,
        player_meta: Dict[str, Any],
        match_rows: List[Tuple[Any, ...]],
        max_24h_elo_gain: int = 0
    ) -> Dict[str, Any]:
        """
        Longitudinally evaluates ALL unique active-season matches accumulated for an account
        in `season_ai_tracker.db` (from dozens to thousands of matches).
        `match_rows` ordered ASC by `battle_ts`:
        (battle_ts, opp_tag, player_crowns, opp_crowns, is_win, player_elixir_leaked, opp_elixir_leaked, deck_hash, league_number)
        """
        season_id = str(player_meta.get("season_id") or "")
        tag = str(player_meta.get("tag") or "")
        name = str(player_meta.get("name") or "Player")
        clan_name = cls._norm_clan_name(player_meta.get("clan_name"))
        rank = int(player_meta.get("current_rank") or 0)
        elo_rating = int(player_meta.get("current_elo") or 0)
        peak_elo = max(elo_rating, int(player_meta.get("peak_elo") or 0))
        last_season_elo = int(player_meta.get("last_season_elo") or 0)
        best_season_elo = int(player_meta.get("best_season_elo") or 0)
        last_season_rank = player_meta.get("last_season_rank")

        elo_jump_vs_last = (peak_elo - last_season_elo) if (peak_elo > 0 and last_season_elo > 0) else (peak_elo if last_season_elo == 0 else 0)
        elo_jump_vs_best = (peak_elo - best_season_elo) if (peak_elo > 0 and best_season_elo > 0) else (peak_elo if best_season_elo == 0 else 0)

        leaks: List[float] = []
        opp_leaks: List[float] = []
        timestamps: List[float] = []
        deck_counts: Dict[str, int] = {}
        opp_stats: Dict[str, Dict[str, int]] = {}
        wins_pol = 0

        loss_streak = 0
        post_loss_leaks: List[float] = []
        normal_leaks: List[float] = []
        max_loss_streak_no_switch = 0
        cur_loss_ns = 0
        prev_deck: Optional[str] = None
        prev_ts: Optional[float] = None

        longest_unbroken_chain = 1 if match_rows else 0
        cur_chain = 1 if match_rows else 0
        dts: List[float] = []
        loss_transitions = 0
        loss_instant_requeues = 0
        rapid_sub90_losses = 0
        prev_is_win: Optional[int] = None

        for idx, m in enumerate(match_rows):
            ts_v, o_tag, p_cr, o_cr, won_i, p_lk, o_lk, d_hash, _ = m
            ts_f = float(ts_v)
            timestamps.append(ts_f)
            if won_i:
                wins_pol += 1
            if p_lk is not None:
                p_lk_f = float(p_lk)
                leaks.append(p_lk_f)
                if loss_streak >= 2:
                    post_loss_leaks.append(p_lk_f)
                else:
                    normal_leaks.append(p_lk_f)
            if o_lk is not None:
                o_lk_f = float(o_lk)
                opp_leaks.append(o_lk_f)
            else:
                o_lk_f = None

            if d_hash:
                deck_counts[d_hash] = deck_counts.get(d_hash, 0) + 1

            if o_tag:
                st = opp_stats.setdefault(
                    o_tag,
                    {"matches": 0, "wins": 0, "losses": 0, "ghost_wins": 0, "ghost_losses": 0}
                )
                st["matches"] += 1
                if won_i:
                    st["wins"] += 1
                else:
                    st["losses"] += 1
                if p_cr == 0 and o_cr == 3 and p_lk is not None and float(p_lk) >= 12.0:
                    st["ghost_losses"] += 1
                if p_cr == 3 and o_cr == 0 and o_lk_f is not None and o_lk_f >= 12.0:
                    st["ghost_wins"] += 1

            if idx > 0 and prev_ts is not None:
                dt = max(0.0, ts_f - prev_ts)
                dts.append(dt)
                if dt <= 420.0:
                    cur_chain += 1
                    longest_unbroken_chain = max(longest_unbroken_chain, cur_chain)
                else:
                    cur_chain = 1

                if prev_is_win == 0:
                    loss_transitions += 1
                    if dt <= 360.0:
                        loss_instant_requeues += 1

                if won_i == 0 and p_cr == 0 and o_cr == 3 and dt <= 105.0:
                    rapid_sub90_losses += 1

            if not won_i:
                same_sess = (prev_ts is not None and (ts_f - prev_ts) <= 420.0)
                same_dk = (prev_deck is not None and d_hash == prev_deck)
                if cur_loss_ns == 0 or (same_sess and same_dk):
                    cur_loss_ns += 1
                else:
                    cur_loss_ns = 1
                max_loss_streak_no_switch = max(max_loss_streak_no_switch, cur_loss_ns)
            else:
                cur_loss_ns = 0

            loss_streak = 0 if won_i else (loss_streak + 1)
            prev_ts = ts_f
            prev_deck = d_hash
            prev_is_win = won_i

        n_matches = len(match_rows)
        if leaks:
            mean_leaked = sum(leaks) / len(leaks)
            std_leaked = math.sqrt(sum((x - mean_leaked) ** 2 for x in leaks) / len(leaks))
            iqr_leaked = GlobalLeaderboardAIScanner._compute_iqr(leaks)
            zero_leak_ratio = sum(1 for x in leaks if x <= 0.15) / len(leaks)
            sub_half_leak_ratio = sum(1 for x in leaks if x <= 0.50) / len(leaks)
        else:
            mean_leaked = 2.0
            std_leaked = 1.5
            iqr_leaked = 1.5
            zero_leak_ratio = 0.0
            sub_half_leak_ratio = 0.0

        mean_opp_leaked = (sum(opp_leaks) / len(opp_leaks)) if opp_leaks else mean_leaked
        leak_advantage = mean_opp_leaked - mean_leaked

        # 1. Longitudinal Robotic elixirLeaked Precision
        season_elixir_precision_anomaly = 8.0
        if len(leaks) >= 6:
            if len(leaks) >= 40 and mean_leaked <= 0.70 and std_leaked <= 0.85:
                season_elixir_precision_anomaly = 94.0
            elif len(leaks) >= 80 and mean_leaked <= 0.85 and leak_advantage >= 2.0:
                season_elixir_precision_anomaly = 92.0
            elif mean_leaked <= 0.25 and zero_leak_ratio >= 0.60:
                season_elixir_precision_anomaly = 96.0
            elif mean_leaked <= 0.55 and std_leaked <= 0.85 and zero_leak_ratio >= 0.35:
                season_elixir_precision_anomaly = 84.0
            elif mean_leaked <= 0.85 and std_leaked <= 1.05 and sub_half_leak_ratio >= 0.45:
                season_elixir_precision_anomaly = 72.0
            elif mean_leaked <= 1.15 and std_leaked <= 1.20 and leak_advantage >= 1.5:
                season_elixir_precision_anomaly = 60.0
            elif mean_leaked <= 1.50 and std_leaked <= 1.30:
                season_elixir_precision_anomaly = 38.0

        # 2. 24h + 48h Multi-Day Circadian & Automated Cadence
        active_hours_24h, matches_24h, max_sleep_24h, start_24h_utc = cls._sliding_window_circadian(timestamps, 86400.0)
        active_hours_48h, matches_48h, max_sleep_48h, start_48h_utc = cls._sliding_window_circadian(timestamps, 172800.0)

        b2b_requeue_ratio = (sum(1 for d in dts if d <= 360.0) / len(dts)) if dts else 0.0
        post_loss_instant_requeue_pct = (loss_instant_requeues / loss_transitions) if loss_transitions > 0 else 0.0

        season_cadence_automation_anomaly = 8.0
        if len(dts) >= 6:
            if active_hours_48h >= 36 and max_sleep_48h <= 3.5 and matches_48h >= 50:
                season_cadence_automation_anomaly = 98.0
            elif active_hours_24h >= 18 and max_sleep_24h <= 3.5 and matches_24h >= 25:
                season_cadence_automation_anomaly = 96.0
            elif rapid_sub90_losses >= 4:
                season_cadence_automation_anomaly = 94.0
            elif longest_unbroken_chain >= 25 and b2b_requeue_ratio >= 0.90:
                season_cadence_automation_anomaly = 90.0
            elif longest_unbroken_chain >= 18 and b2b_requeue_ratio >= 0.85:
                season_cadence_automation_anomaly = 76.0
            elif longest_unbroken_chain >= 12 and b2b_requeue_ratio >= 0.78 and loss_transitions >= 4 and post_loss_instant_requeue_pct >= 0.85:
                season_cadence_automation_anomaly = 64.0
            elif longest_unbroken_chain >= 10 and b2b_requeue_ratio >= 0.70:
                season_cadence_automation_anomaly = 42.0

        # 3. Seasonal Rank Spike & Peak Elo Velocity
        season_rank_spike_anomaly = 8.0
        if peak_elo >= 3000 and last_season_elo == 0 and best_season_elo == 0:
            season_rank_spike_anomaly = 88.0
        elif peak_elo >= 3000 and last_season_elo > 0 and elo_jump_vs_last >= 900 and (best_season_elo == 0 or elo_jump_vs_best >= 600):
            season_rank_spike_anomaly = 82.0
        elif peak_elo >= 2800 and last_season_elo == 0 and best_season_elo > 0 and elo_jump_vs_best >= 450:
            season_rank_spike_anomaly = 68.0
        elif (
            peak_elo >= 2800
            and (last_season_rank is None or int(last_season_rank) > 5000)
            and 0 < rank <= 500
        ):
            season_rank_spike_anomaly = 64.0
        elif max_24h_elo_gain >= 700:
            season_rank_spike_anomaly = 64.0
        elif peak_elo >= 3000 and last_season_elo > 0 and elo_jump_vs_last >= 650:
            season_rank_spike_anomaly = 56.0

        # 4. Mechanical Rigidity & Anti-Tilt
        unique_decks = len(deck_counts)
        total_deck_entries = sum(deck_counts.values())
        dominant_deck_share = (max(deck_counts.values()) / total_deck_entries) if total_deck_entries else 0.0
        win_rate_pol = (wins_pol / n_matches) if n_matches else 0.0

        tilt_detected = bool(
            post_loss_leaks and normal_leaks and
            (sum(post_loss_leaks) / len(post_loss_leaks)) > (sum(normal_leaks) / len(normal_leaks)) + 0.35
        )

        season_mechanical_rigidity_anomaly = 10.0
        if n_matches >= 18 and unique_decks == 1 and not tilt_detected and mean_leaked <= 1.25:
            season_mechanical_rigidity_anomaly = 84.0
        elif (
            n_matches >= 15
            and dominant_deck_share >= 0.93
            and not tilt_detected
            and (
                mean_leaked <= 1.65
                or max_loss_streak_no_switch >= 5
                or win_rate_pol >= 0.82
                or win_rate_pol <= 0.20
            )
        ):
            season_mechanical_rigidity_anomaly = 70.0
        elif n_matches >= 12 and unique_decks == 1 and not tilt_detected:
            season_mechanical_rigidity_anomaly = 48.0
        elif tilt_detected:
            season_mechanical_rigidity_anomaly = 5.0

        # 5. Longitudinal Pairwise Win-Trading in PoL Queue
        max_same_opp = 0
        max_paired_ghosts = 0
        max_onesided_same_opp = 0
        most_repeated_opp = ""
        best_opp_key = (-1, -1)

        for o_t, st in opp_stats.items():
            pg = st["ghost_wins"] + st["ghost_losses"]
            mc = st["matches"]
            onesided = max(st["wins"], st["losses"]) if mc >= 4 else 0
            max_same_opp = max(max_same_opp, mc)
            max_paired_ghosts = max(max_paired_ghosts, pg)
            max_onesided_same_opp = max(max_onesided_same_opp, onesided)
            rk = (pg, mc)
            if rk > best_opp_key:
                best_opp_key = rk
                most_repeated_opp = o_t

        season_wintrading_anomaly = 4.0
        if max_paired_ghosts >= 2:
            season_wintrading_anomaly = 90.0
        elif max_onesided_same_opp >= 5:
            season_wintrading_anomaly = 86.0
        elif max_same_opp >= 3 and max_paired_ghosts >= 1:
            season_wintrading_anomaly = 76.0
        elif max_same_opp == 2 and max_paired_ghosts >= 1:
            season_wintrading_anomaly = 64.0

        # 6. Entropic Consistency
        season_consistency_entropy_anomaly = 10.0
        if len(leaks) >= 10 and iqr_leaked <= 0.45 and mean_leaked <= 1.20:
            season_consistency_entropy_anomaly = 80.0
        elif len(leaks) >= 8 and iqr_leaked <= 0.75 and mean_leaked <= 1.60:
            season_consistency_entropy_anomaly = 54.0

        # Longitudinal Hard Triggers
        hard_violation_tag = ""
        if active_hours_48h >= 36 and max_sleep_48h <= 3.5 and matches_48h >= 50:
            hard_violation_tag = "MULTI_DAY_CIRCADIAN_BOT"
        elif active_hours_24h >= 18 and max_sleep_24h <= 3.5 and matches_24h >= 25:
            hard_violation_tag = "CIRCADIAN_IMPOSSIBILITY_24H"
        elif rapid_sub90_losses >= 4:
            hard_violation_tag = "AUTO_DERANK_SCRIPT"
        elif max_paired_ghosts >= 2 or max_onesided_same_opp >= 5:
            hard_violation_tag = "PAIRWISE_WINTRADING_PROOF"
        elif len(leaks) >= 40 and ((mean_leaked <= 0.70 and std_leaked <= 0.85) or (len(leaks) >= 80 and mean_leaked <= 0.85 and leak_advantage >= 2.0)):
            hard_violation_tag = "SUSTAINED_ROBOTIC_LEAK_AI"
        elif len(leaks) >= 8 and mean_leaked <= 0.25 and zero_leak_ratio >= 0.60:
            hard_violation_tag = "ROBOTIC_ZERO_LEAK_BOT"
        elif (
            season_elixir_precision_anomaly >= 72.0
            and season_cadence_automation_anomaly >= 64.0
            and season_mechanical_rigidity_anomaly >= 60.0
        ):
            hard_violation_tag = "ROBOTIC_AI_MULTI_SIGNAL"

        rule_risk_score = round(
            0.28 * season_elixir_precision_anomaly +
            0.24 * season_cadence_automation_anomaly +
            0.18 * season_rank_spike_anomaly +
            0.14 * season_mechanical_rigidity_anomaly +
            0.10 * season_wintrading_anomaly +
            0.06 * season_consistency_entropy_anomaly,
            1
        )

        evidence_flags: List[str] = []
        red_flags_count = 0

        if season_elixir_precision_anomaly >= 60.0:
            red_flags_count += 1
            evidence_flags.append(
                f"Sustained AI precision: mean leak={mean_leaked:.2f} (std={std_leaked:.2f}, IQR={iqr_leaked:.2f}), adv={leak_advantage:+.2f} over n={len(leaks)} unique"
            )
        if season_cadence_automation_anomaly >= 60.0:
            red_flags_count += 1
            if active_hours_48h >= 36 and matches_48h >= 50:
                evidence_flags.append(
                    f"48h multi-day marathon: {active_hours_48h}h active / {matches_48h} matches since {start_48h_utc}, max gap={max_sleep_48h:.2f}h"
                )
            elif rapid_sub90_losses >= 4:
                evidence_flags.append(
                    f"Auto-Derank Script: {rapid_sub90_losses} rapid 0-3 losses <=105s apart in season {season_id}"
                )
            else:
                evidence_flags.append(
                    f"Automated cadence: chain={longest_unbroken_chain}, B2B={round(b2b_requeue_ratio*100, 1)}%, 24h={active_hours_24h}h/{matches_24h}m"
                )
        if season_rank_spike_anomaly >= 64.0:
            red_flags_count += 1
            evidence_flags.append(
                f"Seasonal spike: peak={peak_elo} (#{rank}) vs prev={last_season_elo} / best={best_season_elo} (max24h=+{max_24h_elo_gain})"
            )
        if season_mechanical_rigidity_anomaly >= 60.0:
            red_flags_count += 1
            evidence_flags.append(
                f"Deck rigidity: {unique_decks} deck(s) ({round(dominant_deck_share*100, 1)}%), WR={round(win_rate_pol*100, 1)}%, zero tilt over {n_matches} PoL"
            )
        if season_wintrading_anomaly >= 60.0:
            red_flags_count += 1
            evidence_flags.append(
                f"Pairwise Win-Trade: opponent {most_repeated_opp} ({max_same_opp}x in {n_matches} PoL), ghosts={max_paired_ghosts}"
            )

        if not evidence_flags:
            evidence_flags.append(
                f"Organic pattern ({n_matches} unique): leak={mean_leaked:.2f}, chain={longest_unbroken_chain}, 24h={active_hours_24h}h"
            )

        ai_triggers = (
            "MULTI_DAY_CIRCADIAN_BOT",
            "CIRCADIAN_IMPOSSIBILITY_24H",
            "SUSTAINED_ROBOTIC_LEAK_AI",
            "ROBOTIC_ZERO_LEAK_BOT",
            "ROBOTIC_AI_MULTI_SIGNAL"
        )
        if hard_violation_tag == "PAIRWISE_WINTRADING_PROOF" or (
            season_wintrading_anomaly >= 76.0 and season_elixir_precision_anomaly < 60.0
        ):
            detection_category = "PAIRWISE_WINTRADING"
        elif hard_violation_tag == "AUTO_DERANK_SCRIPT" or rapid_sub90_losses >= 4:
            detection_category = "AUTO_DERANK_OR_SCRIPT"
        elif (
            hard_violation_tag in ai_triggers
            or (season_elixir_precision_anomaly >= 60.0 and season_cadence_automation_anomaly >= 60.0)
            or (season_elixir_precision_anomaly >= 72.0 and season_mechanical_rigidity_anomaly >= 60.0)
        ):
            detection_category = "AI_BOT_CANDIDATE"
        elif season_rank_spike_anomaly >= 64.0 and (red_flags_count >= 2 or rule_risk_score >= 42.0):
            detection_category = "SEASONAL_SPIKE_OUTLIER"
        else:
            detection_category = "ORGANIC_HUMAN"

        return {
            "season_id": season_id,
            "rank": rank,
            "tag": tag,
            "name": name,
            "clan_name": clan_name,
            "elo_rating": elo_rating,
            "peak_elo": peak_elo,
            "last_season_elo": last_season_elo,
            "best_season_elo": best_season_elo,
            "elo_jump_vs_last": elo_jump_vs_last,
            "max_24h_elo_gain": max_24h_elo_gain,
            "unique_matches_tracked": n_matches,
            "matches_with_leak_data": len(leaks),
            "win_rate_pol_pct": round(win_rate_pol * 100.0, 1),
            "mean_elixir_leaked": round(mean_leaked, 3),
            "std_elixir_leaked": round(std_leaked, 3),
            "iqr_elixir_leaked": round(iqr_leaked, 3),
            "zero_leak_pct": round(zero_leak_ratio * 100.0, 1),
            "leak_advantage": round(leak_advantage, 3),
            "longest_unbroken_chain": longest_unbroken_chain,
            "b2b_requeue_pct": round(b2b_requeue_ratio * 100.0, 1),
            "post_loss_instant_requeue_pct": round(post_loss_instant_requeue_pct * 100.0, 1),
            "rapid_sub90_losses": rapid_sub90_losses,
            "active_hours_24h": active_hours_24h,
            "matches_in_densest_24h": matches_24h,
            "max_sleep_gap_hours": max_sleep_24h,
            "densest_24h_start_utc": start_24h_utc,
            "active_hours_48h": active_hours_48h,
            "matches_in_densest_48h": matches_48h,
            "max_sleep_gap_48h": max_sleep_48h,
            "unique_decks_count": unique_decks,
            "dominant_deck_pct": round(dominant_deck_share * 100.0, 1),
            "max_loss_streak_no_switch": max_loss_streak_no_switch,
            "tilt_detected": tilt_detected,
            "max_same_opponent": max_same_opp,
            "most_repeated_opponent_tag": most_repeated_opp,
            "paired_ghost_events": max_paired_ghosts,
            "detection_category": detection_category,
            "hard_violation_tag": hard_violation_tag,
            "signals": {
                "season_elixir_precision_anomaly": round(season_elixir_precision_anomaly, 1),
                "season_cadence_automation_anomaly": round(season_cadence_automation_anomaly, 1),
                "season_rank_spike_anomaly": round(season_rank_spike_anomaly, 1),
                "season_mechanical_rigidity_anomaly": round(season_mechanical_rigidity_anomaly, 1),
                "season_wintrading_anomaly": round(season_wintrading_anomaly, 1),
                "season_consistency_entropy_anomaly": round(season_consistency_entropy_anomaly, 1)
            },
            "rule_risk_score": rule_risk_score,
            "cohort_z_anomaly": 0.0,
            "final_ai_risk_score": rule_risk_score,
            "red_flags_count": red_flags_count,
            "risk_tier": "CLEAN",
            "evidence_flags": evidence_flags
        }

    def evaluate_season_cohort(self, season_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Evaluates all tracked accounts in `season_id` by reading accumulated unique
        SQLite matches and recalibrating scores against real cohort medians.
        """
        target_season = season_id or GlobalLeaderboardAIScanner._get_current_season_start_utc()[0]
        with self._db_lock:
            with self._connect() as conn:
                player_rows = conn.execute(
                    """
                    SELECT season_id, tag, name, clan_name, current_rank, current_elo,
                           peak_elo, last_season_elo, best_season_elo, last_season_rank
                    FROM season_players
                    WHERE season_id = ?
                    """,
                    (target_season,)
                ).fetchall()

                matches_rows = conn.execute(
                    """
                    SELECT player_tag, battle_ts, opp_tag, player_crowns, opp_crowns,
                           is_win, player_elixir_leaked, opp_elixir_leaked, deck_hash, league_number
                    FROM pol_matches
                    WHERE season_id = ?
                    ORDER BY player_tag ASC, battle_ts ASC
                    """,
                    (target_season,)
                ).fetchall()

                snap_rows = conn.execute(
                    """
                    SELECT tag, captured_ts, elo_rating
                    FROM elo_snapshots
                    WHERE season_id = ?
                    ORDER BY tag ASC, captured_ts ASC
                    """,
                    (target_season,)
                ).fetchall()

                runs_summary = conn.execute(
                    """
                    SELECT COUNT(*), COALESCE(SUM(new_matches_inserted), 0), COALESCE(SUM(duplicates_skipped), 0)
                    FROM tracker_runs
                    WHERE season_id = ?
                    """,
                    (target_season,)
                ).fetchone()

        matches_by_tag: Dict[str, List[Tuple[Any, ...]]] = {}
        for mr in matches_rows:
            matches_by_tag.setdefault(mr[0], []).append(mr[1:])

        max_24h_gain_by_tag: Dict[str, int] = {}
        snaps_by_tag: Dict[str, List[Tuple[float, int]]] = {}
        for sr in snap_rows:
            snaps_by_tag.setdefault(sr[0], []).append((float(sr[1]), int(sr[2])))
        for tg, s_list in snaps_by_tag.items():
            best_g = 0
            l_idx = 0
            for r_idx in range(len(s_list)):
                while s_list[r_idx][0] - s_list[l_idx][0] > 86400.0:
                    l_idx += 1
                if s_list[r_idx][1] > 0 and s_list[l_idx][1] > 0:
                    best_g = max(best_g, s_list[r_idx][1] - s_list[l_idx][1])
            max_24h_gain_by_tag[tg] = best_g

        records: List[Dict[str, Any]] = []
        for pr in player_rows:
            p_meta = {
                "season_id": pr[0],
                "tag": pr[1],
                "name": pr[2],
                "clan_name": pr[3],
                "current_rank": pr[4],
                "current_elo": pr[5],
                "peak_elo": pr[6],
                "last_season_elo": pr[7],
                "best_season_elo": pr[8],
                "last_season_rank": pr[9]
            }
            p_matches = matches_by_tag.get(pr[1], [])
            if not p_matches:
                continue
            rec = self.evaluate_player_ledger(p_meta, p_matches, max_24h_elo_gain=max_24h_gain_by_tag.get(pr[1], 0))
            records.append(rec)

        cal = self._recalibrate_cohort(records)

        # Mark CRITICAL / SUSPICIOUS accounts as priority targets for frequent sweeps
        watch_tags = [r["tag"] for r in records if r["risk_tier"] in ("CRITICAL", "SUSPICIOUS")]
        if watch_tags:
            with self._db_lock:
                with self._connect() as conn:
                    conn.executemany(
                        "UPDATE season_players SET is_priority_watch = 1 WHERE season_id = ? AND tag = ?",
                        [(target_season, wt) for wt in watch_tags]
                    )
                    conn.commit()

        return {
            "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "season_id": target_season,
            "sweeps_completed": int(runs_summary[0] or 0) if runs_summary else 0,
            "total_unique_matches": sum(r["unique_matches_tracked"] for r in records),
            "total_duplicates_blocked": int(runs_summary[2] or 0) if runs_summary else 0,
            "cohort_size": cal["cohort_size"],
            "tier_counts": cal["tier_counts"],
            "category_counts": cal["category_counts"],
            "baselines": cal["baselines"],
            "players": records
        }

    @classmethod
    def _recalibrate_cohort(cls, records: List[Dict[str, Any]]) -> Dict[str, Any]:
        if not records:
            return {"cohort_size": 0, "tier_counts": {}, "category_counts": {}, "baselines": {}}

        leak_vals = [float(r["mean_elixir_leaked"]) for r in records if int(r.get("matches_with_leak_data", 0)) >= 6]
        med_leak, mad_leak = GlobalLeaderboardAIScanner._median_and_mad(leak_vals if leak_vals else [2.5])
        chain_vals = [float(r.get("longest_unbroken_chain", 0)) for r in records]
        med_chain, mad_chain = GlobalLeaderboardAIScanner._median_and_mad(chain_vals)
        b2b_vals = [float(r.get("b2b_requeue_pct", 0.0)) for r in records]
        med_b2b, mad_b2b = GlobalLeaderboardAIScanner._median_and_mad(b2b_vals)
        hrs_vals = [float(r.get("active_hours_24h", 0)) for r in records]
        med_hrs, _ = GlobalLeaderboardAIScanner._median_and_mad(hrs_vals)

        tier_counts = {"CRITICAL": 0, "SUSPICIOUS": 0, "WATCHLIST": 0, "CLEAN": 0}
        category_counts: Dict[str, int] = {}

        for r in records:
            eff_mad_leak = max(0.35, 0.25 * max(0.5, med_leak), mad_leak)
            eff_mad_chain = max(4.0, 0.25 * max(4.0, med_chain), mad_chain)
            eff_mad_b2b = max(12.0, 0.20 * max(15.0, med_b2b), mad_b2b)

            z_leak = max(0.0, (med_leak - float(r["mean_elixir_leaked"])) / (1.4826 * eff_mad_leak)) if r.get("matches_with_leak_data", 0) >= 6 else 0.0
            z_chain = max(0.0, (float(r.get("longest_unbroken_chain", 0)) - med_chain) / (1.4826 * eff_mad_chain))
            z_b2b = max(0.0, (float(r.get("b2b_requeue_pct", 0.0)) - med_b2b) / (1.4826 * eff_mad_b2b))
            z_24h = max(0.0, (float(r.get("active_hours_24h", 0)) - med_hrs) / 4.0)

            raw_z = min(100.0, (z_leak * 22.0) + (z_chain * 14.0) + (z_b2b * 10.0) + (z_24h * 14.0))
            r["cohort_z_anomaly"] = round(raw_z, 1)

            final_score = round((0.75 * float(r["rule_risk_score"])) + (0.25 * raw_z), 1)
            hard_tag = str(r.get("hard_violation_tag") or "")
            if hard_tag:
                final_score = max(final_score, 72.0)
            r["final_ai_risk_score"] = final_score

            rf_cnt = int(r.get("red_flags_count", 0) or 0)
            if hard_tag or (final_score >= 64.0 and rf_cnt >= 2):
                tier = "CRITICAL"
            elif final_score >= 46.0 or (rf_cnt >= 2 and final_score >= 40.0):
                tier = "SUSPICIOUS"
            elif final_score >= 30.0 or rf_cnt >= 1:
                tier = "WATCHLIST"
            else:
                tier = "CLEAN"

            r["risk_tier"] = tier
            tier_counts[tier] += 1
            cat = str(r.get("detection_category") or "ORGANIC_HUMAN")
            category_counts[cat] = category_counts.get(cat, 0) + 1

        records.sort(key=lambda x: (x["final_ai_risk_score"], x["unique_matches_tracked"], -x["rank"]), reverse=True)
        return {
            "cohort_size": len(records),
            "tier_counts": tier_counts,
            "category_counts": category_counts,
            "baselines": {
                "median_elixir_leaked": round(med_leak, 3),
                "median_unbroken_chain": round(med_chain, 1),
                "median_b2b_requeue_pct": round(med_b2b, 1),
                "median_active_hours_24h": round(med_hrs, 1)
            }
        }

    def run_sweep(
        self,
        max_players: int = 10000,
        workers: int = 10,
        priority_only: bool = False,
        refresh_profiles: bool = False,
        progress_callback: Optional[Callable[[int, int, int, int], None]] = None
    ) -> Dict[str, Any]:
        """
        Executes a full or priority sweep across the active season, accumulating
        unique PoL matches in SQLite without duplicating previously logged battles.
        """
        season_id, season_start_ts = GlobalLeaderboardAIScanner._get_current_season_start_utc()
        started_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        now_ts = time.time()
        hour_key = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H")

        if priority_only:
            with self._db_lock:
                with self._connect() as conn:
                    p_rows = conn.execute(
                        """
                        SELECT tag, name, clan_name, current_rank, current_elo, last_profile_refresh_ts, last_season_elo
                        FROM season_players
                        WHERE season_id = ? AND (current_rank BETWEEN 1 AND 1000 OR is_priority_watch = 1)
                        ORDER BY is_priority_watch DESC, current_rank ASC
                        """,
                        (season_id,)
                    ).fetchall()
            if not p_rows:
                with self._db_lock:
                    with self._connect() as conn:
                        p_rows = conn.execute(
                            """
                            SELECT tag, name, clan_name, current_rank, current_elo, last_profile_refresh_ts, last_season_elo
                            FROM season_players
                            WHERE season_id = ?
                            ORDER BY is_priority_watch DESC, first_seen_utc ASC
                            LIMIT ?
                            """,
                            (season_id, min(1000, max_players))
                        ).fetchall()
            targets = [
                {
                    "tag": r[0], "name": r[1], "clan_name": r[2], "rank": r[3],
                    "elo_rating": r[4], "last_profile_refresh_ts": float(r[5] or 0.0),
                    "prev_elo_cached": int(r[4] or 0)
                }
                for r in p_rows
            ]
            if not targets:
                targets = self.discover_top_10k_players(max_players=min(1000, max_players), workers=workers, active_season_id=season_id)
        else:
            targets = self.discover_top_10k_players(max_players=max_players, workers=workers, active_season_id=season_id)

        if self._auth_blocked:
            return {"error": "HTTP 403 from Supercell API (check token/IP allowlist).", "season_id": season_id}
        if not targets:
            return {"error": "No Path of Legends leaderboard players were returned.", "season_id": season_id}

        # Load last profile refresh timestamp for existing players + record hourly Elo snapshots
        with self._db_lock:
            with self._connect() as conn:
                existing_meta = {
                    r[0]: (float(r[1] or 0.0), int(r[2] or 0))
                    for r in conn.execute(
                        "SELECT tag, last_profile_refresh_ts, current_elo FROM season_players WHERE season_id = ?",
                        (season_id,)
                    ).fetchall()
                }
                for t in targets:
                    tg = t["tag"]
                    prev_rf, prev_el = existing_meta.get(tg, (0.0, 0))
                    t["last_profile_refresh_ts"] = prev_rf
                    t["prev_elo_cached"] = prev_el
                    conn.execute(
                        """
                        INSERT INTO season_players (
                            season_id, tag, name, clan_name, current_rank, current_elo,
                            peak_elo, first_seen_elo, first_seen_utc
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(season_id, tag) DO UPDATE SET
                            name = excluded.name,
                            clan_name = excluded.clan_name,
                            current_rank = CASE WHEN excluded.current_rank > 0 THEN excluded.current_rank ELSE season_players.current_rank END,
                            current_elo = MAX(0, excluded.current_elo),
                            peak_elo = MAX(season_players.peak_elo, excluded.current_elo)
                        """,
                        (season_id, tg, t["name"], t["clan_name"], t["rank"], t["elo_rating"], t["elo_rating"], t["elo_rating"], started_utc)
                    )
                    if int(t["elo_rating"] or 0) > 0:
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO elo_snapshots (season_id, tag, snapshot_hour_utc, elo_rating, rank, captured_ts)
                            VALUES (?, ?, ?, ?, ?, ?)
                            """,
                            (season_id, tg, hour_key, t["elo_rating"], t["rank"], now_ts)
                        )
                conn.commit()

        polled = 0
        total_new = 0
        total_dups = 0
        counter_lock = threading.Lock()

        def _poll_one(entry: Dict[str, Any]) -> Tuple[int, int]:
            if self._auth_blocked:
                return 0, 0
            tg = entry["tag"]
            enc = urllib.parse.quote(tg)

            need_prof = (
                refresh_profiles
                or entry.get("last_profile_refresh_ts", 0.0) <= 0.0
                or (time.time() - entry.get("last_profile_refresh_ts", 0.0)) >= 86400.0
                or abs(int(entry.get("elo_rating", 0)) - int(entry.get("prev_elo_cached", 0))) >= 150
            )
            prof_data = self._api_get_json(f"/players/{enc}") if need_prof else None
            bl_data = self._api_get_json(f"/players/{enc}/battlelog")

            ins_cnt = 0
            dup_cnt = 0
            if isinstance(bl_data, list):
                ins_cnt, dup_cnt, _ = self.ingest_player_battlelog(season_id, season_start_ts, tg, bl_data)

            polled_now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            with self._db_lock:
                with self._connect() as conn:
                    if prof_data and isinstance(prof_data, dict):
                        last_p = prof_data.get("lastPathOfLegendSeasonResult") or {}
                        best_p = prof_data.get("bestPathOfLegendSeasonResult") or {}
                        cur_p = prof_data.get("currentPathOfLegendSeasonResult") or {}
                        c_elo = int(cur_p.get("trophies") or entry.get("elo_rating") or 0)
                        conn.execute(
                            """
                            UPDATE season_players SET
                                current_elo = CASE WHEN ? > 0 THEN ? ELSE current_elo END,
                                peak_elo = MAX(peak_elo, ?),
                                last_season_elo = ?,
                                best_season_elo = ?,
                                last_season_rank = ?,
                                last_polled_utc = ?,
                                last_profile_refresh_ts = ?,
                                poll_count = poll_count + 1
                            WHERE season_id = ? AND tag = ?
                            """,
                            (
                                c_elo, c_elo, c_elo,
                                int(last_p.get("trophies") or 0),
                                int(best_p.get("trophies") or 0),
                                last_p.get("rank"),
                                polled_now_utc,
                                time.time(),
                                season_id,
                                tg
                            )
                        )
                    else:
                        conn.execute(
                            """
                            UPDATE season_players SET
                                last_polled_utc = ?,
                                poll_count = poll_count + 1
                            WHERE season_id = ? AND tag = ?
                            """,
                            (polled_now_utc, season_id, tg)
                        )
                    conn.commit()
            return ins_cnt, dup_cnt

        total_t = len(targets)
        with ThreadPoolExecutor(max_workers=max(1, min(14, workers))) as pool:
            futs = [pool.submit(_poll_one, t) for t in targets]
            for fut in as_completed(futs):
                try:
                    n_i, n_d = fut.result()
                except Exception:
                    n_i, n_d = 0, 0
                with counter_lock:
                    polled += 1
                    total_new += n_i
                    total_dups += n_d
                    if progress_callback and (polled % 100 == 0 or polled == total_t):
                        progress_callback(polled, total_t, total_new, total_dups)

        # Evaluate the entire season cohort first to obtain accurate final counts
        pre_report = self.evaluate_season_cohort(season_id=season_id)
        finished_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        status_str = "ABORTED_AUTH_403" if self._auth_blocked else "COMPLETED"
        tc = pre_report.get("tier_counts", {})
        cc = pre_report.get("category_counts", {})

        with self._db_lock:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO tracker_runs (
                        season_id, sweep_mode, started_utc, finished_utc, players_discovered,
                        players_polled, new_matches_inserted, duplicates_skipped, total_unique_matches,
                        critical_count, suspicious_count, ai_bot_count, status, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        season_id,
                        "priority" if priority_only else "full_top10k",
                        started_utc,
                        finished_utc,
                        len(targets),
                        polled,
                        total_new,
                        total_dups,
                        pre_report.get("total_unique_matches", 0),
                        tc.get("CRITICAL", 0),
                        tc.get("SUSPICIOUS", 0),
                        cc.get("AI_BOT_CANDIDATE", 0),
                        status_str,
                        f"polled={polled}/{len(targets)} new={total_new} dups_blocked={total_dups}"
                    )
                )
                conn.commit()

        pre_report["sweeps_completed"] = int(pre_report.get("sweeps_completed", 0)) + 1
        pre_report["total_duplicates_blocked"] = int(pre_report.get("total_duplicates_blocked", 0)) + total_dups
        pre_report["last_sweep_new_matches"] = total_new
        pre_report["last_sweep_duplicates_blocked"] = total_dups
        pre_report["last_sweep_polled"] = polled
        pre_report["status"] = status_str
        return pre_report

    def list_available_seasons(self) -> List[str]:
        active_sid = GlobalLeaderboardAIScanner._get_current_season_start_utc()[0]
        seasons = {active_sid}
        with self._db_lock:
            with self._connect() as conn:
                for row in conn.execute("SELECT DISTINCT season_id FROM season_players"):
                    if row[0]:
                        seasons.add(str(row[0]))
                for row in conn.execute("SELECT DISTINCT season_id FROM pol_matches"):
                    if row[0]:
                        seasons.add(str(row[0]))
        return sorted(seasons, reverse=True)

    def get_db_overview(self, season_id: Optional[str] = None) -> Dict[str, Any]:
        target_season = season_id or GlobalLeaderboardAIScanner._get_current_season_start_utc()[0]
        with self._db_lock:
            with self._connect() as conn:
                p_cnt = conn.execute("SELECT COUNT(*) FROM season_players WHERE season_id = ?", (target_season,)).fetchone()[0]
                m_cnt = conn.execute("SELECT COUNT(*) FROM pol_matches WHERE season_id = ?", (target_season,)).fetchone()[0]
                runs = conn.execute(
                    """
                    SELECT run_id, sweep_mode, started_utc, finished_utc, players_polled,
                           new_matches_inserted, duplicates_skipped, critical_count, suspicious_count, ai_bot_count, status
                    FROM tracker_runs WHERE season_id = ? ORDER BY run_id DESC LIMIT 10
                    """,
                    (target_season,)
                ).fetchall()
                tot_dups = conn.execute(
                    "SELECT COALESCE(SUM(duplicates_skipped), 0) FROM tracker_runs WHERE season_id = ?",
                    (target_season,)
                ).fetchone()[0]
        return {
            "season_id": target_season,
            "players_tracked": int(p_cnt or 0),
            "unique_matches_stored": int(m_cnt or 0),
            "total_duplicates_blocked": int(tot_dups or 0),
            "sweeps_count": len(runs),
            "recent_runs": [
                {
                    "run_id": r[0], "mode": r[1], "started_utc": r[2], "finished_utc": r[3],
                    "polled": r[4], "new_matches": r[5], "duplicates_blocked": r[6],
                    "critical": r[7], "suspicious": r[8], "ai_bots": r[9], "status": r[10]
                }
                for r in runs
            ]
        }

    def export_end_of_season_package(
        self,
        season_id: Optional[str] = None,
        output_dir: Optional[str] = None,
        report: Optional[Dict[str, Any]] = None
    ) -> Dict[str, str]:
        """
        Exports the UNCAPPED end-of-season Fair Play package for Supercell:
        - Uncapped CSV of all CRITICAL / SUSPICIOUS / WATCHLIST accounts
        - Executive Markdown report with zero-duplicate audit
        - Complete cohort JSON with all players and sweep stats
        """
        rep = report or self.evaluate_season_cohort(season_id=season_id)
        sid = str(rep.get("season_id") or GlobalLeaderboardAIScanner._get_current_season_start_utc()[0])
        target_dir = output_dir or os.path.join("season_reports", sid)
        os.makedirs(target_dir, exist_ok=True)

        csv_path = os.path.join(target_dir, f"supercell_season_{sid}_escalation.csv")
        md_path = os.path.join(target_dir, f"supercell_season_{sid}_report.md")
        json_path = os.path.join(target_dir, f"supercell_season_{sid}_full.json")

        players = rep.get("players", [])
        tc = rep.get("tier_counts", {})
        cc = rep.get("category_counts", {})
        bl = rep.get("baselines", {})

        with open(json_path, "w", encoding="utf-8") as fj:
            json.dump(rep, fj, indent=2, ensure_ascii=False)

        flagged = [p for p in players if p.get("risk_tier") in ("CRITICAL", "SUSPICIOUS", "WATCHLIST")]
        if not flagged:
            flagged = list(players)

        fieldnames = [
            "rank", "tag", "name", "clan_name", "elo_rating", "peak_elo",
            "last_season_elo", "elo_jump_vs_last", "max_24h_elo_gain",
            "risk_tier", "detection_category", "hard_violation_tag",
            "final_ai_risk_score", "red_flags_count", "unique_matches_tracked",
            "win_rate_pol_pct", "mean_elixir_leaked", "std_elixir_leaked", "iqr_elixir_leaked",
            "zero_leak_pct", "leak_advantage", "longest_unbroken_chain", "b2b_requeue_pct",
            "post_loss_instant_requeue_pct", "rapid_sub90_losses",
            "active_hours_24h", "matches_in_densest_24h", "max_sleep_gap_hours", "densest_24h_start_utc",
            "active_hours_48h", "matches_in_densest_48h", "max_sleep_gap_48h",
            "unique_decks_count", "max_same_opponent", "most_repeated_opponent_tag",
            "paired_ghost_events", "evidence_summary"
        ]
        with open(csv_path, "w", encoding="utf-8-sig", newline="") as fc:
            writer = csv.DictWriter(fc, fieldnames=fieldnames)
            writer.writeheader()
            for p in flagged:
                row_out = {k: p.get(k, "") for k in fieldnames if k != "evidence_summary"}
                row_out["evidence_summary"] = " | ".join(p.get("evidence_flags", []))
                writer.writerow(row_out)

        criticals = [p for p in players if p.get("risk_tier") == "CRITICAL"]
        suspicious = [p for p in players if p.get("risk_tier") == "SUSPICIOUS"]

        md_lines = [
            f"# Supercell Fair Play End-of-Season Forensic Report -- Season {sid} (Top 10,000 Longitudinal Audit)",
            f"**Generated (UTC):** {rep.get('generated_utc', 'N/A')} | "
            f"**Players Tracked:** {rep.get('cohort_size', len(players))} | "
            f"**Unique PoL Matches Logged:** {rep.get('total_unique_matches', 0)} | "
            f"**Duplicates Blocked:** {rep.get('total_duplicates_blocked', 0)} | "
            f"**Sweeps:** {rep.get('sweeps_completed', 0)}",
            "",
            "---",
            "",
            "## 1. Deduplication & Data Integrity Guarantee",
            "- **Zero-Duplicate Primary Key (`INSERT OR IGNORE`):** Every battle stored in `pol_matches` is keyed by `{season_id}|{player_tag}|{battle_time_sec_utc}|{opp_tag}`. Re-polling the Top 10,000 across the season strictly blocks duplicate insertions (`duplicates_blocked`).",
            "- **Strict Current-Season Isolation:** Only `pathOfLegend` 1v1 matches inside the active season window are recorded (`clanMate`, `friendly`, `2v2`, `TeamVsTeam`, and prior seasons are excluded).",
            f"- **Tier Distribution (Uncapped):** `CRITICAL={tc.get('CRITICAL', 0)}` | `SUSPICIOUS={tc.get('SUSPICIOUS', 0)}` | `WATCHLIST={tc.get('WATCHLIST', 0)}` | `CLEAN={tc.get('CLEAN', 0)}`",
            f"- **Category Breakdown:** `AI_BOT_CANDIDATE={cc.get('AI_BOT_CANDIDATE', 0)}` | `AUTO_DERANK_OR_SCRIPT={cc.get('AUTO_DERANK_OR_SCRIPT', 0)}` | `PAIRWISE_WINTRADING={cc.get('PAIRWISE_WINTRADING', 0)}` | `SEASONAL_SPIKE_OUTLIER={cc.get('SEASONAL_SPIKE_OUTLIER', 0)}`",
            "",
            "## 2. Empirical Cohort Baselines (Medians)",
            f"- **Median Elixir Leaked per PoL Match:** `{bl.get('median_elixir_leaked', 'N/A')} drops`",
            f"- **Median Unbroken B2B Chain:** `{bl.get('median_unbroken_chain', 'N/A')} matches`",
            f"- **Median B2B Requeue Rate (<=360s):** `{bl.get('median_b2b_requeue_pct', 'N/A')}%`",
            f"- **Median Active Hours (24h Window):** `{bl.get('median_active_hours_24h', 'N/A')}h`",
            "",
            f"## 3. CRITICAL Escalations ({len(criticals)} Accounts, Uncapped)",
            ""
        ]

        if criticals:
            md_lines.append("| Rank | Tag | Name | Peak Elo | Category | Trigger | Score | Unique Matches | Avg Leak (Std) | 24h / 48h Active | Evidence Summary |")
            md_lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
            for p in criticals:
                ev_str = " ; ".join(p.get("evidence_flags", [])).replace("|", "/")
                safe_name = str(p.get("name", "")).replace("|", "/")
                md_lines.append(
                    f"| #{p['rank']} | `{p['tag']}` | {safe_name} | {p.get('peak_elo', p.get('elo_rating', 0))} | "
                    f"`{p.get('detection_category', '-')}` | `{p.get('hard_violation_tag') or '-'}` | **{p['final_ai_risk_score']}** | "
                    f"{p.get('unique_matches_tracked', 0)} | {p['mean_elixir_leaked']:.2f} ({p.get('std_elixir_leaked', 0.0):.2f}) | "
                    f"{p.get('active_hours_24h', 0)}h / {p.get('active_hours_48h', 0)}h | {ev_str} |"
                )

        md_lines.extend([
            "",
            f"## 4. SUSPICIOUS Watchlist ({len(suspicious)} Accounts, Uncapped)",
            ""
        ])
        if suspicious:
            md_lines.append("| Rank | Tag | Name | Peak Elo | Category | Score | Unique Matches | Avg Leak | B2B Chain | Evidence Summary |")
            md_lines.append("|---|---|---|---|---|---|---|---|---|---|")
            for p in suspicious:
                ev_str = " ; ".join(p.get("evidence_flags", [])).replace("|", "/")
                safe_name = str(p.get("name", "")).replace("|", "/")
                md_lines.append(
                    f"| #{p['rank']} | `{p['tag']}` | {safe_name} | {p.get('peak_elo', p.get('elo_rating', 0))} | "
                    f"`{p.get('detection_category', '-')}` | {p['final_ai_risk_score']} | {p.get('unique_matches_tracked', 0)} | "
                    f"{p['mean_elixir_leaked']:.2f} | {p.get('longest_unbroken_chain', 0)} | {ev_str} |"
                )

        with open(md_path, "w", encoding="utf-8") as fm:
            fm.write("\n".join(md_lines))

        return {
            "csv_path": csv_path,
            "markdown_path": md_path,
            "json_path": json_path
        }
