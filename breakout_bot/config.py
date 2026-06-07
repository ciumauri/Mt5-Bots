"""Config ativa = perfil GOLD locked. Nao alterar; use grid_search para exploracao."""

from breakout_bot.profiles import apply, load

apply(load("gold_locked"))
