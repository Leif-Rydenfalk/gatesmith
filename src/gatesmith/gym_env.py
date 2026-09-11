"""Optional Gymnasium wrapper.

Actions are JSON strings over the same op protocol the raw engine
accepts, which keeps one action vocabulary across every interface.
Install with ``pip install gatesmith[gym]``.
"""

from __future__ import annotations

import json
import string

from .game import Game, Level, LevelError

try:
    import gymnasium as gym
    from gymnasium import spaces
except ImportError:  # pragma: no cover
    gym = None


def make_env(level: Level, **kwargs):
    if gym is None:
        raise ImportError("install the 'gym' extra: pip install gatesmith[gym]")
    return GatesmithEnv(level, **kwargs)


if gym is not None:

    class GatesmithEnv(gym.Env):
        metadata = {"render_modes": ["ansi"]}

        def __init__(self, level: Level, include_ascii: bool = True):
            self.level = level
            self.game = Game(level, include_ascii=include_ascii)
            n_inputs = len(level.inputs)
            n_outputs = len(level.outputs)
            max_comp = level.budget_max_components or 500
            self.action_space = spaces.Text(max_length=256, charset=set(string.printable))
            self.observation_space = spaces.Dict(
                {
                    "tick": spaces.Discrete(level.budget_max_ticks + 1),
                    "components": spaces.Discrete(max_comp + 1),
                    "inputs": spaces.MultiBinary(n_inputs),
                    "outputs": spaces.MultiBinary(n_outputs),
                    "done": spaces.Discrete(2),
                    "ascii": spaces.Text(max_length=65536),
                }
            )
            self._input_names = [n for n, _ in level.inputs]
            self._output_names = [n for n, _ in level.outputs]

        def _obs(self, raw: dict):
            return {
                "tick": min(raw["tick"], self.level.budget_max_ticks),
                "components": raw["budget"]["components_used"],
                "inputs": [raw["inputs"][n] for n in self._input_names],
                "outputs": [raw["outputs"][n] for n in self._output_names],
                "done": int(raw["done"]),
                "ascii": raw.get("ascii", ""),
            }

        def reset(self, *, seed=None, options=None):
            super().reset(seed=seed)
            raw = self.game.reset()
            return self._obs(raw), {}

        def step(self, action):
            raw, reward, done, info = self.game.step(action)
            return self._obs(raw), reward, done, False, info

        def render(self):
            return self.game.render()

        def close(self):
            pass
