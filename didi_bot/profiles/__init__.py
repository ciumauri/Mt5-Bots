"""Perfis de configuracao do Didi Bot."""

from importlib import import_module
from types import ModuleType


def load(name: str) -> ModuleType:
    return import_module(f"didi_bot.profiles.{name}")


def apply(profile: ModuleType) -> None:
    """Copia constantes UPPER_CASE do perfil para didi_bot.config."""
    import didi_bot.config as cfg

    for key in dir(profile):
        if key.isupper():
            setattr(cfg, key, getattr(profile, key))


def list_profiles() -> list[str]:
    return ["eurusd_v14_strict", "v14_strict_explore"]
