import os
import sys
import math
import json
from datetime import datetime
from typing import Dict, Any
import matplotlib.pyplot as plt
import matplotlib.patches as patches

# Configure path to import clash_core
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

import streamlit as st

# ==============================================================================
# OFFICIAL SUPERCELL TOKEN (GLOBAL CONFIGURATION)
# ==============================================================================
# Paste your token from https://developer.clashroyale.com/ here directly:
OFFICIAL_SUPERCELL_TOKEN = "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzUxMiIsImtpZCI6IjI4YTMxOGY3LTAwMDAtYTFlYi03ZmExLTJjNzQzM2M2Y2NhNSJ9.eyJpc3MiOiJzdXBlcmNlbGwiLCJhdWQiOiJzdXBlcmNlbGw6Z2FtZWFwaSIsImp0aSI6IjJhZWZlMDdlLTM4NGYtNGIzOC1iNjhmLWMzZjNkZjU3Mzc2NyIsImlhdCI6MTc5NDk1Njc5NCwic3ViIjoiZGV2ZWxvcGVyLzAzMDUzNDBhLWYxNmMtNDNmNi05NzExLTgyZmYzZDAyY2ZlMiIsInNjb3BlcyI6WyJyb3lhbGUiXSwibGltaXRzIjpbeyJ0aWVyIjoiZGV2ZWxvcGVyL3NpbHZlciIsInR5cGUiOiJ0aHJvdHRsaW5nIn0seyJjaWRycyI6WyIxODcuMTYxLjEzMi4xMjYiXSwidHlwZSI6ImNsaWVudCJ9XX0.pXKG8j4hKp6Uv_aPMJlbkUh_1IcDLYezQCy17FPK1l0FpTNLUAMo0OVLeWs2R2Juiu1or-5qmPiprMbCXcQIxw"

try:
    from clash_core import (
        build_or_load_canonical_db, get_card, ClashPhysicsEngine,
        ClashMatchReviewer, ClashPlayerTracker, CardCycleTracker,
        ServerConstrainedMatchSimulator, WinProbabilityEngine, SkillRadarEngine,
        Card2VecEngine, resolve_api_key
    )
except ImportError:
    from clash_core.tracker import resolve_api_key

try:
    from clash_core.anti_cheat import AICheatIntegrityDetector
except ImportError:
    AICheatIntegrityDetector = None

try:
    from clash_core.snipe_engine import TacticalSnipeRecommender
except ImportError:
    TacticalSnipeRecommender = None

try:
    from clash_core.dossier import ExecutiveDossierBuilder
except ImportError:
    ExecutiveDossierBuilder = None

try:
    from clash_core.global_scanner import GlobalLeaderboardAIScanner
except ImportError:
    GlobalLeaderboardAIScanner = None

try:
    from clash_core.season_tracker import SeasonLongAITracker
except ImportError:
    SeasonLongAITracker = None

try:
    from clash_core.balance import (
        MultiTowerThreatAnalyzer, MetagameRetentionAdvisor,
        SharedEntityDependencyGraph, GameBalanceAuditSuite,
        AutonomousBalanceOptimizer, HistoricalPatchBacktester,
        HISTORICAL_OFFICIAL_PATCHES
    )
except ImportError:
    AutonomousBalanceOptimizer = None
    HistoricalPatchBacktester = None
    HISTORICAL_OFFICIAL_PATCHES = []

try:
    from clash_core.balance import MetagameNashEquilibriumSimulator
except ImportError:
    MetagameNashEquilibriumSimulator = None

try:
    from clash_core.tracker import resolve_api_key
except ImportError:
    pass

try:
    from clash_core.storage import ClashStorageManager
except ImportError:
    ClashStorageManager = None

try:
    from analyze_ladder_dataset import LadderBatchAnalyzer, generate_mock_ladder_battles
except ImportError:
    LadderBatchAnalyzer = None
    generate_mock_ladder_battles = None

try:
    from fetch_ladder_battles_v2 import TopLadderBattleCollector
except ImportError:
    TopLadderBattleCollector = None

# Robust fallback for resolve_api_key
if "resolve_api_key" not in globals():
    def resolve_api_key(passed_key: str = None) -> str:
        """Resolve API token in priority order: explicit arg > secrets > env > .env > clash_api_key.txt."""
        if passed_key and str(passed_key).strip():
            return str(passed_key).strip()
        try:
            if hasattr(st, "secrets"):
                for sec_key in ["CLASH_API_KEY", "OFFICIAL_SUPERCELL_TOKEN", "SUPERCELL_TOKEN"]:
                    if sec_key in st.secrets and str(st.secrets[sec_key]).strip():
                        return str(st.secrets[sec_key]).strip()
        except Exception:
            pass
        for env_name in ["CLASH_API_KEY", "OFFICIAL_SUPERCELL_TOKEN", "SUPERCELL_TOKEN"]:
            val = os.getenv(env_name, "").strip()
            if val and not val.startswith("#"):
                return val
        for p in ["clash_api_key.txt", os.path.join(os.path.dirname(os.path.abspath(__file__)), "clash_api_key.txt")]:
            if os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        k = f.read().strip()
                        if k and not k.startswith("#"):
                            return k
                except Exception:
                    pass
        return ""


# Streamlit page configuration
st.set_page_config(
    page_title="Clash Royale Tactical & Balance Suite",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==============================================================================
# STYLING SYSTEM AND RESPONSIVE DESIGN (DESKTOP & MOBILE FIRST)
# ==============================================================================
def inject_modern_responsive_theme():
    """Injects responsive layout styling, high-precision dark palette, and mobile/desktop rules."""
    custom_css = """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600;700&display=swap');

    :root {
      --cr-bg-base: #080c14;
      --cr-bg-surface: #0f172a;
      --cr-bg-card: rgba(19, 28, 46, 0.75);
      --cr-border: rgba(255, 255, 255, 0.08);
      --cr-cyan: #06b6d4;
      --cr-blue: #3b82f6;
      --cr-emerald: #10b981;
      --cr-amber: #f59e0b;
      --cr-rose: #f43f5e;
      --cr-text-primary: #f8fafc;
      --cr-text-secondary: #94a3b8;
    }

    /* Global typography and background */
    html, body, [class*="st-"] {
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      color: var(--cr-text-primary);
    }

    .stApp {
      background: radial-gradient(circle at 50% 0%, #111a2e 0%, #080c14 75%) !important;
    }

    /* Sidebar */
    section[data-testid="stSidebar"] {
      background-color: #0b1120 !important;
      border-right: 1px solid rgba(255, 255, 255, 0.08) !important;
    }

    section[data-testid="stSidebar"] div.block-container {
      padding-top: 1.5rem !important;
      padding-bottom: 2rem !important;
    }

    /* Streamlit metric cards */
    div[data-testid="stMetric"] {
      background: rgba(15, 23, 42, 0.82) !important;
      border: 1px solid rgba(255, 255, 255, 0.09) !important;
      border-radius: 10px !important;
      padding: 12px 14px !important;
      box-shadow: 0 4px 16px -2px rgba(0, 0, 0, 0.35) !important;
      transition: transform 0.15s ease, border-color 0.15s ease !important;
    }

    div[data-testid="stMetric"]:hover {
      border-color: rgba(6, 182, 212, 0.45) !important;
      transform: translateY(-2px) !important;
    }

    div[data-testid="stMetric"] label {
      font-size: 0.8rem !important;
      font-weight: 600 !important;
      color: var(--cr-text-secondary) !important;
      letter-spacing: 0.02em !important;
    }

    div[data-testid="stMetric"] div[data-testid="stMetricValue"] {
      font-family: 'JetBrains Mono', monospace !important;
      font-size: 1.45rem !important;
      font-weight: 700 !important;
      color: #ffffff !important;
    }

    /* Tab Navigation Bar */
    div[data-baseweb="tab-list"] {
      gap: 6px !important;
      background: rgba(15, 23, 42, 0.7) !important;
      padding: 6px !important;
      border-radius: 12px !important;
      border: 1px solid rgba(255, 255, 255, 0.08) !important;
    }

    button[data-baseweb="tab"] {
      border-radius: 8px !important;
      padding: 8px 16px !important;
      font-weight: 600 !important;
      font-size: 0.88rem !important;
      color: var(--cr-text-secondary) !important;
      border: none !important;
      transition: all 0.2s ease !important;
      background: transparent !important;
    }

    button[data-baseweb="tab"]:hover {
      color: var(--cr-cyan) !important;
      background: rgba(255, 255, 255, 0.04) !important;
    }

    button[data-baseweb="tab"][aria-selected="true"] {
      color: #ffffff !important;
      background: linear-gradient(135deg, #0284c7 0%, #0369a1 100%) !important;
      box-shadow: 0 2px 10px rgba(2, 132, 199, 0.45) !important;
    }

    /* Collapsible Panels (Expanders) */
    div[data-testid="stExpander"] {
      border: 1px solid rgba(255, 255, 255, 0.08) !important;
      border-radius: 10px !important;
      background: rgba(15, 23, 42, 0.65) !important;
      margin-bottom: 12px !important;
    }

    /* Interactive Buttons */
    div.stButton > button {
      border-radius: 8px !important;
      font-weight: 600 !important;
      border: 1px solid rgba(255, 255, 255, 0.12) !important;
      background: #1e293b !important;
      color: #f8fafc !important;
      transition: all 0.15s ease-in-out !important;
    }

    div.stButton > button:hover {
      border-color: var(--cr-cyan) !important;
      color: #00f0ff !important;
      box-shadow: 0 0 14px rgba(6, 182, 212, 0.28) !important;
      background: #24344d !important;
    }

    /* Progress Bars */
    div[data-testid="stProgress"] > div > div > div {
      background: linear-gradient(90deg, #0284c7 0%, #00f0ff 100%) !important;
      border-radius: 999px !important;
    }

    /* Mobile & Small Screen Responsiveness */
    @media screen and (max-width: 768px) {
      div.block-container {
        padding-left: 0.65rem !important;
        padding-right: 0.65rem !important;
        padding-top: 1rem !important;
      }

      h1 { font-size: 1.5rem !important; }
      h2 { font-size: 1.3rem !important; }
      h3 { font-size: 1.15rem !important; }
      h4 { font-size: 1rem !important; }

      div[data-baseweb="tab-list"] {
        display: flex !important;
        flex-wrap: nowrap !important;
        overflow-x: auto !important;
        -webkit-overflow-scrolling: touch !important;
        scrollbar-width: none !important;
      }
      div[data-baseweb="tab-list"]::-webkit-scrollbar {
        display: none !important;
      }
      button[data-baseweb="tab"] {
        font-size: 0.8rem !important;
        padding: 6px 10px !important;
        flex-shrink: 0 !important;
      }

      div[data-testid="column"] {
        min-width: 100% !important;
        margin-bottom: 8px !important;
      }

      div[data-testid="stImage"] img, div[data-testid="stPyplot"] {
        max-width: 100% !important;
        height: auto !important;
      }
    }
    </style>
    """
    st.markdown(custom_css, unsafe_allow_html=True)

inject_modern_responsive_theme()

# Initialize engine and database with Streamlit cache
@st.cache_resource
def load_engine_and_db():
    db = build_or_load_canonical_db()
    physics = ClashPhysicsEngine(db)
    reviewer = ClashMatchReviewer(physics)
    return db, physics, reviewer

try:
    db, physics, reviewer = load_engine_and_db()
except Exception:
    db, physics, reviewer = {}, None, None

try:
    storage_mgr = ClashStorageManager()
except Exception:
    storage_mgr = None

meta_weights = {
    "The Log": 0.44, "Knight": 0.32, "Fireball": 0.28, "Skeletons": 0.30,
    "Goblins": 0.22, "Valkyrie": 0.22, "Musketeer": 0.20, "Hog Rider": 0.22,
    "P.E.K.K.A": 0.16, "Mini P.E.K.K.A.": 0.18, "Cannon": 0.15, "Tesla": 0.16,
    "Arrows": 0.26, "Zap": 0.24, "Poison": 0.21, "Goblin Barrel": 0.18,
    "Archers": 0.15, "Dart Goblin": 0.16, "Mega Knight": 0.18, "Golden Knight": 0.14
}

# Load empirical telemetry from meta_telemetry_summary.json if generated by fetch_ladder_battles_v2.py
_telemetry_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "meta_telemetry_summary.json")
if os.path.exists(_telemetry_file):
    try:
        with open(_telemetry_file, "r", encoding="utf-8") as _tf:
            _tdata = json.load(_tf).get("cards_telemetry", {})
            for _cname, _cinfo in _tdata.items():
                if "pick_rate" in _cinfo:
                    meta_weights[_cname] = float(_cinfo["pick_rate"])
    except Exception:
        pass

CARD_ICONS_AND_COSTS = {
    "Knight": ("", 3), "Mini P.E.K.K.A.": ("", 4), "Mini P.E.K.K.A": ("", 4), "P.E.K.K.A": ("", 7),
    "Musketeer": ("", 4), "Valkyrie": ("", 4), "Hog Rider": ("", 4),
    "Wizard": ("", 5), "Cannon": ("", 3), "Tesla": ("", 4),
    "Skeletons": ("", 1), "Goblins": ("", 2), "Archers": ("", 3),
    "Dart Goblin": ("", 3), "Fireball": ("", 4), "The Log": ("", 2),
    "Zap": ("", 2), "Arrows": ("", 3), "Rocket": ("", 6),
    "Poison": ("", 4), "Goblin Barrel": ("", 3), "Mega Knight": ("", 7),
    "Firecracker": ("", 3), "Earthquake": ("", 3), "Golem": ("", 8),
    "Electro Dragon": ("", 5), "Skeleton Dragons": ("", 4), "Elite Barbarians": ("", 6),
    "Barbarian Barrel": ("", 2), "Tornado": ("", 3), "Elixir Collector": ("", 6),
    "Baby Dragon": ("", 4), "Golden Knight": ("", 4), "Bandit": ("", 3),
    "Royal Ghost": ("", 3), "Dark Prince": ("", 4), "Electro Wizard": ("", 4),
    "Princess": ("", 3), "Tombstone": ("", 3), "Ice Wizard": ("", 3), "Ice Spirit": ("", 1),
    "Hunter": ("", 4), "Minion Giant": ("", 5), "Giant": ("", 5), "Bowler": ("", 5),
    "Bats": ("", 2), "Rascals": ("", 5), "Flying Machine": ("", 4), "Royal Hogs": ("", 5),
    "Archer Queen": ("", 5), "Royal Delivery": ("", 3), "Miner": ("", 3), "Bomb Tower": ("", 4),
    "Giant Snowball": ("", 2), "Balloon": ("", 5), "Graveyard": ("", 5), "Minions": ("", 3),
    "Battle Ram": ("", 4), "Mother Witch": ("", 4), "Skeleton King": ("", 4),
    "Mighty Miner": ("", 4), "Monk": ("", 5), "Little Prince": ("", 3),
    "Goblinstein": ("", 5), "Boss Bandit": ("", 4), "Skeleton Barrel": ("", 3),
    "Goblin Gang": ("", 3), "Royal Recruits": ("", 7), "Goblin Giant": ("", 6),
    "Goblin Drill": ("", 4), "Goblin Cage": ("", 4), "Lightning": ("", 6),
    "Void": ("", 3), "Witch": ("", 5), "Minion Horde": ("", 5), "Prince": ("", 5),
    "Fisherman": ("", 3), "Magic Archer": ("", 4), "Lumberjack": ("", 4),
    "Ice Golem": ("", 2), "Mega Minion": ("", 3), "Electro Spirit": ("", 1),
    "Goblin Machine": ("", 5), "Inferno Tower": ("", 5), "Spear Goblins": ("", 2),
    "Super Magic Archer": ("", 5), "Skeleton Army": ("", 3), "Zappies": ("", 4),
    "Electro Giant": ("", 7), "Furnace": ("", 4), "Berserker": ("", 4),
    "Rage": ("", 2), "Clone": ("", 3), "Lava Hound": ("", 7), "Heal Spirit": ("", 1),
    "Executioner": ("", 5), "Goblin Curse": ("", 2), "X-Bow": ("", 6),
    "Elixir Golem": ("", 3), "Bomber": ("", 2), "Battle Healer": ("", 4),
    "Ronin": ("", 4), "Royal Giant": ("", 6), "Sparky": ("", 6), "Ram Rider": ("", 5),
    "Freeze": ("", 4), "Vines": ("", 3), "Giant Skeleton": ("", 6),
    "Goblin Demolisher": ("", 4), "Three Musketeers": ("", 9), "Inferno Dragon": ("", 4),
    "Guards": ("", 3), "Mirror": ("", 1), "Super Knight": ("", 7), "Phoenix": ("", 4),
    "Suspicious Bush": ("", 2), "Fire Spirit": ("", 1), "Cannon Cart": ("", 5),
    "Goblin Hut": ("", 5), "Night Witch": ("", 4), "Barbarians": ("", 5),
    "Wall Breakers": ("", 2), "Mortar": ("", 4)
}

# 42 Official Clash Royale Evolutions and Champions
try:
    from clash_core.data_loader import EVOLUTIONS_REGISTRY, ABILITIES_REGISTRY, CHAMPIONS_LIST, HEROES_REGISTRY
    EVO_CYCLES_MAP = {k: v["cycles"] for k, v in EVOLUTIONS_REGISTRY.items()}
    EVO_CYCLES_MAP["Elite Barbarians"] = 1
except Exception:
    EVO_CYCLES_MAP = {
        "Knight": 1, "Skeletons": 2, "Firecracker": 2, "Barbarians": 1,
        "Royal Giant": 1, "Valkyrie": 2, "Bomber": 1, "Wall Breakers": 1,
        "Bats": 2, "Mortar": 2, "Royal Recruits": 1, "Archers": 2,
        "Battle Ram": 1, "Zap": 1, "Wizard": 1, "Goblin Barrel": 2,
        "Goblin Giant": 1, "P.E.K.K.A": 1, "Mega Knight": 1, "Tesla": 1,
        "Ice Spirit": 2, "Goblin Cage": 1, "Goblin Drill": 1, "Giant Snowball": 1,
        "Musketeer": 2, "Electro Dragon": 1, "Witch": 1, "Minion Horde": 1,
        "Cannon": 1, "Dart Goblin": 2, "Hunter": 1, "Prince": 1,
        "Dark Prince": 1, "Rascals": 1, "Royal Hogs": 1, "Flying Machine": 2,
        "Fisherman": 1, "Magic Archer": 2, "Lumberjack": 1, "Princess": 2,
        "Skeleton Barrel": 2, "Royal Ghost": 1, "Elite Barbarians": 1
    }
    ABILITIES_REGISTRY = {}
    CHAMPIONS_LIST = set()
    HEROES_REGISTRY = set()

def calculate_player_state_at_t(curr_t: float, events: list, player_deck: list, active_evo_names: set = None):
    """
    Accurately computes available elixir, the 4 cards in hand, the next card
    in rotation, and evolution [EVO] status at exact second t.
    """
    clean_deck = []
    if player_deck:
        for c in player_deck:
            name = c.get("name", "") if isinstance(c, dict) else str(c)
            if name and name not in clean_deck:
                clean_deck.append(name)
    if len(clean_deck) < 8:
        default_fill = ["Knight", "Musketeer", "Hog Rider", "The Log", "Fireball", "Cannon", "Skeletons", "Archers"]
        for df in default_fill:
            if df not in clean_deck:
                clean_deck.append(df)
            if len(clean_deck) == 8:
                break

    clean_deck = clean_deck[:8]
    current_hand = list(clean_deck[:4])
    current_queue = list(clean_deck[4:])

    curr_elixir = 5.0
    curr_opp_elixir = 5.0

    def get_t(e):
        return float(e.get("time") if "time" in e else e.get("t", 0.0))

    def is_user_event(e):
        if "is_user" in e:
            return bool(e["is_user"])
        if "player" in e:
            return e["player"] == "user"
        return True

    sim_events = sorted([e for e in events if get_t(e) <= curr_t + 1e-4], key=get_t)

    def add_elixir(start_t, end_t, current):
        if end_t <= start_t:
            return current
        cur = current
        t0 = start_t
        while t0 < end_t:
            if t0 < 120.0:
                t_next = min(end_t, 120.0)
                rate = 1.0 / 2.8
            elif t0 < 240.0:
                t_next = min(end_t, 240.0)
                rate = 1.0 / 1.4
            else:
                t_next = end_t
                rate = 1.0 / 0.9
            cur = min(10.0, cur + (t_next - t0) * rate)
            t0 = t_next
        return cur

    played_card_now = None
    last_t = 0.0
    user_card_play_counts = {}

    for ev in sim_events:
        t_ev = get_t(ev)
        curr_elixir = add_elixir(last_t, t_ev, curr_elixir)
        curr_opp_elixir = add_elixir(last_t, t_ev, curr_opp_elixir)

        is_user = is_user_event(ev)
        card_name = ev.get("card", "")
        cost = ev.get("cost")
        if cost is None:
            cost = CARD_ICONS_AND_COSTS.get(card_name, ("", 3))[1]

        if is_user:
            curr_elixir = max(0.0, curr_elixir - float(cost))
            user_card_play_counts[card_name] = user_card_play_counts.get(card_name, 0) + 1
            if abs(t_ev - curr_t) <= 2.0:
                played_card_now = card_name
            if card_name in current_hand:
                current_hand.remove(card_name)
                next_drawn = current_queue.pop(0)
                current_hand.append(next_drawn)
                current_queue.append(card_name)
            elif current_queue and card_name in current_queue:
                current_queue.remove(card_name)
                displaced = current_hand.pop(0)
                current_queue.append(displaced)
                next_drawn = current_queue.pop(0)
                current_hand.append(next_drawn)
                current_queue.append(card_name)
        else:
            curr_opp_elixir = max(0.0, curr_opp_elixir - float(cost))

        last_t = t_ev

    curr_elixir = add_elixir(last_t, curr_t, curr_elixir)
    curr_opp_elixir = add_elixir(last_t, curr_t, curr_opp_elixir)

    # Evolution state for cards currently in hand (only equipped active slots)
    evo_status = {}
    for cname in current_hand:
        is_allowed_evo = (active_evo_names is None) or (cname in active_evo_names)
        if is_allowed_evo and (cname in EVO_CYCLES_MAP):
            req = EVO_CYCLES_MAP[cname]
            cnt = user_card_play_counts.get(cname, 0)
            evo_status[cname] = (cnt > 0 and (cnt % (req + 1) == req))
        else:
            evo_status[cname] = False

    next_card = current_queue[0] if current_queue else None
    return round(curr_elixir, 1), round(curr_opp_elixir, 1), current_hand, played_card_now, next_card, evo_status

