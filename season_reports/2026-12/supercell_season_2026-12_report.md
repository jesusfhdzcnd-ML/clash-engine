# Supercell Fair Play End-of-Season Forensic Report -- Season 2026-12 (Top 10,000 Longitudinal Audit)
**Generated (UTC):** 2026-12-07T20:23:52Z | **Players Tracked:** 3621 | **Unique PoL Matches Logged:** 38208 | **Duplicates Blocked:** 1772 | **Sweeps:** 3

---

## 1. Deduplication & Data Integrity Guarantee
- **Zero-Duplicate Primary Key (`INSERT OR IGNORE`):** Every battle stored in `pol_matches` is keyed by `{season_id}|{player_tag}|{battle_time_sec_utc}|{opp_tag}`. Re-polling the Top 10,000 across the season strictly blocks duplicate insertions (`duplicates_blocked`).
- **Strict Current-Season Isolation:** Only `pathOfLegend` 1v1 matches inside the active season window are recorded (`clanMate`, `friendly`, `2v2`, `TeamVsTeam`, and prior seasons are excluded).
- **Tier Distribution (Uncapped):** `CRITICAL=5` | `SUSPICIOUS=28` | `WATCHLIST=524` | `CLEAN=3064`
- **Category Breakdown:** `AI_BOT_CANDIDATE=9` | `AUTO_DERANK_OR_SCRIPT=0` | `PAIRWISE_WINTRADING=5` | `SEASONAL_SPIKE_OUTLIER=0`

## 2. Empirical Cohort Baselines (Medians)
- **Median Elixir Leaked per PoL Match:** `2.982 drops`
- **Median Unbroken B2B Chain:** `4.0 matches`
- **Median B2B Requeue Rate (<=360s):** `73.1%`
- **Median Active Hours (24h Window):** `2.0h`

## 3. CRITICAL Escalations (5 Accounts, Uncapped)

| Rank | Tag | Name | Peak Elo | Category | Trigger | Score | Unique Matches | Avg Leak (Std) | 24h / 48h Active | Evidence Summary |
|---|---|---|---|---|---|---|---|---|---|---|
| #0 | `#V0PLCC0PG` | Avery | 0 | `AI_BOT_CANDIDATE` | `SUSTAINED_ROBOTIC_LEAK_AI` | **74.7** | 55 | 0.24 (0.63) | 6h / 6h | Sustained AI precision: mean leak=0.24 (std=0.63, IQR=0.00), adv=+3.81 over n=55 unique ; Automated cadence: chain=25, B2B=96.3%, 24h=6h/55m ; Deck rigidity: 1 deck(s) (100.0%), WR=47.3%, zero tilt over 55 PoL |
| #0 | `#JRUY0VCJL` | Hades | 0 | `AI_BOT_CANDIDATE` | `SUSTAINED_ROBOTIC_LEAK_AI` | **72.0** | 44 | 0.27 (0.82) | 7h / 7h | Sustained AI precision: mean leak=0.27 (std=0.82, IQR=0.01), adv=+3.28 over n=44 unique |
| #0 | `#2JY8GLRQ0` | Krallar | 0 | `PAIRWISE_WINTRADING` | `PAIRWISE_WINTRADING_PROOF` | **72.0** | 30 | 3.71 (5.90) | 3h / 3h | Automated cadence: chain=28, B2B=93.1%, 24h=3h/30m ; Pairwise Win-Trade: opponent #P08YC8V22 (2x in 30 PoL), ghosts=2 |
| #0 | `#QPQPG99C` | Porky | 0 | `AI_BOT_CANDIDATE` | `-` | **70.9** | 62 | 1.01 (1.14) | 5h / 5h | Sustained AI precision: mean leak=1.01 (std=1.14, IQR=0.61), adv=+2.10 over n=62 unique ; Automated cadence: chain=62, B2B=100.0%, 24h=5h/62m ; Deck rigidity: 1 deck(s) (100.0%), WR=71.0%, zero tilt over 62 PoL ; Pairwise Win-Trade: opponent #P9JLYPRJ (2x in 62 PoL), ghosts=1 |
| #0 | `#UURG9G280` | nexify | 0 | `AI_BOT_CANDIDATE` | `-` | **65.3** | 60 | 1.05 (1.07) | 7h / 7h | Sustained AI precision: mean leak=1.05 (std=1.07, IQR=1.07), adv=+3.33 over n=60 unique ; Automated cadence: chain=24, B2B=93.2%, 24h=7h/60m ; Deck rigidity: 1 deck(s) (100.0%), WR=50.0%, zero tilt over 60 PoL ; Pairwise Win-Trade: opponent #UU88VUQ0Y (2x in 60 PoL), ghosts=1 |

## 4. SUSPICIOUS Watchlist (28 Accounts, Uncapped)

