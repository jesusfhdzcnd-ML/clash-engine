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
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from .tracker import resolve_api_key


class _ThreadSafeRateLimiter:
    """Thread-safe rate limiter respecting the official Supercell API quota."""

    def __init__(self, requests_per_sec: float = 16.0):
        self.min_interval = 1.0 / max(1.0, float(requests_per_sec))
        self._lock = threading.Lock()
        self._next_allowed = 0.0

    def acquire(self) -> None:
        with self._lock:
            now = time.monotonic()
            if now < self._next_allowed:
                sleep_for = self._next_allowed - now
                self._next_allowed += self.min_interval
            else:
                sleep_for = 0.0
                self._next_allowed = now + self.min_interval
        if sleep_for > 0.0:
            time.sleep(sleep_for)


class GlobalLeaderboardAIScanner:
    """
    Global Top Leaderboard Forensic Scanner (Current-Season Path of Legends) for Supercell Fair Play.

    Evaluates strictly verified server-side telemetry for the active competitive season
    (/locations/global/pathoflegend/players, /players/{tag}, and /players/{tag}/battlelog),
    without mixing lifetime stats:
    1. Robotic elixirLeaked precision (mean, standard deviation, IQR, and leak advantage in PoL).
    2. Inter-match cadence automation (back-to-back chains, post-loss instant requeue, and deranking).
    3. Anomalous seasonal climb (current Elo/rank vs previous season and all-time PoL best).
    4. Mechanical deck rigidity and absence of human tilt under losing streaks in PoL.
    5. Pairwise Win-Trading and 3-0/0-3 ghost forfeits in ranked PoL matchmaking.
    6. Entropic consistency of elixir leak (narrow IQR without human noise).
    """

    BASE_URL = "https://api.clashroyale.com/v1"

    def __init__(
        self,
        api_key: Optional[str] = None,
        db_path: str = "global_ai_scan.db",
        requests_per_sec: float = 16.0
    ):
        self.token = resolve_api_key(api_key)
        self.db_path = db_path
        self.rate_limiter = _ThreadSafeRateLimiter(requests_per_sec=requests_per_sec)
        self._db_lock = threading.Lock()
        self._init_checkpoint_db()

    def _init_checkpoint_db(self) -> None:
        parent = os.path.dirname(os.path.abspath(self.db_path))
        if parent and not os.path.exists(parent):
            os.makedirs(parent, exist_ok=True)
        with self._db_lock:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS scanned_players (
                        tag TEXT PRIMARY KEY,
                        rank INTEGER,
                        elo_rating INTEGER,
                        name TEXT,
                        scanned_at_utc TEXT,
                        scanned_ts REAL,
                        payload_json TEXT
                    )
                    """
                )
                conn.commit()

    def _get_cached_scan(
        self,
        tag: str,
        season_id: str,
        cache_hours: float = 24.0
    ) -> Optional[Dict[str, Any]]:
        cutoff = time.time() - (cache_hours * 3600.0)
        with self._db_lock:
            with sqlite3.connect(self.db_path) as conn:
                row = conn.execute(
                    "SELECT payload_json, scanned_ts FROM scanned_players WHERE tag = ?",
                    (tag,)
                ).fetchone()
        if row and float(row[1]) >= cutoff:
            try:
                payload = json.loads(row[0])
                if payload.get("season_id") == season_id and "detection_category" in payload:
                    return payload
            except Exception:
                return None
        return None

    def _save_scan_checkpoint(self, record: Dict[str, Any]) -> None:
        now_ts = time.time()
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._db_lock:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO scanned_players
                    (tag, rank, elo_rating, name, scanned_at_utc, scanned_ts, payload_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        record.get("tag", ""),
                        int(record.get("rank", 0) or 0),
                        int(record.get("elo_rating", 0) or 0),
                        str(record.get("name", "")),
                        now_iso,
                        now_ts,
                        json.dumps(record, ensure_ascii=False)
                    )
                )
                conn.commit()

    def _api_get_json(self, endpoint: str, max_retries: int = 4, timeout: int = 10) -> Optional[Any]:
        if not self.token:
            return None
        url = f"{self.BASE_URL}{endpoint}"
        headers = {
            "Authorization": f"Bearer {self.token}",
            "User-Agent": "ClashFairPlayScanner/3.0",
            "Accept": "application/json"
        }
        for attempt in range(max_retries):
            self.rate_limiter.acquire()
            req = urllib.request.Request(url, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as he:
                if he.code in (429, 500, 502, 503, 504):
                    time.sleep(min(8.0, 0.75 * (2 ** attempt)))
                    continue
                return None
            except Exception:
                if attempt < max_retries - 1:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                return None
        return None

    @staticmethod
    def _clean_tag(tag: str) -> str:
        t = str(tag or "").strip().upper()
        if t and not t.startswith("#"):
            t = f"#{t}"
        return t

    @staticmethod
    def _parse_battle_time(raw_ts: Optional[str]) -> Optional[float]:
        if not raw_ts or not isinstance(raw_ts, str):
            return None
        ts = raw_ts.strip()
        for fmt in ("%Y%m%dT%H%M%S.%fZ", "%Y%m%dT%H%M%SZ", "%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ"):
            try:
                return datetime.strptime(ts, fmt).replace(tzinfo=timezone.utc).timestamp()
            except ValueError:
                continue
        return None

    @staticmethod
    def _get_current_season_start_utc(now_utc: Optional[datetime] = None) -> Tuple[str, float]:
        """
        Compute the official start of the active Path of Legends season
        (first Monday of the month at 09:00:00 UTC). If the current timestamp precedes
        this month's reset, returns the season started in the previous month.
        """
        ref = now_utc or datetime.now(timezone.utc)
        if ref.tzinfo is None:
            ref = ref.replace(tzinfo=timezone.utc)

        def _first_monday_9am(year: int, month: int) -> datetime:
            first_day = datetime(year, month, 1, 9, 0, 0, tzinfo=timezone.utc)
            offset_days = (0 - first_day.weekday()) % 7
            return first_day + timedelta(days=offset_days)

        cur_reset = _first_monday_9am(ref.year, ref.month)
        if ref >= cur_reset:
            return f"{cur_reset.year:04d}-{cur_reset.month:02d}", cur_reset.timestamp()

        prev_year = ref.year if ref.month > 1 else ref.year - 1
        prev_month = ref.month - 1 if ref.month > 1 else 12
        prev_reset = _first_monday_9am(prev_year, prev_month)
        return f"{prev_reset.year:04d}-{prev_reset.month:02d}", prev_reset.timestamp()

    @staticmethod
    def _median(values: List[float]) -> float:
        if not values:
            return 0.0
        s = sorted(values)
        n = len(s)
        return float(s[n // 2] if n % 2 == 1 else 0.5 * (s[n // 2 - 1] + s[n // 2]))

    @staticmethod
    def _compute_iqr(values: List[float]) -> float:
        if len(values) < 4:
            return 1.5
        s = sorted(values)
        n = len(s)
        q1 = s[n // 4]
        q3 = s[(3 * n) // 4]
        return max(0.0, float(q3 - q1))

    @staticmethod
    def _median_and_mad(values: List[float]) -> Tuple[float, float]:
        if not values:
            return 0.0, 1.0
        s = sorted(values)
        n = len(s)
        med = s[n // 2] if n % 2 == 1 else 0.5 * (s[n // 2 - 1] + s[n // 2])
        devs = sorted(abs(v - med) for v in s)
        mad = devs[n // 2] if n % 2 == 1 else 0.5 * (devs[n // 2 - 1] + devs[n // 2])
        return float(med), max(1e-4, float(mad))

    def fetch_global_leaderboard_players(
        self,
        max_players: int = 1000,
        include_previous_season: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Fetch top global players from the ACTIVE Path of Legends season.
        By default excludes prior seasons to preserve seasonal purity.
        """
        players_by_tag: Dict[str, Dict[str, Any]] = {}

        def _ingest_items(items: List[dict], source_label: str) -> None:
            for idx, it in enumerate(items):
                tag = self._clean_tag(it.get("tag", ""))
                if not tag:
                    continue
                rank = int(it.get("rank") or (idx + 1))
                elo = int(it.get("eloRating") or it.get("trophies") or 0)
                if tag not in players_by_tag:
                    raw_clan = (it.get("clan") or {}).get("name")
                    clean_clan = "No Clan" if (not raw_clan or raw_clan == "Sin Clan") else raw_clan
                    players_by_tag[tag] = {
                        "tag": tag,
                        "name": it.get("name", "Player"),
                        "rank": rank if source_label == "current_season" else (1000 + rank),
                        "elo_rating": elo,
                        "exp_level": int(it.get("expLevel") or 0),
                        "clan_name": clean_clan,
                        "source": source_label
                    }

        after_cursor: Optional[str] = None
        while len(players_by_tag) < max_players:
            batch_limit = min(1000, max_players - len(players_by_tag))
            qs = f"?limit={batch_limit}" + (f"&after={urllib.parse.quote(after_cursor)}" if after_cursor else "")
            data = self._api_get_json(f"/locations/global/pathoflegend/players{qs}")
            if not data or not data.get("items"):
                break
            prev_len = len(players_by_tag)
            _ingest_items(data["items"], "current_season")
            after_cursor = ((data.get("paging") or {}).get("cursors") or {}).get("after")
            if not after_cursor or len(players_by_tag) == prev_len:
                break

        if len(players_by_tag) < max_players and include_previous_season:
            seasons_data = self._api_get_json("/locations/global/seasons")
            season_items = (seasons_data or {}).get("items", [])
            if season_items:
                latest_season = season_items[-1].get("id")
                if latest_season:
                    after_prev: Optional[str] = None
                    while len(players_by_tag) < max_players:
                        qs = "?limit=1000" + (f"&after={urllib.parse.quote(after_prev)}" if after_prev else "")
                        prev_data = self._api_get_json(
                            f"/locations/global/pathoflegend/{urllib.parse.quote(str(latest_season))}/rankings/players{qs}"
                        )
                        if not prev_data or not prev_data.get("items"):
                            break
                        prev_len = len(players_by_tag)
                        _ingest_items(prev_data["items"], f"season_{latest_season}")
                        after_prev = ((prev_data.get("paging") or {}).get("cursors") or {}).get("after")
                        if not after_prev or len(players_by_tag) == prev_len:
                            break

        ordered = list(players_by_tag.values())
        ordered.sort(key=lambda x: x["rank"])
        return ordered[:max_players]

    @classmethod
    def evaluate_real_account_telemetry(
        cls,
        rank_entry: Dict[str, Any],
        profile: Dict[str, Any],
        raw_battlelog: List[Dict[str, Any]],
        season_start_ts: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Audits strictly active-season Path of Legends matches and PoL seasonal results
        without account-age or lifetime-donation bias.
        """
        season_id, default_start_ts = cls._get_current_season_start_utc()
        active_season_start_ts = float(season_start_ts if season_start_ts is not None else default_start_ts)
        season_start_utc = datetime.fromtimestamp(active_season_start_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        tag = cls._clean_tag(profile.get("tag") or rank_entry.get("tag", ""))
        name = str(profile.get("name") or rank_entry.get("name") or "Player")
        rank = int(rank_entry.get("rank") or 0)

        cur_pol = profile.get("currentPathOfLegendSeasonResult") or {}
        last_pol = profile.get("lastPathOfLegendSeasonResult") or {}
        best_pol = profile.get("bestPathOfLegendSeasonResult") or {}

        elo_rating = int(
            cur_pol.get("trophies")
            or rank_entry.get("elo_rating")
            or 0
        )
        cur_rank = cur_pol.get("rank")
        if cur_rank is None and rank > 0 and rank_entry.get("source", "current_season") == "current_season":
            cur_rank = rank
        elif cur_rank is not None and int(cur_rank) > 0 and rank_entry.get("source", "current_season") != "current_season":
            rank = int(cur_rank)
        last_season_elo = int(last_pol.get("trophies") or 0)
        last_season_rank = last_pol.get("rank")
        best_season_elo = int(best_pol.get("trophies") or 0)
        elo_jump_vs_last = (elo_rating - last_season_elo) if (elo_rating > 0 and last_season_elo > 0) else (elo_rating if last_season_elo == 0 else 0)
        elo_jump_vs_best = (elo_rating - best_season_elo) if (elo_rating > 0 and best_season_elo > 0) else (elo_rating if best_season_elo == 0 else 0)

        # Filter strictly to 1v1 Path of Legends matches inside the ACTIVE season
        pol_matches: List[Dict[str, Any]] = []
        prior_season_ignored = 0
        non_pol_matches_ignored = 0
        l7_opponents_seen: List[str] = []
        l7_opp_set = set()

        for rb in raw_battlelog or []:
            teams = rb.get("team", [])
            opps = rb.get("opponent", [])
            if len(teams) != 1 or len(opps) != 1:
                non_pol_matches_ignored += 1
                continue
            b_type = str(rb.get("type", "")).lower()
            gm_name = str((rb.get("gameMode") or {}).get("name") or "").lower()
            if (
                b_type != "pathoflegend"
                or "friendly" in gm_name
                or "2v2" in gm_name
                or "teamvsteam" in gm_name
                or "boat" in gm_name
            ):
                non_pol_matches_ignored += 1
                continue

            ts_parsed = cls._parse_battle_time(rb.get("battleTime"))
            if ts_parsed is not None and ts_parsed < active_season_start_ts:
                prior_season_ignored += 1
                continue

            pol_matches.append(rb)
            if int(rb.get("leagueNumber") or 0) == 7:
                o_tag_l7 = cls._clean_tag(opps[0].get("tag", ""))
                if o_tag_l7 and o_tag_l7 not in l7_opp_set:
                    l7_opp_set.add(o_tag_l7)
                    l7_opponents_seen.append(o_tag_l7)

        recent_pol = pol_matches[:30]

        leaks: List[float] = []
        opp_leaks: List[float] = []
        decks_seen: List[Tuple[str, ...]] = []
        chron_entries: List[Tuple[float, int, int, bool, Optional[float], Tuple[str, ...]]] = []
        opp_stats: Dict[str, Dict[str, int]] = {}
        wins_pol = 0

        for rb in recent_pol:
            team = rb["team"][0]
            opp = rb["opponent"][0]
            opp_tag_r = cls._clean_tag(opp.get("tag", ""))
            t_crowns = int(team.get("crowns", 0) or 0)
            o_crowns = int(opp.get("crowns", 0) or 0)
            is_win = t_crowns > o_crowns
            if is_win:
                wins_pol += 1

            t_leak = team.get("elixirLeaked")
            o_leak = opp.get("elixirLeaked")
            t_leak_f: Optional[float] = float(t_leak) if t_leak is not None else None
            o_leak_f: Optional[float] = float(o_leak) if o_leak is not None else None

            if t_leak_f is not None:
                leaks.append(t_leak_f)
            if o_leak_f is not None:
                opp_leaks.append(o_leak_f)

            if opp_tag_r:
                st = opp_stats.setdefault(
                    opp_tag_r,
                    {"matches": 0, "wins": 0, "losses": 0, "ghost_wins": 0, "ghost_losses": 0}
                )
                st["matches"] += 1
                if is_win:
                    st["wins"] += 1
                else:
                    st["losses"] += 1
                if t_crowns == 0 and o_crowns == 3 and t_leak_f is not None and t_leak_f >= 12.0:
                    st["ghost_losses"] += 1
                if t_crowns == 3 and o_crowns == 0 and o_leak_f is not None and o_leak_f >= 12.0:
                    st["ghost_wins"] += 1

            deck_cards = tuple(sorted([str(c.get("name", "")) for c in team.get("cards", []) if c.get("name")]))
            if len(deck_cards) >= 4:
                decks_seen.append(deck_cards)

            ts_val = cls._parse_battle_time(rb.get("battleTime"))
            if ts_val is not None:
                chron_entries.append((ts_val, t_crowns, o_crowns, is_win, t_leak_f, deck_cards))

        chron_entries.sort(key=lambda x: x[0])
        battle_timestamps = [e[0] for e in chron_entries]

        # ------------------------------------------------------------------
        # SIGNAL 1: Robotic elixirLeaked Precision in Active-Season PoL
        # ------------------------------------------------------------------
        if leaks:
            mean_leaked = sum(leaks) / len(leaks)
            var_leak = sum((x - mean_leaked) ** 2 for x in leaks) / len(leaks)
            std_leaked = math.sqrt(var_leak)
            iqr_leaked = cls._compute_iqr(leaks)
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

        season_elixir_precision_anomaly = 8.0
        if len(leaks) >= 6:
            if mean_leaked <= 0.25 and zero_leak_ratio >= 0.60:
                season_elixir_precision_anomaly = 96.0
            elif mean_leaked <= 0.55 and std_leaked <= 0.85 and zero_leak_ratio >= 0.35:
                season_elixir_precision_anomaly = 84.0
            elif mean_leaked <= 0.85 and std_leaked <= 1.05 and sub_half_leak_ratio >= 0.45:
                season_elixir_precision_anomaly = 72.0
            elif mean_leaked <= 1.15 and std_leaked <= 1.20 and leak_advantage >= 1.5:
                season_elixir_precision_anomaly = 60.0
            elif mean_leaked <= 1.50 and std_leaked <= 1.30:
                season_elixir_precision_anomaly = 38.0

        # ------------------------------------------------------------------
        # SIGNAL 2: Inter-Match Cadence Automation (Real Inter-Match dts)
        # ------------------------------------------------------------------
        dts: List[float] = []
        longest_unbroken_chain = 1 if chron_entries else 0
        cur_chain = 1 if chron_entries else 0
        loss_transitions = 0
        loss_instant_requeues = 0
        rapid_sub90_losses = 0

        for i in range(1, len(chron_entries)):
            prev_e = chron_entries[i - 1]
            curr_e = chron_entries[i]
            dt = max(0.0, curr_e[0] - prev_e[0])
            dts.append(dt)

            if dt <= 420.0:
                cur_chain += 1
                longest_unbroken_chain = max(longest_unbroken_chain, cur_chain)
            else:
                cur_chain = 1

            # Immediate requeue after losing the previous match
            if not prev_e[3]:
                loss_transitions += 1
                if dt <= 360.0:
                    loss_instant_requeues += 1

            # Auto-derank / rapid farming script: 0-3 loss within <= 105s between match starts
            if not curr_e[3] and curr_e[1] == 0 and curr_e[2] == 3 and dt <= 105.0:
                rapid_sub90_losses += 1

        session_dts = [d for d in dts if d <= 1800.0]
        b2b_requeue_ratio = (sum(1 for d in dts if d <= 360.0) / len(dts)) if dts else 0.0
        median_intermatch_sec = cls._median(session_dts) if session_dts else (cls._median(dts) if dts else 600.0)
        post_loss_instant_requeue_pct = (loss_instant_requeues / loss_transitions) if loss_transitions > 0 else 0.0

        active_hours_24h = 0
        max_sleep_gap_hours = 24.0
        matches_in_densest_24h = 0
        densest_24h_start_utc = ""

        if len(battle_timestamps) >= 2:
            for start_idx, t_start in enumerate(battle_timestamps):
                window_ts = [t for t in battle_timestamps[start_idx:] if t <= t_start + 86400.0]
                distinct_hrs = len({int((t - t_start) // 3600) for t in window_ts})
                if len(window_ts) > matches_in_densest_24h or (
                    len(window_ts) == matches_in_densest_24h and distinct_hrs > active_hours_24h
                ):
                    matches_in_densest_24h = len(window_ts)
                    active_hours_24h = distinct_hrs
                    densest_24h_start_utc = datetime.fromtimestamp(t_start, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    if len(window_ts) >= 2:
                        max_gap_sec = max(window_ts[j + 1] - window_ts[j] for j in range(len(window_ts) - 1))
                        max_sleep_gap_hours = round(max_gap_sec / 3600.0, 2)

        season_cadence_automation_anomaly = 8.0
        if len(dts) >= 6:
            if active_hours_24h >= 18 and max_sleep_gap_hours <= 3.5 and matches_in_densest_24h >= 25:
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

        # ------------------------------------------------------------------
        # SIGNAL 3: Anomalous Seasonal PoL Rank Spike (Zero Lifetime Metrics)
        # ------------------------------------------------------------------
        season_rank_spike_anomaly = 8.0
        if elo_rating >= 3000 and last_season_elo == 0 and best_season_elo == 0:
            season_rank_spike_anomaly = 88.0
        elif elo_rating >= 3000 and last_season_elo > 0 and elo_jump_vs_last >= 900 and (best_season_elo == 0 or elo_jump_vs_best >= 600):
            season_rank_spike_anomaly = 82.0
        elif elo_rating >= 2800 and last_season_elo == 0 and best_season_elo > 0 and elo_jump_vs_best >= 450:
            season_rank_spike_anomaly = 68.0
        elif (
            elo_rating >= 2800
            and (last_season_rank is None or int(last_season_rank) > 5000)
            and cur_rank is not None
            and 0 < int(cur_rank) <= 500
        ):
            season_rank_spike_anomaly = 64.0
        elif elo_rating >= 3000 and last_season_elo > 0 and elo_jump_vs_last >= 650:
            season_rank_spike_anomaly = 56.0

        # ------------------------------------------------------------------
        # SIGNAL 4: Mechanical Deck Rigidity and Absence of Tilt in PoL
        # ------------------------------------------------------------------
        deck_counts: Dict[Tuple[str, ...], int] = {}
        for d in decks_seen:
            deck_counts[d] = deck_counts.get(d, 0) + 1
        unique_decks = len(deck_counts)
        dominant_deck_share = (max(deck_counts.values()) / len(decks_seen)) if decks_seen else 0.0
        win_rate_pol = (wins_pol / len(recent_pol)) if recent_pol else 0.0

        loss_streak = 0
        post_loss_leaks: List[float] = []
        normal_leaks: List[float] = []
        max_loss_streak_no_switch = 0
        cur_loss_ns = 0
        prev_deck: Optional[Tuple[str, ...]] = None
        prev_entry_ts: Optional[float] = None

        for ts_e, _, _, won_e, lk_e, dk_e in chron_entries:
            if lk_e is not None:
                if loss_streak >= 2:
                    post_loss_leaks.append(lk_e)
                else:
                    normal_leaks.append(lk_e)
            if not won_e:
                same_session = (prev_entry_ts is not None and (ts_e - prev_entry_ts) <= 420.0)
                same_deck = (prev_deck is not None and dk_e == prev_deck)
                if cur_loss_ns == 0 or (same_session and same_deck):
                    cur_loss_ns += 1
                else:
                    cur_loss_ns = 1
                max_loss_streak_no_switch = max(max_loss_streak_no_switch, cur_loss_ns)
            else:
                cur_loss_ns = 0
            loss_streak = 0 if won_e else (loss_streak + 1)
            prev_deck = dk_e
            prev_entry_ts = ts_e

        tilt_detected = bool(
            post_loss_leaks and normal_leaks and
            (sum(post_loss_leaks) / len(post_loss_leaks)) > (sum(normal_leaks) / len(normal_leaks)) + 0.35
        )

        season_mechanical_rigidity_anomaly = 10.0
        if len(recent_pol) >= 18 and unique_decks == 1 and not tilt_detected and mean_leaked <= 1.25:
            season_mechanical_rigidity_anomaly = 84.0
        elif (
            len(recent_pol) >= 15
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
        elif len(recent_pol) >= 12 and unique_decks == 1 and not tilt_detected:
            season_mechanical_rigidity_anomaly = 48.0
        elif tilt_detected:
            season_mechanical_rigidity_anomaly = 5.0

        # ------------------------------------------------------------------
        # SIGNAL 5: Pairwise Win-Trading in Ranked PoL Queue
        # ------------------------------------------------------------------
        max_same_opp = 0
        max_paired_ghosts = 0
        max_onesided_same_opp = 0
        most_repeated_opp = ""
        best_opp_rank_key = (-1, -1)

        for o_tag, st in opp_stats.items():
            p_ghosts = st["ghost_wins"] + st["ghost_losses"]
            m_cnt = st["matches"]
            onesided = max(st["wins"], st["losses"]) if m_cnt >= 3 else 0
            max_same_opp = max(max_same_opp, m_cnt)
            max_paired_ghosts = max(max_paired_ghosts, p_ghosts)
            max_onesided_same_opp = max(max_onesided_same_opp, onesided)
            rk = (p_ghosts, m_cnt)
            if rk > best_opp_rank_key:
                best_opp_rank_key = rk
                most_repeated_opp = o_tag

        season_wintrading_anomaly = 4.0
        if max_paired_ghosts >= 2:
            season_wintrading_anomaly = 90.0
        elif max_onesided_same_opp >= 4:
            season_wintrading_anomaly = 86.0
        elif max_same_opp >= 3 and max_paired_ghosts >= 1:
            season_wintrading_anomaly = 76.0
        elif max_same_opp == 2 and max_paired_ghosts >= 1:
            season_wintrading_anomaly = 64.0

        # ------------------------------------------------------------------
        # SIGNAL 6: Entropic Consistency (Narrow Elixir Leak IQR)
        # ------------------------------------------------------------------
        season_consistency_entropy_anomaly = 10.0
        if len(leaks) >= 10 and iqr_leaked <= 0.45 and mean_leaked <= 1.20:
            season_consistency_entropy_anomaly = 80.0
        elif len(leaks) >= 8 and iqr_leaked <= 0.75 and mean_leaked <= 1.60:
            season_consistency_entropy_anomaly = 54.0

        # ------------------------------------------------------------------
        # HARD VIOLATIONS AND DETECTION CATEGORY (ACTIVE SEASON)
        # ------------------------------------------------------------------
        hard_violation_tag = ""
        if active_hours_24h >= 18 and max_sleep_gap_hours <= 3.5 and matches_in_densest_24h >= 25:
            hard_violation_tag = "CIRCADIAN_IMPOSSIBILITY_24H"
        elif rapid_sub90_losses >= 4:
            hard_violation_tag = "AUTO_DERANK_SCRIPT"
        elif max_paired_ghosts >= 2 or max_onesided_same_opp >= 4:
            hard_violation_tag = "PAIRWISE_WINTRADING_PROOF"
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
                f"PoL AI precision: mean leak={mean_leaked:.2f} drops (std={std_leaked:.2f}, IQR={iqr_leaked:.2f}), vs opp adv={leak_advantage:+.2f} over n={len(leaks)}"
            )
        if season_cadence_automation_anomaly >= 60.0:
            red_flags_count += 1
            if rapid_sub90_losses >= 4:
                evidence_flags.append(
                    f"Auto-Derank Script: {rapid_sub90_losses} rapid 0-3 losses <=105s apart in current PoL season"
                )
            else:
                evidence_flags.append(
                    f"Automated PoL cadence: chain={longest_unbroken_chain} consecutive matches, B2B requeue={round(b2b_requeue_ratio*100, 1)}%, post-loss={round(post_loss_instant_requeue_pct*100, 1)}%"
                )
        if season_rank_spike_anomaly >= 64.0:
            red_flags_count += 1
            evidence_flags.append(
                f"Seasonal PoL spike: current Elo={elo_rating} (#{cur_rank or rank}) vs prev season={last_season_elo} / all-time best={best_season_elo}"
            )
        if season_mechanical_rigidity_anomaly >= 60.0:
            red_flags_count += 1
            evidence_flags.append(
                f"PoL mechanical rigidity: {unique_decks} deck(s) ({round(dominant_deck_share*100, 1)}%), WR={round(win_rate_pol*100, 1)}%, zero tilt (max loss streak={max_loss_streak_no_switch})"
            )
        if season_wintrading_anomaly >= 60.0:
            red_flags_count += 1
            evidence_flags.append(
                f"Pairwise PoL Win-Trade: opponent {most_repeated_opp} faced {max_same_opp} times (in last {len(recent_pol)}); paired ghosts={max_paired_ghosts}"
            )
        if season_consistency_entropy_anomaly >= 60.0:
            evidence_flags.append(
                f"Low PoL leak entropy: IQR={iqr_leaked:.2f} with mean leak {mean_leaked:.2f}"
            )

        if not evidence_flags:
            evidence_flags.append(
                f"Organic pattern season {season_id}: mean leak {mean_leaked:.2f} (PoL={len(recent_pol)}), B2B chain={longest_unbroken_chain}, prev Elo={last_season_elo}"
            )

        if hard_violation_tag == "PAIRWISE_WINTRADING_PROOF" or (
            season_wintrading_anomaly >= 76.0 and season_elixir_precision_anomaly < 60.0
        ):
            detection_category = "PAIRWISE_WINTRADING"
        elif hard_violation_tag == "AUTO_DERANK_SCRIPT" or rapid_sub90_losses >= 4:
            detection_category = "AUTO_DERANK_OR_SCRIPT"
        elif (
            hard_violation_tag in ("CIRCADIAN_IMPOSSIBILITY_24H", "ROBOTIC_ZERO_LEAK_BOT", "ROBOTIC_AI_MULTI_SIGNAL")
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
            "season_start_utc": season_start_utc,
            "rank": rank,
            "tag": tag,
            "name": name,
            "elo_rating": elo_rating,
            "last_season_elo": last_season_elo,
            "last_season_rank": last_season_rank,
            "best_season_elo": best_season_elo,
            "elo_jump_vs_last": elo_jump_vs_last,
            "elo_jump_vs_best": elo_jump_vs_best,
            "clan_name": ("No Clan" if (not ((profile.get("clan") or {}).get("name") or rank_entry.get("clan_name")) or ((profile.get("clan") or {}).get("name") or rank_entry.get("clan_name")) == "Sin Clan") else ((profile.get("clan") or {}).get("name") or rank_entry.get("clan_name"))),
            "source": rank_entry.get("source", "current_season"),
            "season_pol_matches": len(pol_matches),
            "matches_analyzed": len(recent_pol),
            "recent_window_matches": len(recent_pol),
            "matches_with_leak_data": len(leaks),
            "prior_season_ignored": prior_season_ignored,
            "non_pol_matches_ignored": non_pol_matches_ignored,
            "win_rate_pol_pct": round(win_rate_pol * 100.0, 1),
            "mean_elixir_leaked": round(mean_leaked, 3),
            "std_elixir_leaked": round(std_leaked, 3),
            "iqr_elixir_leaked": round(iqr_leaked, 3),
            "zero_leak_pct": round(zero_leak_ratio * 100.0, 1),
            "sub_half_leak_pct": round(sub_half_leak_ratio * 100.0, 1),
            "mean_opp_elixir_leaked": round(mean_opp_leaked, 3),
            "leak_advantage": round(leak_advantage, 3),
            "longest_unbroken_chain": longest_unbroken_chain,
            "b2b_requeue_pct": round(b2b_requeue_ratio * 100.0, 1),
            "median_intermatch_sec": round(median_intermatch_sec, 1),
            "post_loss_instant_requeue_pct": round(post_loss_instant_requeue_pct * 100.0, 1),
            "rapid_sub90_losses": rapid_sub90_losses,
            "active_hours_24h": active_hours_24h,
            "matches_in_densest_24h": matches_in_densest_24h,
            "densest_24h_start_utc": densest_24h_start_utc,
            "max_sleep_gap_hours": max_sleep_gap_hours,
            "max_same_opponent": max_same_opp,
            "most_repeated_opponent_tag": most_repeated_opp,
            "paired_ghost_events": max_paired_ghosts,
            "max_onesided_same_opp": max_onesided_same_opp,
            "unique_decks_count": unique_decks,
            "dominant_deck_pct": round(dominant_deck_share * 100.0, 1),
            "max_loss_streak_no_switch": max_loss_streak_no_switch,
            "tilt_detected": tilt_detected,
            "current_season_l7_opponents": l7_opponents_seen,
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

    @classmethod
    def recalibrate_cohort_anomalies(cls, records: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calibrates anomaly scores strictly against ACTIVE-SEASON distributions (Median and MAD)
        without artificial caps or lifetime stat contamination.
        """
        if not records:
            return {"cohort_size": 0, "tier_counts": {}, "category_counts": {}, "baselines": {}}

        leak_vals = [float(r["mean_elixir_leaked"]) for r in records if int(r.get("matches_with_leak_data", 0)) >= 6]
        med_leak, mad_leak = cls._median_and_mad(leak_vals if leak_vals else [float(r["mean_elixir_leaked"]) for r in records])

        chain_vals = [float(r.get("longest_unbroken_chain", 0)) for r in records]
        med_chain, mad_chain = cls._median_and_mad(chain_vals)

        b2b_vals = [float(r.get("b2b_requeue_pct", 0.0)) for r in records]
        med_b2b, mad_b2b = cls._median_and_mad(b2b_vals)

        jump_vals = [
            float(max(0, int(r.get("elo_jump_vs_last", 0))))
            for r in records
            if int(r.get("elo_rating", 0)) >= 2600
        ]
        med_jump, mad_jump = cls._median_and_mad(jump_vals if jump_vals else [0.0])
        med_hrs, _ = cls._median_and_mad([float(r.get("active_hours_24h", 0)) for r in records])

        tier_counts = {"CRITICAL": 0, "SUSPICIOUS": 0, "WATCHLIST": 0, "CLEAN": 0}
        category_counts: Dict[str, int] = {}

        for r in records:
            eff_mad_leak = max(0.35, 0.25 * max(0.5, med_leak), mad_leak)
            eff_mad_chain = max(4.0, 0.25 * max(4.0, med_chain), mad_chain)
            eff_mad_b2b = max(12.0, 0.20 * max(15.0, med_b2b), mad_b2b)
            eff_mad_jump = max(350.0, 0.25 * max(300.0, med_jump), mad_jump)

            if int(r.get("matches_with_leak_data", 0)) >= 6:
                z_leak = max(0.0, (med_leak - float(r["mean_elixir_leaked"])) / (1.4826 * eff_mad_leak))
            else:
                z_leak = 0.0
            z_chain = max(0.0, (float(r.get("longest_unbroken_chain", 0)) - med_chain) / (1.4826 * eff_mad_chain))
            z_b2b = max(0.0, (float(r.get("b2b_requeue_pct", 0.0)) - med_b2b) / (1.4826 * eff_mad_b2b))
            z_jump = max(0.0, (float(max(0, int(r.get("elo_jump_vs_last", 0)))) - med_jump) / (1.4826 * eff_mad_jump))

            raw_z_score = min(100.0, (z_leak * 22.0) + (z_chain * 14.0) + (z_b2b * 10.0) + (z_jump * 10.0))
            r["cohort_z_anomaly"] = round(raw_z_score, 1)

            final_score = round((0.75 * float(r["rule_risk_score"])) + (0.25 * raw_z_score), 1)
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

        records.sort(key=lambda x: (x["final_ai_risk_score"], -x["rank"]), reverse=True)

        baselines = {
            "median_elixir_leaked": round(med_leak, 3),
            "median_unbroken_chain": round(med_chain, 1),
            "median_b2b_requeue_pct": round(med_b2b, 1),
            "median_elo_jump_vs_last": round(med_jump, 1),
            "median_active_hours_24h": round(med_hrs, 1)
        }
        return {
            "cohort_size": len(records),
            "tier_counts": tier_counts,
            "category_counts": category_counts,
            "baselines": baselines
        }

    def _scan_single_player(
        self,
        rank_entry: Dict[str, Any],
        season_id: str,
        season_start_ts: float,
        resume: bool = True,
        cache_hours: float = 24.0
    ) -> Optional[Dict[str, Any]]:
        tag = self._clean_tag(rank_entry.get("tag", ""))
        if not tag:
            return None

        if resume:
            cached = self._get_cached_scan(tag, season_id=season_id, cache_hours=cache_hours)
            if cached:
                cached["rank"] = int(rank_entry.get("rank") or cached.get("rank") or 0)
                cached["elo_rating"] = int(rank_entry.get("elo_rating") or cached.get("elo_rating") or 0)
                return cached

        enc_tag = urllib.parse.quote(tag)
        profile = self._api_get_json(f"/players/{enc_tag}")
        if not profile:
            return None

        battlelog = self._api_get_json(f"/players/{enc_tag}/battlelog")
        if battlelog is None or not isinstance(battlelog, list):
            battlelog = []

        record = self.evaluate_real_account_telemetry(
            rank_entry,
            profile,
            battlelog,
            season_start_ts=season_start_ts
        )
        self._save_scan_checkpoint(record)
        return record

    def scan_global_top(
        self,
        max_players: int = 1000,
        workers: int = 8,
        expand_opponents: bool = False,
        resume: bool = True,
        progress_callback: Optional[Callable[[int, int, Dict[str, int]], None]] = None
    ) -> Dict[str, Any]:
        """
        Executes a full live scan over the Global Top Leaderboard for the ACTIVE SEASON
        without mixing prior seasons or capping flagged player results.
        """
        start_time = time.time()
        season_id, season_start_ts = self._get_current_season_start_utc()
        season_start_utc = datetime.fromtimestamp(season_start_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        seed_players = self.fetch_global_leaderboard_players(
            max_players=max_players,
            include_previous_season=False
        )
        if not seed_players:
            return {
                "error": "Could not retrieve the active global leaderboard from Supercell API (check token/IP).",
                "cohort_size": 0,
                "players": []
            }

        results_by_tag: Dict[str, Dict[str, Any]] = {}
        tier_live_counts = {"CRITICAL": 0, "SUSPICIOUS": 0, "WATCHLIST": 0, "CLEAN": 0}
        discovered_opponents: Dict[str, Dict[str, Any]] = {}

        def _preliminary_tier(rec: Dict[str, Any]) -> str:
            if rec.get("hard_violation_tag"):
                return "CRITICAL"
            sc = float(rec["rule_risk_score"])
            rf = int(rec.get("red_flags_count", 0) or 0)
            if sc >= 64.0 and rf >= 2:
                return "CRITICAL"
            if sc >= 46.0 or (rf >= 2 and sc >= 40.0):
                return "SUSPICIOUS"
            if sc >= 30.0 or rf >= 1:
                return "WATCHLIST"
            return "CLEAN"

        with ThreadPoolExecutor(max_workers=max(1, min(12, workers))) as pool:
            future_map = {
                pool.submit(self._scan_single_player, entry, season_id, season_start_ts, resume): entry
                for entry in seed_players
            }
            done_cnt = 0
            total_target = len(seed_players)
            for fut in as_completed(future_map):
                done_cnt += 1
                try:
                    rec = fut.result()
                    if rec:
                        results_by_tag[rec["tag"]] = rec
                        tier_live_counts[_preliminary_tier(rec)] += 1
                        if expand_opponents:
                            opp_candidates = rec.get("current_season_l7_opponents") or []
                            if rec.get("most_repeated_opponent_tag"):
                                opp_candidates = [rec["most_repeated_opponent_tag"]] + list(opp_candidates)
                            for o_tag in opp_candidates:
                                if o_tag and o_tag not in results_by_tag and o_tag not in discovered_opponents:
                                    discovered_opponents[o_tag] = {
                                        "tag": o_tag,
                                        "name": "Opponent_PoL_CurrentSeason",
                                        "rank": len(seed_players) + len(discovered_opponents) + 1,
                                        "elo_rating": rec.get("elo_rating", 0),
                                        "source": "opponent_expansion_current_season"
                                    }
                except Exception:
                    pass
                if progress_callback and (done_cnt % 25 == 0 or done_cnt == total_target):
                    progress_callback(done_cnt, total_target, dict(tier_live_counts))

        # Expand current-season coverage using active League 7 (Ultimate Champion) opponents
        if expand_opponents and len(results_by_tag) < max_players and discovered_opponents:
            needed = max_players - len(results_by_tag)
            extra_targets = [
                e for t, e in discovered_opponents.items()
                if t not in results_by_tag
            ][:needed]
            with ThreadPoolExecutor(max_workers=max(1, min(12, workers))) as pool:
                for rec in pool.map(
                    lambda e: self._scan_single_player(e, season_id, season_start_ts, resume),
                    extra_targets
                ):
                    if rec and rec["tag"] not in results_by_tag:
                        results_by_tag[rec["tag"]] = rec

        all_records = list(results_by_tag.values())
        calibration = self.recalibrate_cohort_anomalies(all_records)
        elapsed_sec = round(time.time() - start_time, 1)

        return {
            "scan_timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "season_id": season_id,
            "season_start_utc": season_start_utc,
            "elapsed_seconds": elapsed_sec,
            "requested_max_players": max_players,
            "cohort_size": calibration["cohort_size"],
            "tier_counts": calibration["tier_counts"],
            "category_counts": calibration["category_counts"],
            "baselines": calibration["baselines"],
            "players": all_records
        }

    @classmethod
    def export_supercell_reports(cls, scan_summary: Dict[str, Any], output_dir: str = ".") -> Dict[str, str]:
        """
        Generates the 3 official submission files WITHOUT truncation:
        1. global_ai_scan_report.json
        2. supercell_fairplay_escalation.csv
        3. supercell_fairplay_report.md
        """
        os.makedirs(output_dir, exist_ok=True)
        players = scan_summary.get("players", [])
        baselines = scan_summary.get("baselines", {})
        tier_counts = scan_summary.get("tier_counts", {})
        category_counts = scan_summary.get("category_counts", {})

        json_path = os.path.join(output_dir, "global_ai_scan_report.json")
        csv_path = os.path.join(output_dir, "supercell_fairplay_escalation.csv")
        md_path = os.path.join(output_dir, "supercell_fairplay_report.md")

        with open(json_path, "w", encoding="utf-8") as fj:
            json.dump(scan_summary, fj, indent=2, ensure_ascii=False)

        flagged = [p for p in players if p.get("risk_tier") in ("CRITICAL", "SUSPICIOUS", "WATCHLIST")]
        if not flagged:
            flagged = list(players)

        fieldnames = [
            "rank", "tag", "name", "elo_rating", "last_season_elo", "elo_jump_vs_last",
            "clan_name", "risk_tier", "detection_category", "hard_violation_tag",
            "final_ai_risk_score", "red_flags_count", "season_pol_matches",
            "win_rate_pol_pct", "mean_elixir_leaked", "std_elixir_leaked", "iqr_elixir_leaked",
            "zero_leak_pct", "longest_unbroken_chain", "b2b_requeue_pct",
            "post_loss_instant_requeue_pct", "rapid_sub90_losses", "active_hours_24h",
            "max_sleep_gap_hours", "unique_decks_count", "max_same_opponent",
            "most_repeated_opponent_tag", "paired_ghost_events", "evidence_summary"
        ]
        with open(csv_path, "w", encoding="utf-8-sig", newline="") as fc:
            writer = csv.DictWriter(fc, fieldnames=fieldnames)
            writer.writeheader()
            for p in flagged:
                writer.writerow({
                    "rank": p.get("rank", 0),
                    "tag": p.get("tag", ""),
                    "name": p.get("name", ""),
                    "elo_rating": p.get("elo_rating", 0),
                    "last_season_elo": p.get("last_season_elo", 0),
                    "elo_jump_vs_last": p.get("elo_jump_vs_last", 0),
                    "clan_name": p.get("clan_name", ""),
                    "risk_tier": p.get("risk_tier", ""),
                    "detection_category": p.get("detection_category", ""),
                    "hard_violation_tag": p.get("hard_violation_tag", ""),
                    "final_ai_risk_score": p.get("final_ai_risk_score", 0.0),
                    "red_flags_count": p.get("red_flags_count", 0),
                    "season_pol_matches": p.get("season_pol_matches", p.get("matches_analyzed", 0)),
                    "win_rate_pol_pct": p.get("win_rate_pol_pct", 0.0),
                    "mean_elixir_leaked": p.get("mean_elixir_leaked", 0.0),
                    "std_elixir_leaked": p.get("std_elixir_leaked", 0.0),
                    "iqr_elixir_leaked": p.get("iqr_elixir_leaked", 0.0),
                    "zero_leak_pct": p.get("zero_leak_pct", 0.0),
                    "longest_unbroken_chain": p.get("longest_unbroken_chain", 0),
                    "b2b_requeue_pct": p.get("b2b_requeue_pct", 0.0),
                    "post_loss_instant_requeue_pct": p.get("post_loss_instant_requeue_pct", 0.0),
                    "rapid_sub90_losses": p.get("rapid_sub90_losses", 0),
                    "active_hours_24h": p.get("active_hours_24h", 0),
                    "max_sleep_gap_hours": p.get("max_sleep_gap_hours", 0.0),
                    "unique_decks_count": p.get("unique_decks_count", 0),
                    "max_same_opponent": p.get("max_same_opponent", 0),
                    "most_repeated_opponent_tag": p.get("most_repeated_opponent_tag", ""),
                    "paired_ghost_events": p.get("paired_ghost_events", 0),
                    "evidence_summary": " | ".join(p.get("evidence_flags", []))
                })

        criticals = [p for p in players if p.get("risk_tier") == "CRITICAL"]
        suspicious = [p for p in players if p.get("risk_tier") == "SUSPICIOUS"]
        watchlist = [p for p in players if p.get("risk_tier") == "WATCHLIST"]

        md_lines = [
            "# Supercell Fair Play Escalation Report -- Current-Season Path of Legends Telemetry Audit",
            f"**Generated (UTC):** {scan_summary.get('scan_timestamp_utc', 'N/A')} | "
            f"**Season:** {scan_summary.get('season_id', 'Current')} (since {scan_summary.get('season_start_utc', 'N/A')}) | "
            f"**Cohort Size:** {scan_summary.get('cohort_size', len(players))} Top Global Players | "
            f"**Elapsed:** {scan_summary.get('elapsed_seconds', 0)}s",
            "",
            "---",
            "",
            "## 1. Executive Summary & Risk Distribution (Uncapped Current-Season Audit)",
            "- **Data Integrity Guarantee:** All risk scores are computed strictly from official Supercell API v1 Path of Legends endpoints (`/v1/locations/global/pathoflegend/players`, `/v1/players/{tag}`, `/v1/players/{tag}/battlelog`) filtered strictly to **current-season 1v1 `pathOfLegend` matches**. Zero lifetime profile stats (`YearsPlayed`, lifetime donations, badges) and zero simulated events are used.",
            f"- **CRITICAL (Hard AI/Script/Win-Trade Violation or >=2 Red Flags):** `{tier_counts.get('CRITICAL', 0)}` accounts",
            f"- **SUSPICIOUS (High-Priority AI / Rank-Spike / Automation Watchlist):** `{tier_counts.get('SUSPICIOUS', 0)}` accounts",
            f"- **WATCHLIST (Seasonal Outlier):** `{tier_counts.get('WATCHLIST', 0)}` accounts",
            f"- **CLEAN (Organic Human Profile):** `{tier_counts.get('CLEAN', 0)}` accounts",
            f"- **Category Breakdown:** AI Bot Candidates=`{category_counts.get('AI_BOT_CANDIDATE', 0)}`, Auto-Derank Scripts=`{category_counts.get('AUTO_DERANK_OR_SCRIPT', 0)}`, Pairwise Win-Trading=`{category_counts.get('PAIRWISE_WINTRADING', 0)}`, Seasonal Spike Outliers=`{category_counts.get('SEASONAL_SPIKE_OUTLIER', 0)}`",
            "",
            "## 2. Current-Season Detection Methodology & Anti-False-Positive Controls",
            "- **Strict Current-Season Isolation:** Excludes all prior-season matches (`battleTime < season_start_utc`), `clanMate`, `friendly`, `2v2`, `TeamVsTeam`, and casual modes. Prevents veteran account donations/badges from masking AI operators.",
            "- **Inter-Match Cadence & Unbroken Session Chaining (`dt` Raw):** Computes raw time deltas between consecutive PoL matches (`dt = t[i+1] - t[i]`), tracking unbroken streaks (`dt <= 420s`), back-to-back requeue ratio (`dt <= 360s`), post-loss instant requeue rate, and sub-105s 0-3 losses (`AUTO_DERANK_SCRIPT`).",
            "- **Seasonal Rank Spike Detection:** Compares `currentPathOfLegendSeasonResult` directly against `lastPathOfLegendSeasonResult` and `bestPathOfLegendSeasonResult` to isolate accounts with zero prior Top finish suddenly dominating 3,000+ Elo.",
            "- **Robotic `elixirLeaked` Precision & IQR Entropy:** Evaluates mean leak, standard deviation, interquartile range (IQR), zero-leak ratio, and leak advantage over opponent strictly in current-season PoL.",
            "- **API v1 Scope Disclaimer:** Public endpoints do not expose client-side touch coordinates or frame-level tap intervals. All escalated accounts represent full, uncapped server telemetry candidates for internal Supercell replay inspection.",
            "",
            "## 3. Current-Season Cohort Baselines (Medians)",
            f"- **Median Elixir Leaked in Current-Season PoL:** `{baselines.get('median_elixir_leaked', 'N/A')} drops`",
            f"- **Median Unbroken Back-to-Back Chain:** `{baselines.get('median_unbroken_chain', 'N/A')} matches`",
            f"- **Median Back-to-Back Requeue Rate (<=360s):** `{baselines.get('median_b2b_requeue_pct', 'N/A')}%`",
            f"- **Median Seasonal Elo Jump vs Last Season:** `{baselines.get('median_elo_jump_vs_last', 'N/A')}`",
            f"- **Median Active Hours in 24h Window:** `{baselines.get('median_active_hours_24h', 'N/A')}h`",
            "",
            "---",
            "",
            f"## 4. Priority Escalation Candidates -- CRITICAL ({len(criticals)} Accounts, Uncapped)",
            ""
        ]

        if criticals:
            md_lines.append("| Rank | Tag | Player Name | Elo (Prev) | Category | Hard Trigger | Score | PoL N | Avg Leak (Std) | B2B Chain (Requeue %) | Evidence Summary |")
            md_lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
            for p in criticals:
                ev_str = " ; ".join(p.get("evidence_flags", [])).replace("|", "/")
                safe_name = str(p.get("name", "")).replace("|", "/")
                h_tag = p.get("hard_violation_tag") or "-"
                cat = p.get("detection_category", "-")
                md_lines.append(
                    f"| #{p['rank']} | `{p['tag']}` | {safe_name} | {p['elo_rating']} ({p.get('last_season_elo', 0)}) | "
                    f"`{cat}` | `{h_tag}` | **{p['final_ai_risk_score']}** | {p.get('season_pol_matches', 0)} | "
                    f"{p['mean_elixir_leaked']:.2f} ({p.get('std_elixir_leaked', 0.0):.2f}) | "
                    f"{p.get('longest_unbroken_chain', 0)} ({p.get('b2b_requeue_pct', 0.0)}%) | {ev_str} |"
                )
        else:
            md_lines.append("No accounts met the `CRITICAL` threshold in this snapshot.")

        md_lines.extend([
            "",
            f"## 5. High-Priority Watchlist -- SUSPICIOUS ({len(suspicious)} Accounts, Uncapped)",
            ""
        ])
        if suspicious:
            md_lines.append("| Rank | Tag | Player Name | Elo (Prev) | Category | Score | PoL N | Avg Leak (Std) | B2B Chain (Requeue %) | Evidence Summary |")
            md_lines.append("|---|---|---|---|---|---|---|---|---|---|")
            for p in suspicious:
                ev_str = " ; ".join(p.get("evidence_flags", [])).replace("|", "/")
                safe_name = str(p.get("name", "")).replace("|", "/")
                cat = p.get("detection_category", "-")
                md_lines.append(
                    f"| #{p['rank']} | `{p['tag']}` | {safe_name} | {p['elo_rating']} ({p.get('last_season_elo', 0)}) | "
                    f"`{cat}` | {p['final_ai_risk_score']} | {p.get('season_pol_matches', 0)} | "
                    f"{p['mean_elixir_leaked']:.2f} ({p.get('std_elixir_leaked', 0.0):.2f}) | "
                    f"{p.get('longest_unbroken_chain', 0)} ({p.get('b2b_requeue_pct', 0.0)}%) | {ev_str} |"
                )
        else:
            md_lines.append("No accounts met the `SUSPICIOUS` threshold in this snapshot.")

        md_lines.extend([
            "",
            f"## 6. Secondary Watchlist -- WATCHLIST ({len(watchlist)} Accounts)",
            f"All `{len(watchlist)}` WATCHLIST accounts are included in `supercell_fairplay_escalation.csv` without truncation."
        ])

        with open(md_path, "w", encoding="utf-8") as fm:
            fm.write("\n".join(md_lines))

        return {
            "json_report": json_path,
            "csv_escalation": csv_path,
            "markdown_report": md_path
        }