HERO_ABILITIES = {
    "Bowler": {"hero_name": "Hero Bowler", "ability_name": "Seismic Throw", "ability_cost": 2, "description": "Hurls a colossal seismic boulder that knocks back heavy troops and stuns an area."},
    "Hero Bowler": {"hero_name": "Hero Bowler", "ability_name": "Seismic Throw", "ability_cost": 2, "description": "Hurls a colossal seismic boulder that knocks back heavy troops and stuns an area."},
    "Knight": {"hero_name": "Hero Knight", "ability_name": "Radiant Shield", "ability_cost": 1, "description": "Deploys a sacred shield that reduces incoming damage by 60% and reflects light projectiles."},
    "Hero Knight": {"hero_name": "Hero Knight", "ability_name": "Radiant Shield", "ability_cost": 1, "description": "Deploys a sacred shield that reduces incoming damage by 60% and reflects light projectiles."},
    "Giant": {"hero_name": "Hero Giant", "ability_name": "Titanic Stomp", "ability_cost": 2, "description": "Slams the ground to trigger a shockwave that destroys swarms and slows defensive buildings."},
    "Hero Giant": {"hero_name": "Hero Giant", "ability_name": "Titanic Stomp", "ability_cost": 2, "description": "Slams the ground to trigger a shockwave that destroys swarms and slows defensive buildings."},
    "Musketeer": {"hero_name": "Hero Musketeer", "ability_name": "Sniper Shot", "ability_cost": 2, "description": "Fires a long-range piercing projectile in a line that strikes the enemy tower."},
    "Hero Musketeer": {"hero_name": "Hero Musketeer", "ability_name": "Sniper Shot", "ability_cost": 2, "description": "Fires a long-range piercing projectile in a line that strikes the enemy tower."},
    "Valkyrie": {"hero_name": "Hero Valkyrie", "ability_name": "Axe Whirlwind", "ability_cost": 2, "description": "Accelerated continuous spin that pulls enemy troops inward and triples DPS."},
    "Hero Valkyrie": {"hero_name": "Hero Valkyrie", "ability_name": "Axe Whirlwind", "ability_cost": 2, "description": "Accelerated continuous spin that pulls enemy troops inward and triples DPS."},
    "Balloon": {"hero_name": "Hero Balloon", "ability_name": "Volatile Charge", "ability_cost": 2, "description": "Speed burst that drops a trail of incendiary bombs down the lane."},
    "Hero Balloon": {"hero_name": "Hero Balloon", "ability_name": "Volatile Charge", "ability_cost": 2, "description": "Speed burst that drops a trail of incendiary bombs down the lane."},
    "Mini PEKKA": {"hero_name": "Hero Mini PEKKA", "ability_name": "Pancake Overdrive", "ability_cost": 2, "description": "Berserker fury granting maximum speed and double damage against high-HP targets."},
    "Mini P.E.K.K.A.": {"hero_name": "Hero Mini PEKKA", "ability_name": "Pancake Overdrive", "ability_cost": 2, "description": "Berserker fury granting maximum speed and double damage against high-HP targets."},
    "Hero Mini PEKKA": {"hero_name": "Hero Mini PEKKA", "ability_name": "Pancake Overdrive", "ability_cost": 2, "description": "Berserker fury granting maximum speed and double damage against high-HP targets."},
    "Wizard": {"hero_name": "Hero Wizard", "ability_name": "Fiery Vortex", "ability_cost": 2, "description": "Creates an area firestorm that continuously burns ground and air troops."},
    "Hero Wizard": {"hero_name": "Hero Wizard", "ability_name": "Fiery Vortex", "ability_cost": 2, "description": "Creates an area firestorm that continuously burns ground and air troops."},
    "Magic Archer": {"hero_name": "Hero Magic Archer", "ability_name": "Transcendent Arrow", "ability_cost": 2, "description": "Fires an infinite energy arrow that pierces the entire arena all the way to the King Tower."},
    "Hero Magic Archer": {"hero_name": "Hero Magic Archer", "ability_name": "Transcendent Arrow", "ability_cost": 2, "description": "Fires an infinite energy arrow that pierces the entire arena all the way to the King Tower."},
    "Dark Prince": {"hero_name": "Hero Dark Prince", "ability_name": "Crushing Charge", "ability_cost": 2, "description": "Charge with an unbreakable shield dealing massive 360-degree stun."},
    "Hero Dark Prince": {"hero_name": "Hero Dark Prince", "ability_name": "Crushing Charge", "ability_cost": 2, "description": "Charge with an unbreakable shield dealing massive 360-degree stun."},
    "Barbarian Barrel": {"hero_name": "Hero Barbarian Barrel", "ability_name": "Barrel Blitz", "ability_cost": 1, "description": "Barrel explodes with stunning shrapnel and spawns an enraged Barbarian."},
    "Hero Barbarian Barrel": {"hero_name": "Hero Barbarian Barrel", "ability_name": "Barrel Blitz", "ability_cost": 1, "description": "Barrel explodes with stunning shrapnel and spawns an enraged Barbarian."},
    "Ice Wizard": {"hero_name": "Hero Ice Wizard", "ability_name": "Absolute Zero", "ability_cost": 2, "description": "Instantly freezes all enemy troops and buildings within a 4-tile radius."},
    "Hero Ice Wizard": {"hero_name": "Hero Ice Wizard", "ability_name": "Absolute Zero", "ability_cost": 2, "description": "Instantly freezes all enemy troops and buildings within a 4-tile radius."},
    "Tombstone": {"hero_name": "Hero Tombstone", "ability_name": "Skeleton Shrine", "ability_cost": 2, "description": "Summons a swarm of 8 armored Skeletons."},
    "Hero Tombstone": {"hero_name": "Hero Tombstone", "ability_name": "Skeleton Shrine", "ability_cost": 2, "description": "Summons a swarm of 8 armored Skeletons."},
    "Ice Golem": {"hero_name": "Hero Ice Golem", "ability_name": "Glacial Blast", "ability_cost": 1, "description": "Cryogenic detonation slowing enemies by 70% for 5 seconds."},
    "Hero Ice Golem": {"hero_name": "Hero Ice Golem", "ability_name": "Glacial Blast", "ability_cost": 1, "description": "Cryogenic detonation slowing enemies by 70% for 5 seconds."},
    "Goblins": {"hero_name": "Hero Goblins", "ability_name": "Stealth Strike", "ability_cost": 1, "description": "Goblins gain invisibility for 3 seconds to reach the tower."},
    "Hero Goblins": {"hero_name": "Hero Goblins", "ability_name": "Stealth Strike", "ability_cost": 1, "description": "Goblins gain invisibility for 3 seconds to reach the tower."},
    "Mega Minion": {"hero_name": "Hero Mega Minion", "ability_name": "Aerial Armor", "ability_cost": 1, "description": "Spell-immune steel armor with increased attack speed."},
    "Hero Mega Minion": {"hero_name": "Hero Mega Minion", "ability_name": "Aerial Armor", "ability_cost": 1, "description": "Spell-immune steel armor with increased attack speed."},
    "Berserker": {"hero_name": "Hero Berserker", "ability_name": "Ancestral Wrath", "ability_cost": 2, "description": "Increases attack speed by 50% with life steal per hit."},
    "Hero Berserker": {"hero_name": "Hero Berserker", "ability_name": "Ancestral Wrath", "ability_cost": 2, "description": "Increases attack speed by 50% with life steal per hit."}
}

def analyze_player_deck_and_evolutions(deck_raw: list, events: list, curr_t: float, is_user: bool):
    """
    Analyzes for a player (Allied or Opponent):
    1. All 8 deck cards with individual costs and average elixir cost.
    2. Active Champions or Heroes in the deck and their active abilities.
    3. Strict identification of cards with ACTIVE evolution (max 2 slots per official rules):
       - From Supercell API: only cards with evolutionLevel == 1.
       - From plain text input: only the first 2 evolvable cards in the deck.
    4. Cycle rotation state of each active-evolution card at exact second curr_t:
       - Total plays in the match up to curr_t.
       - Cycle requirement (1 or 2).
       - Progress in the current cycle.
       - '[EVO READY]' badge if (plays % (req + 1) == req), else 'Cycle {c}/{req}'.
    """
    clean_cards = []
    seen_names = set()

    if deck_raw:
        for item in deck_raw:
            if isinstance(item, dict):
                cname = item.get("name", "")
                if cname and cname not in seen_names:
                    seen_names.add(cname)
                    clean_cards.append(item)
            elif isinstance(item, str):
                cname = item.strip()
                if cname and cname not in seen_names:
                    seen_names.add(cname)
                    clean_cards.append({"name": cname})

    fallback_deck = ["Knight", "Musketeer", "Hog Rider", "The Log", "Fireball", "Cannon", "Skeletons", "Archers"]
    for fb in fallback_deck:
        if len(clean_cards) >= 8:
            break
        if fb not in seen_names:
            seen_names.add(fb)
            clean_cards.append({"name": fb})

    clean_cards = clean_cards[:8]

    # 1. Calculate elixir costs
    cards_with_cost = []
    total_cost = 0
    for c in clean_cards:
        cname = c.get("name", "")
        cost = CARD_ICONS_AND_COSTS.get(cname, ("", 3))[1]
        cards_with_cost.append((cname, cost))
        total_cost += cost
    avg_elixir = round(total_cost / max(1, len(clean_cards)), 2)

    # 2. Detect Hero(es) and Champion(s) EXCLUSIVELY in the first 3 slots (indices 0, 1, 2)
    # OFFICIAL CLASH ROYALE RULE: Only the first 3 slots (indices 0, 1, 2) can hold an Evolution, Hero, or Champion.
    # Slots 4 to 8 (indices 3 to 7) are always Standard cards.
    heroes_and_champions = []
    hero_cards_map = {}
    hero_card_names = set()

    special_slots_cards = clean_cards[:3]

    for c in special_slots_cards:
        cname = c.get("name", "")
        evo_lvl = c.get("evolutionLevel")
        rarity = str(c.get("rarity", "")).lower()
        has_hero_url = "heroMedium" in str(c.get("iconUrls", {}))
        is_hero_flag = c.get("is_hero", False)

        # 2a. Official Champion
        if rarity == "champion" or cname in CHAMPIONS_LIST:
            ab = ABILITIES_REGISTRY.get(cname, {})
            cost = CARD_ICONS_AND_COSTS.get(cname, ("", 4))[1]
            champ_info = {
                "name": cname,
                "card_name": cname,
                "card_type": "Champion",
                "cost": cost,
                "ability_name": ab.get("ability_name", "Active Ability"),
                "ability_cost": ab.get("elixir_cost", 1),
                "description": ab.get("description", "Special tactical ability"),
                "max_uses": ab.get("max_uses_per_deployment", 1)
            }
            heroes_and_champions.append(champ_info)
            hero_cards_map[cname] = champ_info
            hero_card_names.add(cname)
            continue

        # 2b. Card Hero (evolutionLevel >= 2 or heroMedium or Hero {name})
        is_hero_status = (
            (evo_lvl is not None and evo_lvl >= 2) or
            (has_hero_url and evo_lvl != 1 and (evo_lvl is not None and evo_lvl >= 2)) or
            is_hero_flag or
            cname.startswith("Hero ") or
            (cname in HERO_ABILITIES and (evo_lvl is not None and evo_lvl >= 2)) or
            (has_hero_url and "heroMedium" in str(c.get("iconUrls", {})) and evo_lvl != 1) or
            (cname in HEROES_REGISTRY and evo_lvl is None)
        )

        if is_hero_status:
            hab = HERO_ABILITIES.get(cname) or HERO_ABILITIES.get(f"Hero {cname}") or {}
            cost = CARD_ICONS_AND_COSTS.get(cname, ("", 4))[1]
            h_display_name = hab.get("hero_name", f"Hero {cname}" if not cname.startswith("Hero ") else cname)
            hero_item = {
                "name": h_display_name,
                "card_name": cname,
                "card_type": "Hero",
                "cost": cost,
                "ability_name": hab.get("ability_name", f"{h_display_name} Power"),
                "ability_cost": hab.get("ability_cost", 2),
                "description": hab.get("description", "Active heroic buff in combat."),
                "max_uses": 1
            }
            heroes_and_champions.append(hero_item)
            hero_cards_map[cname] = hero_item
            hero_card_names.add(cname)

    hero_info = heroes_and_champions[0] if heroes_and_champions else None
    hero_card_name = hero_info["card_name"] if hero_info else None

    # 3. Detect Active Evolutions EXCLUSIVELY in the first 3 slots (Max 2 slots per official rules)
    has_explicit_evo = any(c.get("evolutionLevel") == 1 for c in special_slots_cards)
    active_evo_names = set()

    if has_explicit_evo:
        for c in special_slots_cards:
            cname = c.get("name", "")
            if c.get("evolutionLevel") == 1 and cname not in hero_card_names:
                active_evo_names.add(cname)
                if len(active_evo_names) >= 2:
                    break
    else:
        for c in special_slots_cards:
            cname = c.get("name", "")
            if (cname in EVO_CYCLES_MAP or c.get("maxEvolutionLevel", 0) >= 1) and cname not in hero_card_names:
                active_evo_names.add(cname)
                if len(active_evo_names) >= 2:
                    break

    # 4. Count card plays up to curr_t for this player
    def get_t(e):
        return float(e.get("time") if "time" in e else e.get("t", 0.0))

    def check_is_user(e):
        if "is_user" in e:
            return bool(e["is_user"])
        if "player" in e:
            return e["player"] == "user"
        return True

    play_counts = {}
    for ev in events:
        if get_t(ev) <= curr_t + 1e-4:
            ev_is_user = check_is_user(ev)
            if ev_is_user == is_user:
                c = ev.get("card", "")
                if c:
                    play_counts[c] = play_counts.get(c, 0) + 1

    # 5. Generate rotation status for active evolution cards
    evo_cards_status = []
    for cname, cost in cards_with_cost:
        if cname in active_evo_names:
            req = EVO_CYCLES_MAP.get(cname, 1)
            period = req + 1
            plays = play_counts.get(cname, 0)
            cur_cycle = plays % period
            is_ready = (cur_cycle == req)
            remaining = req - cur_cycle if not is_ready else 0
            
            evo_meta = EVOLUTIONS_REGISTRY.get(cname, {}) if isinstance(EVOLUTIONS_REGISTRY, dict) else {}
            ability_name = evo_meta.get("ability_name", "Tactical Evolution")

            evo_cards_status.append({
                "card": cname,
                "cost": cost,
                "req": req,
                "plays_so_far": plays,
                "current_cycle": cur_cycle,
                "is_ready": is_ready,
                "remaining_cycles": remaining,
                "ability_name": ability_name,
                "status_label": "[EVO READY]" if is_ready else f"Cycle {cur_cycle}/{req} ({remaining} left)"
            })

    return {
        "deck": cards_with_cost,
        "avg_elixir": avg_elixir,
        "hero": hero_info,
        "hero_card_name": hero_card_name,
        "heroes_and_champions": heroes_and_champions,
        "hero_cards_map": hero_cards_map,
        "hero_card_names": hero_card_names,
        "active_evo_names": active_evo_names,
        "evolutions": evo_cards_status
    }

def render_deck_heroes_and_evos(stats: dict, is_user_side: bool, player_title: str, curr_second: float):
    """
    Renders deck composition (8 cards with individual and average elixir cost),
    active Hero/Champion with ability and cost, and real-time evolution rotation
    at exact second curr_second respecting the official 2-evolution slot limit.
    """
    st.markdown(f"#### **{player_title}**")
    st.caption(f"Average Cost: **{stats['avg_elixir']} Elixir** | 8 Official Cards")
    
    hero_cards_map = stats.get("hero_cards_map", {})
    active_evos = stats.get("active_evo_names", set())

    # 8-card grid (2 rows x 4 columns)
    c_grid = st.columns(4)
    for idx, (cname, cost) in enumerate(stats["deck"]):
        col_idx = idx % 4
        is_special_slot = (idx < 3)
        is_hero_or_champ = is_special_slot and (cname in hero_cards_map)
        evo_entry = next((e for e in stats["evolutions"] if e["card"] == cname), None) if is_special_slot else None
        
        badge_tag = "Standard"
        badge_color = "#a0aec0"
        border_color = "#2d3748"
        bg_color = "#171923"
        
        if is_hero_or_champ:
            h_entry = hero_cards_map[cname]
            h_type = h_entry.get("card_type", "Hero")
            badge_tag = f"[{h_type.upper()}]"
            if h_type.lower() == "champion":
                badge_color = "#d6bcfa"
                border_color = "#805ad5"
                bg_color = "#2b1b42"
            else:
                badge_color = "#ecc94b"
                border_color = "#d69e2e"
                bg_color = "#2c2411"
        elif is_special_slot and cname in active_evos and evo_entry:
            if evo_entry["is_ready"]:
                badge_tag = "[EVO READY]"
                badge_color = "#48bb78"
                border_color = "#38a169"
                bg_color = "#14291e"
            else:
                badge_tag = f"[EVO {evo_entry['current_cycle']}/{evo_entry['req']}]"
                badge_color = "#63b3ed"
                border_color = "#3182ce"
                bg_color = "#132338"
                
        with c_grid[col_idx]:
            st.markdown(
                f"<div style='border:1px solid {border_color}; border-radius:8px; padding:8px 4px; text-align:center; margin-bottom:8px; background-color:{bg_color}; min-height:72px; box-shadow:0 3px 8px rgba(0,0,0,0.3);'>"
                f"<div style='font-weight:700; font-size:12px; color:#ffffff; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;'>{cname}</div>"
                f"<div style='color:#00f0ff; font-size:11px; font-weight:700; margin:2px 0;'>{cost} Elixir</div>"
                f"<div style='color:{badge_color}; font-size:9.5px; font-weight:700; letter-spacing:0.02em;'>{badge_tag}</div>"
                f"</div>",
                unsafe_allow_html=True
            )
            
    # Heroes and Champions Section
    heroes_and_champs = stats.get("heroes_and_champions", [])
    if not heroes_and_champs and stats.get("hero"):
        heroes_and_champs = [stats["hero"]]

    if heroes_and_champs:
        for h in heroes_and_champs:
            st.markdown(f"**Active {h['card_type']}:** `{h['name']}` ({h['cost']} Elixir)")
            st.info(f"**Active Ability:** {h['ability_name']} | **Activation Cost:** {h['ability_cost']} Elixir\n\n**Tactical Effect:** {h['description']}")
    else:
        st.caption("No Champion or Hero in this deck (Standard Deck).")
        
    # Evolution Rotation Section at time t
    if stats.get("evolutions"):
        st.markdown(f"**Evolution Rotation at t = {curr_second:.0f}s (Official Slots: {len(stats['evolutions'])}):**")
        for evo in stats["evolutions"]:
            cname = evo["card"]
            req = evo["req"]
            plays = evo["plays_so_far"]
            cur_c = evo["current_cycle"]
            ready = evo["is_ready"]
            rem = evo["remaining_cycles"]
            ab_name = evo["ability_name"]
            
            prog_val = 1.0 if ready else (cur_c / float(req))
            if ready:
                st.success(f"**{cname}**: [EVO READY] ({plays} plays by t={curr_second:.0f}s) - Next deployment will be evolved ({ab_name})")
                st.progress(1.0)
            else:
                st.info(f"**{cname}**: Cycle {cur_c}/{req} ({plays} plays by t={curr_second:.0f}s) - {rem} play(s) needed to activate '{ab_name}'")
                st.progress(max(0.0, min(1.0, prog_val)))
    else:
        st.caption("No active evolution cards in this deck.")

def calculate_tower_hp_at_t(curr_t: float, events: list, team_crowns: int = 0, opp_crowns: int = 0, duration: float = 180.0):
    """
    Computes live HP across all 6 crown towers from damage events
    and match crown score progression.
    """
    MAX_PRINCESS = 3052
    MAX_KING = 4824

    hp_ul = float(MAX_PRINCESS)
    hp_ur = float(MAX_PRINCESS)
    hp_uk = float(MAX_KING)

    hp_ol = float(MAX_PRINCESS)
    hp_or = float(MAX_PRINCESS)
    hp_ok = float(MAX_KING)

    sim_events = [e for e in events if float(e.get("time") if "time" in e else e.get("t", 0.0)) <= curr_t + 1e-4]

    for ev in sim_events:
        t_dam = ev.get("tower_damage")
        if t_dam:
            target = t_dam.get("target")
            amount = float(t_dam.get("amount", 200))
            if target == "user_left":
                hp_ul = max(0.0, hp_ul - amount)
            elif target == "user_right":
                hp_ur = max(0.0, hp_ur - amount)
            elif target == "user_king":
                hp_uk = max(0.0, hp_uk - amount)
            elif target == "opp_left":
                hp_ol = max(0.0, hp_ol - amount)
            elif target == "opp_right":
                hp_or = max(0.0, hp_or - amount)
            elif target == "opp_king":
                hp_ok = max(0.0, hp_ok - amount)

    # Synchronize tower falls according to final crowns over time
    if team_crowns >= 1:
        prog = min(1.0, max(0.0, curr_t / min(116.0, duration)))
        hp_ol = min(hp_ol, MAX_PRINCESS * (1.0 - prog))
    if team_crowns >= 2:
        prog2 = min(1.0, max(0.0, max(0.0, curr_t - 116.0) / max(1.0, duration - 116.0)))
        hp_or = min(hp_or, MAX_PRINCESS * (1.0 - prog2))
    if team_crowns == 3 and curr_t >= duration - 3.0:
        hp_ok = 0.0

    if opp_crowns >= 1:
        prog_o = min(1.0, max(0.0, curr_t / min(132.0, duration)))
        hp_ul = min(hp_ul, MAX_PRINCESS * (1.0 - prog_o))
    if opp_crowns >= 2:
        prog_o2 = min(1.0, max(0.0, max(0.0, curr_t - 132.0) / max(1.0, duration - 132.0)))
        hp_ur = min(hp_ur, MAX_PRINCESS * (1.0 - prog_o2))
    if opp_crowns == 3 and curr_t >= duration - 3.0:
        hp_uk = 0.0

    return {
        "user_left": int(round(hp_ul)),
        "user_right": int(round(hp_ur)),
        "user_king": int(round(hp_uk)),
        "opp_left": int(round(hp_ol)),
        "opp_right": int(round(hp_or)),
        "opp_king": int(round(hp_ok)),
    }

def render_elixir_advantage_chart(events, deck, duration: float, current_second: float, blunders: list = None, brilliant_moves: list = None, eval_timeline: list = None):
    """
    Renders the continuous Match Tactical Advantage chart (0s to 180s+, Chess.com / CAPS2 style)
    across the full match, with evaluation curve (Delta V_t), shaded areas,
    current-second marker, red dots for Blunders (??), and cyan stars for Brilliant Moves (!!).
    """
    times = []
    diffs = []
    dur_int = max(30, int(duration))
    step = 1 if dur_int <= 200 else 2

    # Build eval_timeline map if available
    eval_map = {}
    if eval_timeline:
        for item in eval_timeline:
            eval_map[round(float(item.get("time", 0.0)), 1)] = float(item.get("delta_v", 0.0))

    for t_sec in range(0, dur_int + 1, step):
        t_f = float(t_sec)
        times.append(t_f)
        if t_f in eval_map:
            diffs.append(eval_map[t_f])
        else:
            res_state = calculate_player_state_at_t(t_f, events, deck)
            u_el, o_el = res_state[0], res_state[1]
            diffs.append(round(u_el - o_el, 2))

    fig, ax = plt.subplots(figsize=(10, 2.7), dpi=100)
    fig.patch.set_facecolor('#0f172a')
    ax.set_facecolor('#1e293b')

    # Zero baseline
    ax.axhline(0, color='#64748b', linestyle='--', linewidth=1.0, alpha=0.8)

    import numpy as np
    t_arr = np.array(times)
    d_arr = np.array(diffs)

    # Positive area (Allied Advantage) in cyan
    ax.fill_between(t_arr, d_arr, 0, where=(d_arr >= 0), color='#06b6d4', alpha=0.35, interpolate=True)
    # Negative area (Opponent Advantage) in red
    ax.fill_between(t_arr, d_arr, 0, where=(d_arr < 0), color='#ef4444', alpha=0.35, interpolate=True)

    # Continuous tactical advantage line
    ax.plot(t_arr, d_arr, color='#38bdf8', linewidth=2.0, label='Tactical Advantage Delta V')

    # Phase markers
    if duration >= 120:
        ax.axvline(120, color='#f59e0b', linestyle=':', linewidth=1.2, alpha=0.8)
        ax.text(121, 4.3, 'Double Elixir', color='#fbbf24', fontsize=7.5, weight='bold')
    if duration >= 180:
        ax.axvline(180, color='#dc2626', linestyle=':', linewidth=1.2, alpha=0.8)
        ax.text(181, 4.3, 'Sudden Death', color='#f87171', fontsize=7.5, weight='bold')

    # Selected current-second marker
    res_now = calculate_player_state_at_t(current_second, events, deck)
    curr_diff = eval_map.get(round(current_second, 1), round(res_now[0] - res_now[1], 1))
    ax.axvline(current_second, color='#ffffff', linestyle='-', linewidth=2.0, alpha=0.9)
    ax.scatter([current_second], [curr_diff], color='#ffffff', s=55, zorder=6, edgecolors='#0f172a', linewidth=1.5)
    ax.text(current_second, curr_diff + (0.8 if curr_diff >= 0 else -1.2),
            f"t = {current_second:.0f}s ({curr_diff:+.1f})",
            color='#ffffff', fontsize=7.5, ha='center', weight='bold',
            bbox=dict(boxstyle='round,pad=0.2', fc='#0f172a', ec='#38bdf8', lw=1.2, alpha=0.95))

    # Blunder markers (Chess.com style red points ??)
    for b in (blunders or []):
        t_b = float(b.get('time', 0.0))
        if 0 <= t_b <= duration:
            val_at_b = eval_map.get(round(t_b, 1), -2.5)
            ax.scatter([t_b], [val_at_b], color='#ef4444', marker='o', s=80, zorder=8, edgecolors='#ffffff', linewidth=1.5)
            ax.annotate(f"?? {t_b:.0f}s", (t_b, val_at_b), textcoords='offset points', xytext=(0, -14),
                        ha='center', color='#fca5a5', fontsize=7.0, weight='bold',
                        bbox=dict(boxstyle='round,pad=0.15', fc='#450a0a', ec='#ef4444', lw=0.8, alpha=0.9))

    # Brilliant move markers (Chess.com style cyan stars !!)
    for br in (brilliant_moves or []):
        t_br = float(br.get('time', 0.0))
        if 0 <= t_br <= duration:
            val_at_br = eval_map.get(round(t_br, 1), 2.5)
            ax.scatter([t_br], [val_at_br], color='#06b6d4', marker='*', s=140, zorder=8, edgecolors='#ffffff', linewidth=1.2)
            ax.annotate(f"!! {t_br:.0f}s", (t_br, val_at_br), textcoords='offset points', xytext=(0, 10),
                        ha='center', color='#67e8f9', fontsize=7.0, weight='bold',
                        bbox=dict(boxstyle='round,pad=0.15', fc='#083344', ec='#06b6d4', lw=0.8, alpha=0.9))

    ax.set_xlim(0, duration)
    ax.set_ylim(-6.0, 6.0)
    ax.set_ylabel('Tactical Advantage Delta V', color='#94a3b8', fontsize=8)
    ax.set_xlabel('Match Time (seconds)', color='#94a3b8', fontsize=8)
    ax.tick_params(colors='#64748b', labelsize=7)
    ax.grid(color='#334155', linestyle=':', linewidth=0.5, alpha=0.5)
    ax.set_title('Continuous Match Tactical Advantage Chart (Chess.com / CAPS2 Style)', color='#f8fafc', fontsize=9.5, weight='bold')
    plt.tight_layout()
    return fig

