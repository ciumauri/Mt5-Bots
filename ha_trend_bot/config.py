"""Config ativa = perfil default exploratório. Troque via --profile ou apply(load(...))."""

from ha_trend_bot.profiles import apply, load

apply(load("us30_d1_exploratory"))
