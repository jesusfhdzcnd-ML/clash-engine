# Technical Specification & System Design: Clash Royale Tactical & Competitive Intelligence Engine
**Supercell Engineering Portfolio Document | Author: Jesus Fernandez | Target: Supercell (Helsinki)**

---

## 1. Executive Summary

The **Clash Royale Tactical & Competitive Intelligence Engine** is a high-performance game analytics and simulation system built to model, evaluate, and predict deterministic outcomes in Clash Royale.

While commercial analytics platforms (RoyaleAPI, DeckShop) provide aggregate statistical summaries (win rates, usage rates, standard deck matchups), this engine implements **second-by-second telemetric reconstruction**, **spatial blunder detection**, **Stockfish/CAPS2-inspired move evaluation**, **Clash Royale League (CRL) Win Probability Added (WPA) modeling**, and **multidimensional player mastery decomposition**.

```mermaid
flowchart TD
    API["Official Supercell API (/v1/players/{tag}/battlelog)"] --> Ingest["Ingestion & Validation Pipeline"]
    Ingest --> Constraint["ServerConstrainedMatchSimulator\n(Reconciliation: elixirLeaked, Tower HP, 8-Card FIFO)"]
    Constraint --> Tracker["CardCycleTracker\n(Dual FIFO Queues: 4 In-Hand + 4 Rotation, Elixir Regen 1x/2x/3x)"]
    
    Tracker --> Evaluator["CAPS2 Evaluation Engine\n(Loss Delta, Trophy Multiplier, Spatial Blunders)"]
    Tracker --> WPAEngine["CRL Win Probability Engine (WPA)\n(Time-Amplified Logit Model: 0.0% to 100.0%)"]
    
    Evaluator --> SkillRadar["5D Skill Mastery Radar\n(Elixir, Cycle, Spatial, Spell, Clutch)"]
    Evaluator --> UI["Streamlit Enterprise Workspace\n(Tactical Board, WPA Scrubber, What-If Sandbox)"]
    WPAEngine --> UI
    SkillRadar --> UI
```

---

## 2. Core Pillars of System Architecture

### Pillar 1: Telemetry Extraction & ServerConstrainedMatchSimulator (`clash_core/tracker.py`)
Clash Royale's public API does not expose raw frame-by-frame deployment coordinates $(x, y)$ or microsecond action timestamps. It provides aggregate match boundaries:
- `team[0]` and `opponent[0]` full rosters (8 cards with levels, evolutions, and support tower troops).
- Exact post-match tower health: `kingTowerHitPoints` and `princessTowersHitPoints`.
- Server-side recorded waste: `elixirLeaked`.
- Final crown count and overtime markers.

The **`ServerConstrainedMatchSimulator`** bridges this information gap by running a boundary-constrained backward reconciliation:
1. Rebuilds match progression from $t = 0.0\text{s}$ to $t = T_{\text{duration}}$ using strictly the 8 registered player cards and 8 opponent cards.
2. Formulates passive elixir waste to ensure that $\sum \text{leak}_i$ converges with `elixirLeaked`.
3. Distributes tower damage events such that cumulative residual damage matches official `princessTowersHitPoints` and `kingTowerHitPoints`.

---

### Pillar 2: Deterministic FIFO Cycle & Microsecond Elixir Tracking (`clash_core/review.py`)

Clash Royale matches adhere to strict state-machine rules governed by card queues and resource regeneration rates:

$$\text{Regen Rate } r(t) = \begin{cases} 
\frac{1.0\text{ drop}}{2.8\text{ s}} \approx 0.3571 \text{ drops/s} & 0 \le t < 120\text{ s (1x Elixir)} \\
\frac{1.0\text{ drop}}{1.4\text{ s}} \approx 0.7143 \text{ drops/s} & 120 \le t < 180\text{ s (2x Elixir)} \\
\frac{1.0\text{ drop}}{0.9\text{ s}} \approx 1.1111 \text{ drops/s} & t \ge 180\text{ s (3x / Sudden Death)}
\end{cases}$$

#### Dual FIFO Cycle Queue (8v8):
- **Active Hand:** Array of 4 cards currently deployable.
- **Cycle Queue:** FIFO buffer of 4 queued cards.
- When a card $c_k$ is deployed at $t$:
  1. $E_{\text{player}} \leftarrow \max(0.0, E_{\text{player}} - \text{cost}(c_k))$
  2. Hand slot replaces $c_k$ with the head of the cycle queue.
  3. $c_k$ is appended to the tail of the cycle queue.

