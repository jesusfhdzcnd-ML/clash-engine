# Clash Royale Tactical & Competitive Intelligence Engine

[![CI Build](https://img.shields.io/badge/build-passing-brightgreen.svg)]()
[![Python Version](https://img.shields.io/badge/python-3.11%2B-blue.svg)]()
[![Test Suite](https://img.shields.io/badge/tests-52%20passed%20(100%25)-success.svg)]()
[![Supercell API](https://img.shields.io/badge/Supercell%20API-v1%20Compatible-orange.svg)]()
[![Docker Ready](https://img.shields.io/badge/docker-ready-blue.svg)]()
[![License](https://img.shields.io/badge/license-MIT-green.svg)]()

Quantitative game simulation, telemetry reconciliation, Stockfish/CAPS2 tactical move review, Clash Royale League (CRL) Win Probability Added (WPA) modeling, and Card2Vec machine learning for Clash Royale.

---

## 1. System Architecture & Pipeline

```mermaid
flowchart TD
    API["Official Supercell API (/v1/players/{tag}/battlelog)"] --> Ingest["Ingestion & Validation Gateway"]
    Ingest --> Simulator["ServerConstrainedMatchSimulator\n(Reconciliation: elixirLeaked, Tower HPs, Support Troops)"]
    
    Simulator --> Cycle["CardCycleTracker\n(Dual FIFO 8v8: 4 Active Hand + 4 Queue, 1x/2x/3x Elixir Physics)"]
    
    Cycle --> Reviewer["CAPS2 Tactical Reviewer\n(Delta Loss, Trophy Multiplier, 4 Spatial Blunders)"]
    Cycle --> WPA["CRL Win Probability Engine (WPA)\n(Time-Amplified Logit Model: 0.0% to 100.0%)"]
    Cycle --> Embeddings["Card2Vec ML Engine (R^16)\n(Cosine Substitutions, Archetype Centroids, 2D PCA)"]
    
    Reviewer --> Radar["5D Skill Mastery Radar\n(Elixir, Cycle, Spatial, Spell, Clutch vs Benchmarks)"]
    
    WPA --> UI["Streamlit Interactive Workspace\n(Tactical Board, WPA Scrubber, What-If Simulator)"]
    Radar --> UI
    Embeddings --> UI
    Reviewer --> UI
    Reviewer --> REST["FastAPI Microservice (/api/review, /api/balance)"]
```

---

## 2. The 6 Production Pillars

### Pillar 1: Server-Constrained Simulation (`clash_core/tracker.py`)
- Reconciles end-of-match aggregate telemetry from `/v1/players/{tag}/battlelog` (`elixirLeaked`, `kingTowerHitPoints`, `princessTowersHitPoints`, `supportCards`) into a second-by-second deterministic timeline ($0\text{s}$ to $180\text{s}+$).
- Ensures that simulated passive elixir leaks and cumulative tower damage converge with official server records.

### Pillar 2: Deterministic FIFO Cycle & Elixir Physics (`clash_core/review.py`)
- Maintains two synchronized FIFO queues of 8 cards (4 in hand + 4 in rotation) for player and opponent at each second $t$.
- Official generation rates:
  - $1\times$ (0 to 120s): $1\text{ drop} / 2.8\text{s} \approx 0.3571\text{ drops/s}$
  - $2\times$ (120 to 180s): $1\text{ drop} / 1.4\text{s} \approx 0.7143\text{ drops/s}$
  - $3\times$ (180s+): $1\text{ drop} / 0.9\text{s} \approx 1.1111\text{ drops/s}$

### Pillar 3: Stockfish / CAPS2 Tactical Move Review (`clash_core/review.py`)
- Evaluates lost expected value against all 4 cards available in active hand:
  $$\Delta L_i = \max_{c \in \text{Hand}} V(c, \text{threat}) - V(c_{\text{played}}, \text{threat})$$
- **Technical Move Taxonomy:** `[BRILLIANT !!]`, `[GREAT !]`, `[BEST]`, `[INACCURACY ?!]`, `[MISTAKE ?]`, `[BLUNDER ??]`.
- **The 4 Spatial Blunders:**
  - *Placement Blunder:* Defensive structure deployed at $>5.5$ tiles from threat (outside sight range).
  - *Spell-Value Blunder:* Deploying troop of cost $\ge 3$ at $<2.5$ tiles from Princess Tower while opponent holds a medium/heavy spell in hand.
  - *Lane Blunder:* Spending $\ge 4$ elixir in opposite lane ignoring an active lethal threat.
  - *Critical Elixir Leak:* Remaining $\ge 7\text{s}$ at 10.0 cap or leaking $\ge 3.0$ drops during combat.
- **CAPS2 Exponential Accuracy Formula:**
  $$\text{Acc}_i = \max\left(0.0,\; 103.1668 \cdot \exp\left(-0.22 \cdot \Delta L_i \cdot M_{\text{trophy}}\right) - 3.1669\right)$$
  With $M_{\text{trophy}}$ scaling from $0.70\times$ ($<4000$) to $1.15\times$ ($9000+$ Ultimate Champion).

### Pillar 4: Clash Royale League (CRL) Win Probability Model (`clash_core/win_probability.py`)
- Continuous Win Probability Added (WPA) curve ($0.0\%$ to $100.0\%$) with time-amplified urgency factor $\beta_{\text{hp}}(t) = 3.2 \cdot (1.0 + 2.8(t/T)^2)$.
- Detection of pivotal match decisions with $|\Delta \text{WPA}| \ge 12.0\%$ (`[GAME-CHANGER]`).
- Executive match metrics: Dominance %, Average Probability, MVP Play, and Fatal Blunder.

### Pillar 5: Multidimensional Player Skill Radar (`clash_core/skill_radar.py`)
- Decomposes match performance into 5 orthogonal mastery axes $[0 - 100]$:
  1. *Elixir Management:* Efficiency against passive leaks and punishing opponent over-commitments.
  2. *Cycle Mastery:* Rotation pace, win condition retention, and out-of-cycle punish frequency.
  3. *Spatial Precision:* Building attraction positioning and lane defense integrity.
  4. *Spell Value:* Net trade efficiency from spells and avoiding spell-value blunders.
  5. *Clutch & Pressure:* Decision accuracy in overtime ($t \ge 120\text{s}$) or with towers below $1000\text{ HP}$.
- Automatic benchmarking against the player's competitive arena tier.

### Pillar 6: Card2Vec Machine Learning & Deck Archetype Classifier (`clash_core/embeddings.py`)
- Dense latent representation $V \in \mathbb{R}^{16}$ with unit hypersphere normalization ($\|V\|_2 = 1.0$).
- Cosine similarity card substitution engine ($\text{Sim} = V_A \cdot V_B$).
- Unsupervised classification across the 8 competitive archetypes: *Fast Cycle (2.6)*, *Beatdown (Golem/Giant)*, *Log Bait*, *Bridge Spam*, *Control*, *Siege*, *Split-Lane*, and *Graveyard*.
- Functional role synergy audit (Win Condition, Tank Killer, Swarm, Air Defense, Small Spell, Big Spell / Building).
- 2D PCA Metagame Projection (Game Pace vs Tactical Methodology).

### Pillar 7: Supervised Historical Patch Backtester & Metagame Elasticity (`clash_core/balance.py`)
- Calibrates `AutonomousBalanceOptimizer` against official Supercell balance updates (Seasons 60, 62, and 64) as supervised Ground Truth.
- Empirical metagame elasticity modeling ($\eta = \frac{|\%\Delta \text{PickRate}|}{|\%\Delta \text{Stat}|} \approx 2.14\times$) and 100.0% directional detection accuracy across historical nerfs and buffs.

### Pillar 8: Forensic AI/Bot Integrity Detector & Tactical Snipe Engine (`clash_core/anti_cheat.py`, `clash_core/snipe_engine.py`)
- **Fair Play & Anti-Cheat Telemetry (`AICheatIntegrityDetector`):** Evaluates 6 orthogonal biometric and account vectors (inter-arrival cadence CV, 2D Shannon spatial entropy, sub-human reaction latency, blind elixir-punish overlay detection, organic social footprint, and queue/tilt cadence) with an integrated **Proactive Human Predict Discriminator** to prevent false positives on high-skill pre-placed spells.
- **Competitive Snipe Recommender (`TacticalSnipeRecommender`):** Combines 16D `Card2VecEngine` vulnerability scouting with `ClashPhysicsEngine` 1v1 combat simulations to rank hard-counter archetypes, generate step-by-step tactical gameplans, and recommend single-card Tech swaps.

### Pillar 9: Longitudinal Top 10,000 Path of Legends Fair Play Auditor (`clash_core/global_scanner.py`, `clash_core/season_tracker.py`, `track_season_top10k.py`, `scan_top_global_ai.py`)
- **Zero-Duplicate SQLite WAL Match Ledger (`SeasonLongAITracker`):** Continuously tracks up to 10,000 ranked Path of Legends players (Global Top 1,000 + top 50 country boards) across an entire active season, enforcing a composite primary key `{season_id}|{player_tag}|{battle_time_sec_utc}|{opp_tag}` (`INSERT OR IGNORE`) to prevent duplicate match inflation across sweeps.
- **Strict Active-Season Isolation:** Excludes `clanMate`, `friendly`, `2v2`, `TeamVsTeam`, and prior seasons via the official monthly `09:00:00 UTC` season boundary plus a 15-minute League-7 rollover guard, and removes lifetime metrics (`YearsPlayed`, career donations) so veteran accounts running vision/RL bots cannot hide behind account age.
- **Robust Empirical Cohort Calibration (Median / MAD):** Benchmarks every player dynamically against empirical cohort medians (`elixirLeaked`, unbroken back-to-back chains, `<=360s` requeue rate, multi-day 24h/48h circadian density, and seasonal Elo spikes) to surface `CRITICAL`, `SUSPICIOUS`, `WATCHLIST`, and `CLEAN` classifications.

### Published Fair Play Audit Datasets (Uncapped Server Telemetry)
- **Season `2026-11` End-of-Season Audit (`9,476` active players / `237,862` unique PoL matches):**
  - [season_reports/2026-11/supercell_season_2026-11_report.md](season_reports/2026-11/supercell_season_2026-11_report.md)
  - [season_reports/2026-11/supercell_season_2026-11_escalation.csv](season_reports/2026-11/supercell_season_2026-11_escalation.csv)
- **Season `2026-12` Day-1 Opening Audit (`3,621` active players / `38,208` unique PoL matches):**
  - [season_reports/2026-12/supercell_season_2026-12_report.md](season_reports/2026-12/supercell_season_2026-12_report.md)
  - [season_reports/2026-12/supercell_season_2026-12_escalation.csv](season_reports/2026-12/supercell_season_2026-12_escalation.csv)
- **Top Global Snapshot (`1,453` players):**
  - [supercell_fairplay_report.md](supercell_fairplay_report.md) | [supercell_fairplay_escalation.csv](supercell_fairplay_escalation.csv)

---

## 3. High-Throughput Performance Benchmarks

Measured on a standard single-core execution environment (`Python 3.11` / `NumPy`):

| Component / Subsystem | Benchmark Task | Throughput | Mean Latency |
|---|---|---|---|
| **CardCycleTracker** | 8v8 FIFO match cycle simulation | **93,809** matches/sec | 0.011 ms / match |
| **WinProbabilityEngine** | CRL continuous W(t) evaluation | **375,645** states/sec | 2.66 microseconds |
| **Card2VecEngine** | 16D vector cosine similarity | **600,505** pairs/sec | 1.67 microseconds |
| **Archetype & Synergy** | Full deck clustering & role audit | **4,565** decks/sec | 0.219 ms / deck |
| **ClashMatchReviewer** | Complete CAPS2 tournament match review | **15,625** matches/sec | 0.064 ms / review |

---

## 4. Quickstart Guide

### Option A: Local Execution

```bash
# 1. Clone repository
git clone https://github.com/jesusfhdzcnd-ML/clash-engine.git
cd clash-engine

# 2. Install dependencies
pip install -r requirements.txt

# 3. Launch Streamlit interactive workspace
streamlit run app.py
```

### Option B: Docker Container

```bash
# Build production container image
docker build -t clash-engine .

# Run container (ports 8501 for UI, 8000 for FastAPI)
docker run -p 8501:8501 -p 8000:8000 clash-engine
```

### Option C: FastAPI REST Service

```bash
uvicorn clash_api.main:app --host 0.0.0.0 --port 8000 --reload
# Interactive Swagger Documentation: http://localhost:8000/docs
```

---

## 5. Verification & Test Suite

The engine includes **52 unit and integration tests** covering cycle queues, spatial blunders, 3-slot evolution isolation, WPA bounds, radar dimensions, Card2Vec embeddings, historical patch calibration, AI/Bot forensic detection, longitudinal Top 10,000 tracking, and tactical snipe recommendations:

```bash
# Execute complete test suite
python -m unittest discover tests -v

# Run performance benchmark suite
python benchmarks/benchmark_engine.py
```

```
Ran 52 tests in 9.8s

OK
```

---

## 6. Engineering Standards

- **Strict 3-Slot Rule:** In accordance with official Clash Royale mechanics, only deck indices 0, 1, and 2 can be classified as Evolutions, Heroes, or Champions. Slots 4 to 8 are strictly Standard.
- **Zero-Emoji Policy:** Production-grade formatting across all codebases, UI strings, logs, and telemetry using textual brackets: `[BRILLIANT !!]`, `[GREAT !]`, `[BEST]`, `[INACCURACY ?!]`, `[MISTAKE ?]`, `[BLUNDER ??]`.