def render_win_probability_chart(wpa_timeline: list, duration: float, current_second: float):
    """
    Renders the continuous CRL-broadcast-grade Win Probability (WPA) curve from 0% to 100%.
    """
    import numpy as np
    times = [float(p.get("time", 0.0)) for p in wpa_timeline]
    probs = [float(p.get("win_probability_pct", 50.0)) for p in wpa_timeline]

    fig, ax = plt.subplots(figsize=(10, 2.7), dpi=100)
    fig.patch.set_facecolor('#0f172a')
    ax.set_facecolor('#1e293b')

    # 50% baseline
    ax.axhline(50.0, color='#64748b', linestyle='--', linewidth=1.0, alpha=0.8)

    t_arr = np.array(times)
    p_arr = np.array(probs)

    # Upper area (>50% Allied Probability) in cyan
    ax.fill_between(t_arr, p_arr, 50.0, where=(p_arr >= 50.0), color='#06b6d4', alpha=0.35, interpolate=True)
    # Lower area (<50% Opponent Probability) in red
    ax.fill_between(t_arr, p_arr, 50.0, where=(p_arr < 50.0), color='#ef4444', alpha=0.35, interpolate=True)

    # Continuous WPA curve
    ax.plot(t_arr, p_arr, color='#38bdf8', linewidth=2.0, label='Allied Win Probability (%)')

    # Phase markers
    if duration >= 120:
        ax.axvline(120, color='#f59e0b', linestyle=':', linewidth=1.2, alpha=0.8)
        ax.text(121, 91.0, 'Double Elixir', color='#fbbf24', fontsize=7.5, weight='bold')
    if duration >= 180:
        ax.axvline(180, color='#dc2626', linestyle=':', linewidth=1.2, alpha=0.8)
        ax.text(181, 91.0, 'Sudden Death', color='#f87171', fontsize=7.5, weight='bold')

    # Marker at selected current second
    curr_point = next((p for p in wpa_timeline if abs(float(p.get("time", 0.0)) - current_second) <= 0.6), None)
    curr_p_val = float(curr_point.get("win_probability_pct", 50.0)) if curr_point else 50.0
    ax.axvline(current_second, color='#ffffff', linestyle='-', linewidth=2.0, alpha=0.9)
    ax.scatter([current_second], [curr_p_val], color='#ffffff', s=55, zorder=6, edgecolors='#0f172a', linewidth=1.5)
    ax.text(current_second, min(92.0, max(8.0, curr_p_val + (8.0 if curr_p_val < 80 else -10.0))),
            f"t = {current_second:.0f}s ({curr_p_val:.1f}%)",
            color='#ffffff', fontsize=7.5, ha='center', weight='bold',
            bbox=dict(boxstyle='round,pad=0.2', fc='#0f172a', ec='#38bdf8', lw=1.2, alpha=0.95))

    # Game-Changer points (|delta_wpa| >= 0.12)
    for p in wpa_timeline:
        if p.get("is_game_changer"):
            t_gc = float(p.get("time", 0.0))
            p_gc = float(p.get("win_probability_pct", 50.0))
            d_pct = float(p.get("delta_wpa_pct", 0.0))
            c_gc = '#06b6d4' if d_pct > 0 else '#ef4444'
            ax.scatter([t_gc], [p_gc], color=c_gc, marker='D', s=65, zorder=7, edgecolors='#ffffff', linewidth=1.2)

    ax.set_xlim(0, duration)
    ax.set_ylim(0.0, 100.0)
    ax.set_ylabel('Win Prob (%)', color='#94a3b8', fontsize=8)
    ax.set_xlabel('Match Time (seconds)', color='#94a3b8', fontsize=8)
    ax.tick_params(colors='#64748b', labelsize=7)
    ax.grid(color='#334155', linestyle=':', linewidth=0.5, alpha=0.5)
    ax.set_title('Continuous Win Probability Model (WPA - CRL Broadcast Engine)', color='#f8fafc', fontsize=9.5, weight='bold')
    plt.tight_layout()
    return fig

def render_skill_radar_chart(radar_data: dict):
    """
    Renders the 5-dimensional Skill Radar chart (Spider Chart) comparing
    player performance against their arena/trophy benchmark.
    """
    player_scores = radar_data.get("player_scores", {})
    benchmark_scores = radar_data.get("benchmark_scores", {})
    categories = [
        "Elixir Management",
        "Cycle Mastery",
        "Spatial Precision",
        "Spell Value",
        "Clutch & Pressure"
    ]
    keys = ["elixir_management", "cycle_mastery", "spatial_precision", "spell_value", "clutch_pressure"]

    p_vals = [float(player_scores.get(k, 50.0)) for k in keys]
    b_vals = [float(benchmark_scores.get(k, 50.0)) for k in keys]

    # Close polygon
    p_vals += p_vals[:1]
    b_vals += b_vals[:1]

    N = len(categories)
    angles = [n / float(N) * 2 * math.pi for n in range(N)]
    angles += angles[:1]

    fig, ax = plt.subplots(figsize=(4.8, 4.4), subplot_kw=dict(polar=True), dpi=100)
    fig.patch.set_facecolor('#0f172a')
    ax.set_facecolor('#1e293b')

    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(categories, color='#cbd5e1', size=8, weight='bold')

    ax.set_ylim(0, 100)
    ax.set_yticks([20, 40, 60, 80, 100])
    ax.set_yticklabels(["20", "40", "60", "80", "100"], color='#64748b', size=6.5)
    ax.grid(color='#334155', linestyle=':', linewidth=0.8)
    ax.spines['polar'].set_color('#475569')

    # Benchmark Polygon
    ax.plot(angles, b_vals, color='#94a3b8', linewidth=1.5, linestyle='--', label=f"Benchmark ({radar_data.get('benchmark_label', 'Ladder')})")
    ax.fill(angles, b_vals, color='#94a3b8', alpha=0.12)

    # Player Polygon
    ax.plot(angles, p_vals, color='#00d2ff', linewidth=2.2, label='Your Performance')
    ax.fill(angles, p_vals, color='#00d2ff', alpha=0.28)
    ax.scatter(angles[:-1], p_vals[:-1], color='#00d2ff', s=35, zorder=5, edgecolors='#ffffff', linewidth=1.0)

    ax.legend(loc='upper right', bbox_to_anchor=(1.30, 1.15), facecolor='#0f172a', edgecolor='#334155', labelcolor='#cbd5e1', fontsize=7.0)
    plt.tight_layout()
    return fig

def render_deck_archetype_2d_map(user_deck: list, opp_deck: list = None):
    """
    Renders the 2D metagame map (Card2Vec PCA projection) showing the positions
    of the player's deck, opponent's deck, and competitive archetype centroids.
    """
    fig, ax = plt.subplots(figsize=(5.4, 4.4), dpi=100)
    fig.patch.set_facecolor('#0f172a')
    ax.set_facecolor('#1e293b')

    # Archetype coordinates
    arch_coords = {
        "Fast Cycle": (-0.75, 0.20, '#38bdf8'),
        "Log Bait": (-0.60, -0.65, '#4ade80'),
        "Beatdown": (0.80, 0.40, '#f87171'),
        "Bridge Spam": (0.25, -0.75, '#fb923c'),
        "Control": (0.10, 0.70, '#a855f7'),
        "Siege": (-0.25, 0.85, '#e879f9'),
        "Split-Lane": (0.45, -0.20, '#fbbf24'),
        "Graveyard": (0.30, 0.50, '#94a3b8')
    }

    # Axes and quadrants
    ax.axhline(0, color='#334155', linestyle='--', linewidth=0.8)
    ax.axvline(0, color='#334155', linestyle='--', linewidth=0.8)

    # Quadrant labels
    ax.text(-0.95, 0.90, "Cycle / Siege", color='#64748b', fontsize=7.0, weight='bold')
    ax.text(0.55, 0.90, "Beatdown / Control", color='#64748b', fontsize=7.0, weight='bold')
    ax.text(-0.95, -0.92, "Cycle / Bait", color='#64748b', fontsize=7.0, weight='bold')
    ax.text(0.48, -0.92, "Bridge Spam / Pressure", color='#64748b', fontsize=7.0, weight='bold')

    # Reference centroids
    for name, (ax_x, ax_y, color) in arch_coords.items():
        ax.scatter([ax_x], [ax_y], color=color, s=45, alpha=0.6, zorder=2)
        ax.text(ax_x, ax_y + 0.08, name, color=color, fontsize=6.8, ha='center', weight='bold')

    # User deck point
    u_x, u_y = Card2VecEngine.project_deck_2d(user_deck)
    ax.scatter([u_x], [u_y], color='#00d2ff', s=130, zorder=5, edgecolors='#ffffff', linewidth=1.8, marker='*')
    ax.annotate("Your Deck", (u_x, u_y), textcoords='offset points', xytext=(0, 10),
                ha='center', color='#ffffff', fontsize=8.0, weight='bold',
                bbox=dict(boxstyle='round,pad=0.2', fc='#0284c7', ec='#38bdf8', lw=1.0, alpha=0.95))

    # Opponent deck point
    if opp_deck:
        o_x, o_y = Card2VecEngine.project_deck_2d(opp_deck)
        ax.scatter([o_x], [o_y], color='#ef4444', s=100, zorder=4, edgecolors='#ffffff', linewidth=1.5, marker='o')
        ax.annotate("Opponent", (o_x, o_y), textcoords='offset points', xytext=(0, -12),
                    ha='center', color='#ffffff', fontsize=7.5, weight='bold',
                    bbox=dict(boxstyle='round,pad=0.2', fc='#7f1d1d', ec='#ef4444', lw=1.0, alpha=0.95))

    ax.set_xlim(-1.1, 1.1)
    ax.set_ylim(-1.1, 1.1)
    ax.set_xlabel('X Axis: Game Pace (Fast <---> Heavy)', color='#94a3b8', fontsize=7.5)
    ax.set_ylabel('Y Axis: Tactical Style (Swarm/Spam <---> Control/Building)', color='#94a3b8', fontsize=7.5)
    ax.tick_params(colors='#64748b', labelsize=6.5)
    ax.grid(color='#334155', linestyle=':', linewidth=0.5, alpha=0.5)
    ax.set_title('2D Metagame Map (Card2Vec PCA Projection)', color='#f8fafc', fontsize=9.0, weight='bold')
    plt.tight_layout()
    return fig


def render_arena_timeline(curr_time: float, events: list, show_optimal: bool = True, blunders: list = None, tower_hps: dict = None):
    """Renders the step-by-step Clash Royale arena at exact second curr_time with dynamic tower HP bars."""
    fig, ax = plt.subplots(figsize=(5.5, 7.8), dpi=100)
    fig.patch.set_facecolor('#0f172a')
    ax.set_facecolor('#1e293b')

    ax.set_xlim(0, 18)
    ax.set_ylim(0, 32)

    ax.grid(color='#334155', linestyle=':', linewidth=0.5, alpha=0.5)
    ax.set_xticks(range(0, 19, 3))
    ax.set_yticks(range(0, 33, 4))
    ax.tick_params(colors='#64748b', labelsize=7)
    ax.axvline(x=9.0, color='#475569', linestyle='--', linewidth=1.0, alpha=0.6)

    # 1. River and Bridges
    river = patches.Rectangle((0, 15.0), 18, 2.0, color='#0284c7', alpha=0.35, zorder=1)
    ax.add_patch(river)
    ax.text(9.0, 16.0, "-- R I V E R --", color='#38bdf8', fontsize=8, ha='center', va='center', weight='bold', alpha=0.7)

    bridge_l = patches.Rectangle((2.5, 15.0), 2.0, 2.0, color='#78350f', alpha=0.9, zorder=2)
    bridge_r = patches.Rectangle((13.5, 15.0), 2.0, 2.0, color='#78350f', alpha=0.9, zorder=2)
    ax.add_patch(bridge_l)
    ax.add_patch(bridge_r)

    # 2 & 3. Towers with Dynamic HP Bars
    if not tower_hps:
        tower_hps = calculate_tower_hp_at_t(curr_time, events)

    def draw_tower(x, y, w, h, base_color, name_str, hp, max_hp, is_top=False):
        pct = max(0.0, min(1.0, hp / max_hp))
        is_dead = (hp <= 0)
        box_col = '#334155' if is_dead else base_color
        box_alpha = 0.35 if is_dead else 0.88
        ax.add_patch(patches.Rectangle((x, y), w, h, color=box_col, alpha=box_alpha, zorder=2))

        lbl_text = f"{name_str}\n(DOWN)" if is_dead else f"{name_str}\n{hp} HP"
        txt_col = '#94a3b8' if is_dead else 'white'
        ax.text(x + w/2.0, y + h/2.0, lbl_text, color=txt_col, fontsize=6.8, ha='center', va='center', weight='bold', zorder=3)

        bar_y = y - 0.65 if is_top else y + h + 0.25
        bar_w = w
        bar_h = 0.35
        ax.add_patch(patches.Rectangle((x, bar_y), bar_w, bar_h, color='#0f172a', alpha=0.9, zorder=3))
        if not is_dead:
            bar_color = '#10b981' if pct > 0.50 else ('#f59e0b' if pct > 0.20 else '#ef4444')
            ax.add_patch(patches.Rectangle((x, bar_y), bar_w * pct, bar_h, color=bar_color, alpha=0.95, zorder=4))

    # Allied (Bottom, blue)
    draw_tower(2.5, 5.5, 2.5, 2.5, '#0284c7', 'Left Tower', tower_hps.get('user_left', 3052), 3052, is_top=False)
    draw_tower(13.0, 5.5, 2.5, 2.5, '#0284c7', 'Right Tower', tower_hps.get('user_right', 3052), 3052, is_top=False)
    draw_tower(7.5, 1.5, 3.0, 3.0, '#1d4ed8', 'Allied King', tower_hps.get('user_king', 4824), 4824, is_top=False)

    # Opponent (Top, red)
    draw_tower(2.5, 24.0, 2.5, 2.5, '#dc2626', 'Left Tower', tower_hps.get('opp_left', 3052), 3052, is_top=True)
    draw_tower(13.0, 24.0, 2.5, 2.5, '#dc2626', 'Right Tower', tower_hps.get('opp_right', 3052), 3052, is_top=True)
    draw_tower(7.5, 27.5, 3.0, 3.0, '#991b1b', 'Enemy King', tower_hps.get('opp_king', 4824), 4824, is_top=True)

    # 4. Plays in time window
    def _ev_time(e):
        return float(e.get('time') if 'time' in e else e.get('t', 0.0))
    def _ev_is_user(e):
        return e.get('is_user', e.get('player') == 'user')

    active_events = [ev for ev in events if max(0.0, curr_time - 7.0) <= _ev_time(ev) <= curr_time + 1.0]

    # Map blunders recorded in report
    blunder_lookup = {}
    for b in (blunders or []):
        t_b = round(float(b.get('time', 0.0)), 0)
        blunder_lookup[t_b] = b

    if not active_events:
        ax.text(9.0, 11.0, f"No active deployments at t = {curr_time:.0f}s\n(Accumulating elixir / Awaiting next play)",
                color='#94a3b8', fontsize=8.5, ha='center', va='center', style='italic')
    else:
        for ev in active_events:
            t_ev = _ev_time(ev)
            card = ev.get('card', 'Card')
            tile = ev.get('tile', (9.0, 14.0))
            is_user = _ev_is_user(ev)
            target_att = ev.get('target_attacker')
            is_recent = abs(curr_time - t_ev) <= 2.5

            b_info = blunder_lookup.get(round(t_ev, 0)) if is_user else None
            is_blunder = is_user and (b_info is not None or ('Cannon' in card and ev.get('enemy_lane_x')) or ('Wizard' in card and target_att == 'Goblin Barrel'))

            if target_att and is_recent:
                opp_x = ev.get('enemy_lane_x', 3.5 if tile[0] < 9 else 14.5)
                opp_y = 19.5
                ax.scatter(opp_x, opp_y, color='#ef4444', s=320, zorder=6, edgecolors='white', linewidth=2)
                ax.annotate(f"Opponent Threat:\n{target_att}", (opp_x, opp_y), textcoords="offset points", xytext=(0, 14),
                            ha='center', color='#fecaca', fontsize=8, weight='bold',
                            bbox=dict(boxstyle="round,pad=0.25", fc="#7f1d1d", ec="#ef4444", alpha=0.95))
                ax.annotate('', xy=(opp_x, 9.0), xytext=(opp_x, opp_y - 1.5),
                            arrowprops=dict(arrowstyle="->", color="#ef4444", lw=2, ls='--'))

            if is_blunder:
                b_desc = b_info.get("type", "BLUNDER") if b_info else "PLACEMENT_BLUNDER"
                ax.scatter(tile[0], tile[1], color='#ef4444', s=330, zorder=6, edgecolors='white', linewidth=2)
                ax.annotate(f"[YOUR PLAY ({t_ev:.0f}s)]:\n{card} ({b_desc})", (tile[0], tile[1]), textcoords="offset points",
                            xytext=(0, -28), ha='center', color='#fca5a5', fontsize=8, weight='bold',
                            bbox=dict(boxstyle="round,pad=0.3", fc="#1e293b", ec="#ef4444", lw=1.5, alpha=0.95))

                pull_bad = patches.Circle((tile[0], tile[1]), 5.5, edgecolor='#ef4444', facecolor='none',
                                          linestyle=':', linewidth=1.5, alpha=0.7, zorder=4)
                ax.add_patch(pull_bad)

                if show_optimal:
                    opt_tile = (7.0, 13.0) if tile[0] < 9 else (11.0, 13.0)
                    ax.scatter(opt_tile[0], opt_tile[1], color='#10b981', s=300, zorder=6, edgecolors='white', linewidth=2)
                    ax.annotate(f"[OPTIMAL POSITION]:\n{card} (4-3 Kite)", (opt_tile[0], opt_tile[1]), textcoords="offset points",
                                xytext=(0, 16), ha='center', color='#6ee7b7', fontsize=8, weight='bold',
                                bbox=dict(boxstyle="round,pad=0.3", fc="#064e3b", ec="#10b981", lw=1.5, alpha=0.95))
                    pull_good = patches.Circle(opt_tile, 5.5, edgecolor='#10b981', facecolor='#10b981',
                                               linestyle='--', linewidth=1.5, alpha=0.15, zorder=3)
                    ax.add_patch(pull_good)
            else:
                p_color = '#38bdf8' if is_user else '#f87171'
                fc_color = '#0f172a' if is_user else '#450a0a'
                border_color = '#0284c7' if is_user else '#ef4444'
                dot_size = 280 if is_recent else 180
                alpha_val = 1.0 if is_recent else 0.65

                ax.scatter(tile[0], tile[1], color=p_color, s=dot_size, zorder=6, edgecolors='white', linewidth=1.8, alpha=alpha_val)
                ax.annotate(f"{'[Allied] ' if is_user else '[Opponent] '}{card}\n({t_ev:.0f}s)", (tile[0], tile[1]), textcoords="offset points",
                            xytext=(0, 14 if tile[1] < 20 else -20), ha='center', color='white', fontsize=7.5, weight='bold',
                            alpha=alpha_val,
                            bbox=dict(boxstyle="round,pad=0.25", fc=fc_color, ec=border_color, alpha=0.9))

    phase_label = "1x (Normal)" if curr_time < 120 else ("2x (Double Elixir)" if curr_time < 180 else "3x (Sudden Death)")
    ax.set_title(f"Tactical Arena -- t = {curr_time:.0f}s | Phase: {phase_label}", color='#f8fafc', fontsize=11, weight='bold', pad=12)
    plt.tight_layout()
    return fig

