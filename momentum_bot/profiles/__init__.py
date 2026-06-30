"""Perfis Momentum — apply() sobrescreve momentum_bot.config."""

from importlib import import_module
from types import ModuleType


def load(name: str) -> ModuleType:
    return import_module(f"momentum_bot.profiles.{name}")


def apply(profile: ModuleType) -> None:
    import momentum_bot.config as cfg

    for key in dir(profile):
        if key.isupper():
            setattr(cfg, key, getattr(profile, key))
