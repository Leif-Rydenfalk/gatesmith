"""Optional Gymnasium wrapper."""

import pytest

gym = pytest.importorskip("gymnasium")

from gatesmith import load_level  # noqa: E402
from gatesmith.gym_env import GatesmithEnv  # noqa: E402


def test_env_smoke():
    env = GatesmithEnv(load_level("wire"))
    obs, info = env.reset()
    assert obs["inputs"] == [0]
    assert obs["tick"] == 0
    for x in (1, 2, 3, 4):
        env.step(f'{{"op": "place", "kind": "wire", "x": {x}, "y": 0, "facing": "E"}}')
    obs, reward, done, truncated, info = env.step('{"op": "set", "name": "a", "value": 1}')
    assert reward == 0.0 and not done
    obs, reward, done, truncated, info = env.step('{"op": "tick", "n": 8}')
    assert obs["outputs"] == [1]
    obs, reward, done, truncated, info = env.step('{"op": "submit"}')
    assert done is True
    assert reward == 1.0


def test_env_action_space_is_text():
    env = GatesmithEnv(load_level("wire"))
    assert env.action_space.contains('{"op": "tick", "n": 1}')