# ==============================================================================
# SIDEBAR: PLAYER TRACKER & BATTLE SELECTOR
# ==============================================================================
with st.sidebar:
    st.markdown(
        """
        <div style="background: linear-gradient(135deg, rgba(2, 132, 199, 0.25) 0%, rgba(15, 23, 42, 0.85) 100%); border: 1px solid rgba(6, 182, 212, 0.35); border-radius: 10px; padding: 14px 16px; margin-bottom: 12px; box-shadow: 0 4px 14px rgba(0,0,0,0.3);">
            <div style="font-size: 1.15rem; font-weight: 800; color: #ffffff; letter-spacing: -0.01em;">CLASH ANALYTICS SUITE</div>
            <div style="font-family: 'JetBrains Mono', monospace; font-size: 0.72rem; color: #38bdf8; font-weight: 600; margin-top: 3px;">TACTICAL ENGINE v2.0 | META 2026</div>
        </div>
        """,
        unsafe_allow_html=True
    )
    
    st.subheader("Player Tracker")

    # Silently resolve token from secrets, env, clash_api_key.txt, or constant
    active_token = resolve_api_key(OFFICIAL_SUPERCELL_TOKEN)
    if active_token:
        st.markdown(
            """
            <div style="background: rgba(16, 185, 129, 0.12); border: 1px solid rgba(16, 185, 129, 0.35); border-radius: 8px; padding: 7px 12px; margin-bottom: 12px; display: flex; align-items: center; gap: 8px;">
                <span style="display: inline-block; width: 8px; height: 8px; border-radius: 50%; background-color: #10b981; box-shadow: 0 0 8px #10b981;"></span>
                <span style="font-family: 'JetBrains Mono', monospace; font-size: 0.72rem; color: #6ee7b7; font-weight: 600;">SUPERCELL API CONNECTED</span>
            </div>
            """,
            unsafe_allow_html=True
        )
    else:
        st.markdown(
            """
            <div style="background: rgba(245, 158, 11, 0.12); border: 1px solid rgba(245, 158, 11, 0.35); border-radius: 8px; padding: 7px 12px; margin-bottom: 12px; display: flex; align-items: center; gap: 8px;">
                <span style="display: inline-block; width: 8px; height: 8px; border-radius: 50%; background-color: #f59e0b;"></span>
                <span style="font-family: 'JetBrains Mono', monospace; font-size: 0.72rem; color: #fcd34d; font-weight: 600;">DETERMINISTIC HISTORICAL MODE</span>
            </div>
            """,
            unsafe_allow_html=True
        )

    st.markdown("Featured Profiles (Quick Access):")
    preset_col1, preset_col2 = st.columns(2)
    with preset_col1:
        if st.button("QLS CHUY", use_container_width=True):
            st.session_state["target_tag"] = "#2CQUR982"
            st.session_state["target_name"] = "QLS CHUY"
            st.session_state["search_input_widget"] = ""
            st.session_state["loaded_battle"] = None
            st.session_state["selected_battle_idx"] = 0
            st.session_state["timeline_sec"] = None
            st.rerun()
        if st.button("Ryley", use_container_width=True):
            st.session_state["target_tag"] = "#Y098V"
            st.session_state["target_name"] = "Ryley"
            st.session_state["search_input_widget"] = ""
            st.session_state["loaded_battle"] = None
            st.session_state["selected_battle_idx"] = 0
            st.session_state["timeline_sec"] = None
            st.rerun()
        if st.button("Pedro", use_container_width=True):
            st.session_state["target_tag"] = "#8V920P"
            st.session_state["target_name"] = "Pedro"
            st.session_state["search_input_widget"] = ""
            st.session_state["loaded_battle"] = None
            st.session_state["selected_battle_idx"] = 0
            st.session_state["timeline_sec"] = None
            st.rerun()
    with preset_col2:
        if st.button("Mohamed Light", use_container_width=True):
            st.session_state["target_tag"] = "#2PP"
            st.session_state["target_name"] = "Mohamed Light"
            st.session_state["search_input_widget"] = ""
            st.session_state["loaded_battle"] = None
            st.session_state["selected_battle_idx"] = 0
            st.session_state["timeline_sec"] = None
            st.rerun()
        if st.button("Ian77", use_container_width=True):
            st.session_state["target_tag"] = "#8L9L9GL"
            st.session_state["target_name"] = "Ian77"
            st.session_state["search_input_widget"] = ""
            st.session_state["loaded_battle"] = None
            st.session_state["selected_battle_idx"] = 0
            st.session_state["timeline_sec"] = None
            st.rerun()
        if st.button("LucasX", use_container_width=True):
            st.session_state["target_tag"] = "#29URGYV8"
            st.session_state["target_name"] = "LucasXGamer"
            st.session_state["search_input_widget"] = ""
            st.session_state["loaded_battle"] = None
            st.session_state["selected_battle_idx"] = 0
            st.session_state["timeline_sec"] = None
            st.rerun()

    # Unified Name or Tag search
    st.markdown("---")
    st.markdown("**Search Player by Name or Tag (#):**")
    
    col_input, col_clear = st.columns([3, 1])
    with col_input:
        search_query = st.text_input(
            "Search by Name or Tag:",
            placeholder="e.g. Pedro, Mohamed, #2PP...",
            help="Enter any player name or Player Tag (with or without #).",
            key="search_input_widget",
            label_visibility="collapsed"
        )
    with col_clear:
        if st.button("X", help="Clear search filter", use_container_width=True):
            st.session_state["search_input_widget"] = ""
            st.rerun()

    # Unified Name or Tag search
    st.markdown("---")
    st.markdown("**Search Player by Name or Tag (#):**")
    
    col_input, col_clear = st.columns([3, 1])
    with col_input:
        search_query = st.text_input(
            "Search by Name or Tag:",
            placeholder="e.g. Pedro, Mohamed, #2PP...",
            help="Enter any player name or Player Tag (with or without #).",
            key="search_input_widget",
            label_visibility="collapsed"
        )
    with col_clear:
        if st.button("X", help="Clear search filter", use_container_width=True):
            st.session_state["search_input_widget"] = ""
            st.rerun()

    # Search tracker (matches by name and tag)
    tracker = ClashPlayerTracker()
    matching_players = tracker.search_players(search_query, api_key=active_token)

    # Display matched players
    if search_query.strip() and search_query.strip() != "#":
        st.markdown(f"**Matches found ({len(matching_players)}):**")
    else:
        st.markdown(f"**Registered Players ({len(matching_players)}):**")

    player_options = []
    current_selected_tag = st.session_state.get("target_tag", "#2CQUR982")
    default_option_idx = 0

    for idx, p in enumerate(matching_players):
        clan_name = p.get("clan", {}).get("name", "")
        clan_str = f" • Clan: {clan_name}" if clan_name else ""
        label = f"{p['name']} ({p['tag']}) — {p.get('trophies', 0)} Trophies{clan_str}"
        player_options.append((p['tag'], p['name'], label))
        if p['tag'] == current_selected_tag:
            default_option_idx = idx

    if not player_options:
        player_options = [("#2CQUR982", "QLS CHUY", "QLS CHUY (#2CQUR982) — 14000 Trophies • Clan: Hunter X Hunter")]
        default_option_idx = 0

    chosen_player = st.selectbox(
        "Select player to load:",
        player_options,
        index=min(default_option_idx, len(player_options) - 1),
        format_func=lambda x: x[2],
        key="player_match_dropdown_selector"
    )

    if chosen_player:
        chosen_tag, chosen_name, _ = chosen_player
        if st.session_state.get("target_tag") != chosen_tag:
            st.session_state["target_tag"] = chosen_tag
            st.session_state["target_name"] = chosen_name
            st.session_state["loaded_battle"] = None
            st.session_state["selected_battle_idx"] = 0
            st.session_state["timeline_sec"] = None
            st.rerun()

    final_search_tag = st.session_state.get("target_tag", "#2CQUR982")
    final_search_name = st.session_state.get("target_name", None)

    # Fetch profile and battles for selected player
    with st.spinner(f"Fetching profile for {final_search_name or final_search_tag}..."):
        player_profile, api_status = tracker.get_player_profile(
            final_search_tag,
            player_name=final_search_name,
            api_key=active_token
        )
        recent_battles = tracker.get_player_battles(
            final_search_tag,
            player_name=player_profile["name"],
            api_key=active_token
        )
        if "custom_real_battles" in st.session_state and st.session_state["custom_real_battles"]:
            recent_battles = st.session_state["custom_real_battles"] + recent_battles

    # Sync name in session_state
    st.session_state["target_name"] = player_profile["name"]

    # Profile card
    st.markdown(f"### **{player_profile['name']}** `{player_profile['tag']}`")
    st.caption(f"**{player_profile['trophies']}** Trophies | {player_profile['league']}")
    st.caption(f"Clan: **{player_profile['clan']['name']}** ({player_profile['clan']['role']})")
    st.caption(f"Win Rate: **{player_profile['winRate']}%** ({player_profile['wins']}W - {player_profile['losses']}L)")
    st.caption(f"Tower Troop: **{player_profile['towerTroop']}**")

    with st.expander("Player Active Deck", expanded=False):
        deck_cols = st.columns(4)
        for idx, cname in enumerate(player_profile['currentDeck']):
            _, cost = CARD_ICONS_AND_COSTS.get(cname, ("", 3))
            with deck_cols[idx % 4]:
                st.caption(f"**{cname}** ({cost} Elixir)")

    # Custom Player Stats Editor
    with st.expander("Edit My Real Stats", expanded=False):
        st.caption("Configure your exact Clash Royale stats:")
        edit_col1, edit_col2 = st.columns(2)
        with edit_col1:
            curr_trophies = int(player_profile.get("trophies", 14000))
            custom_trophies = st.number_input("Trophies:", min_value=0, max_value=max(50000, curr_trophies + 10000), value=curr_trophies, step=50, key="edit_trophies")
            curr_wins = int(player_profile.get("wins", 20843))
            custom_wins = st.number_input("Wins:", min_value=0, max_value=max(200000, curr_wins + 20000), value=curr_wins, step=10, key="edit_wins")
        with edit_col2:
            custom_clan = st.text_input("Clan:", value=player_profile.get("clan", {}).get("name", "Hunter X Hunter"), key="edit_clan")
            curr_losses = int(player_profile.get("losses", 13683))
            custom_losses = st.number_input("Losses:", min_value=0, max_value=max(200000, curr_losses + 20000), value=curr_losses, step=10, key="edit_losses")

        tower_choices = ["Princess Tower", "Cannoneer", "Dagger Duchess", "Royal Chef"]
        curr_tower = player_profile.get("towerTroop", "Princess Tower")
        custom_tower = st.selectbox(
            "Active Tower Troop:",
            tower_choices,
            index=tower_choices.index(curr_tower) if curr_tower in tower_choices else 0,
            key="edit_tower"
        )
        # Deck card selector
        st.caption("Select the 8 cards of your Real Deck:")
        all_available_cards = sorted(list(CARD_ICONS_AND_COSTS.keys()))
        curr_deck = player_profile.get("currentDeck", ["Knight", "Musketeer", "Hog Rider", "The Log", "Tesla", "Firecracker", "Earthquake", "Mini P.E.K.K.A."])
        custom_deck_selected = st.multiselect(
            "Deck Cards (exactly 8):",
            options=all_available_cards,
            default=[c for c in curr_deck if c in all_available_cards][:8],
            key="edit_deck_multiselect"
        )

        if st.button("Save My Real Stats", use_container_width=True):
            tot = custom_wins + custom_losses
            wr = round(custom_wins / tot * 100, 1) if tot > 0 else 50.0
            player_profile["trophies"] = custom_trophies
            player_profile["clan"]["name"] = custom_clan
            player_profile["wins"] = custom_wins
            player_profile["losses"] = custom_losses
            player_profile["battleCount"] = tot
            player_profile["winRate"] = wr
            player_profile["towerTroop"] = custom_tower
            if custom_deck_selected and len(custom_deck_selected) >= 4:
                player_profile["currentDeck"] = custom_deck_selected[:8]
            player_profile["source"] = "Player Real Profile (Saved in SQLite)"
            if final_search_tag in tracker.KNOWN_PLAYERS:
                tracker.KNOWN_PLAYERS[final_search_tag].update(player_profile)
            if storage_mgr is not None:
                storage_mgr.save_player_profile(player_profile)
            st.session_state["loaded_battle"] = None
            st.session_state["selected_battle_idx"] = 0
            st.success("Your real stats have been saved permanently.")
            st.rerun()

    st.markdown("---")
    st.subheader("Select Recent Battle")

    # Custom Real Battle Importer / Creator
    with st.expander("Load / Audit Custom Battle", expanded=False):
        st.caption("Enter details of a battle you played to run a tactical audit:")
        custom_opp_name = st.text_input("Opponent Name:", value="Rival_Ladder", key="c_opp_name")
        c_mode = st.selectbox("Game Mode:", ["Path of Legends (Top Ladder)", "Classic Grand Challenge (12 Wins)", "Clan Wars", "Trophy Ladder"], key="c_mode")
        c_res_type = st.radio("Result:", ["Victory (2 - 1)", "Victory (1 - 0)", "Defeat (1 - 2)", "Defeat (0 - 3)"], horizontal=True, key="c_res_type")
        c_dur = st.slider("Duration (seconds):", min_value=60, max_value=300, value=180, step=15, key="c_dur")
        
        c_had_leak = st.checkbox("Was there elixir leakage (>2s at 10 cap)?", value=False, key="c_had_leak")
        c_had_blunder = st.checkbox("Was there a building/placement blunder?", value=False, key="c_had_blunder")
        
        if st.button("Audit This Custom Match", use_container_width=True):
            p_cr = 2 if "Victory" in c_res_type and "2 - 1" in c_res_type else (1 if "Victory" in c_res_type else (1 if "1 - 2" in c_res_type else 0))
            o_cr = 1 if "2 - 1" in c_res_type else (0 if "1 - 0" in c_res_type else (2 if "1 - 2" in c_res_type else 3))
            res_val = "win" if "Victory" in c_res_type else "loss"
            
            p_deck = player_profile.get("currentDeck", ["Knight", "Musketeer", "Hog Rider", "The Log", "Tesla", "Firecracker", "Earthquake", "Mini P.E.K.K.A."])
            custom_opp_deck = ["Mini P.E.K.K.A.", "Dart Goblin", "Hog Rider", "Fireball", "The Log", "Knight", "Tesla", "Skeletons"]
            
            # Generate continuous events with full card cycle for recorded match
            new_events = tracker._generate_events_for_match(
                p_deck,
                custom_opp_deck,
                team_crowns=p_cr,
                opp_crowns=o_cr,
                duration_seconds=float(c_dur)
            )
            
            custom_battle_entry = {
                "battle_id": f"custom_real_{len(recent_battles)+1}",
                "time_ago": "Recorded Real Match",
                "game_mode": c_mode,
                "result": c_res_type,
                "result_type": res_val,
                "player_crowns": p_cr,
                "opponent_crowns": o_cr,
                "player_trophies": player_profile.get("trophies", 14000),
                "opponent": {
                    "name": custom_opp_name,
                    "tag": "#OPP_REAL",
                    "clan": "Opponent Clan",
                    "deck": custom_opp_deck,
                    "towerTroop": "Princess Tower"
                },
                "duration_seconds": float(c_dur),
                "events": new_events
            }
            if "custom_real_battles" not in st.session_state:
                st.session_state["custom_real_battles"] = []
            st.session_state["custom_real_battles"].insert(0, custom_battle_entry)
            st.session_state["loaded_battle"] = custom_battle_entry
            st.session_state["selected_battle_idx"] = 0
            st.session_state["timeline_sec"] = None
            st.success("Custom match loaded successfully for tactical audit.")
            st.rerun()
    
    battle_options = []
    for b in recent_battles:
        bid = b.get("battle_id", "")
        if bid.startswith("custom_real"):
            tag_badge = "[Custom Match]"
        elif bid.startswith("live_battle"):
            tag_badge = "[Supercell Official]"
        else:
            tag_badge = "[Tactical Demo]"
        battle_options.append(f"{tag_badge} {b['result']} vs {b['opponent']['name']} ({b['time_ago']})")
    
    selected_battle_idx = st.selectbox(
        "Choose a battle to audit:",
        range(len(battle_options)),
        index=min(st.session_state.get("selected_battle_idx", 0), max(0, len(battle_options) - 1)),
        format_func=lambda i: battle_options[i],
        key="battle_select_widget"
    )

    if selected_battle_idx != st.session_state.get("selected_battle_idx", 0):
        st.session_state["selected_battle_idx"] = selected_battle_idx
        st.session_state["loaded_battle"] = None
        st.session_state["timeline_sec"] = None
        st.rerun()

    current_battle = recent_battles[selected_battle_idx]
    st.session_state["loaded_battle"] = current_battle

    st.info(f"**Battle:** {current_battle['game_mode']}\n\n"
            f"Result: **{current_battle['result']}**\n\n"
            f"Opponent: **{current_battle['opponent']['name']}** ({current_battle['opponent']['clan']})")

    st.markdown("---")
    st.markdown("[github.com/jesusfhdzcnd-ML/clash-engine](https://github.com/jesusfhdzcnd-ML/clash-engine)")

# Load active battle
active_battle = current_battle

# Application Tabs
tab_review, tab_balance, tab_retention, tab_history, tab_anticheat, tab_snipe = st.tabs([
    "Tactical Game Review & Timeline",
    "Supercell Balance Studio",
    "Metagame Retention Model",
    "Batch Collection & History",
    "Bot, AI & Cheat Forensics",
    "Snipe Engine & Counter-Archetypes"
])

