"""Config ativa do Didi Bot.

EURUSD v1.4 Strict H1 esta LOCKED em profiles/eurusd_v14_strict.py.
Este modulo carrega o perfil de exploracao (outros pares).
"""

from didi_bot.profiles import apply, load

apply(load("v14_strict_explore"))