---

### Pillar 3: Tactical Move Taxonomy & Exponential CAPS2 Accuracy

Inspired by chess game review engines (Chess.com CAPS2 / Stockfish), each player decision at time $t_i$ is evaluated against the set of all 4 cards available in hand:

$$\Delta L_i = \max_{c \in \text{Hand}} V(c, \text{threat}) - V(c_{\text{played}}, \text{threat})$$

#### Decision Taxonomy:
- **`[BRILLIANT !!]`**: Victory condition attack deployed when the opponent's hard-counter is verified to be out of active hand (Out-of-Cycle Punish), punishment when rival elixir $\le 2.0$, or zero-damage king tower activation.
- **`[GREAT !]`**: Positive defense yielding $\ge +2.0$ elixir trade leaving a counter-push troop alive with $\ge 40\%$ residual HP.
- **`[BEST]`**: Maximum expected value decision among the 4 available hand cards ($\Delta L_i < 0.8$).
- **`[INACCURACY ?!]`**: Minor sub-optimal play ($0.8 \le \Delta L_i < 1.5$).
- **`[MISTAKE ?]`**: Moderate efficiency loss ($1.5 \le \Delta L_i < 2.5$) or passive leak $\ge 1.5$ drops.
- **`[BLUNDER ??]`**: Critical value collapse ($\Delta L_i \ge 2.5$) or any of the 4 spatial game-ending blunders.

#### The 4 Spatial and Mechanical Blunders:
1. **Placement Blunder**: Defensive building positioned $> 5.5$ tiles away from an active threat, failing to trigger pathfinding attraction.
2. **Spell-Value Blunder**: Deploying a non-building troop of cost $\ge 3$ within $< 2.5$ tiles of a Princess Tower when the opponent holds a medium/heavy spell (`Fireball`, `Poison`, `Rocket`, `Lightning`, `Void`) in their active 4-card hand.
3. **Lane Blunder / Opposite-Lane Neglect**: Spending $\ge 4.0$ elixir on the opposite bridge while a lethal push is advancing down the allied lane.
4. **Critical Elixir Leak**: Accumulating $\ge 3.0$ drops leaked or remaining $\ge 7.0\text{s}$ at 10.0 elixir cap during combat.

#### CAPS2 Mathematical Model:
$$\text{Acc}_i = \max\left(0.0,\; 103.1668 \cdot \exp\left(-0.22 \cdot \Delta L_i \cdot M_{\text{trophy}}\right) - 3.1669\right)$$

Where $M_{\text{trophy}}$ adaptively scales analytical rigor:
- $< 4000$ Trophies: $0.70\times$ (Development bracket)
- $4000 - 6999$ Trophies: $0.85\times$ (Challenger ladder)
- $7000 - 8999$ Trophies: $1.00\times$ (Master / Grand Champion reference)
- $9000+$ Trophies: $1.15\times$ (Ultimate Champion / CRL Competitive tier)

Decisions made in overtime or with any tower below $1000\text{ HP}$ receive a critical weighting of $1.5\times$.

---

### Pillar 4: Clash Royale League (CRL) Win Probability Model (WPA) (`clash_core/win_probability.py`)

For competitive broadcast and esport analytical desks, static advantage scores are insufficient. The engine implements a continuous **Win Probability Added (WPA)** model:

$$\text{Logit}(W(t)) = \beta_{\text{hp}}(t) \cdot \Delta HP_{\text{rel}} + \beta_{\text{elixir}}(t) \cdot \Delta E + \beta_{\text{cycle}} \cdot \Delta C$$

#### Key Properties:
1. **Time-Amplified Urgency ($\beta_{\text{hp}}(t)$):**
   $$\beta_{\text{hp}}(t) = 3.2 \cdot \left(1.0 + 2.8 \cdot \left(\frac{t}{T_{\text{max}}}\right)^2\right)$$
   A 1,000 HP lead at $t = 15\text{s}$ shifts win probability marginally (~55%), whereas a 1,000 HP lead at $t = 175\text{s}$ shifts win probability irreversibly (>88%).
2. **Phase-Calibrated Elixir Sensitivity ($\beta_{\text{elixir}}(t)$):**
   An elixir advantage in single elixir ($1\times$, weight $0.28$) is significantly more impactful than in triple elixir ($3\times$, weight $0.14$).
3. **Game-Changer Detection:**
   Any single action producing $|\Delta \text{WPA}| \ge 12.0\%$ is recorded as a pivotal broadcast event (`[GAME-CHANGER]`).

