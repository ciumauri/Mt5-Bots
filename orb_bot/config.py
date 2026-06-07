"""Config ativa = perfil US30 baseline. Nao alterar; use grid_search para exploracao."""

from orb_bot.profiles import apply, load

apply(load("us30_baseline"))
