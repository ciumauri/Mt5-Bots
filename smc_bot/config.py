"""Config ativa = perfil baseline EURUSD. Perfis futuros via smc_bot.profiles.apply."""

from smc_bot.profiles import apply, load

apply(load("core"))
