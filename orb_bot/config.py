"""Config ativa = perfil live ORB (trend H1). Backtests chamam apply() explicitamente."""

from orb_bot.profiles import apply, load

apply(load("us30_trend_h1"))
