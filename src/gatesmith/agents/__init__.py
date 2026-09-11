"""Bundled agents: baselines for humans, starting points for agents."""

from __future__ import annotations

import json
import random
from abc import ABC, abstractmethod


class Agent(ABC):
    """A player. Subclass and implement ``act``.

    ``act`` receives the observation dict returned by ``Game.step`` /
    ``Game.reset`` and must return one action dict (or JSON string).
    """

    name = "agent"

    @abstractmethod
    def act(self, obs: dict) -> dict | str: ...


class ScriptedAgent(Agent):
    """Replays a fixed list of actions, then ticks once and submits."""

    name = "scripted"

    def __init__(self, ops: list[dict | str]):
        self.ops = [json.loads(o) if isinstance(o, str) else o for o in ops]
        self.i = 0

    def act(self, obs: dict) -> dict | str:
        if self.i < len(self.ops):
            op = self.ops[self.i]
            self.i += 1
            return op
        if obs["done"]:
            return {"op": "tick", "n": 1}
        if obs["tick"] == 0:
            return {"op": "tick", "n": 1}
        return {"op": "submit"}


class RandomAgent(Agent):
    """Pokes at the board: mostly ticks, sometimes edits near the pins.

    A deliberately weak baseline: useful for smoke-testing environments
    and for measuring how far structured reasoning beats noise.
    """

    name = "random"

    def __init__(self, seed: int | None = None, tick_bias: float = 0.9):
        self.rng = random.Random(seed)
        self.tick_bias = tick_bias
        self._submitted = False

    def act(self, obs: dict) -> dict | str:
        if obs["done"]:
            return {"op": "tick", "n": 1}
        if self.rng.random() < self.tick_bias:
            return {"op": "tick", "n": self.rng.randint(1, 3)}
        roll = self.rng.random()
        if roll < 0.45 and obs["budget"]["components_used"] < (obs["budget"]["max_components"] or 0):
            kind = self.rng.choice(["wire", "splitter", "crossover", "not", "and", "or", "xor", "nand", "nor"])
            cells = {(c["x"], c["y"]) for c in obs["cells"]}
            for _ in range(20):
                x = self.rng.randint(0, 12)
                y = self.rng.randint(-4, 12)
                if (x, y) not in cells:
                    return {"op": "place", "kind": kind, "x": x, "y": y, "facing": self.rng.choice("NESW")}
            return {"op": "tick", "n": 1}
        if roll < 0.55 and obs["cells"]:
            cell = self.rng.choice(obs["cells"])
            if cell["kind"] not in ("switch", "lamp"):
                return {"op": "remove", "x": cell["x"], "y": cell["y"]}
            return {"op": "tick", "n": 1}
        if roll < 0.7:
            name = self.rng.choice(list(obs["inputs"]))
            return {"op": "set", "name": name, "value": self.rng.randint(0, 1)}
        if not self._submitted and obs["tick"] > 5:
            self._submitted = True
            return {"op": "submit"}
        return {"op": "tick", "n": 1}
