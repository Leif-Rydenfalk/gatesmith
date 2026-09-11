"""Engine API: op validation, budgets, submission, determinism."""

import pytest

from gatesmith import Game, all_level_names, load_level, run_solution
from gatesmith.solutions import SOLUTIONS


def make_game(name="wire"):
    return Game(load_level(name))


def apply(game, *actions):
    last = None
    for action in actions:
        last = game.step(action)
    return last


class TestOpValidation:
    def test_place_on_occupied_cell_errors(self):
        game = make_game("not_gate")
        obs, _, _, info = apply(
            game,
            {"op": "place", "kind": "wire", "x": 1, "y": 0, "facing": "E"},
            {"op": "place", "kind": "and", "x": 1, "y": 0, "facing": "E"},
        )
        assert "error" in info
        assert "occupied" in info["error"]

    def test_remove_pin_errors(self):
        game = make_game("wire")
        _, _, _, info = apply(game, {"op": "remove", "x": 0, "y": 0})
        assert "error" in info
        assert "pin" in info["error"]

    def test_remove_empty_errors(self):
        game = make_game("wire")
        _, _, _, info = apply(game, {"op": "remove", "x": 9, "y": 9})
        assert "error" in info

    def test_unknown_kind_errors(self):
        game = make_game("wire")
        _, _, _, info = apply(game, {"op": "place", "kind": "cpu", "x": 2, "y": 0})
        assert "error" in info

    def test_bad_facing_errors(self):
        game = make_game("wire")
        _, _, _, info = apply(game, {"op": "place", "kind": "wire", "x": 1, "y": 0, "facing": "NE"})
        assert "error" in info

    def test_cannot_place_switch_or_lamp(self):
        game = make_game("wire")
        _, _, _, info = apply(game, {"op": "place", "kind": "switch", "x": 2, "y": 2})
        assert "error" in info

    def test_set_unknown_input_errors(self):
        game = make_game("wire")
        _, _, _, info = apply(game, {"op": "set", "name": "zzz", "value": 1})
        assert "error" in info

    def test_bad_json_string_errors_without_raising(self):
        game = make_game("wire")
        _, _, _, info = game.step("{not json")
        assert "error" in info
        _, _, _, info = game.step('{"op": "set", "name": "a", "value": 1}')
        assert "error" not in info

    def test_negative_coordinates_are_legal(self):
        game = make_game("wire")
        _, _, _, info = apply(game, {"op": "place", "kind": "wire", "x": 2, "y": -3, "facing": "N"})
        assert "error" not in info


class TestBudget:
    def test_component_budget_enforced(self):
        game = make_game("wire")
        for x in range(1, 13):
            _, _, _, info = apply(game, {"op": "place", "kind": "wire", "x": x, "y": 5, "facing": "E"})
            assert "error" not in info, info
        _, _, _, info = apply(game, {"op": "place", "kind": "wire", "x": 13, "y": 5, "facing": "E"})
        assert "error" in info
        assert "budget" in info["error"]

    def test_tick_budget_ends_episode(self):
        game = make_game("wire")
        obs, _, done, info = apply(game, {"op": "tick", "n": 400})
        assert done is True
        obs, reward, done, info = game.step({"op": "tick", "n": 1})
        assert done is True
        assert "error" in info

    def test_tick_n_must_be_positive(self):
        game = make_game("wire")
        _, _, _, info = apply(game, {"op": "tick", "n": 0})
        assert "error" in info


class TestSubmission:
    def test_submit_scores_reference_solution(self):
        game = make_game("and_gate")
        obs = game.reset()
        for op in SOLUTIONS["and_gate"]():
            obs, _, _, _ = game.step(op)
        obs, reward, done, info = game.step({"op": "submit"})
        assert done is True
        assert info["result"]["correct"] is True
        assert 0.0 < reward <= 1.0

    def test_submit_empty_board_fails(self):
        game = make_game("and_gate")
        game.reset()
        _, reward, done, info = game.step({"op": "submit"})
        assert done is True
        assert info["result"]["correct"] is False
        assert reward == 0.0

    def test_open_challenge_submit_is_ungraded(self):
        game = Game(load_level("universal_machine"))
        game.reset()
        _, _, _, info = game.step({"op": "submit"})
        assert info["result"]["correct"] is None

    def test_submit_ends_episode(self):
        game = make_game("wire")
        game.reset()
        _, _, done, _ = game.step({"op": "submit"})
        assert done is True
        _, _, _, info = game.step({"op": "tick", "n": 1})
        assert "error" in info


class TestLifecycle:
    def test_reset_restores_initial_board(self):
        game = make_game("wire")
        game.reset()
        apply(game, {"op": "place", "kind": "xor", "x": 3, "y": 3, "facing": "N"})
        assert any(c["x"] == 3 and c["y"] == 3 for c in game.observe()["cells"])
        game.reset()
        assert not any(c["x"] == 3 and c["y"] == 3 for c in game.observe()["cells"])

    def test_determinism_across_games(self):
        results = []
        for _ in range(2):
            game = make_game("sr_latch")
            game.reset()
            for op in SOLUTIONS["sr_latch"]():
                game.step(op)
            game.step({"op": "tick", "n": 30})
            results.append(game.observe()["cells"])
        assert results[0] == results[1]

    def test_observation_shape(self):
        obs = make_game("wire").reset()
        for key in ("level", "tick", "budget", "inputs", "outputs", "cells"):
            assert key in obs
        assert obs["inputs"] == {"a": 0}
        assert obs["outputs"] == {"out": 0}

    def test_all_levels_constructable(self):
        for name in all_level_names():
            game = Game(load_level(name))
            obs = game.reset()
            assert obs["level"] == name
