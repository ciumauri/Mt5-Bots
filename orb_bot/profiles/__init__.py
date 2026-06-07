"""Perfis ORB Bot."""

from importlib import import_module
from types import ModuleType


def load(name: str) -> ModuleType:
    return import_module(f"orb_bot.profiles.{name}")


def apply(profile: ModuleType) -> None:
    import orb_bot.config as cfg

    for key in dir(profile):
        if key.isupper():
            setattr(cfg, key, getattr(profile, key))