# ==============================================================================
# TAB 1: VISUAL GAME REVIEW & TIMELINE SCRUBBER
# ==============================================================================
with tab_review:
    _res_str = str(active_battle.get('result', '')).lower()
    is_win = "victory" in _res_str or "victoria" in _res_str or "win" in str(active_battle.get('result_type', '')).lower()
    res_badge = "[VICTORY]" if is_win else "[DEFEAT]"
    badge_bg = "rgba(16, 185, 129, 0.18)" if is_win else "rgba(239, 68, 68, 0.18)"
    badge_border = "#10b981" if is_win else "#ef4444"
    badge_text = "#34d399" if is_win else "#f87171"

    st.markdown(
        f"""
        <div style="background: linear-gradient(135deg, rgba(15, 23, 42, 0.92) 0%, rgba(30, 41, 59, 0.85) 100%); border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 12px; padding: 14px 18px; margin-bottom: 14px; box-shadow: 0 4px 18px rgba(0,0,0,0.35);">
            <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;">
                <div>
                    <div style="font-size: 1.3rem; font-weight: 800; color: #ffffff; letter-spacing: -0.01em;">Tactical Audit: {player_profile['name']} vs {active_battle['opponent']['name']}</div>
                    <div style="font-size: 0.82rem; color: #94a3b8; margin-top: 4px;">
                        <span>Mode: <strong style="color: #cbd5e1;">{active_battle['game_mode']}</strong></span> | 
                        <span>Duration: <strong style="color: #cbd5e1;">{active_battle['duration_seconds']:.0f}s</strong></span>
                    </div>
                </div>
                <div>
                    <span style="background: {badge_bg}; border: 1px solid {badge_border}; color: {badge_text}; padding: 6px 14px; border-radius: 999px; font-weight: 800; font-size: 0.82rem; font-family: 'JetBrains Mono', monospace; letter-spacing: 0.03em;">
                        {res_badge} {active_battle['player_crowns']} - {active_battle['opponent_crowns']}
                    </span>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    active_bid = active_battle.get("battle_id", "")
    if active_bid.startswith("custom_real"):
        st.success("**Custom Recorded Match Audit:** Evaluating placements and micro-interactions across your deck.")
    elif active_bid.startswith("live_battle"):
        st.info("**Official Supercell Live Match Audit:** Telemetry synchronized directly from official servers.")
    else:
        st.caption("*Reference Top Ladder tactical demo match. To audit your own battles, use 'Load / Audit Custom Battle' in the sidebar or link your official token.*")

    # Run tactical analysis on active battle
    match_report = reviewer.analyze_match(active_battle) if reviewer else {
        "tactical_accuracy_pct": 82.5,
        "summary": {"blunders": 1, "mistakes": 0, "good_moves": 3, "brilliant_moves": 0, "elixir_leaks": 1},
        "blunders": [{"time": 112.0, "type": "PLACEMENT_BLUNDER", "card_played": "Cannon", "description": "Building placed outside 5.5-tile pull radius."}],
        "leaks": [{"time": 65.0, "seconds_at_cap": 3.2, "leaked_elixir": 1.14}]
    }

    # Auto-save to clash_analytics.db (once per battle_id per session)
    if storage_mgr is not None:
        _saved_ids = st.session_state.setdefault("saved_battle_ids", set())
        _bid = active_battle.get("battle_id", "")
        if _bid and _bid not in _saved_ids:
            try:
                storage_mgr.save_match_review(active_battle, match_report)
                _saved_ids.add(_bid)
            except Exception:
                pass

    # Global Metric Cards
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Tactical Accuracy", f"{match_report['tactical_accuracy_pct']}%", delta=f"{match_report['tactical_accuracy_pct'] - 75:.1f}% vs Meta")
    m2.metric("Critical Blunders", match_report['summary']['blunders'], delta="-10 pts/blunder", delta_color="inverse")
    m3.metric("Elixir Leaks", match_report['summary']['elixir_leaks'], delta="Passive gift", delta_color="inverse")
    m4.metric("Book / Strong Plays", match_report['summary']['good_moves'] + match_report['summary']['brilliant_moves'])

    # Competitive Mastery Radar (5 Dimensions)
    player_trophies = int(player_profile.get("trophies", 6000))
    radar_data = SkillRadarEngine.evaluate_match_skills(match_report, active_battle, player_trophies=player_trophies)

    with st.expander("Competitive Mastery Radar (5-Dimension Evaluation vs Trophy Benchmark)", expanded=True):
        r_col_chart, r_col_metrics = st.columns([1, 1])
        with r_col_chart:
            fig_radar = render_skill_radar_chart(radar_data)
            st.pyplot(fig_radar)
        with r_col_metrics:
            st.markdown(f"#### **Overall Mastery Index: {radar_data['overall_mastery']} / 100**")
            st.caption(f"Performance comparison against the official benchmark for: **{radar_data['benchmark_label']}**")

            p_scores = radar_data["player_scores"]
            b_scores = radar_data["benchmark_scores"]

            for k, label in [
                ("elixir_management", "Elixir Management"),
                ("cycle_mastery", "Cycle Mastery"),
                ("spatial_precision", "Spatial Precision"),
                ("spell_value", "Spell Value"),
                ("clutch_pressure", "Clutch & Pressure")
            ]:
                diff = p_scores[k] - b_scores[k]
                diff_sign = "+" if diff >= 0 else ""
                st.write(f"**{label}:** `{p_scores[k]:.1f} / 100` (Benchmark: {b_scores[k]:.1f} | Delta: {diff_sign}{diff:.1f})")
                st.progress(max(0.0, min(1.0, p_scores[k] / 100.0)))

            st.info(f"**Top Strength:** `{radar_data['strongest_pillar']['label']}` ({radar_data['strongest_pillar']['score']} pts, {radar_data['strongest_pillar']['diff_vs_benchmark']:+.1f} vs Benchmark)\n\n"
                    f"**Priority Focus Area:** `{radar_data['weakest_pillar']['label']}` ({radar_data['weakest_pillar']['score']} pts, {radar_data['weakest_pillar']['diff_vs_benchmark']:+.1f} vs Benchmark)")

    st.markdown("---")


    max_duration = float(active_battle.get("duration_seconds", 180.0))
    match_events = active_battle.get("events", [])
    blunder_times = [b.get("time", 0.0) for b in match_report.get("blunders", [])]
    leak_times = [l.get("time", 0.0) for l in match_report.get("leaks", [])]

    # Current time in session_state adapted to active battle
    if st.session_state.get("timeline_sec") is None:
        if blunder_times:
            st.session_state["timeline_sec"] = blunder_times[0]
        elif match_events:
            st.session_state["timeline_sec"] = float(match_events[0].get("time", 15.0))
        else:
            st.session_state["timeline_sec"] = 20.0

    current_second = float(st.session_state["timeline_sec"])

    # --------------------------------------------------------------------------
    # 1. ARENA MAP AND DIAGNOSTIC PANEL
    # --------------------------------------------------------------------------
    col_arena, col_breakdown = st.columns([1, 1])

    with col_arena:
        st.subheader("2D Tactical Arena Map")
        show_best_move_toggle = st.checkbox("Show Best Move (Optimal Placement)", value=True)
        tower_hps = calculate_tower_hp_at_t(
            current_second, match_events,
            team_crowns=active_battle.get("player_crowns", 0),
            opp_crowns=active_battle.get("opponent_crowns", 0),
            duration=max_duration
        )
        fig_timeline = render_arena_timeline(
            current_second,
            match_events,
            show_optimal=show_best_move_toggle,
            blunders=match_report.get("blunders", []),
            tower_hps=tower_hps
        )
        st.pyplot(fig_timeline)

    with col_breakdown:
        st.subheader(f"Diagnosis at t = {current_second:.0f}s")
        
        instant_events = [ev for ev in match_events if abs(float(ev.get("time") if "time" in ev else ev.get("t", 0.0)) - current_second) <= 4.0]
        
        # Check if a Blunder or Leak occurred near this second
        matched_blunder = next((b for b in match_report.get("blunders", []) if abs(b.get("time", 0.0) - current_second) <= 4.0), None)
        matched_leak = next((l for l in match_report.get("leaks", []) if abs(l.get("time", 0.0) - current_second) <= 4.0), None)

        if matched_blunder:
            b_type = matched_blunder.get("type", "BLUNDER")
            st.error(f"**[{matched_blunder.get('time'):.0f}s] {b_type}**")
            st.write(f"• **Tactical Diagnosis:** {matched_blunder.get('description')}")
            if "PLACEMENT" in b_type and show_best_move_toggle:
                st.success("**Optimal Fix:** Center tile (7.0, 11.0) to trigger a 4-3 kite under crossfire from both Princess Towers.")
            elif "TRADE" in b_type and show_best_move_toggle:
                st.success(f"**Best Card in Hand:** '{matched_blunder.get('optimal_card')}' yielded a net elixir advantage.")
            elif "LANE" in b_type and show_best_move_toggle:
                st.warning("**Correction:** Defend the threatened lane instead of spending elixir in the opposite lane.")
            elif "ELIXIR" in b_type:
                st.warning("**Correction:** Never stay capped at 10 elixir. Cycle a cheap card behind your King Tower if no threat is active.")
        elif matched_leak:
            st.warning(f"**[{matched_leak.get('time'):.0f}s] ELIXIR LEAK DETECTED**")
            st.write(f"• You stayed **{matched_leak.get('seconds_at_cap')}s** at the 10-elixir cap.")
            st.write(f"• Gifted **{matched_leak.get('leaked_elixir')} elixir** of free advantage to your opponent.")
        elif instant_events:
            for ev in instant_events:
                t_ev = ev.get("time", 0.0)
                card = ev.get("card", "Card")
                player = ev.get("player")
                tile = ev.get("tile", (9, 14))
                st.info(f"**[{t_ev:.0f}s] {card} Deployment ({'Allied' if player=='user' else 'Opponent'}):** Standard placement at `{tile}`.")
        else:
            st.write("• No active card deployments at this exact second.")
            st.write("• Both players are regenerating elixir and waiting for the next move.")
            st.caption("Use the scrubber slider below or quick-jump buttons to inspect card deployments.")

        st.markdown("---")
        st.write("**Critical Match Moments:**")
        for b in match_report.get("blunders", []):
            st.error(f"• **Second {b['time']}s:** {b['type']} with `{b['card_played']}` - {b['description']}")
        for l in match_report.get("leaks", []):
            st.warning(f"• **Second {l['time']}s:** Leaked {l['leaked_elixir']} elixir ({l['seconds_at_cap']}s at cap).")

    # --------------------------------------------------------------------------
    # 2. DECK COMPOSITION, HEROES & EVOLUTION ROTATION
    # --------------------------------------------------------------------------
    st.markdown("---")
    st.subheader(f"Deck Composition, Heroes & Evolution Rotation (t = {current_second:.0f}s)")
    
    user_deck_raw = active_battle.get("player_cards") or active_battle.get("player_deck") or active_battle.get("deck") or player_profile.get("currentDeckCards") or player_profile.get("currentDeck", [])
    opp_deck_raw = active_battle.get("opponent", {}).get("cards") or active_battle.get("opponent", {}).get("deck", [])
    
    user_deck_stats = analyze_player_deck_and_evolutions(user_deck_raw, match_events, current_second, is_user=True)
    opp_deck_stats = analyze_player_deck_and_evolutions(opp_deck_raw, match_events, current_second, is_user=False)
    
    col_u_deck, col_o_deck = st.columns(2)
    with col_u_deck:
        render_deck_heroes_and_evos(user_deck_stats, is_user_side=True, player_title=f"Allied Deck: {player_profile.get('name', 'You')}", curr_second=current_second)
    with col_o_deck:
        opp_name = active_battle.get("opponent", {}).get("name", "Opponent")
        render_deck_heroes_and_evos(opp_deck_stats, is_user_side=False, player_title=f"Opponent Deck: {opp_name}", curr_second=current_second)

    # --------------------------------------------------------------------------
    # MACHINE LEARNING DECK INTELLIGENCE (CARD2VEC & ARCHETYPES)
    # --------------------------------------------------------------------------
    user_clean_deck = [c.get("name") if isinstance(c, dict) else str(c) for c in user_deck_raw]
    opp_clean_deck = [c.get("name") if isinstance(c, dict) else str(c) for c in (opp_deck_raw or [])]

    user_archetype_info = Card2VecEngine.classify_deck_archetype(user_clean_deck)
    user_synergy_info = Card2VecEngine.evaluate_deck_synergy(user_clean_deck)

    with st.expander("Metagame & Card2Vec Intelligence (Archetype Classification & ML Substitutions)", expanded=True):
        arch_c1, arch_c2 = st.columns([1, 1])

        with arch_c1:
            st.markdown(f"#### **Primary Archetype:** `{user_archetype_info['primary_archetype']}`")
            st.write(f"• **Classifier Confidence:** `{user_archetype_info['confidence_pct']}%`")
            st.write(f"• **Functional Synergy Score:** `{user_synergy_info['synergy_score']} / 100`")
            st.progress(user_synergy_info['synergy_score'] / 100.0)

            # Tactical role coverage summary
            st.markdown("**Tactical Role Coverage:**")
            cov_col1, cov_col2 = st.columns(2)
            half_len = max(1, len(user_synergy_info['covered_roles']) // 2)
            with cov_col1:
                for item in user_synergy_info['covered_roles'][:half_len]:
                    st.write(f"[COVERED] {item['role']}")
            with cov_col2:
                for item in user_synergy_info['covered_roles'][half_len:]:
                    st.write(f"[COVERED] {item['role']}")

            if user_synergy_info['missing_roles']:
                for miss in user_synergy_info['missing_roles']:
                    st.warning(f"**Tactical Gap:** {miss['role']} - {miss['recommendation']}")

            # Smart Card Substitution Recommender
            st.markdown("---")
            st.markdown("**Smart Card Substitution Recommender (Card2Vec Cosine Similarity):**")
            sub_target_card = st.selectbox(
                "Select a card to find functional alternatives:",
                user_clean_deck if user_clean_deck else ["Knight"],
                key="sub_recommender_select"
            )
            substitutes = Card2VecEngine.find_substitutes(sub_target_card, top_k=3, exclude_cards=user_clean_deck)
            for s in substitutes:
                st.info(f"• **Alternative:** `{s['card']}` | Latent Similarity: **{s['similarity_pct']}%**")

        with arch_c2:
            fig_map_2d = render_deck_archetype_2d_map(user_clean_deck, opp_clean_deck)
            st.pyplot(fig_map_2d)

    # --------------------------------------------------------------------------
    # 3. CARDS IN HAND & AVAILABLE ELIXIR (BELOW DECKS)
    # --------------------------------------------------------------------------
    st.markdown("---")
    st.subheader(f"Active Hand & Elixir Bar at t = {current_second:.0f}s")

    
    # Compute elixir and hand cards via continuous cycle + evolution simulation
    deck_to_use = [c.get("name") if isinstance(c, dict) else str(c) for c in user_deck_raw]
    active_user_evos = user_deck_stats.get("active_evo_names", set())
    curr_elixir, curr_opp_elixir, curr_hand, active_play_card, next_cycle_card, evo_status = calculate_player_state_at_t(
        current_second, match_events, deck_to_use, active_evo_names=active_user_evos
    )

    elixir_gauge_col, eval_bar_col = st.columns([1, 1])

    with elixir_gauge_col:
        st.write(f"**Your Available Elixir:** `{curr_elixir:.1f} / 10.0`")
        st.progress(min(1.0, curr_elixir / 10.0), text=f"{curr_elixir:.1f} / 10.0 Elixir")
        phase_txt = "1x Normal Phase (1 elixir / 2.8s)" if current_second < 120 else ("2x Double Elixir Phase (1 elixir / 1.4s)" if current_second < 180 else "3x Sudden Death Phase (1 elixir / 0.9s)")
        st.caption(f"{phase_txt} | Estimated Opponent Elixir: ~{curr_opp_elixir:.1f}")

    with eval_bar_col:
        st.write("**Elixir Differential (Evaluation):**")
        diff_elixir = round(curr_elixir - curr_opp_elixir, 1)
        if diff_elixir > 0.5:
            st.progress(min(1.0, 0.5 + (diff_elixir / 10.0)), text=f"Allied Advantage: +{diff_elixir:.1f} Elixir")
        elif diff_elixir < -0.5:
            st.progress(max(0.0, 0.5 + (diff_elixir / 10.0)), text=f"Opponent Advantage: {abs(diff_elixir):.1f} Elixir")
        else:
            st.progress(0.5, text="Even Elixir (0.0)")
        st.caption("Live resource differential projection.")

    # Cards in Hand Cards
    st.write(f"**Cards in Hand ({len(curr_hand)} available):**")
    hand_cols = st.columns(4)
    for i, cname in enumerate(curr_hand):
        _, cost = CARD_ICONS_AND_COSTS.get(cname, ("", 3))
        is_playing = (active_play_card == cname)
        can_afford = (curr_elixir >= cost)
        is_evo = evo_status.get(cname, False)
        evo_badge = " [EVO]" if is_evo else ""
        border_box = "[PLAYING NOW (EVO)]" if (is_playing and is_evo) else (
            "[PLAYING NOW]" if is_playing else (
                "[EVO READY]" if is_evo else (
                    "[Available]" if can_afford else "[Low Elixir]"
                )
            )
        )
        with hand_cols[i]:
            if is_playing or is_evo:
                st.info(f"### **{cname}{evo_badge}**\n\n**{cost} Elixir**\n\n`{border_box}`")
            elif can_afford:
                st.success(f"### **{cname}**\n\n**{cost} Elixir**\n\n`{border_box}`")
            else:
                st.warning(f"### **{cname}**\n\n**{cost} Elixir**\n\n`{border_box}`")

    if next_cycle_card:
        _, next_cost = CARD_ICONS_AND_COSTS.get(next_cycle_card, ("", 3))
        st.caption(f"**Next Card in Your Cycle:** {next_cycle_card} ({next_cost} Elixir)")

    # Estimated opponent rotation at current second
    opp_deck_names = [c.get("name") if isinstance(c, dict) else str(c) for c in (opp_deck_raw or [])]
    if len(opp_deck_names) < 8:
        opp_deck_names = opp_deck_names + ["Mini P.E.K.K.A.", "Knight", "The Log", "Fireball", "Tesla", "Goblins", "Dart Goblin", "Hog Rider"][:8 - len(opp_deck_names)]
    opp_deck_names = opp_deck_names[:8]

    # Simulate opponent FIFO cycle up to current second
    opp_cycle = CardCycleTracker(deck_to_use, opp_deck_names)
    for ev in match_events:
        ev_t = ev.get("time", ev.get("t", 0.0))
        if ev_t <= current_second:
            opp_cycle.advance_time(ev_t)
            opp_cycle.play_card(ev.get("player", "opponent"), ev.get("card", ""), ev.get("cost", 3))
        else:
            break
    opp_curr_hand = list(opp_cycle.opp_hand)
    opp_next_card = opp_cycle.opp_queue[0] if opp_cycle.opp_queue else None

    st.write(f"**Estimated Opponent Hand ({len(opp_curr_hand)} cards in active rotation):**")
    opp_hand_cols = st.columns(4)
    for i, ocname in enumerate(opp_curr_hand):
        _, ocost = CARD_ICONS_AND_COSTS.get(ocname, ("", 3))
        can_opp_afford = (curr_opp_elixir >= ocost)
        border_txt = "[Ready in Hand]" if can_opp_afford else "[Low Elixir]"
        with opp_hand_cols[i]:
            if can_opp_afford:
                st.info(f"### **{ocname}**\n\n**{ocost} Elixir**\n\n`{border_txt}`")
            else:
                st.warning(f"### **{ocname}**\n\n**{ocost} Elixir**\n\n`{border_txt}`")

    if opp_next_card:
        _, onext_cost = CARD_ICONS_AND_COSTS.get(opp_next_card, ("", 3))
        st.caption(f"**Next Card in Opponent Cycle:** {opp_next_card} ({onext_cost} Elixir)")

    # Official Supercell Server Telemetry Breakdown (/battlelog)
    st.markdown("#### **Official Supercell Server Telemetry (/battlelog)**")
    t1, t2, t3 = st.columns(3)
    p_leak = float(active_battle.get("player_elixir_leaked", 0.0) or 0.0)
    o_leak = float(active_battle.get("opponent_elixir_leaked", 0.0) or 0.0)
    with t1:
        st.metric(
            "Official Elixir Leaked",
            f"{p_leak:.1f} elixir",
            delta=f"{p_leak - o_leak:+.1f} vs opponent ({o_leak:.1f} elixir)",
            delta_color="inverse"
        )
    with t2:
        p_p_hp = active_battle.get("player_princess_hp") or [3052, 3052]
        p_k_hp = active_battle.get("player_king_hp", 4008)
        left_val = p_p_hp[0] if len(p_p_hp) > 0 else 0
        right_val = p_p_hp[1] if len(p_p_hp) > 1 else 0
        st.metric(
            "Remaining Tower HP (Server)",
            f"P: {left_val} / {right_val}",
            delta=f"King Tower: {p_k_hp} HP"
        )
    with t3:
        # Theoretical 8v8 Matchup Score
        net_adv_sum = 0.0
        n_comp = 0
        for my_c in deck_to_use[:8]:
            for opp_c in opp_deck_names[:8]:
                inter = physics.simulate_two_way_interaction(my_c, opp_c)
                if inter:
                    net_adv_sum += inter.get("net_elixir_advantage", 0.0)
                    n_comp += 1
        lead_avg = round(net_adv_sum / max(1, n_comp), 2)
        win_prob_est = round(max(20.0, min(80.0, 50.0 + (lead_avg * 12.0))), 1)
        st.metric(
            "Theoretical 8v8 Matchup Score",
            f"{win_prob_est}% Win Prob",
            delta=f"{lead_avg:+.2f} theoretical elixir edge"
        )

    # --------------------------------------------------------------------------
    # 4. INTERACTIVE TIMELINE SCRUBBER
    # --------------------------------------------------------------------------
    import time as _time
    st.markdown("---")
    st.subheader("Continuous Timeline (Scrubber)")

    # Autoplay controls
    ap_col1, ap_col2, ap_col3 = st.columns([1, 1, 3])
    with ap_col1:
        autoplay_on = st.toggle("Autoplay", value=False, key="autoplay_toggle",
                                help="Automatically replays the match second by second")
    with ap_col2:
        play_speed = st.select_slider(
            "Speed", options=[0.3, 0.5, 0.8, 1.0, 1.5],
            value=0.5, format_func=lambda v: f"{v}s/frame",
            key="autoplay_speed"
        )
    with ap_col3:
        if autoplay_on and current_second >= max_duration:
            st.info("Playback finished. Reset to 0s")

    # Continuous slider
    timeline_value = st.slider(
        "Match time (seconds):",
        min_value=0.0,
        max_value=max_duration,
        value=current_second,
        step=1.0,
        format="%.0fs"
    )

    if timeline_value != current_second:
        st.session_state["timeline_sec"] = timeline_value
        st.rerun()

    # Autoplay logic: step 1s per frame and rerun
    if autoplay_on and current_second < max_duration:
        _time.sleep(play_speed)
        new_next_t = min(max_duration, current_second + 1.0)
        st.session_state["timeline_sec"] = new_next_t
        st.rerun()

    # Dynamic jump buttons adapted to actual mistakes in this match
    b1, b2, b3, b4, b5 = st.columns(5)
    with b1:
        if st.button("0s (Start)", use_container_width=True):
            st.session_state["timeline_sec"] = 0.0
            st.rerun()
    with b2:
        if st.button("-5s", use_container_width=True):
            new_t = max(0.0, current_second - 5.0)
            st.session_state["timeline_sec"] = new_t
            st.rerun()
    with b3:
        if st.button("+5s", use_container_width=True):
            new_t = min(max_duration, current_second + 5.0)
            st.session_state["timeline_sec"] = new_t
            st.rerun()
    with b4:
        next_blunders = [t for t in blunder_times if t > current_second + 0.5]
        target_blunder = next_blunders[0] if next_blunders else (blunder_times[0] if blunder_times else None)
        if target_blunder is not None:
            if st.button(f"Jump to Blunder ({target_blunder:.0f}s)", use_container_width=True):
                st.session_state["timeline_sec"] = float(target_blunder)
                st.rerun()
        else:
            st.button("No Blunders", disabled=True, use_container_width=True)
    with b5:
        next_leaks = [t for t in leak_times if t > current_second + 0.5]
        target_leak = next_leaks[0] if next_leaks else (leak_times[0] if leak_times else None)
        if target_leak is not None:
            if st.button(f"Jump to Leak ({target_leak:.0f}s)", use_container_width=True):
                st.session_state["timeline_sec"] = float(target_leak)
                st.rerun()
        else:
            st.button("No Leaks", disabled=True, use_container_width=True)

    # --------------------------------------------------------------------------
    # 5. CONTINUOUS ANALYTICAL CURVES (CHESS.COM CAPS2 & CRL BROADCAST WPA)
    # --------------------------------------------------------------------------
    st.markdown("---")
    st.subheader("Continuous Analytical Charts (Chess.com CAPS2 & CRL Broadcast Style)")

    tab_delta_v, tab_wpa_curve = st.tabs([
        "Tactical Advantage Delta V (CAPS2)",
        "Continuous Win Probability (WPA - CRL Broadcast)"
    ])

    with tab_delta_v:
        st.caption("Tactical advantage evolution (Delta V_t) from 0s to 180s+ with Blunder (red [??]) and Brilliant Move (cyan [!!]) markers:")
        fig_elixir_curve = render_elixir_advantage_chart(
            match_events, deck_to_use, max_duration, current_second,
            blunders=match_report.get("blunders", []),
            brilliant_moves=match_report.get("brilliant_moves", []),
            eval_timeline=match_report.get("eval_timeline", [])
        )
        st.pyplot(fig_elixir_curve)

    with tab_wpa_curve:
        st.caption("Continuous Win Probability Added (WPA) curve from 0.0% to 100.0% calibrated by elixir phases, tower HP differential, and card cycle:")
        wpa_timeline = WinProbabilityEngine.generate_match_wpa_timeline(
            active_battle,
            match_report.get("eval_timeline", [])
        )
        wpa_summary = WinProbabilityEngine.compute_wpa_summary(wpa_timeline)

        fig_wpa = render_win_probability_chart(wpa_timeline, max_duration, current_second)
        st.pyplot(fig_wpa)

        wpa_c1, wpa_c2, wpa_c3, wpa_c4 = st.columns(4)
        wpa_c1.metric("Match Dominance", f"{wpa_summary['control_dominance_pct']}%", help="Percentage of match time with win probability >= 55%")
        wpa_c2.metric("Average Win Probability", f"{wpa_summary['avg_win_probability_pct']}%")
        wpa_c3.metric("Decisive Moments", f"{wpa_summary['game_changers_count']} Plays", help="Plays with |Delta WPA| >= 12%")

        mvp_txt = f"+{wpa_summary['mvp_play']['gain_pct']}% at t={wpa_summary['mvp_play']['time']:.0f}s" if wpa_summary.get('mvp_play') else "N/A"
        wpa_c4.metric("MVP Play (+WPA)", mvp_txt)


    # --------------------------------------------------------------------------
    # 6. WHAT-IF SIMULATOR / TACTICAL SANDBOX AT CURRENT SECOND
    # --------------------------------------------------------------------------
    st.markdown("---")
    st.subheader(f"What-If Simulator / Tactical Board (t = {current_second:.0f}s)")
    st.caption("Select an alternative card from your hand and deployment coordinates (x, y) to simulate live how the tactical evaluation would have shifted:")

    wcol1, wcol2, wcol3 = st.columns([2, 2, 2])
    with wcol1:
        whatif_card = st.selectbox("Alternative card in hand:", curr_hand if curr_hand else deck_to_use[:4], key="whatif_card_select")
    with wcol2:
        whatif_lane = st.selectbox("Deployment Lane:", ["Left Lane (x=3.5)", "Center / Pull (x=9.0)", "Right Lane (x=14.5)"], key="whatif_lane_select")
    with wcol3:
        whatif_depth = st.selectbox("Deployment Depth:", ["Offensive Bridge (y=14.0)", "Defensive Pocket (y=10.0)", "Behind Princess Tower (y=5.0)"], key="whatif_depth_select")

    x_val = 3.5 if "3.5" in whatif_lane else (14.5 if "14.5" in whatif_lane else 9.0)
    y_val = 14.0 if "14.0" in whatif_depth else (5.0 if "5.0" in whatif_depth else 10.0)

    c_meta = get_card(db, whatif_card)
    w_cost = c_meta.get("elixir", 3) if c_meta else 3
    is_w_building = c_meta and c_meta.get("type") == "building"

    opp_spells = [sp for sp in opp_curr_hand if sp in ClashMatchReviewer.HEAVY_SPELLS]
    d_l_t = math.hypot(x_val - 3.5, y_val - 6.0)
    d_r_t = math.hypot(x_val - 14.5, y_val - 6.0)
    m_t_d = min(d_l_t, d_r_t)

    active_threat = next((ev.get("card") for ev in match_events if not ev.get("is_user", False) and abs(ev.get("time", 0.0) - current_second) <= 4.0), None)
    real_user_ev = next((ev for ev in match_events if (ev.get("is_user", False) or ev.get("player") == "user") and abs(ev.get("time", 0.0) - current_second) <= 2.0), None)
    real_card = real_user_ev.get("card", active_play_card or "None") if real_user_ev else (active_play_card or "None")

    if m_t_d < 2.5 and w_cost >= 3 and len(opp_spells) > 0 and not is_w_building:
        w_class = "[BLUNDER] Spell-Value Blunder"
        w_delta_v = -2.7
        w_desc = f"Would gift spell value by deploying {m_t_d:.1f} tiles from your Princess Tower while the opponent holds '{opp_spells[0]}' in active hand."
        w_status = "error"
    elif is_w_building and active_threat and math.hypot(x_val - 3.5, y_val - 16.0) > 5.5:
        w_class = "[BLUNDER] Placement Blunder"
        w_delta_v = -2.8
        w_desc = f"Building placed at ({x_val}, {y_val}) would lie outside the 5.5-tile pull radius of incoming threat '{active_threat}'."
        w_status = "error"
    elif is_w_building and active_threat and x_val == 9.0 and y_val == 10.0:
        w_class = "[BEST] Optimal Defensive Play"
        w_delta_v = +2.5
        w_desc = f"Optimal center tile (9.0, 10.0) activating a 4-3 kite under dual Princess Tower fire against '{active_threat}'."
        w_status = "success"
    elif whatif_card in ClashMatchReviewer.WIN_CONDITIONS and not any(cnt in opp_curr_hand for cnt in ClashMatchReviewer.WIN_CONDITION_HARD_COUNTERS.get(whatif_card, [])):
        w_class = "[BRILLIANT] Brilliant Move (Out-of-Cycle Punish)"
        w_delta_v = +3.0
        w_desc = f"Opponent's counters for '{whatif_card}' are out of their 4-card active hand. Clean tower punish."
        w_status = "info"
    elif active_threat:
        sim_w = physics.simulate_troop_combat(whatif_card, active_threat, with_tower_for_b=True)
        adv_w = sim_w["elixir_advantage_for_a"] if sim_w else 0.0
        if adv_w >= 2.0 and sim_w and sim_w.get("residual_hp_pct", 0) >= 40.0:
            w_class = "[GREAT] Strong Defensive Trade"
            w_delta_v = round(adv_w, 1)
            w_desc = f"Positive trade of +{adv_w:.1f} elixir leaving a counterpush unit at {sim_w.get('residual_hp_pct', 0):.0f}% HP."
            w_status = "success"
        elif adv_w >= 0.5:
            w_class = "[BEST] Solid Defense"
            w_delta_v = round(adv_w, 1)
            w_desc = f"Effective defense against '{active_threat}' with a +{adv_w:.1f} elixir advantage."
            w_status = "success"
        else:
            w_class = "[INACCURACY] Tactical Inaccuracy"
            w_delta_v = -1.0
            w_desc = f"Unfavorable trade against '{active_threat}'."
            w_status = "warning"
    else:
        w_class = "[BEST] Standard Proactive Move"
        w_delta_v = +0.5
        w_desc = f"Safe proactive deployment of '{whatif_card}' at ({x_val}, {y_val})."
        w_status = "success"

    c_w_real, c_w_hyp = st.columns(2)
    with c_w_real:
        st.markdown(f"**Actual Play in Match:** `{real_card}`")
        real_blunder = next((b for b in match_report.get("blunders", []) if abs(b.get("time", 0.0) - current_second) <= 2.0), None)
        if real_blunder:
            st.error(f"**Actual Result:** [BLUNDER] {real_blunder.get('type')}\n\n{real_blunder.get('description')}")
        else:
            st.info(f"**Actual Result:** Standard play executed at t={current_second:.0f}s.")

    with c_w_hyp:
        st.markdown(f"**Simulated Hypothetical Line:** `{whatif_card}` at `({x_val}, {y_val})`")
        if w_status == "error":
            st.error(f"**Evaluation:** {w_class}\n\n• **Differential:** `{w_delta_v:+.1f} elixir`\n\n• {w_desc}")
        elif w_status == "info":
            st.info(f"**Evaluation:** {w_class}\n\n• **Differential:** `{w_delta_v:+.1f} elixir`\n\n• {w_desc}")
        elif w_status == "warning":
            st.warning(f"**Evaluation:** {w_class}\n\n• **Differential:** `{w_delta_v:+.1f} elixir`\n\n• {w_desc}")
        else:
            st.success(f"**Evaluation:** {w_class}\n\n• **Differential:** `{w_delta_v:+.1f} elixir`\n\n• {w_desc}")

# ==============================================================================
# TAB 2: SUPERCELL BALANCE STUDIO
# ==============================================================================
with tab_balance:
    st.markdown(
        """
        <div style="background: linear-gradient(135deg, rgba(15, 23, 42, 0.92) 0%, rgba(30, 41, 59, 0.85) 100%); border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 12px; padding: 14px 18px; margin-bottom: 14px; box-shadow: 0 4px 18px rgba(0,0,0,0.35);">
            <div style="font-size: 1.3rem; font-weight: 800; color: #ffffff; letter-spacing: -0.01em;">Supercell Balance Studio: Quantitative Simulator & Breakpoints</div>
            <div style="font-size: 0.82rem; color: #94a3b8; margin-top: 4px;">
                Models micro-adjustments within realistic bounds (&plusmn;1% to &plusmn;5%) and audits spell survival margins, troop interactions, and all 5 Crown Tower Troops in real time.
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    if db and physics:
        col_card, col_stat, col_pct = st.columns([2, 2, 2])
        with col_card:
            playable_names = sorted([c["name"] for c in db.values() if isinstance(c, dict) and c.get("name") and c.get("type") in ["troop", "champion", "hero"]])
            target_card = st.selectbox("Select card to balance:", playable_names, index=playable_names.index("Knight") if "Knight" in playable_names else 0)
        with col_stat:
            stat_choice = st.selectbox("Attribute to modify:", ["hp", "damage_per_hit"])
        with col_pct:
            pct_adjustment = st.slider("Proposed Percentage Adjustment:", min_value=-5.0, max_value=5.0, value=-3.5, step=0.5, format="%.1f%%")

        suite = GameBalanceAuditSuite(physics, meta_weights)
        meta_roster = ["Knight", "Mini P.E.K.K.A.", "Musketeer", "Valkyrie", "Hog Rider", "P.E.K.K.A", "Archers", "Goblins", "Dart Goblin", "Skeletons"]
        audit_res = suite.audit_card_proposal(target_card, stat_choice, pct_adjustment, meta_roster)

        # Stat Alteration Metrics
        b1, b2, b3 = st.columns(3)
        b1.metric("Original Value (Level 11)", audit_res["original_value"])
        b2.metric("Post-Patch Value", audit_res["new_value"], delta=f"{audit_res['delta_absolute']} ({pct_adjustment:+.1f}%)")
        b3.metric("Overall Assessment", "HEALTHY TUNING" if abs(pct_adjustment) <= 4.0 else "AGGRESSIVE TUNING")

        st.markdown("---")

        # Shared Entity Dependency Alert
        graph = SharedEntityDependencyGraph(db, meta_weights)
        ripple = graph.audit_shared_entity_ripple(target_card, stat_choice, pct_adjustment)
        if ripple.get("is_shared"):
            st.warning(f"**Shared Entity Alert:** This card spawns shared subunit **'{ripple['subunit_name']}'**.")
            st.write(f"Modifying this stat impacts a family of **{len(ripple['affected_family_cards'])} cards** totaling **{ripple['total_meta_exposure_pct']}% metagame exposure**:")
            cols_fam = st.columns(len(ripple['family_breakdown']))
            for i, sib in enumerate(ripple['family_breakdown']):
                with cols_fam[i]:
                    st.caption(f"**{sib['card']}** ({sib['pick_rate']}%)")
            if ripple.get("isolated_tuning_option"):
                st.info(f"**Decoupled Alternative:** {ripple['isolated_tuning_option']}")
            st.markdown("---")

        col_towers, col_spells = st.columns([1, 1])

        with col_towers:
            st.subheader("Audit vs. All 5 Tower Troops (Solo Push)")
            if audit_res.get("tower_audit"):
                for tow_name, tow_info in audit_res["tower_audit"].items():
                    status_txt = tow_info["status"]
                    if "BROKEN" in status_txt or "DANGER" in status_txt:
                        st.error(f"**{tow_name}:** {status_txt}")
                    elif "Connects" in status_txt or "Always connects" in status_txt:
                        st.success(f"**{tow_name}:** {status_txt}")
                    else:
                        st.info(f"**{tow_name}:** {status_txt}")
            else:
                st.write("Tower troop audits apply primarily to Hitpoint (HP) adjustments.")

        with col_spells:
            st.subheader("Survival Margin Against Key Spells")
            if audit_res.get("spell_margins"):
                for sp_name, sp_data in audit_res["spell_margins"].items():
                    orig_m = sp_data["orig_margin"]
                    new_m = sp_data["new_margin"]
                    crossed = sp_data["crossed"]
                    if crossed:
                        st.error(f"**{sp_name} ({sp_data['spell_dmg']} DMG):** THRESHOLD CROSSED! Now dies to 1 spell cast.")
                    elif new_m > 200:
                        st.success(f"**{sp_name}:** Prior margin = +{orig_m} HP -> New margin = **+{new_m} HP** *(Survives)*")
                    else:
                        st.warning(f"**{sp_name}:** Prior margin = +{orig_m} HP -> New margin = **+{new_m} HP** *(Borderline)*")
            else:
                st.write("Spell survival margins are audited when evaluating Hitpoint (HP) changes.")

        st.subheader("Altered Meta Breakpoints (Hits-to-Kill)")
        if audit_res["breakpoint_shifts"]:
            for bp in audit_res["breakpoint_shifts"]:
                st.write(f"• **vs {bp['opponent']}:** Shifts from **{bp['hits_before']} to {bp['hits_after']} hits-to-kill** (saves attacker {bp['time_saved_sec']}s).")
        else:
            st.info("No integer hits-to-kill threshold was altered against reference meta troops.")

        st.markdown("---")

        # SUB-PANEL: CALIBRATION & BACKTESTING WITH OFFICIAL SUPERCELL HISTORICAL PATCHES
        st.markdown(
            """
            <div style="background: linear-gradient(135deg, rgba(30, 41, 59, 0.7) 0%, rgba(15, 23, 42, 0.85) 100%); border: 1px solid rgba(6, 182, 212, 0.25); border-radius: 12px; padding: 14px 18px; margin-top: 15px; margin-bottom: 14px;">
                <div style="font-size: 1.15rem; font-weight: 700; color: #38bdf8; letter-spacing: -0.01em;">
                    Calibration & Backtesting Against Official Supercell Patches
                </div>
                <div style="font-size: 0.82rem; color: #94a3b8; margin-top: 4px;">
                    Validates and calibrates the predictive balance engine using historical Supercell balance decisions as supervised Ground Truth (Seasons 64, 62, and 60).
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )

        with st.expander("Backtesting & Supervised Calibration Panel", expanded=True):
            if AutonomousBalanceOptimizer and HistoricalPatchBacktester and HISTORICAL_OFFICIAL_PATCHES:
                optimizer = AutonomousBalanceOptimizer(physics, meta_weights)
                backtester = HistoricalPatchBacktester(optimizer, suite)

                patch_opts = {p["name"]: p["patch_id"] for p in HISTORICAL_OFFICIAL_PATCHES}
                sel_patch_name = st.selectbox("Select Official Supercell Patch to Audit:", list(patch_opts.keys()))
                sel_patch_id = patch_opts[sel_patch_name]

                res_backtest = backtester.run_backtest_on_patch(sel_patch_id, meta_roster)
                elasticity_info = backtester.compute_empirical_elasticity()

                col_m1, col_m2, col_m3 = st.columns(3)
                col_m1.metric("Directional Accuracy", f"{res_backtest['detection_accuracy_pct']}%", delta="Ground Truth")
                col_m2.metric("Mean Calibration Error (MACE)", f"{res_backtest['mean_calibration_error_pct']}%", delta_color="inverse")
                col_m3.metric("Mean Meta Elasticity", f"{elasticity_info['mean_elasticity']}x", delta="Pick-Rate Sensitivity")

                st.caption(f"**Patch Summary:** {res_backtest['description']}")

                evals_data = []
                for ev in res_backtest.get("evaluations", []):
                    evals_data.append({
                        "Card": ev["card"],
                        "Attribute": ev["stat"],
                        "Official Action": ev["supercell_action"],
                        "Supercell Delta": f"{ev['supercell_pct']:+.1f}%",
                        "Model Prediction": f"{ev['optimizer_recommended_pct']:+.1f}%",
                        "Match": "CORRECT" if ev["direction_match"] else "MISMATCH",
                        "Absolute Error": f"{ev['calibration_error']:.1f}%",
                        "Design Rationale": ev["reason"]
                    })

                st.dataframe(evals_data, use_container_width=True)

                if st.button("Apply Global Supervised Calibration to Optimizer"):
                    calib_res = backtester.calibrate_system(meta_roster)
                    st.success(
                        f"**Calibration Completed Successfully:**\n\n"
                        f"• **Global Detection Accuracy:** {calib_res['global_detection_accuracy_pct']}%\n\n"
                        f"• **Mean Absolute Calibration Error (MACE):** {calib_res['mean_absolute_calibration_error']}%\n\n"
                        f"• **Calibrated Optimal Z-Nerf Threshold:** +{calib_res['recommended_z_nerf']}\n\n"
                        f"• **Calibrated Optimal Z-Buff Threshold:** {calib_res['recommended_z_buff']}\n\n"
                        f"• **Applied Empirical Elasticity:** {calib_res['mean_meta_elasticity']}x"
                    )
            else:
                st.info("Calibration modules unavailable.")

        # SUB-PANEL: METAGAME NASH EQUILIBRIUM SIMULATOR (EVOLUTIONARY GAME THEORY)
        with st.expander("Metagame Nash Equilibrium Simulator (14-Day Replicator Dynamics)", expanded=False):
            if MetagameNashEquilibriumSimulator is not None:
                nash_days = st.slider("Post-Patch Projection Horizon (Days):", min_value=7, max_value=30, value=14, step=1, key="nash_days_slider")
                nash_res = MetagameNashEquilibriumSimulator.project_patch_nash_shift(
                    target_card=target_card,
                    stat_to_tune=stat_choice,
                    pct_adjustment=pct_adjustment,
                    days=nash_days
                )
                n_c1, n_c2, n_c3, n_c4 = st.columns(4)
                n_c1.metric("Pre-Patch Meta Entropy", f"{nash_res['entropy_pre']:.3f}")
                n_c2.metric("Projected Entropy", f"{nash_res['entropy_post']:.3f}", delta=f"{nash_res['delta_entropy']:+.4f}")
                n_c3.metric("Winning Archetype", nash_res["biggest_winner"]["short_label"], delta=f"{nash_res['biggest_winner']['delta_pp']:+.2f} pp")
                n_c4.metric("Displaced Archetype", nash_res["biggest_loser"]["short_label"], delta=f"{nash_res['biggest_loser']['delta_pp']:+.2f} pp")

                if nash_res.get("butterfly_warning"):
                    st.warning(nash_res["butterfly_warning"])

                # Pre-patch vs Day-N Projection Bar Chart
                shifts = nash_res["archetype_shifts"]
                fig_nash, ax_nash = plt.subplots(figsize=(8.0, 3.6), facecolor="#0f172a")
                ax_nash.set_facecolor("#0f172a")
                x_n = list(range(len(shifts)))
                w_bar = 0.36
                pre_vals = [s["pre_share_pct"] for s in shifts]
                post_vals = [s["post_share_pct"] for s in shifts]
                labels_n = [s["short_label"] for s in shifts]

                ax_nash.bar([i - w_bar / 2 for i in x_n], pre_vals, width=w_bar, color="#64748b", label="Current Meta (Day 0)")
                ax_nash.bar([i + w_bar / 2 for i in x_n], post_vals, width=w_bar, color="#06b6d4", label=f"Projected Equilibrium (Day {nash_days})")
                ax_nash.set_xticks(x_n)
                ax_nash.set_xticklabels(labels_n, color="#e2e8f0", fontsize=8.5, rotation=15)
                ax_nash.set_ylabel("Metagame Share (%)", color="#94a3b8", fontsize=8.5)
                ax_nash.tick_params(axis="y", colors="#94a3b8", labelsize=8)
                ax_nash.spines["top"].set_visible(False)
                ax_nash.spines["right"].set_visible(False)
                ax_nash.spines["bottom"].set_color("#334155")
                ax_nash.spines["left"].set_color("#334155")
                ax_nash.grid(axis="y", color="#1e293b", linestyle="--", alpha=0.5)
                ax_nash.legend(facecolor="#0f172a", edgecolor="#334155", labelcolor="#f8fafc", fontsize=8)
                plt.tight_layout()
                st.pyplot(fig_nash)
            else:
                st.info("Nash Equilibrium Simulator unavailable.")
    else:
        st.info("Initializing card catalog...")

# ==============================================================================
# TAB 3: RETENTION & METAGAME HEALTH MODEL (CHURN RISK)
# ==============================================================================
with tab_retention:
    st.markdown(
        """
        <div style="background: linear-gradient(135deg, rgba(15, 23, 42, 0.92) 0%, rgba(30, 41, 59, 0.85) 100%); border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 12px; padding: 14px 18px; margin-bottom: 14px; box-shadow: 0 4px 18px rgba(0,0,0,0.35);">
            <div style="font-size: 1.3rem; font-weight: 800; color: #ffffff; letter-spacing: -0.01em;">Quantitative Metagame Health & Retention Model (DAU/MAU)</div>
            <div style="font-size: 0.82rem; color: #94a3b8; margin-top: 4px;">
                Evaluates how archetype diversity shifts impact player satisfaction and Churn Risk via Shannon Entropy.
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    r1, r2 = st.columns([1, 1])
    with r1:
        scenario = st.radio(
            "Select test scenario:",
            ["Historical Case: Dagger Duchess Monopoly (88% Pick Rate)", "Projected Case: Diversified Healthy Patch"]
        )

    if "Monopoly" in scenario:
        pre_meta = {"Princess Tower": 0.52, "Cannoneer": 0.48}
        post_meta = {"Dagger Duchess": 0.88, "Princess Tower": 0.08, "Cannoneer": 0.04}
        pol_factor = 1.0
    else:
        pre_meta = {"Dagger Duchess": 0.88, "Princess Tower": 0.08, "Cannoneer": 0.04}
        post_meta = {"Princess Tower": 0.38, "Cannoneer": 0.32, "Dagger Duchess": 0.20, "Royal Chef": 0.10}
        pol_factor = 0.0

    try:
        ret_eval = MetagameRetentionAdvisor.evaluate_retention_and_satisfaction(pre_meta, post_meta, meta_polarization_factor=pol_factor)

        c_ent, c_fat, c_risk = st.columns(3)
        c_ent.metric("Meta Entropy (H)", f"{ret_eval['entropy_post']}", delta=f"{ret_eval['delta_entropy']} vs Pre-Patch")
        c_fat.metric("Meta Fatigue Index", f"{ret_eval['meta_fatigue_score']} / 100", delta_color="inverse")
        c_risk.metric("Churn Risk Level", ret_eval['churn_risk_level'])

        st.markdown("---")
        st.subheader("Causal Projection & LiveOps Recommendation:")
        st.info(f"**Retention Projection:** {ret_eval['retention_projection']}")
        st.write(ret_eval["recommendation"])
    except Exception:
        st.write("Computing retention projection...")

# ==============================================================================
# TAB 4: BATCH COLLECTION & ANALYTICAL HISTORY
# ==============================================================================
with tab_history:
    st.markdown(
        """
        <div style="background: linear-gradient(135deg, rgba(15, 23, 42, 0.92) 0%, rgba(30, 41, 59, 0.85) 100%); border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 12px; padding: 14px 18px; margin-bottom: 14px; box-shadow: 0 4px 18px rgba(0,0,0,0.35);">
            <div style="font-size: 1.3rem; font-weight: 800; color: #ffffff; letter-spacing: -0.01em;">Batch Match Collection & Analytical History</div>
            <div style="font-size: 0.82rem; color: #94a3b8; margin-top: 4px;">
                Triggers Top Ladder or demo match collection, stores every audit in clash_analytics.db, and charts historical Tactical Accuracy and Elixir Leaks.
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    # --------------------------------------------------------------------------
    # 1. LAUNCH PANEL
    # --------------------------------------------------------------------------
    st.subheader("Launch New Collection")

    col_cfg1, col_cfg2, col_cfg3 = st.columns([2, 1, 1])
    with col_cfg1:
        session_label_input = st.text_input(
            "Session label (e.g. 'Top Ladder 2026-10-13 - Evening'):",
            value=f"Session {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            key="tab4_session_label"
        )
    with col_cfg2:
        limit_players_input = st.number_input(
            "Max players to analyze:",
            min_value=1, max_value=200, value=20, step=5,
            key="tab4_limit_players"
        )
    with col_cfg3:
        offline_mode = st.checkbox(
            "Demo Mode (no API / offline)",
            value=not bool(active_token),
            key="tab4_offline_mode",
            help="Enable if you do not have an API token configured or want to test offline."
        )

    col_btn1, col_btn2 = st.columns([1, 3])
    with col_btn1:
        run_collection = st.button(
            "Collect & Audit",
            type="primary",
            use_container_width=True,
            key="tab4_run_btn"
        )

    # --------------------------------------------------------------------------
    # 2. PIPELINE EXECUTION (Fetch -> Analyze -> Save)
    # --------------------------------------------------------------------------
    if run_collection:
        if storage_mgr is None:
            st.error("Could not initialize local SQLite database.")
            st.info("Verify that you have write permissions in the project directory.")
        elif not db or physics is None:
            st.error("Card catalog is unavailable.")
            st.info("Ensure `canonical_cards_db.json` exists in the project directory and restart the app.")
        else:
            progress_bar = st.progress(0, text="Starting collection...")

            # Step 1: Match collection
            try:
                progress_bar.progress(10, text="Connecting to Top Ladder via Supercell API...")
                collector = TopLadderBattleCollector(api_key=active_token if not offline_mode else None)
                result = collector.collect_battles(
                    max_players=int(limit_players_input),
                    force_offline=offline_mode
                )
                progress_bar.progress(40, text=f"{result['total_battles']} matches collected. Starting tactical audit...")
            except Exception as e:
                st.error(f"Collection error: {e}")
                result = None

            if result is not None:
                # Step 2: Load generated dataset
                try:
                    battles_path = result.get("battles_path", "top_ladder_battles.json")
                    with open(battles_path, "r", encoding="utf-8") as _f:
                        fetched_battles = json.load(_f)
                except Exception:
                    # Fallback: use demo data
                    fetched_battles = generate_mock_ladder_battles(count=20)

                progress_bar.progress(55, text="Auditing matches with the tactical engine...")

                # Step 3: Batch audit with LadderBatchAnalyzer
                try:
                    analyzer = LadderBatchAnalyzer(db)
                    report = analyzer.process_dataset(fetched_battles)
                    progress_bar.progress(80, text="Saving session to clash_analytics.db...")

                    # Step 4: Persist in SQLite
                    session_id = storage_mgr.save_audit_session(
                        report=report,
                        session_label=session_label_input.strip() or None
                    )
                    progress_bar.progress(100, text=f"Session #{session_id} saved successfully.")

                    # Immediate session results
                    st.success(f"**Session #{session_id}** completed and persisted to `clash_analytics.db`.")
                    r1_col, r2_col, r3_col, r4_col = st.columns(4)
                    r1_col.metric("Matches Audited", report.get("total_matches_analyzed", 0))
                    r2_col.metric("Avg Tactical Accuracy", f"{report.get('average_tactical_accuracy', 0):.1f}%")
                    r3_col.metric("Critical Blunders", report.get("total_blunders_detected", 0))
                    r4_col.metric("Elixir Leaks", f"{report.get('total_elixir_leaks', 0)} ({report.get('total_elixir_wasted_in_leaks', 0):.1f} elixir)")

                    # Blunder breakdown by category
                    if report.get("blunders_by_category"):
                        with st.expander("Blunder Breakdown by Category", expanded=False):
                            for btype, cnt in report["blunders_by_category"].items():
                                st.write(f"• **{btype}:** {cnt} occurrences")
                        with st.expander("Top Cards Associated with Blunders", expanded=False):
                            for cname, cnt in report.get("top_blunder_cards", []):
                                st.write(f"• **{cname}:** {cnt} mistakes")

                except Exception as e:
                    st.error(f"Error during audit or persistence: {e}")

    # --------------------------------------------------------------------------
    # 3. SESSION HISTORY FROM clash_analytics.db
    # --------------------------------------------------------------------------
    st.markdown("---")
    h_title_col, h_refresh_col = st.columns([5, 1])
    with h_title_col:
        st.subheader("Audit History in clash_analytics.db")
    with h_refresh_col:
        st.write("")  # vertical spacing
        if st.button("Refresh", key="tab4_refresh_btn", use_container_width=True,
                     help="Reload history from the SQLite database"):
            st.rerun()

    history_rows: list = []
    if storage_mgr is not None:
        try:
            history_rows = storage_mgr.get_audit_history(limit=100)
        except Exception as e:
            st.warning(f"Could not read history: {e}")

    # Theme-adaptive palette (dark default, light if user theme is configured)
    _theme_base = st.get_option("theme.base") or "dark"
    if _theme_base == "light":
        _bg_fig    = "#f8fafc"
        _bg_ax     = "#f1f5f9"
        _col_text  = "#1e293b"
        _col_grid  = "#cbd5e1"
        _col_spine = "#94a3b8"
        _col_tick  = "#475569"
    else:
        _bg_fig    = "#0f172a"
        _bg_ax     = "#1e293b"
        _col_text  = "#f8fafc"
        _col_grid  = "#334155"
        _col_spine = "#475569"
        _col_tick  = "#94a3b8"

    if not history_rows:
        st.info(
            "No sessions recorded yet.\n\n"
            "• Click **Collect & Audit** above to run a batch session.\n"
            "• Or simply **open battles in the Tactical Game Review tab** — they are saved automatically."
        )
    else:
        st.caption(f"**{len(history_rows)} session(s)** stored in `clash_analytics.db`")

        # ---------- Summary Table ----------
        import pandas as pd

        df_hist = pd.DataFrame([
            {
                "ID": r["id"],
                "Label": r["session_label"],
                "Matches": r["total_battles"],
                "Precision (%)": round(r["avg_tactical_accuracy"], 1),
                "Blunders": r["total_blunders"],
                "Elixir Leaks": r["total_leaks"],
                "Elixir Wasted": round(r["total_elixir_wasted"], 2),
                "Leaks / Match": round(r["avg_leaks_per_match"], 2),
                "Date (UTC)": r["created_at"][:16].replace("T", " "),
            }
            for r in history_rows
        ])

        st.dataframe(
            df_hist.style.format({
                "Precision (%)": "{:.1f}",
                "Elixir Wasted": "{:.2f}",
                "Leaks / Match": "{:.2f}",
            }).background_gradient(subset=["Precision (%)"], cmap="RdYlGn")
             .background_gradient(subset=["Elixir Wasted"], cmap="YlOrRd_r"),
            use_container_width=True
        )

        # ---------- Evolution Charts ----------
        st.markdown("---")
        st.subheader("Historical Evolution")

        dates = [r["created_at"][:16].replace("T", " ") for r in history_rows]
        accuracies_series = [r["avg_tactical_accuracy"] for r in history_rows]
        leaks_series = [r["avg_leaks_per_match"] for r in history_rows]
        elixir_series = [r["total_elixir_wasted"] for r in history_rows]

        chart_col_a, chart_col_b = st.columns(2)

        # Chart 1: Tactical Accuracy
        with chart_col_a:
            st.markdown("**Average Tactical Accuracy per Session**")
            fig_acc, ax_acc = plt.subplots(figsize=(5.5, 3.5), dpi=110)
            fig_acc.patch.set_facecolor(_bg_fig)
            ax_acc.set_facecolor(_bg_ax)

            x_idx = list(range(len(dates)))
            x_arr = [float(i) for i in x_idx]

            ax_acc.plot(x_idx, accuracies_series, color="#38bdf8", linewidth=2.5,
                        marker="o", markersize=6, markerfacecolor="#0ea5e9",
                        markeredgecolor="white", markeredgewidth=1.2, zorder=5,
                        label="Accuracy per session")

            # Shaded fill beneath curve
            ax_acc.fill_between(x_idx, accuracies_series, alpha=0.15, color="#38bdf8")

            # Trendline (linear regression) + +/-1 sigma band
            if len(x_arr) >= 3:
                import numpy as _np
                _coeffs = _np.polyfit(x_arr, accuracies_series, 1)
                _trend  = _np.polyval(_coeffs, x_arr)
                _sigma  = float(_np.std([a - t for a, t in zip(accuracies_series, _trend)]))
                ax_acc.plot(x_idx, _trend, color="#f59e0b", linewidth=1.8,
                            linestyle="-.", zorder=4, label=f"Trend ({_coeffs[0]:+.1f}%/sess)")
                ax_acc.fill_between(x_idx,
                                    [t - _sigma for t in _trend],
                                    [t + _sigma for t in _trend],
                                    alpha=0.12, color="#f59e0b", label=f"+/-1 sigma ({_sigma:.1f}%)")

            # Reference line: meta average (75%)
            ax_acc.axhline(75.0, color="#64748b", linestyle="--", linewidth=1.0,
                           alpha=0.7, label="Meta Ref: 75%")

            # Best point annotation
            if accuracies_series:
                best_idx = accuracies_series.index(max(accuracies_series))
                ax_acc.annotate(
                    f"Max: {max(accuracies_series):.1f}%",
                    (best_idx, max(accuracies_series)),
                    textcoords="offset points", xytext=(0, 10),
                    color="#6ee7b7", fontsize=8.5, ha="center", weight="bold"
                )

            ax_acc.set_xticks(x_idx)
            ax_acc.set_xticklabels(
                [d[-5:] if len(d) >= 5 else d for d in dates],
                rotation=35, ha="right", fontsize=7, color=_col_tick
            )
            ax_acc.set_yticks(range(0, 105, 10))
            ax_acc.tick_params(axis="y", colors=_col_tick, labelsize=8)
            ax_acc.set_ylim(0, 105)
            ax_acc.set_ylabel("Accuracy (%)", color=_col_text, fontsize=9)
            ax_acc.set_xlabel("Session", color=_col_text, fontsize=9)
            ax_acc.legend(facecolor=_bg_ax, edgecolor=_col_grid,
                          labelcolor=_col_text, fontsize=7.5)
            ax_acc.grid(color=_col_grid, linestyle=":", linewidth=0.5, alpha=0.6)
            ax_acc.spines["bottom"].set_color(_col_spine)
            ax_acc.spines["left"].set_color(_col_spine)
            ax_acc.spines["top"].set_visible(False)
            ax_acc.spines["right"].set_visible(False)

            plt.tight_layout()
            st.pyplot(fig_acc)

        # Chart 2: Elixir Leaks
        with chart_col_b:
            st.markdown("**Average Elixir Leaks per Match**")
            fig_leak, ax_leak = plt.subplots(figsize=(5.5, 3.5), dpi=110)
            fig_leak.patch.set_facecolor(_bg_fig)
            ax_leak.set_facecolor(_bg_ax)

            bar_colors = ["#ef4444" if v > 1.5 else "#f97316" if v > 0.8 else "#22c55e"
                          for v in leaks_series]
            bars = ax_leak.bar(x_idx, leaks_series, color=bar_colors, alpha=0.85,
                               edgecolor="white", linewidth=0.6, zorder=4)

            # Overlay: total elixir wasted (secondary axis)
            ax_leak2 = ax_leak.twinx()
            ax_leak2.plot(x_idx, elixir_series, color="#a78bfa", linewidth=2.0,
                          marker="D", markersize=5.5, markerfacecolor="#7c3aed",
                          markeredgecolor="white", markeredgewidth=1.0,
                          linestyle="--", label="Total elixir wasted", zorder=5)
            ax_leak2.set_ylabel("Total Elixir Wasted", color="#a78bfa", fontsize=8)
            ax_leak2.tick_params(axis="y", colors="#a78bfa", labelsize=7.5)
            ax_leak2.spines["right"].set_color("#7c3aed")
            ax_leak2.spines["top"].set_visible(False)
            ax_leak2.spines["left"].set_visible(False)
            ax_leak2.spines["bottom"].set_visible(False)

            # Labels above each bar
            bar_text_color = "#1e293b" if _theme_base == "light" else "white"
            for bar_rect, val in zip(bars, leaks_series):
                if val > 0:
                    ax_leak.text(
                        bar_rect.get_x() + bar_rect.get_width() / 2,
                        bar_rect.get_height() + 0.03,
                        f"{val:.1f}",
                        ha="center", va="bottom", color=bar_text_color,
                        fontsize=7.5, weight="bold"
                    )

            ax_leak.set_xticks(x_idx)
            ax_leak.set_xticklabels(
                [d[-5:] if len(d) >= 5 else d for d in dates],
                rotation=35, ha="right", fontsize=7, color=_col_tick
            )
            ax_leak.tick_params(axis="y", colors=_col_tick, labelsize=8)
            ax_leak.set_ylabel("Avg Leaks / Match", color=_col_text, fontsize=9)
            ax_leak.set_xlabel("Session", color=_col_text, fontsize=9)
            ax_leak.grid(axis="y", color=_col_grid, linestyle=":", linewidth=0.5, alpha=0.5)
            ax_leak.spines["bottom"].set_color(_col_spine)
            ax_leak.spines["left"].set_color(_col_spine)
            ax_leak.spines["top"].set_visible(False)
            ax_leak.spines["right"].set_visible(False)

            from matplotlib.patches import Patch
            legend_elems = [
                Patch(facecolor="#22c55e", label="Optimal (< 0.8)"),
                Patch(facecolor="#f97316", label="Moderate (0.8-1.5)"),
                Patch(facecolor="#ef4444", label="Critical (> 1.5)"),
            ]
            ax_leak.legend(handles=legend_elems, facecolor=_bg_ax, edgecolor=_col_grid,
                           labelcolor=_col_text, fontsize=7.5, loc="upper left")

            plt.tight_layout()
            st.pyplot(fig_leak)


        # ---------- Selected Session Detail ----------
        st.markdown("---")
        st.subheader("Session Detail")
        selected_session_id = st.selectbox(
            "Select a session to view its full report:",
            options=[r["id"] for r in history_rows],
            format_func=lambda sid: next(
                (f"#{r['id']} — {r['session_label']} ({r['created_at'][:10]})" for r in history_rows if r["id"] == sid),
                str(sid)
            ),
            key="tab4_session_selector"
        )
        selected_session = next((r for r in history_rows if r["id"] == selected_session_id), None)
        if selected_session:
            detail_c1, detail_c2, detail_c3, detail_c4 = st.columns(4)
            detail_c1.metric("Tactical Accuracy", f"{selected_session['avg_tactical_accuracy']:.1f}%")
            detail_c2.metric("Blunders", selected_session["total_blunders"])
            detail_c3.metric("Elixir Leaks", selected_session["total_leaks"])
            detail_c4.metric("Elixir Wasted", f"{selected_session['total_elixir_wasted']:.2f} elixir")

            try:
                full_report = json.loads(selected_session["report_json"])
                with st.expander("View Full JSON Report", expanded=False):
                    st.json(full_report)
            except Exception:
                pass

        # ---------- Export Full History ----------
        st.markdown("---")
        if st.button("Export Full History as JSON", key="tab4_export_btn"):
            export_json = json.dumps(
                [json.loads(r["report_json"]) if r.get("report_json") else {} for r in history_rows],
                indent=2, ensure_ascii=False
            )
            st.download_button(
                label="Download clash_audit_history.json",
                data=export_json.encode("utf-8"),
                file_name="clash_audit_history.json",
                mime="application/json",
                key="tab4_download_btn"
            )


# ==============================================================================
# TAB 5: BOT, AI AGENT & CHEAT FORENSICS (FAIR PLAY ENGINE)
# ==============================================================================
with tab_anticheat:
    st.markdown(
        """
        <div style="background: linear-gradient(135deg, rgba(15, 23, 42, 0.94) 0%, rgba(30, 41, 59, 0.88) 100%); border: 1px solid rgba(6, 182, 212, 0.3); border-radius: 12px; padding: 16px 20px; margin-bottom: 16px; box-shadow: 0 4px 18px rgba(0,0,0,0.35);">
            <div style="font-size: 1.3rem; font-weight: 800; color: #ffffff; letter-spacing: -0.01em;">
                Forensic Detector for AI Accounts, Ladder Bots & External Overlays
            </div>
            <div style="font-size: 0.84rem; color: #94a3b8; margin-top: 4px;">
                Audits biometric deployment telemetry (inter-arrival Coefficient of Variation, Shannon Spatial Entropy, sub-human reaction latency, elixir leakage, and organic social footprint) to distinguish human players from AI agents or cycle-tracking scripts.
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    if AICheatIntegrityDetector is not None:
        opp_name_act = active_battle.get("opponent", {}).get("name", "Active Opponent")
        opp_tag_act = active_battle.get("opponent", {}).get("tag", "#OPP")

        ac_scope_mode = st.radio(
            "Anti-Cheat Forensic Analysis Scope:",
            [
                "Full Profile & History Audit (6 Vectors + battleTime)",
                "Isolated Single Match Forensic Audit",
                "Global Top Scan (Top 1000+ for Supercell Fair Play)",
                "Continuous Season Tracking (Top 10,000 Deduplicated)"
            ],
            horizontal=True,
            key="ac_audit_scope_radio"
        )

        if "Global Top" in ac_scope_mode:
            st.markdown("#### Global Top Leaderboard Scan — Current Path of Legends Season")
            st.caption("Exclusively audits current-season Path of Legends matches (/v1/players/{tag} and battlelog): robotic elixirLeaked precision, unbroken back-to-back chains, seasonal Elo jumps, auto-derank scripts, and pairwise win-trading (no lifetime stat contamination).")

            if GlobalLeaderboardAIScanner is None:
                st.info("GlobalLeaderboardAIScanner module unavailable.")
            else:
                ws_dir = os.path.dirname(os.path.abspath(__file__))
                report_json_path = os.path.join(ws_dir, "global_ai_scan_report.json")
                report_csv_path = os.path.join(ws_dir, "supercell_fairplay_escalation.csv")
                report_md_path = os.path.join(ws_dir, "supercell_fairplay_report.md")

                col_run1, col_run2, col_run3 = st.columns([1.2, 1.0, 1.8])
                with col_run1:
                    scan_target_count = st.selectbox(
                        "Global Top Sample Size:",
                        [1000, 1500, 2000, 100, 50],
                        index=0,
                        key="global_scan_size_select"
                    )
                with col_run2:
                    expand_opps_flag = st.checkbox(
                        "Expand >1000 via PoL Opponents",
                        value=(scan_target_count > 1000),
                        key="global_scan_expand_cb"
                    )
                with col_run3:
                    st.markdown("<div style='height: 26px;'></div>", unsafe_allow_html=True)
                    launch_scan_btn = st.button(
                        f"Run Live Scan (Top {scan_target_count})",
                        use_container_width=True,
                        key="global_scan_launch_btn"
                    )

                if launch_scan_btn:
                    if not active_token:
                        st.error("A valid Supercell API token with an authorized IP is required to scan the Global Top.")
                    else:
                        prog_bar = st.progress(0.0, text="Fetching official Path of Legends Global Leaderboard...")
                        scanner = GlobalLeaderboardAIScanner(
                            api_key=active_token,
                            db_path=os.path.join(ws_dir, "global_ai_scan.db"),
                            requests_per_sec=16.0
                        )

                        def _ui_progress(done_n: int, total_n: int, tiers_map: dict):
                            frac = min(1.0, done_n / max(1, total_n))
                            prog_bar.progress(
                                frac,
                                text=f"Scanning Global Top: {done_n}/{total_n} players | Preliminary CRITICAL: {tiers_map.get('CRITICAL', 0)}"
                            )

                        scan_out = scanner.scan_global_top(
                            max_players=int(scan_target_count),
                            workers=8,
                            expand_opponents=expand_opps_flag,
                            resume=True,
                            progress_callback=_ui_progress
                        )
                        if scan_out.get("error"):
                            st.error(scan_out["error"])
                        else:
                            GlobalLeaderboardAIScanner.export_supercell_reports(scan_out, output_dir=ws_dir)
                            st.session_state["global_ai_scan_cache"] = scan_out
                            prog_bar.progress(1.0, text=f"Scan complete: {scan_out.get('cohort_size', 0)} profiles audited.")
                            st.success(f"Scan finished in {scan_out.get('elapsed_seconds', 0)}s. Supercell Fair Play reports updated.")

                # Load existing batch report from disk or session_state
                global_data = st.session_state.get("global_ai_scan_cache")
                if global_data is None and os.path.exists(report_json_path):
                    try:
                        with open(report_json_path, "r", encoding="utf-8") as fr:
                            global_data = json.load(fr)
                    except Exception:
                        global_data = None

                if global_data and global_data.get("players"):
                    tc = global_data.get("tier_counts", {})
                    cc = global_data.get("category_counts", {})
                    bl = global_data.get("baselines", {})
                    st.caption(
                        f"**Last Scan:** `{global_data.get('scan_timestamp_utc', 'N/A')}` | "
                        f"**Season:** `{global_data.get('season_id', 'Current')}` | "
                        f"**Cohort:** `{global_data.get('cohort_size', 0)}` players | "
                        f"**Median PoL Leak:** `{bl.get('median_elixir_leaked', 'N/A')} elixir` | "
                        f"**Median B2B Chain:** `{bl.get('median_unbroken_chain', 'N/A')}` | "
                        f"**Median B2B Requeue:** `{bl.get('median_b2b_requeue_pct', 'N/A')}%`"
                    )
                    if cc:
                        st.caption(
                            f"**Detected Categories:** AI Bot Candidates=`{cc.get('AI_BOT_CANDIDATE', 0)}` | "
                            f"Auto-Derank Scripts=`{cc.get('AUTO_DERANK_OR_SCRIPT', 0)}` | "
                            f"Win-Trading=`{cc.get('PAIRWISE_WINTRADING', 0)}` | "
                            f"Seasonal Spikes=`{cc.get('SEASONAL_SPIKE_OUTLIER', 0)}`"
                        )

                    gk1, gk2, gk3, gk4 = st.columns(4)
                    gk1.metric("CRITICAL (Direct Escalation)", int(tc.get("CRITICAL", 0)))
                    gk2.metric("SUSPICIOUS (Watchlist)", int(tc.get("SUSPICIOUS", 0)))
                    gk3.metric("WATCHLIST (Minor Outlier)", int(tc.get("WATCHLIST", 0)))
                    gk4.metric("CLEAN (Organic Human)", int(tc.get("CLEAN", 0)))

                    # Direct download for Supercell Fair Play reports
                    st.markdown("**Official Export for Supercell Fair Play:**")
                    dl_g1, dl_g2, dl_g3 = st.columns(3)
                    if os.path.exists(report_csv_path):
                        with dl_g1:
                            with open(report_csv_path, "rb") as f_csv:
                                st.download_button(
                                    "Download Escalation CSV (.csv)",
                                    data=f_csv.read(),
                                    file_name="supercell_fairplay_escalation.csv",
                                    mime="text/csv",
                                    use_container_width=True,
                                    key="dl_global_csv"
                                )
                    if os.path.exists(report_md_path):
                        with dl_g2:
                            with open(report_md_path, "rb") as f_md:
                                st.download_button(
                                    "Download Supercell Report (.md)",
                                    data=f_md.read(),
                                    file_name="supercell_fairplay_report.md",
                                    mime="text/markdown",
                                    use_container_width=True,
                                    key="dl_global_md"
                                )
                    if os.path.exists(report_json_path):
                        with dl_g3:
                            with open(report_json_path, "rb") as f_js:
                                st.download_button(
                                    "Download Full Telemetry (.json)",
                                    data=f_js.read(),
                                    file_name="global_ai_scan_report.json",
                                    mime="application/json",
                                    use_container_width=True,
                                    key="dl_global_json"
                                )

                    st.markdown("---")
                    flt_c1, flt_c2, flt_c3 = st.columns([1.4, 1.0, 1.2])
                    with flt_c1:
                        tier_filter = st.multiselect(
                            "Filter by Risk Tier:",
                            ["CRITICAL", "SUSPICIOUS", "WATCHLIST", "CLEAN"],
                            default=["CRITICAL", "SUSPICIOUS", "WATCHLIST"],
                            key="global_tier_filter"
                        )
                    with flt_c2:
                        min_risk_val = st.slider(
                            "Minimum AI Risk Score:",
                            min_value=0.0, max_value=95.0, value=32.0, step=2.0,
                            key="global_min_risk_slider"
                        )
                    with flt_c3:
                        search_global_q = st.text_input(
                            "Search Name or Tag in Cohort:",
                            value="",
                            placeholder="e.g. #20PURRGR2 or name...",
                            key="global_search_q"
                        ).strip().lower()

                    all_players_g = global_data.get("players", [])
                    filtered_g = [
                        p for p in all_players_g
                        if (not tier_filter or p.get("risk_tier") in tier_filter)
                        and float(p.get("final_ai_risk_score", 0.0)) >= min_risk_val
                        and (
                            not search_global_q
                            or search_global_q in str(p.get("name", "")).lower()
                            or search_global_q in str(p.get("tag", "")).lower()
                        )
                    ]

                    st.subheader(f"Detected Profiles ({len(filtered_g)} filtered results — uncapped)")
                    if filtered_g:
                        table_rows = [
                            {
                                "Rank": p.get("rank"),
                                "Tag": p.get("tag"),
                                "Player": p.get("name"),
                                "Elo": p.get("elo_rating"),
                                "Category": p.get("detection_category", "-"),
                                "Tier": p.get("risk_tier"),
                                "AI Risk": p.get("final_ai_risk_score"),
                                "Season PoL": p.get("season_pol_matches", p.get("matches_analyzed", 0)),
                                "Mean Leak": p.get("mean_elixir_leaked"),
                                "B2B Chain": p.get("longest_unbroken_chain", 0),
                                "Requeue %": p.get("b2b_requeue_pct", 0.0),
                                "Elo Jump": p.get("elo_jump_vs_last", 0),
                                "Primary Evidence": " | ".join(p.get("evidence_flags", [])[:2])
                            }
                            for p in filtered_g
                        ]
                        st.dataframe(table_rows, use_container_width=True)

                        # Anomaly Scatter Plot + Forensic Inspector
                        col_scat, col_insp = st.columns([1.2, 1.0])
                        with col_scat:
                            st.subheader("Cohort Map: Elixir Leak vs Consecutive PoL Chain")
                            fig_sc, ax_sc = plt.subplots(figsize=(6.4, 3.8), facecolor="#0f172a")
                            ax_sc.set_facecolor("#0f172a")
                            tier_colors = {
                                "CLEAN": "#10b981",
                                "WATCHLIST": "#38bdf8",
                                "SUSPICIOUS": "#f59e0b",
                                "CRITICAL": "#ef4444"
                            }
                            for tr_name, tr_col in tier_colors.items():
                                pts = [p for p in all_players_g if p.get("risk_tier") == tr_name]
                                if pts:
                                    ax_sc.scatter(
                                        [p.get("mean_elixir_leaked", 0.0) for p in pts],
                                        [p.get("longest_unbroken_chain", p.get("active_hours_24h", 0)) for p in pts],
                                        c=tr_col,
                                        label=f"{tr_name} ({len(pts)})",
                                        alpha=0.82 if tr_name != "CLEAN" else 0.35,
                                        s=42 if tr_name in ("CRITICAL", "SUSPICIOUS") else 18,
                                        edgecolors="white" if tr_name == "CRITICAL" else "none",
                                        linewidths=0.6
                                    )
                            ax_sc.set_xlabel("Mean Current-Season PoL Elixir Leak (Elixir)", color="#94a3b8", fontsize=8.5)
                            ax_sc.set_ylabel("Unbroken Consecutive PoL Chain (Matches)", color="#94a3b8", fontsize=8.5)
                            ax_sc.tick_params(colors="#94a3b8", labelsize=8)
                            ax_sc.spines["top"].set_visible(False)
                            ax_sc.spines["right"].set_visible(False)
                            ax_sc.spines["bottom"].set_color("#334155")
                            ax_sc.spines["left"].set_color("#334155")
                            ax_sc.grid(True, color="#1e293b", linestyle="--", alpha=0.5)
                            ax_sc.legend(facecolor="#0f172a", edgecolor="#334155", labelcolor="#f8fafc", fontsize=7.5)
                            plt.tight_layout()
                            st.pyplot(fig_sc)

                        with col_insp:
                            st.subheader("Individual Dossier Inspector")
                            inspect_opts = [
                                f"#{p['rank']} | {p['name']} ({p['tag']}) — {p.get('detection_category', p['risk_tier'])} [{p['risk_tier']} {p['final_ai_risk_score']}%]"
                                for p in filtered_g
                            ]
                            sel_insp_idx = st.selectbox(
                                "Inspect selected account:",
                                range(len(inspect_opts)),
                                format_func=lambda i: inspect_opts[i],
                                key="global_inspector_select"
                            )
                            insp_p = filtered_g[sel_insp_idx]
                            st.markdown(
                                f"**Account:** `{insp_p['tag']}` ({insp_p['name']}) | **Clan:** {insp_p.get('clan_name', 'N/A')} | **Elo:** `{insp_p.get('elo_rating', 0)}`"
                            )
                            sig_dict = insp_p.get("signals", {})
                            for s_k, s_v in sig_dict.items():
                                st.caption(f"• **{s_k}:** `{s_v}/100`")
                            st.markdown("**Server-Verified Evidence:**")
                            for ev_f in insp_p.get("evidence_flags", []):
                                st.warning(ev_f)
                    else:
                        st.info("No player matches the active filter. Lower the minimum risk threshold to view the full cohort.")
                else:
                    st.info("No `global_ai_scan_report.json` file exists in this directory yet. Click the button above or run `python scan_top_global_ai.py --max-players 1000`.")

        elif "Top 10,000" in ac_scope_mode:
            st.markdown("#### Full-Season Longitudinal Tracking (Top 10,000 Deduplicated)")
            st.caption("Accumulates unique Path of Legends matches in SQLite WAL throughout the season (second-precision UTC composite key) to catch sustained AI agents, 48h marathons, Auto-Derank scripts, and Win-Trading before season close.")

            if SeasonLongAITracker is None:
                st.info("SeasonLongAITracker module unavailable.")
            else:
                ws_dir = os.path.dirname(os.path.abspath(__file__))
                db_10k_path = os.path.join(ws_dir, "season_ai_tracker.db")
                st_tracker = SeasonLongAITracker(api_key=active_token, db_path=db_10k_path, requests_per_sec=18.0)
                avail_seasons = st_tracker.list_available_seasons()
                sel_sid_10k = st.selectbox(
                    "Season recorded in DB:",
                    avail_seasons,
                    index=0,
                    key="season_10k_selector"
                )
                ov_10k = st_tracker.get_db_overview(season_id=sel_sid_10k)
                cur_sid = ov_10k["season_id"]

                sk1, sk2, sk3, sk4 = st.columns(4)
                sk1.metric("Selected Season", cur_sid)
                sk2.metric("Accounts Tracked", f"{ov_10k['players_tracked']:,}")
                sk3.metric("Unique PoL Matches", f"{ov_10k['unique_matches_stored']:,}")
                sk4.metric("Duplicates Blocked", f"{ov_10k['total_duplicates_blocked']:,}")

                act_c1, act_c2, act_c3 = st.columns(3)
                with act_c1:
                    run_prio_btn = st.button("Priority Sweep (Top 1000 + Watchlist)", use_container_width=True, key="btn_10k_prio")
                with act_c2:
                    run_eval_btn = st.button("Recalibrate & Export Supercell Package", use_container_width=True, key="btn_10k_export")
                with act_c3:
                    st.caption("For automated 10,000-player sweeps run `python -u track_season_top10k.py --daemon` in the background.")

                if run_prio_btn:
                    if not active_token:
                        st.error("A valid Supercell API token with an authorized IP is required.")
                    else:
                        pbar_10k = st.progress(0.0, text="Starting deduplicated priority sweep...")
                        def _cb_10k(dn, tot, nw, dp):
                            pbar_10k.progress(min(1.0, dn / max(1, tot)), text=f"Polling {dn}/{tot} | New={nw} | Duplicates blocked={dp}")
                        rep_10k = st_tracker.run_sweep(max_players=1000, workers=8, priority_only=True, progress_callback=_cb_10k)
                        if rep_10k.get("error"):
                            st.error(rep_10k["error"])
                        else:
                            active_sid = str(rep_10k.get("season_id") or cur_sid)
                            out_10k = os.path.join(ws_dir, "season_reports", active_sid)
                            st_tracker.export_end_of_season_package(season_id=active_sid, output_dir=out_10k, report=rep_10k)
                            st.session_state["season_10k_report"] = rep_10k
                            st.session_state["season_10k_report_sid"] = active_sid
                            st.success(f"Priority sweep completed ({active_sid}): {rep_10k.get('last_sweep_new_matches', 0)} new matches, {rep_10k.get('last_sweep_duplicates_blocked', 0)} duplicates blocked.")

                rep_10k = st.session_state.get("season_10k_report") if st.session_state.get("season_10k_report_sid") == cur_sid else None
                if run_eval_btn or (rep_10k is None and ov_10k["unique_matches_stored"] > 0):
                    rep_10k = st_tracker.evaluate_season_cohort(season_id=cur_sid)
                    out_10k = os.path.join(ws_dir, "season_reports", str(cur_sid))
                    st_tracker.export_end_of_season_package(season_id=cur_sid, output_dir=out_10k, report=rep_10k)
                    st.session_state["season_10k_report"] = rep_10k
                    st.session_state["season_10k_report_sid"] = cur_sid
                    if run_eval_btn:
                        st.success(f"End-of-season package exported to `season_reports/{cur_sid}/`.")

                if rep_10k and rep_10k.get("players"):
                    tc10 = rep_10k.get("tier_counts", {})
                    cc10 = rep_10k.get("category_counts", {})
                    st.caption(
                        f"**CRITICAL:** `{tc10.get('CRITICAL', 0)}` | **SUSPICIOUS:** `{tc10.get('SUSPICIOUS', 0)}` | "
                        f"**AI_BOT:** `{cc10.get('AI_BOT_CANDIDATE', 0)}` | **AUTO_DERANK:** `{cc10.get('AUTO_DERANK_OR_SCRIPT', 0)}` | "
                        f"**WINTRADE:** `{cc10.get('PAIRWISE_WINTRADING', 0)}`"
                    )

                    pkg_dir = os.path.join(ws_dir, "season_reports", str(cur_sid))
                    csv_10k = os.path.join(pkg_dir, f"supercell_season_{cur_sid}_escalation.csv")
                    md_10k = os.path.join(pkg_dir, f"supercell_season_{cur_sid}_report.md")
                    json_10k = os.path.join(pkg_dir, f"supercell_season_{cur_sid}_full.json")
                    d10_1, d10_2, d10_3 = st.columns(3)
                    if os.path.exists(csv_10k):
                        with d10_1:
                            with open(csv_10k, "rb") as fc10:
                                st.download_button("Download Season CSV (.csv)", fc10.read(), file_name=os.path.basename(csv_10k), mime="text/csv", use_container_width=True, key="dl_10k_csv")
                    if os.path.exists(md_10k):
                        with d10_2:
                            with open(md_10k, "rb") as fm10:
                                st.download_button("Download Season Report (.md)", fm10.read(), file_name=os.path.basename(md_10k), mime="text/markdown", use_container_width=True, key="dl_10k_md")
                    if os.path.exists(json_10k):
                        with d10_3:
                            with open(json_10k, "rb") as fj10:
                                st.download_button("Download Full JSON (.json)", fj10.read(), file_name=os.path.basename(json_10k), mime="application/json", use_container_width=True, key="dl_10k_json")

                    tier_10k_filter = st.multiselect(
                        "Filter Risk Tier (Season 10k):",
                        ["CRITICAL", "SUSPICIOUS", "WATCHLIST", "CLEAN"],
                        default=["CRITICAL", "SUSPICIOUS"],
                        key="season_10k_tier_filter"
                    )
                    shown_10k = [p for p in rep_10k["players"] if not tier_10k_filter or p.get("risk_tier") in tier_10k_filter]
                    st.write(f"**Detected Accounts ({len(shown_10k)} uncapped):**")
                    st.dataframe(
                        [
                            {
                                "Rank": p.get("rank"),
                                "Tag": p.get("tag"),
                                "Player": p.get("name"),
                                "Peak Elo": p.get("peak_elo", p.get("elo_rating")),
                                "Tier": p.get("risk_tier"),
                                "Category": p.get("detection_category"),
                                "Hard Trigger": p.get("hard_violation_tag") or "-",
                                "AI Risk": p.get("final_ai_risk_score"),
                                "Unique PoL": p.get("unique_matches_tracked"),
                                "Mean Leak": p.get("mean_elixir_leaked"),
                                "24h / 48h": f"{p.get('active_hours_24h', 0)}h / {p.get('active_hours_48h', 0)}h",
                                "Evidence": " | ".join(p.get("evidence_flags", [])[:2])
                            }
                            for p in shown_10k
                        ],
                        use_container_width=True
                    )
                else:
                    st.info("The longitudinal repository `season_ai_tracker.db` has no recorded matches yet. Run a sweep or launch `track_season_top10k.py --daemon`.")

        elif "Single Match" in ac_scope_mode:
            st.markdown("#### Isolated Single Match Forensic Audit (No Account Social Bias)")
            st.caption("Evaluates strictly intra-match telemetry for a specific battle: inter-arrival cadence regularity, spatial rigidity, sub-human reaction latency with Human Predict exemption, and blind elixir punishes.")

            single_match_sources = []
            for idx_b, b_item in enumerate(recent_battles):
                b_opp = b_item.get("opponent", {}).get("name", "Opponent")
                single_match_sources.append((f"Match #{idx_b+1} from Active Profile: {b_item.get('result', '')} vs {b_opp}", b_item, player_profile.get("name", "Player")))
            single_match_sources.append(("Forensic Benchmark Match 1: AI Bot (bot_sim_1 vs AlphaRoyale_Bot_094)", AICheatIntegrityDetector.BENCHMARK_SUSPECT_PROFILES["RL_BOT_AGENT_V4"]["battles"][0], "AlphaRoyale_Bot_094"))
            single_match_sources.append(("Forensic Benchmark Match 2: Auto-Punish Overlay (ovr_sim_1 vs MacroPrecision_X)", AICheatIntegrityDetector.BENCHMARK_SUSPECT_PROFILES["OVERLAY_SCRIPT_SUSPECT"]["battles"][0], "MacroPrecision_X"))

            col_sm1, col_sm2 = st.columns([2, 1])
            with col_sm1:
                sel_sm_idx = st.selectbox(
                    "Choose individual match to audit:",
                    range(len(single_match_sources)),
                    format_func=lambda i: single_match_sources[i][0],
                    key="ac_single_match_selector"
                )
            with col_sm2:
                sm_actor_choice = st.selectbox(
                    "Subject inside match:",
                    ["Both Players (Side-by-Side Comparison)", "Primary Player Only", "Opponent Only"],
                    key="ac_single_actor_selector"
                )

            _, chosen_battle_sm, chosen_pname_sm = single_match_sources[sel_sm_idx]
            sm_target_arg = "both" if "Both" in sm_actor_choice else ("user" if "Primary" in sm_actor_choice else "opponent")
            sm_res = AICheatIntegrityDetector.analyze_single_match_integrity(
                chosen_battle_sm,
                audit_target=sm_target_arg,
                player_name=chosen_pname_sm
            )
            st.session_state["last_single_match_anticheat"] = sm_res

            def _render_single_side_card(rep: Dict[str, Any], label_prefix: str):
                p_bot = rep["bot_probability_pct"]
                r_lvl = rep["risk_level"]
                bg_c = "rgba(239, 68, 68, 0.16)" if r_lvl == "CRITICAL" else ("rgba(245, 158, 11, 0.16)" if r_lvl == "MODERATE" else "rgba(16, 185, 129, 0.16)")
                bd_c = "#ef4444" if r_lvl == "CRITICAL" else ("#f59e0b" if r_lvl == "MODERATE" else "#10b981")
                tx_c = "#f87171" if r_lvl == "CRITICAL" else ("#fbbf24" if r_lvl == "MODERATE" else "#34d399")

                st.markdown(
                    f"""
                    <div style="background: {bg_c}; border: 1px solid {bd_c}; border-radius: 10px; padding: 14px 16px; margin-bottom: 10px;">
                        <div style="font-family: 'JetBrains Mono', monospace; font-size: 0.72rem; color: {tx_c}; font-weight: 700;">
                            {label_prefix}: {rep['target_name']} ({rep['target_tag']})
                        </div>
                        <div style="font-size: 1.05rem; font-weight: 800; color: #ffffff; margin-top: 3px;">
                            {rep['verdict']} — <span style="color: {tx_c};">{p_bot:.1f}%</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )
                tm_s = rep["telemetry_metrics"]
                s_m1, s_m2, s_m3, s_m4 = st.columns(4)
                s_m1.metric("Cadence CV", f"{tm_s['cv_inter_arrival']:.2f}")
                s_m2.metric("Entropy (bits)", f"{tm_s['shannon_spatial_entropy_bits']:.2f}")
                s_m3.metric("Min Reaction", f"{tm_s['min_reaction_time_ms']:.0f} ms")
                s_m4.metric("Exempt Predicts", f"{tm_s.get('human_predicts_detected', 0)}")
                for f_line in rep.get("forensic_findings", []):
                    st.caption(f"• {f_line}")

            if sm_res.get("audit_mode") == "SINGLE_MATCH_BOTH":
                col_u_sm, col_o_sm = st.columns(2)
                with col_u_sm:
                    _render_single_side_card(sm_res["user_audit"], "PRIMARY PLAYER")
                with col_o_sm:
                    _render_single_side_card(sm_res["opponent_audit"], "OPPONENT")
            else:
                _render_single_side_card(sm_res, "AUDITED MATCH SUBJECT")

            st.markdown("---")
            st.subheader("Event-by-Event Forensic Match Log")
            ev_log = sm_res.get("event_forensic_log", [])
            if ev_log:
                formatted_log = [
                    {
                        "Second (t)": f"{row['t']:.2f}s",
                        "Actor": "Player" if row["actor"] == "user" else "Opponent",
                        "Card": row["card"],
                        "Coordinate (X, Y)": f"({row['tile'][0]}, {row['tile'][1]})",
                        "Response Latency": f"{row['reaction_ms']:.0f} ms" if row["reaction_ms"] is not None else "Initiative / N/A",
                        "Forensic Classification": row["classification"]
                    }
                    for row in ev_log
                ]
                st.dataframe(formatted_log, use_container_width=True)
            else:
                st.info("No deployment events recorded in this match to audit.")
        else:
            audit_mode_options = [
                f"Selected Player: {player_profile['name']} ({player_profile['tag']})",
                f"Active Battle Opponent: {opp_name_act} ({opp_tag_act})",
                "Forensic Case 1: Autonomous AI Agent / Ladder Bot (AlphaRoyale_Bot_094)",
                "Forensic Case 2: Elixir Overlay & Auto-Punish Suspect (MacroPrecision_X)",
                "Audit Another Player Live by Tag (#)"
            ]

            col_sel_ac, col_tag_ac = st.columns([2, 1])
            with col_sel_ac:
                selected_ac_mode = st.selectbox(
                    "Select subject or profile to audit:",
                    audit_mode_options,
                    key="ac_subject_selector"
                )

            ac_profile = player_profile
            ac_battles = recent_battles
            ac_target_flag = "user"

            if "Active Battle Opponent" in selected_ac_mode:
                ac_profile = player_profile
                ac_battles = [active_battle]
                ac_target_flag = "opponent"
            elif "Forensic Case 1" in selected_ac_mode:
                bench = AICheatIntegrityDetector.BENCHMARK_SUSPECT_PROFILES["RL_BOT_AGENT_V4"]
                ac_profile = bench["profile"]
                ac_battles = bench["battles"]
                ac_target_flag = "user"
            elif "Forensic Case 2" in selected_ac_mode:
                bench = AICheatIntegrityDetector.BENCHMARK_SUSPECT_PROFILES["OVERLAY_SCRIPT_SUSPECT"]
                ac_profile = bench["profile"]
                ac_battles = bench["battles"]
                ac_target_flag = "user"
            elif "Audit Another Player" in selected_ac_mode:
                with col_tag_ac:
                    custom_ac_tag = st.text_input(
                        "Player Tag to Audit:",
                        value="#2PP",
                        placeholder="e.g. #2PP, #8L9L9GL...",
                        key="ac_custom_tag_input"
                    )
                if custom_ac_tag.strip():
                    ac_profile, _ = tracker.get_player_profile(custom_ac_tag.strip(), api_key=active_token)
                    ac_battles = tracker.get_player_battles(custom_ac_tag.strip(), player_name=ac_profile["name"], api_key=active_token)
                    ac_target_flag = "user"

            ac_report = AICheatIntegrityDetector.analyze_player_integrity(
                ac_profile,
                ac_battles,
                audit_target=ac_target_flag
            )
            st.session_state["last_full_anticheat"] = ac_report

            # Forensic Verdict Banner
            prob_bot = ac_report["bot_probability_pct"]
            risk_lvl = ac_report["risk_level"]
            if risk_lvl == "CRITICAL":
                v_bg = "rgba(239, 68, 68, 0.16)"
                v_border = "#ef4444"
                v_color = "#f87171"
            elif risk_lvl == "MODERATE":
                v_bg = "rgba(245, 158, 11, 0.16)"
                v_border = "#f59e0b"
                v_color = "#fbbf24"
            else:
                v_bg = "rgba(16, 185, 129, 0.16)"
                v_border = "#10b981"
                v_color = "#34d399"

            st.markdown(
                f"""
                <div style="background: {v_bg}; border: 1px solid {v_border}; border-radius: 12px; padding: 16px 20px; margin-bottom: 18px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;">
                    <div>
                        <div style="font-family: 'JetBrains Mono', monospace; font-size: 0.76rem; color: {v_color}; font-weight: 700; text-transform: uppercase;">
                            FORENSIC INTEGRITY VERDICT — SUBJECT: {ac_report['target_name']} ({ac_report['target_tag']})
                        </div>
                        <div style="font-size: 1.25rem; font-weight: 800; color: #ffffff; margin-top: 4px;">
                            {ac_report['verdict']}
                        </div>
                    </div>
                    <div style="text-align: right;">
                        <div style="font-size: 0.75rem; color: #cbd5e1;">AI / Cheat Probability Index</div>
                        <div style="font-family: 'JetBrains Mono', monospace; font-size: 1.8rem; font-weight: 800; color: {v_color};">
                            {prob_bot:.1f}%
                        </div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True
            )

            # Key Biometric Metrics + battleTime session cadence
            tm = ac_report["telemetry_metrics"]
            sq = ac_report.get("session_queue_telemetry", {})
            m_c1, m_c2, m_c3, m_c4, m_c5, m_c6 = st.columns(6)
            m_c1.metric(
                "Cadence Variance (CV)",
                f"{tm['cv_inter_arrival']:.2f}",
                delta="Normal >= 0.35" if tm["cv_inter_arrival"] >= 0.35 else "Robotic (< 0.25)",
                delta_color="normal" if tm["cv_inter_arrival"] >= 0.35 else "inverse"
            )
            m_c2.metric(
                "Spatial Entropy (H)",
                f"{tm['shannon_spatial_entropy_bits']:.2f} bits",
                delta=f"{int(tm['normalized_spatial_entropy']*100)}% diversity"
            )
            m_c3.metric(
                "Min Reaction",
                f"{tm['min_reaction_time_ms']:.0f} ms",
                delta="Human (>= 280 ms)" if tm["min_reaction_time_ms"] >= 280 else "Sub-Human",
                delta_color="normal" if tm["min_reaction_time_ms"] >= 280 else "inverse"
            )
            m_c4.metric(
                "Exempt Predicts",
                f"{tm.get('human_predicts_detected', 0)}",
                delta="Proactive Filter"
            )
            m_c5.metric(
                "Blind Punishes",
                f"{tm['blind_punish_detections']}",
                delta="Clean" if tm["blind_punish_detections"] == 0 else "Overlay Suspect",
                delta_color="normal" if tm["blind_punish_detections"] == 0 else "inverse"
            )
            m_c6.metric(
                "Requeue battleTime",
                f"{sq.get('avg_queue_sec', 0.0):.1f}s" if sq.get("has_official_timestamps") else "No TS",
                delta="Human Tilt" if sq.get("tilt_detected") else ("Bot 24/7" if sq.get("queue_anomaly_score", 0) >= 65 else "Organic")
            )

            st.markdown("---")
            col_vec_chart, col_findings = st.columns([1.2, 1])

            with col_vec_chart:
                st.subheader("Breakdown Across 6 Forensic Anomaly Vectors")
                vecs = ac_report["vectors"]
                fig_ac, ax_ac = plt.subplots(figsize=(6.5, 3.8), facecolor="#0f172a")
                ax_ac.set_facecolor("#0f172a")

                labels_v = list(vecs.keys())
                values_v = list(vecs.values())
                y_pos = list(range(len(labels_v)))

                bar_cols_ac = [
                    "#ef4444" if v >= 65 else ("#f59e0b" if v >= 38 else "#10b981")
                    for v in values_v
                ]
                bars_ac = ax_ac.barh(y_pos, values_v, color=bar_cols_ac, height=0.55, edgecolor="white", linewidth=0.6)
                ax_ac.axvline(65.0, color="#ef4444", linestyle="--", linewidth=1.2, label="Critical Bot/AI Threshold (65%)")
                ax_ac.axvline(38.0, color="#f59e0b", linestyle=":", linewidth=1.0, label="Suspicion Threshold (38%)")

                ax_ac.set_yticks(y_pos)
                ax_ac.set_yticklabels(labels_v, color="#e2e8f0", fontsize=8.5, weight="bold")
                ax_ac.set_xlim(0, 105)
                ax_ac.set_xlabel("Non-Human Anomaly Level (0 - 100)", color="#94a3b8", fontsize=8.5)
                ax_ac.tick_params(axis="x", colors="#94a3b8", labelsize=8)
                ax_ac.invert_yaxis()
                ax_ac.spines["top"].set_visible(False)
                ax_ac.spines["right"].set_visible(False)
                ax_ac.spines["bottom"].set_color("#334155")
                ax_ac.spines["left"].set_color("#334155")
                ax_ac.grid(axis="x", color="#1e293b", linestyle="--", alpha=0.6)

                for bar_r, v_val in zip(bars_ac, values_v):
                    ax_ac.text(
                        min(98.0, v_val + 2.0),
                        bar_r.get_y() + bar_r.get_height() / 2.0,
                        f"{v_val:.1f}%",
                        va="center", ha="left", color="#f8fafc", fontsize=8, weight="bold"
                    )

                ax_ac.legend(loc="lower right", facecolor="#0f172a", edgecolor="#334155", labelcolor="#cbd5e1", fontsize=7.5)
                plt.tight_layout()
                st.pyplot(fig_ac)

            with col_findings:
                st.subheader("Technical Verdict & Biometric Evidence")
                for idx_f, f_txt in enumerate(ac_report["forensic_findings"], 1):
                    if any(kw in f_txt.lower() for kw in ("alert", "anomaly", "metronomic", "sub-human", "low spatial", "24/7", "robotic", "bot")):
                        st.warning(f"**Finding #{idx_f}:** {f_txt}")
                    else:
                        st.info(f"**Evidence #{idx_f}:** {f_txt}")

                st.caption(
                    "**Methodology Note:** Reinforcement-learning bots (RL-Bots) and farming scripts lack natural motor jitter when dragging cards on screen, requeue mechanically on `battleTime`, and operate accounts with zero clan donation activity across thousands of matches."
                )
    else:
        st.info("Integrity audit module unavailable.")


# ==============================================================================
# TAB 6: SNIPE ENGINE & COUNTER-ARCHETYPE RECOMMENDER
# ==============================================================================
with tab_snipe:
    st.markdown(
        """
        <div style="background: linear-gradient(135deg, rgba(15, 23, 42, 0.94) 0%, rgba(30, 41, 59, 0.88) 100%); border: 1px solid rgba(59, 130, 246, 0.35); border-radius: 12px; padding: 16px 20px; margin-bottom: 16px; box-shadow: 0 4px 18px rgba(0,0,0,0.35);">
            <div style="font-size: 1.3rem; font-weight: 800; color: #ffffff; letter-spacing: -0.01em;">
                Competitive Snipe Engine & Hard-Counter Deck Recommender
            </div>
            <div style="font-size: 0.84rem; color: #94a3b8; margin-top: 4px;">
                Scans the active deck and battle history of any target player, detects structural vulnerabilities in the 16-dimensional Card2Vec latent space, and simulates which archetypes and Tech cards maximize your win probability when sniping them.
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    if TacticalSnipeRecommender is not None and db and physics:
        snipe_engine = TacticalSnipeRecommender(db, physics)

        opp_info_snipe = active_battle.get("opponent", {})
        opp_name_s = opp_info_snipe.get("name", "Opponent")
        opp_tag_s = opp_info_snipe.get("tag", "#OPP")

        snipe_target_modes = [
            f"Sidebar Active Player: {player_profile['name']} ({player_profile['tag']})",
            f"Selected Battle Opponent: {opp_name_s} ({opp_tag_s})",
            "Search Specific Player by Tag or Name for Live Snipe",
            "Configure Opponent Deck Manually (Tournament / Duel)"
        ]

        col_snipe_sel, col_snipe_search = st.columns([2, 1])
        with col_snipe_sel:
            sel_snipe_mode = st.selectbox(
                "Select target player or deck to snipe:",
                snipe_target_modes,
                key="snipe_mode_selector"
            )

        target_prof_snipe = player_profile
        target_battles_snipe = recent_battles

        if "Selected Battle Opponent" in sel_snipe_mode:
            target_prof_snipe = {
                "name": opp_name_s,
                "tag": opp_tag_s,
                "trophies": active_battle.get("player_trophies", 9000),
                "towerTroop": opp_info_snipe.get("towerTroop", "Princess Tower"),
                "currentDeck": opp_info_snipe.get("deck", ["P.E.K.K.A", "Battle Ram", "Bandit", "Royal Ghost", "Electro Wizard", "Magic Archer", "Poison", "Zap"])
            }
            target_battles_snipe = []
        elif "Search Specific Player" in sel_snipe_mode:
            with col_snipe_search:
                snipe_query_tag = st.text_input(
                    "Target Tag or Name:",
                    value="#Y098V",
                    placeholder="e.g. #2PP, #Y098V, Ryley...",
                    key="snipe_custom_query_input"
                )
            if snipe_query_tag.strip():
                found_matches = tracker.search_players(snipe_query_tag.strip(), api_key=active_token)
                chosen_t = found_matches[0]["tag"] if found_matches else snipe_query_tag.strip()
                target_prof_snipe, _ = tracker.get_player_profile(chosen_t, api_key=active_token)
                target_battles_snipe = tracker.get_player_battles(chosen_t, player_name=target_prof_snipe["name"], api_key=active_token)
        elif "Configure Opponent Deck Manually" in sel_snipe_mode:
            all_cards_snipe = sorted(list(CARD_ICONS_AND_COSTS.keys()))
            default_manual_deck = ["Golem", "Baby Dragon", "Electro Dragon", "Mini P.E.K.K.A.", "Tornado", "Lightning", "Barbarian Barrel", "Lumberjack"]
            manual_target_deck = st.multiselect(
                "Select the 8 cards of the deck you want to counter:",
                options=all_cards_snipe,
                default=[c for c in default_manual_deck if c in all_cards_snipe][:8],
                key="snipe_manual_deck_select"
            )
            target_prof_snipe = {
                "name": "Custom Target",
                "tag": "#CUSTOM",
                "trophies": 9000,
                "towerTroop": "Princess Tower",
                "currentDeck": manual_target_deck if len(manual_target_deck) >= 4 else default_manual_deck
            }
            target_battles_snipe = []

        snipe_report = snipe_engine.generate_snipe_recommendations(
            target_profile=target_prof_snipe,
            target_battles=target_battles_snipe,
            user_current_deck=player_profile.get("currentDeck", [])
        )
        scouting = snipe_report["scouting_report"]

        # 1. Target Scouting Summary
        st.subheader(f"1. Target Intelligence & Scouting Breakdown: {snipe_report['target_name']} ({snipe_report['target_tag']})")
        sc1, sc2, sc3, sc4 = st.columns(4)
        sc1.metric("Detected Archetype", scouting["primary_archetype"], delta=f"{scouting['archetype_confidence_pct']}% confidence")
        sc2.metric("One-Trick Index (Predictability)", f"{scouting['one_trick_predictability_pct']}%", delta="Highly Predictable" if scouting["one_trick_predictability_pct"] >= 75 else "Rotates Decks")
        sc3.metric("Target Avg Elixir", f"{scouting['avg_elixir']} Elixir")
        sc4.metric("Target Tower Troop", snipe_report["target_tower_troop"])

        # Render target deck cards
        st.markdown("**Identified Target Active Deck:**")
        tgt_cols = st.columns(8)
        for idx_tc, tc_name in enumerate(scouting["target_deck"][:8]):
            _, tc_cost = CARD_ICONS_AND_COSTS.get(tc_name, ("", 3))
            with tgt_cols[idx_tc % 8]:
                st.markdown(
                    f"""
                    <div style="background: rgba(30, 41, 59, 0.85); border: 1px solid rgba(255,255,255,0.12); border-radius: 8px; padding: 8px 6px; text-align: center;">
                        <div style="font-size: 0.78rem; font-weight: 700; color: #f8fafc;">{tc_name}</div>
                        <div style="font-size: 0.70rem; color: #38bdf8; margin-top: 2px;">{tc_cost} Elixir</div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

        st.markdown("#### Structural Vulnerabilities Detected in Target Deck:")
        if scouting["weaknesses"]:
            w_cols = st.columns(min(3, len(scouting["weaknesses"])))
            for idx_w, w_item in enumerate(scouting["weaknesses"][:3]):
                with w_cols[idx_w % len(w_cols)]:
                    sev = w_item["severity"]
                    if sev == "CRITICAL":
                        st.error(f"**[{sev}] {w_item['vector']}**\n\n{w_item['detail']}")
                    elif sev == "HIGH":
                        st.warning(f"**[{sev}] {w_item['vector']}**\n\n{w_item['detail']}")
                    else:
                        st.info(f"**[{sev}] {w_item['vector']}**\n\n{w_item['detail']}")

        st.markdown("---")

        # 2. Top Recommended Snipe Decks & Archetypes
        st.subheader("2. Top Recommended Snipe Decks & Archetypes (Hard-Counters)")
        for rank_idx, counter_deck in enumerate(snipe_report["top_snipe_decks"][:3], 1):
            wr_val = counter_deck["expected_win_rate_pct"]
            with st.expander(
                f"Option #{rank_idx}: {counter_deck['name']} — Estimated Win Rate: {wr_val}% [{counter_deck['dominance_grade']}]",
                expanded=(rank_idx == 1)
            ):
                top_c1, top_c2, top_c3 = st.columns([2, 1, 1])
                top_c1.markdown(f"**Archetype:** `{counter_deck['archetype']}`")
                top_c2.markdown(f"**Ideal Tower Troop:** `{counter_deck['tower_troop']}`")
                top_c3.markdown(f"**Key Win Condition:** `{counter_deck['win_condition']}`")

                # Render the 8 snipe deck cards
                snipe_card_cols = st.columns(8)
                for idx_sc, sc_name in enumerate(counter_deck["cards"]):
                    _, sc_cost = CARD_ICONS_AND_COSTS.get(sc_name, ("", 3))
                    with snipe_card_cols[idx_sc % 8]:
                        st.markdown(
                            f"""
                            <div style="background: linear-gradient(180deg, rgba(6, 182, 212, 0.18) 0%, rgba(15, 23, 42, 0.9) 100%); border: 1px solid rgba(6, 182, 212, 0.4); border-radius: 8px; padding: 8px 6px; text-align: center; margin-bottom: 8px;">
                                <div style="font-size: 0.78rem; font-weight: 700; color: #ffffff;">{sc_name}</div>
                                <div style="font-size: 0.70rem; color: #67e8f9; margin-top: 2px;">{sc_cost} Elixir</div>
                            </div>
                            """,
                            unsafe_allow_html=True
                        )

                col_why, col_plan = st.columns(2)
                with col_why:
                    st.markdown("**Why it crushes the target deck:**")
                    for r_txt in counter_deck["snipe_reasons"]:
                        st.write(f"• {r_txt}")
                    if counter_deck["favorable_physical_duels"]:
                        st.markdown("**Favorable 1v1 Physics Interactions:**")
                        for d_txt in counter_deck["favorable_physical_duels"]:
                            st.caption(f"• {d_txt}")

                with col_plan:
                    gp = counter_deck["tactical_gameplan"]
                    st.markdown("**Step-by-Step Tactical Gameplan:**")
                    st.info(
                        f"**Single Elixir (1x):** {gp['single_elixir_plan']}\n\n"
                        f"**Double/Triple Elixir (2x/3x):** {gp['double_elixir_plan']}\n\n"
                        f"**Golden Cycle Rule:** {gp['key_card_to_track']}"
                    )

        st.markdown("---")

        # 3. Tech Card Injector for Current Deck
        st.subheader("3. Surgical Adaptation (Tech Card Swaps for Your Current Deck)")
        st.caption("If you prefer to keep your current deck rather than switching archetypes, make one of these targeted swaps to flip the matchup:")
        if snipe_report["tech_card_swaps"]:
            tech_cols = st.columns(len(snipe_report["tech_card_swaps"]))
            for idx_t, swap in enumerate(snipe_report["tech_card_swaps"]):
                with tech_cols[idx_t]:
                    st.success(
                        f"**Tech Swap #{idx_t+1} ({swap['win_rate_boost']} Win Rate)**\n\n"
                        f"• **Remove:** `{swap['remove_card']}`\n\n"
                        f"• **Inject:** `{swap['add_tech_card']}`\n\n"
                        f"• **Impact:** {swap['tactical_reason']}"
                    )

        st.markdown("---")

        # 4. Optimal Target Ban Recommender (CRL Format)
        st.subheader("4. Optimal Tournament / CRL Target Ban Calculator")
        ban_recs = snipe_report.get("target_ban_recommendations", {})
        keystone = ban_recs.get("primary_keystone_ban")
        if keystone:
            st.error(
                f"**PRIMARY KEYSTONE BAN (#1 TARGET BAN): `{keystone['card']}`** "
                f"(Priority: `{keystone['ban_priority_score']}/100` | Role: `{keystone['role_label']}` | Synergy Drop: `-{keystone['synergy_drop_pts']} pts`)\n\n"
                f"{keystone['ban_reason']}"
            )
            top_bans = ban_recs.get("top_bans", [])
            if top_bans:
                b_cols = st.columns(len(top_bans))
                for idx_b, b_item in enumerate(top_bans):
                    with b_cols[idx_b]:
                        st.info(
                            f"**Priority #{idx_b+1}: {b_item['card']}**\n\n"
                            f"• Impact Score: `{b_item['ban_priority_score']}/100`\n\n"
                            f"• Role: {b_item['role_label']}\n\n"
                            f"• Synergy Drop: `-{b_item['synergy_drop_pts']} pts`"
                        )

        st.markdown("---")

        # 5. CRL Best-of-3 Duel Lineup (24 Unique Cards)
        st.subheader("5. CRL Best-of-3 Duel Lineup (3 Decks / 24 Unique Cards)")
        duel_info = snipe_report.get("crl_duel_lineup", {})
        if duel_info and duel_info.get("duel_decks"):
            d_m1, d_m2, d_m3 = st.columns(3)
            d_m1.metric("Projected Bo3 Series Win Prob", f"{duel_info['series_win_probability_pct']}%")
            d_m2.metric("Unique Cards in Lineup", f"{duel_info['unique_card_count']} / 24")
            d_m3.metric("CRL Rule Validation", "STRICT (0 REPEATS)" if duel_info["is_strictly_disjoint"] else "OVERLAP DETECTED")

            duel_cols = st.columns(3)
            for idx_d, d_deck in enumerate(duel_info["duel_decks"]):
                with duel_cols[idx_d]:
                    cards_str = " | ".join(d_deck["cards"])
                    st.markdown(
                        f"""
                        <div style="background: rgba(15, 23, 42, 0.9); border: 1px solid rgba(56, 189, 248, 0.35); border-radius: 10px; padding: 12px 14px; height: 100%;">
                            <div style="font-size: 0.78rem; color: #38bdf8; font-weight: 700;">DUEL DECK #{idx_d+1} ({d_deck['expected_win_rate_pct']}% WR)</div>
                            <div style="font-size: 0.95rem; font-weight: 800; color: #ffffff; margin: 4px 0;">{d_deck['name']}</div>
                            <div style="font-size: 0.76rem; color: #cbd5e1; margin-bottom: 6px;">Tower: <strong>{d_deck['tower_troop']}</strong></div>
                            <div style="font-size: 0.78rem; color: #94a3b8; line-height: 1.45;">{cards_str}</div>
                        </div>
                        """,
                        unsafe_allow_html=True
                    )

        st.markdown("---")

        # 6. Executive Scouting & Fair Play Dossier Exporter
        st.subheader("6. Export Executive Intelligence Dossier (Scouting & Fair Play)")
        if ExecutiveDossierBuilder is not None:
            ac_for_dossier = st.session_state.get("last_full_anticheat")
            if ac_for_dossier is None and AICheatIntegrityDetector is not None:
                ac_for_dossier = AICheatIntegrityDetector.analyze_player_integrity(
                    target_prof_snipe, target_battles_snipe, audit_target="user"
                )
            sm_for_dossier = st.session_state.get("last_single_match_anticheat")

            dossier_payload = ExecutiveDossierBuilder.build_dossier_payload(
                player_profile=target_prof_snipe,
                active_battle=active_battle,
                skill_radar=None,
                anticheat_report=ac_for_dossier,
                single_match_ac=sm_for_dossier,
                snipe_report=snipe_report
            )
            dossier_md = ExecutiveDossierBuilder.render_markdown_dossier(dossier_payload)
            dossier_json = json.dumps(dossier_payload, indent=2, ensure_ascii=False)

            dl_c1, dl_c2 = st.columns(2)
            with dl_c1:
                st.download_button(
                    label="Download Executive Dossier (.md)",
                    data=dossier_md.encode("utf-8"),
                    file_name=f"dossier_{target_prof_snipe.get('tag', 'player').lstrip('#')}.md",
                    mime="text/markdown",
                    use_container_width=True,
                    key="snipe_download_md_btn"
                )
            with dl_c2:
                st.download_button(
                    label="Download Structured Dossier (.json)",
                    data=dossier_json.encode("utf-8"),
                    file_name=f"dossier_{target_prof_snipe.get('tag', 'player').lstrip('#')}.json",
                    mime="application/json",
                    use_container_width=True,
                    key="snipe_download_json_btn"
                )
    else:
        st.info("Initializing Snipe Engine and competitive intelligence...")