| Rank | Tag | Name | Peak Elo | Category | Score | Unique Matches | Avg Leak | B2B Chain | Evidence Summary |
|---|---|---|---|---|---|---|---|---|---|
| #0 | `#8LL2G9CCV` | Mave… | 0 | `AI_BOT_CANDIDATE` | 60.6 | 51 | 0.50 | 43 | Sustained AI precision: mean leak=0.50 (std=0.97, IQR=0.46), adv=+2.42 over n=51 unique ; Automated cadence: chain=43, B2B=92.0%, 24h=4h/51m |
| #0 | `#2CVY0CUU` | kaan* | 0 | `AI_BOT_CANDIDATE` | 60.6 | 41 | 0.80 | 41 | Sustained AI precision: mean leak=0.80 (std=1.05, IQR=0.72), adv=+2.28 over n=41 unique ; Automated cadence: chain=41, B2B=95.0%, 24h=3h/41m |
| #0 | `#9VCQPRGC` | FalamBoy | 0 | `AI_BOT_CANDIDATE` | 55.3 | 30 | 1.05 | 30 | Sustained AI precision: mean leak=1.05 (std=0.99, IQR=1.24), adv=+1.75 over n=30 unique ; Automated cadence: chain=30, B2B=100.0%, 24h=2h/30m |
| #0 | `#8Y0V2VY2` | Jonaswzq | 0 | `ORGANIC_HUMAN` | 54.0 | 58 | 1.55 | 45 | Automated cadence: chain=45, B2B=89.5%, 24h=5h/58m ; Deck rigidity: 1 deck(s) (100.0%), WR=63.8%, zero tilt over 58 PoL ; Pairwise Win-Trade: opponent #PULPCPC8U (2x in 58 PoL), ghosts=1 |
| #0 | `#PUJJYV2L` | Andres1.7 | 0 | `ORGANIC_HUMAN` | 53.3 | 30 | 0.68 | 30 | Automated cadence: chain=30, B2B=100.0%, 24h=2h/30m ; Deck rigidity: 1 deck(s) (100.0%), WR=76.7%, zero tilt over 30 PoL |
| #0 | `#GRP0Q9Y8R` | ʟᴏɢ❤️ʙᴀɪᴛ | 0 | `ORGANIC_HUMAN` | 51.1 | 33 | 1.28 | 23 | Automated cadence: chain=23, B2B=96.9%, 24h=4h/33m ; Deck rigidity: 1 deck(s) (100.0%), WR=57.6%, zero tilt over 33 PoL |
| #0 | `#J8QC90C8J` | missfortina | 0 | `ORGANIC_HUMAN` | 50.6 | 30 | 1.73 | 30 | Automated cadence: chain=30, B2B=100.0%, 24h=2h/30m ; Pairwise Win-Trade: opponent #9YU09Y8L8 (2x in 30 PoL), ghosts=1 |
| #0 | `#UU88VUQ0Y` | Darwin✨永恆的愛 | 0 | `PAIRWISE_WINTRADING` | 49.9 | 59 | 6.85 | 37 | Automated cadence: chain=37, B2B=94.8%, 24h=5h/59m ; Pairwise Win-Trade: opponent #UURG9G280 (4x in 59 PoL), ghosts=1 |
| #0 | `#8PYRVGYCL` | T@u®oN_e5150 | 0 | `ORGANIC_HUMAN` | 49.8 | 63 | 5.16 | 47 | Automated cadence: chain=47, B2B=98.4%, 24h=5h/63m ; Pairwise Win-Trade: opponent #202QPCQ89C (2x in 63 PoL), ghosts=1 |
| #0 | `#80UQPC0V9` | w Alexxito | 0 | `ORGANIC_HUMAN` | 49.1 | 23 | 1.31 | 22 | Automated cadence: chain=22, B2B=90.9%, 24h=3h/23m ; Deck rigidity: 1 deck(s) (100.0%), WR=69.6%, zero tilt over 23 PoL |
| #0 | `#8R08P8U02` | Spartan | 0 | `ORGANIC_HUMAN` | 48.8 | 44 | 2.87 | 38 | Automated cadence: chain=38, B2B=90.7%, 24h=4h/44m ; Pairwise Win-Trade: opponent #VYU2QPV2 (2x in 44 PoL), ghosts=1 |
| #0 | `#20982LC9U8` | Hyper :) | 0 | `ORGANIC_HUMAN` | 48.7 | 31 | 1.50 | 28 | Automated cadence: chain=28, B2B=96.7%, 24h=3h/31m ; Deck rigidity: 1 deck(s) (100.0%), WR=77.4%, zero tilt over 31 PoL |
| #0 | `#PC2QC9UP0` | elcharro | 0 | `ORGANIC_HUMAN` | 47.5 | 30 | 2.68 | 30 | Automated cadence: chain=30, B2B=100.0%, 24h=2h/30m ; Pairwise Win-Trade: opponent #CCY0Y2Q00 (2x in 30 PoL), ghosts=1 |
| #0 | `#9G2PV0UYU` | XatRik=) | 0 | `ORGANIC_HUMAN` | 46.8 | 39 | 1.39 | 18 | Deck rigidity: 1 deck(s) (100.0%), WR=79.5%, zero tilt over 39 PoL ; Pairwise Win-Trade: opponent #CVYGUJYJP (2x in 39 PoL), ghosts=1 |
| #0 | `#JJJ0YUCL0` | Simon | 0 | `ORGANIC_HUMAN` | 46.8 | 12 | 0.53 | 12 | Sustained AI precision: mean leak=0.53 (std=0.75, IQR=0.89), adv=+7.82 over n=12 unique |
| #0 | `#V9LLQJP9G` | saslol | 0 | `ORGANIC_HUMAN` | 45.3 | 30 | 3.92 | 30 | Automated cadence: chain=30, B2B=100.0%, 24h=3h/30m ; Deck rigidity: 1 deck(s) (100.0%), WR=60.0%, zero tilt over 30 PoL |
| #0 | `#UGJP889P` | MiTo-BR | 0 | `PAIRWISE_WINTRADING` | 45.1 | 55 | 0.81 | 11 | Deck rigidity: 2 deck(s) (98.2%), WR=54.5%, zero tilt over 55 PoL ; Pairwise Win-Trade: opponent #VUQ0RYYQU (3x in 55 PoL), ghosts=1 |
| #0 | `#YPYPV88RQ` | KRONWERK | 0 | `ORGANIC_HUMAN` | 44.4 | 30 | 3.30 | 30 | Automated cadence: chain=30, B2B=100.0%, 24h=2h/30m ; Deck rigidity: 1 deck(s) (100.0%), WR=53.3%, zero tilt over 30 PoL |
| #0 | `#JPPPGG0YP` | ту дуду | 0 | `ORGANIC_HUMAN` | 44.3 | 54 | 3.82 | 30 | Automated cadence: chain=30, B2B=94.3%, 24h=5h/54m ; Pairwise Win-Trade: opponent #LC8QC2RVC (2x in 54 PoL), ghosts=1 |
| #0 | `#9Y8PJVQ9G` | Yersons #1 Fan | 0 | `ORGANIC_HUMAN` | 44.1 | 16 | 0.89 | 15 | Sustained AI precision: mean leak=0.89 (std=0.91, IQR=0.81), adv=+3.33 over n=16 unique ; Deck rigidity: 1 deck(s) (100.0%), WR=100.0%, zero tilt over 16 PoL |
| #0 | `#GQ282VVU` | Boydy | 0 | `ORGANIC_HUMAN` | 43.2 | 30 | 1.50 | 22 | Automated cadence: chain=22, B2B=93.1%, 24h=4h/30m ; Deck rigidity: 1 deck(s) (100.0%), WR=63.3%, zero tilt over 30 PoL |
| #0 | `#2Q2JQLUQ` | Felix El Grande | 0 | `ORGANIC_HUMAN` | 42.9 | 30 | 2.82 | 30 | Automated cadence: chain=30, B2B=93.1%, 24h=3h/30m ; Pairwise Win-Trade: opponent #PLGUUY09R (2x in 30 PoL), ghosts=1 |
| #0 | `#VGPLP28LU` | I wish to fly. | 0 | `ORGANIC_HUMAN` | 42.6 | 30 | 6.38 | 30 | Automated cadence: chain=30, B2B=100.0%, 24h=2h/30m ; Pairwise Win-Trade: opponent #PR22P00Q (2x in 30 PoL), ghosts=1 |
| #0 | `#880PVCY8J` | MaZeN | 0 | `ORGANIC_HUMAN` | 42.4 | 38 | 1.34 | 18 | Automated cadence: chain=18, B2B=94.6%, 24h=5h/38m ; Deck rigidity: 1 deck(s) (100.0%), WR=68.4%, zero tilt over 38 PoL |
| #0 | `#JV9Y0VLGP` | ᴍᴀꜱᴛᴇʀ ꜱʜʀᴇᴅᴅᴇʀ | 0 | `ORGANIC_HUMAN` | 41.4 | 28 | 7.82 | 28 | Automated cadence: chain=28, B2B=100.0%, 24h=2h/28m ; Pairwise Win-Trade: opponent #L9C0VV89U (2x in 28 PoL), ghosts=1 |
| #0 | `#JRCG9RJV` | ~ MR.PILOT ~✌️️ | 0 | `AI_BOT_CANDIDATE` | 41.3 | 20 | 0.85 | 16 | Sustained AI precision: mean leak=0.85 (std=1.18, IQR=1.66), adv=+2.52 over n=20 unique ; Automated cadence: chain=16, B2B=84.2%, 24h=2h/20m |
| #0 | `#J2UCYPQ` | $M®KE$ | 0 | `ORGANIC_HUMAN` | 41.2 | 15 | 0.99 | 10 | Sustained AI precision: mean leak=0.99 (std=1.04, IQR=1.09), adv=+2.65 over n=15 unique ; Deck rigidity: 1 deck(s) (100.0%), WR=80.0%, zero tilt over 15 PoL |
| #0 | `#JLY9LCQC2` | SHAH_SB | 0 | `ORGANIC_HUMAN` | 40.5 | 22 | 1.74 | 22 | Automated cadence: chain=22, B2B=90.5%, 24h=2h/22m ; Deck rigidity: 1 deck(s) (100.0%), WR=86.4%, zero tilt over 22 PoL |