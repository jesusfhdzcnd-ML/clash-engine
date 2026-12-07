from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict

from .routers import review, balance, cards, intelligence

app = FastAPI(
    title="Clash Royale Analytics & Tactical Engine API",
    description="""
    High-throughput REST API for quantitative Clash Royale analytics:
    1. **Game Review & Blunder Detection**: Chess.com CAPS2-style play-by-play tactical match auditing.
    2. **Game Balance, Nash Equilibrium & Patch Simulator**: Multi-card patch simulation and evolutionary metagame dynamics.
    3. **Autonomous Meta Radar**: Live meta health scan, Z-scores, and balance watchlist constrained by hard breakpoints.
    4. **Breakpoints & Card Stats**: Canonical card stat sheets and spell survival breakpoint audits.
    5. **Anti-Cheat Forensics & Snipe Intelligence**: AI/Bot detection (full profile and isolated single match), CRL Bans, and Bo3 Snipe lineups.
    """,
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Enable CORS for mobile clients (React Native/Expo) and web dashboards
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routers
app.include_router(review.router)
app.include_router(balance.router)
app.include_router(cards.router)
app.include_router(intelligence.router)

@app.get("/", tags=["Health"])
def health_check() -> Dict[str, str]:
    return {
        "status": "online",
        "engine": "Clash Royale Analytics & Physics Core v2.0",
        "docs_url": "/docs",
        "redoc_url": "/redoc"
    }
