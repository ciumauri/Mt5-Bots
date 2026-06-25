"""FastAPI — API SaaS MT5 Bots."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import get_settings
from backend.routers import accounts, billing, bots, health, me, portfolio, trades

settings = get_settings()

app = FastAPI(
    title="MT5 Bots SaaS",
    description="API para portfólio locked de snipers via MetaApi",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(me.router)
app.include_router(bots.router)
app.include_router(accounts.router)
app.include_router(portfolio.router)
app.include_router(trades.router)
app.include_router(billing.router)
