"""The agent-facing game loop.

``Game`` wraps a level and a live simulator. Agents drive it with JSON
actions (``place``, ``remove``, ``rotate``, ``set``, ``tick``,
``submit``) and read structured observations back. The game never
raises on agent mistakes: bad actions come back as ``info["error"]``
with the board untouched, so an LLM agent can simply read the message
and retry. ``step`` also accepts a raw JSON string.
"""

from __future__ import annotations

import json

from ..core.simulation import Simulator
from ..render import render_ascii
from .level import Level
from .validation import clone_cells, run_spec, try_op


class Game:
    def __init__(self, level: Level, include_ascii: bool = True):
        self.level = level
        self.include_ascii = include_ascii
        self.reset()

    def reset(self) -> dict:
        self.cells = self.level.initial_cells()
        self.sim = Simulator(self.cells)
        self.ticks_used = 0
        self.done = False
        self.result: dict | None = None
        return self.observe()

    @property
    def components_used(self) -> int:
        return len(self.cells) - len(self.level.inputs) - len(self.level.outputs)

    def step(self, action: dict | str) -> tuple[dict, float, bool, dict]:
        if isinstance(action, (str, bytes)):
            try:
                action = json.loads(action)
            except json.JSONDecodeError as exc:
                return self._pack(0.0, True, {"error": f"action is not valid JSON: {exc}"})
        if not isinstance(action, dict):
            return self._pack(0.0, True, {"error": "action must be a JSON object"})

        if self.done:
            return self._pack(0.0, True, {"error": "episode is over; call reset()"})

        op = action.get("op")
        if op == "tick":
            err = self._do_tick(action)
        elif op == "set":
            err = self._do_set(action)
        elif op == "submit":
            return self._submit()
        else:
            err = try_op(self.cells, self.level, action)
        if err is not None:
            return self._pack(0.0, False, {"error": err})
        return self._pack(0.0, False, {})

    def _do_tick(self, action: dict) -> str | None:
        n = action.get("n", 1)
        if isinstance(n, bool) or not isinstance(n, int) or n < 1:
            return "tick needs an integer n >= 1"
        remaining = self.level.budget_max_ticks - self.ticks_used
        if remaining <= 0:
            return f"tick budget exhausted ({self.level.budget_max_ticks} ticks used)"
        n = min(n, remaining)
        self.sim.tick(n)
        self.ticks_used += n
        if self.ticks_used >= self.level.budget_max_ticks:
            self.done = True
            return None
        return None

    def _do_set(self, action: dict) -> str | None:
        name = action.get("name")
        value = action.get("value")
        if value not in (0, 1, True, False):
            return "set needs a binary value (0 or 1)"
        for input_name, pos in self.level.inputs:
            if input_name == name:
                self.cells[pos].value = int(bool(value))
                return None
        known = ", ".join(n for n, _ in self.level.inputs)
        return f"unknown input {name!r}; level inputs are: {known}"

    def _submit(self) -> tuple[dict, float, bool, dict]:
        result = run_spec(self.level, self.cells)
        self.result = result
        self.done = True
        reward = 0.0
        if result["correct"] is True:
            reward = result.get("score", 0) / 1000.0
        elif result["correct"] is False:
            reward = 0.0
        obs, _, _, info = self._pack(reward, True, {"result": result})
        return obs, reward, True, info

    def _pack(self, reward: float, done: bool, info: dict) -> tuple[dict, float, bool, dict]:
        if self.done and self.ticks_used >= self.level.budget_max_ticks and "result" not in info:
            info.setdefault("note", "tick budget exhausted; submit to get scored")
        return self.observe(), reward, self.done, info

    def observe(self) -> dict:
        used = self.components_used
        obs = {
            "level": self.level.name,
            "tick": self.sim.t,
            "done": self.done,
            "budget": {
                "components_used": used,
                "max_components": self.level.budget_max_components,
                "ticks_used": self.ticks_used,
                "max_ticks": self.level.budget_max_ticks,
            },
            "inputs": {name: self.cells[pos].value for name, pos in self.level.inputs},
            "outputs": {name: self.cells[pos].out for name, pos in self.level.outputs},
            "cells": [
                dict({"x": x, "y": y}, **comp.to_dict())
                for (x, y), comp in sorted(self.cells.items(), key=lambda item: (item[0][1], item[0][0]))
            ],
        }
        if self.include_ascii:
            obs["ascii"] = render_ascii(self.cells)
        return obs

    def render(self) -> str:
        return render_ascii(self.cells)

    def summary(self) -> str:
        obs = self.observe()
        return (
            f"{self.level.name}: tick {obs['tick']}, "
            f"components {obs['budget']['components_used']}, "
            f"inputs {obs['inputs']}, outputs {obs['outputs']}"
        )