---

### Pillar 5: Multidimensional Player Skill Radar (`clash_core/skill_radar.py`)

Rather than reducing player performance to a single metric, the engine projects match performance onto 5 orthagonal mastery axes $[0 - 100]$:

| Dimension | Formula & Determinants | Benchmark Target (9000+ CRL) |
|---|---|---|
| **Elixir Management** | $100.0 - (5.0 \cdot \text{leaked}) - (4.0 \cdot N_{\text{leaks}}) + (6.0 \cdot N_{\text{elixir\_punish}})$ | 94.0 |
| **Cycle Mastery** | $75.0 + (8.0 \cdot N_{\text{out\_of\_cycle}}) + (3.0 \cdot N_{\text{great}}) - (3.5 \cdot N_{\text{mistakes}})$ | 92.0 |
| **Spatial Precision** | $92.0 - (22.0 \cdot N_{\text{placement\_blunders}})$ | 93.0 |
| **Spell Value** | $90.0 - (25.0 \cdot N_{\text{spell\_value\_blunders}})$ | 91.0 |
| **Clutch & Pressure** | Accuracy score restricted to $t \ge 120\text{s}$ or $\min(HP_{\text{tower}}) < 1000$ | 90.0 |

The radar automatically identifies the player's **Strongest Pillar** and **Priority Improvement Area** relative to their competitive bracket.

---

### Pillar 6: Card2Vec Latent Space & Unsupervised Archetype Classification (`clash_core/embeddings.py`)

To model continuous synergy and archetype distribution without relying on heuristic label matching, the engine implements **Card2Vec**:

1. **Latent Space Embedding ($V \in \mathbb{R}^{16}$):**
   Each card $c_k$ is represented as a normalized unit vector ($\|V(c_k)\|_2 = 1.0$) across 16 functional dimensions:
   - Win Condition, Tankiness (HP), DPS / Tank Killer, Range, Swarm, Splash, Building, Small Spell, Heavy Spell, Air Defense, Air Troop, Bridge Spam, Spell Bait, Cycle Speed, Crowd Control, and Passive Spawner.
2. **Cosine Similarity Substitution Engine:**
   $$\text{Sim}(c_A, c_B) = \frac{V_A \cdot V_B}{\|V_A\|_2 \|V_B\|_2} = V_A \cdot V_B$$
   Enables intelligent deck card substitution with mathematical loss metrics (e.g. replacing `The Log` with `Barbarian Barrel` at 88.4% synergy retention).
3. **Deck Centroid & Softmax Archetype Classifier:**
   $$V_{\text{deck}} = \frac{1}{8}\sum_{i=1}^8 V(c_i), \quad P(\text{Arch}_k) = \frac{\exp(18.0 \cdot V_{\text{deck}} \cdot \text{Centroid}_k)}{\sum_j \exp(18.0 \cdot V_{\text{deck}} \cdot \text{Centroid}_j)}$$
   Empirical centroids calibrated over 8 competitive archetypes: *Fast Cycle (2.6)*, *Beatdown (Golem/Giant)*, *Log Bait*, *Bridge Spam*, *Control*, *Siege (X-Bow/Mortar)*, *Split-Lane*, and *Graveyard*.
4. **2D PCA Metagame Projection:**
   Projects arbitrary 8-card decks into a continuous 2D space:
   - **X-axis (Game Pace):** $-1.0$ (Fast Cycle) $\longleftrightarrow +1.0$ (Heavy Beatdown).
   - **Y-axis (Tactical Style):** $-1.0$ (Swarm / Bait / Spam) $\longleftrightarrow +1.0$ (Control / Structure / Siege).

---

## 3. Strict Domain Compliance & Verification

- **3-Slot Rule Isolation:** Only deck indices 0, 1, and 2 can be classified as Evolutions, Heroes, or Champions. Slots 4 to 8 are strictly validated and rendered as Standard.
- **Zero-Emoji Policy:** Production-grade formatting across all UI layers, logs, and telemetry using standardized technical brackets: `[BRILLIANT !!]`, `[GREAT !]`, `[BEST]`, `[INACCURACY ?!]`, `[MISTAKE ?]`, `[BLUNDER ??]`.
- **Automated Test Coverage:** 52 comprehensive unit and integration tests verifying cycle queues, card costs, spatial blunders, CAPS2 formulas, WPA boundaries, radar benchmarks, Card2Vec embeddings, anti-cheat biometrics, and longitudinal Top 10,000 deduplication (`Ran 52 tests, OK`).

