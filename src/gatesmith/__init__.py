"""gatesmith: a Turing-complete digital-logic sandbox game for AI agents."""

from .core import Component, Kind, Simulator
from .game import (
    Game,
    Level,
    LevelError,
    all_level_names,
    apply_ops,
    load_level,
    run_solution,
    try_op,
)
from .render import render_ascii

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "Component",
    "Kind",
    "Simulator",
    "Game",
    "Level",
    "LevelError",
    "all_level_names",
    "apply_ops",
    "load_level",
    "run_solution",
    "try_op",
    "render_ascii",
]
