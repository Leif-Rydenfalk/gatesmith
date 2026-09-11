"""Every bundled reference solution must validate; broken ones must not."""

import pytest

from gatesmith import all_level_names, load_level, run_solution
from gatesmith.solutions import SOLUTIONS


def test_all_bundled_levels_load():
    names = all_level_names()
    assert len(names) == 12
    for name in names:
        level = load_level(name)
        assert level.name == name


@pytest.mark.parametrize("name", sorted(SOLUTIONS))
def test_reference_solution_validates(name):
    level = load_level(name)
    result = run_solution(level, SOLUTIONS[name]())
    assert result["correct"] is True, f"{name}: {result['failures']}"
    assert result["score"] == 1000, f"{name}: used {result['components']} components, par {level.par_components}"


@pytest.mark.parametrize("name", sorted(set(all_level_names()) - set(SOLUTIONS)))
def test_non_tutorial_levels_exist(name):
    level = load_level(name)
    assert level.title
    assert level.inputs and level.outputs


def test_and_gate_rejects_or_implementation():
    level = load_level("and_gate")
    ops = []
    for op in SOLUTIONS["and_gate"]():
        if op.get("kind") == "and":
            op = dict(op, kind="or")
        ops.append(op)
    result = run_solution(level, ops)
    assert result["correct"] is False
    assert result["failures"]


def test_wire_level_rejects_gap():
    level = load_level("wire")
    ops = [op for op in SOLUTIONS["wire"]() if op["x"] != 3]
    result = run_solution(level, ops)
    assert result["correct"] is False


def test_sr_latch_rejects_uncoupled_gates():
    level = load_level("sr_latch")
    ops = [op for op in SOLUTIONS["sr_latch"]() if not (op["op"] == "place" and (op["x"], op["y"]) == (5, 0))]
    result = run_solution(level, ops)
    assert result["correct"] is False


def test_solution_is_replayable_through_engine():
    from gatesmith import Game
    from gatesmith.agents import ScriptedAgent

    level = load_level("xor_gate")
    game = Game(level)
    agent = ScriptedAgent(SOLUTIONS["xor_gate"]())
    obs = game.reset()
    for _ in range(100):
        obs, _, done, info = game.step(agent.act(obs))
        if done:
            break
    assert info.get("result", {}).get("correct") is True
