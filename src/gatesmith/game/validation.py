"""Board-editing operations and level-spec evaluation.

``try_op`` is the single source of truth for what a place/remove/rotate
action does; the live engine and the offline solution runner both go
through it, so an agent's board is always interpreted identically no
matter which path validates it.
"""

from __future__ import annotations

import copy

from ..core.components import DIRECTIONAL, PINS, Component, Kind, dir_from_name
from ..core.simulation import Board, Simulator
from .level import Level

_PLACEABLE = set(Kind) - {Kind.SWITCH, Kind.LAMP}


def clone_cells(cells: Board) -> Board:
    return {pos: comp.copy() for pos, comp in cells.items()}


def place_component(cells: Board, comp: Component, pos: tuple[int, int]) -> None:
    cells[pos] = comp
    comp.init_state()


def try_op(cells: Board, level: Level, op: dict) -> str | None:
    """Apply a board-editing op in place. Returns an error string or None.

    ``tick`` and ``set`` are time-dependent and are ignored here; the
    engine handles them against its live simulator. Accepting them here
    without error lets one op list be replayed through either path.
    """
    if not isinstance(op, dict):
        return "action must be a JSON object"
    action = op.get("op")
    if action == "place":
        return _op_place(cells, level, op)
    if action == "remove":
        return _op_remove(cells, level, op)
    if action == "rotate":
        return _op_rotate(cells, op)
    if action in ("tick", "set", "submit"):
        return None
    return f"unknown op {action!r}; expected place, remove, rotate, set, tick or submit"


def _coord(op: dict, key: str) -> int | None:
    val = op.get(key)
    if isinstance(val, bool) or not isinstance(val, int):
        return None
    return val


def _op_place(cells: Board, level: Level, op: dict) -> str | None:
    x, y = _coord(op, "x"), _coord(op, "y")
    if x is None or y is None:
        return "place needs integer x and y"
    try:
        kind = Kind(op.get("kind"))
    except ValueError:
        return f"unknown kind {op.get('kind')!r}"
    if kind in PINS:
        return f"kind {kind.value!r} is a level pin and cannot be placed"
    if kind not in _PLACEABLE:
        return f"kind {kind.value!r} cannot be placed"
    if (x, y) in cells:
        return f"cell ({x}, {y}) is occupied; remove it first"
    if level.budget_max_components is not None:
        used = len(cells) - len(level.inputs) - len(level.outputs)
        if used >= level.budget_max_components:
            return (
                f"component budget exhausted: {used} placed, "
                f"max {level.budget_max_components}"
            )
    facing = (1, 0)
    if kind in DIRECTIONAL:
        try:
            facing = dir_from_name(op.get("facing", "E"))
        except ValueError as exc:
            return str(exc)
    comp = Component(kind, facing=facing)
    if kind is Kind.CLOCK:
        period = op.get("period", 2)
        phase = op.get("phase", 0)
        if not isinstance(period, int) or isinstance(period, bool) or period < 1:
            return "clock period must be an integer >= 1"
        if not isinstance(phase, int) or isinstance(phase, bool) or phase < 0:
            return "clock phase must be a non-negative integer"
        comp.period = period
        comp.phase = phase
    place_component(cells, comp, (x, y))
    return None


def _op_remove(cells: Board, level: Level, op: dict) -> str | None:
    x, y = _coord(op, "x"), _coord(op, "y")
    if x is None or y is None:
        return "remove needs integer x and y"
    pos = (x, y)
    comp = cells.get(pos)
    if comp is None:
        return f"cell ({x}, {y}) is empty"
    if comp.kind in PINS:
        return f"cell ({x}, {y}) holds level pin {comp.name!r} and cannot be removed"
    del cells[pos]
    return None


def _op_rotate(cells: Board, op: dict) -> str | None:
    x, y = _coord(op, "x"), _coord(op, "y")
    if x is None or y is None:
        return "rotate needs integer x and y"
    comp = cells.get((x, y))
    if comp is None:
        return f"cell ({x}, {y}) is empty"
    if not comp.directional:
        return f"{comp.kind.value} has no facing to rotate"
    try:
        comp.facing = dir_from_name(op.get("facing", ""))
    except ValueError as exc:
        return str(exc)
    return None


def apply_ops(level: Level, ops: list[dict]) -> tuple[Board, str | None]:
    """Build a fresh board from the level's initial state plus op list."""
    cells = level.initial_cells()
    for op in ops:
        err = try_op(cells, level, op)
        if err is not None:
            return cells, f"op {op!r}: {err}"
    return cells, None


def run_spec(level: Level, cells: Board) -> dict:
    """Evaluate the level spec against a finished board.

    Every evaluation starts from a fresh simulation so results are a
    pure function of the board, never of anything an agent did while
    experimenting.
    """
    components = len(cells) - len(level.inputs) - len(level.outputs)
    result = {
        "level": level.name,
        "correct": None,
        "components": components,
        "par_components": level.par_components,
        "score": None,
        "failures": [],
    }
    if level.open_challenge or level.spec is None:
        result["correct"] = None
        result["note"] = "open challenge: no bundled spec; grade your own milestones"
        return result
    spec = level.spec
    if spec["type"] == "truth_table":
        failures = _run_truth_table(level, cells, spec)
    else:
        failures = _run_sequence(level, cells, spec)
    result["failures"] = failures[:5]
    result["correct"] = not failures
    if result["correct"]:
        if level.par_components is not None:
            ratio = min(1.0, level.par_components / max(1, components))
            result["score"] = round(1000 * ratio)
            result["efficiency"] = round(ratio, 3)
        else:
            result["score"] = 1000
    return result


def run_solution(level: Level, ops: list[dict]) -> dict:
    cells, err = apply_ops(level, ops)
    if err is not None:
        return {
            "level": level.name,
            "correct": False,
            "components": 0,
            "par_components": level.par_components,
            "score": 0,
            "failures": [err],
        }
    return run_spec(level, cells)


def _read_outputs(level: Level, cells: Board) -> dict[str, int]:
    return {name: cells[pos].out for name, pos in level.outputs}


def _check_expect(level: Level, cells: Board, expect: dict, failures: list, label: str) -> None:
    actual = _read_outputs(level, cells)
    for name, want in expect.items():
        got = actual.get(name)
        if got != want:
            failures.append(f"{label}: output {name!r} expected {want}, got {got}")


def _run_truth_table(level: Level, cells: Board, spec: dict) -> list[str]:
    settle = spec.get("settle", 16)
    failures: list[str] = []
    for i, vector in enumerate(spec["vectors"]):
        board = clone_cells(cells)
        sim = Simulator(board)
        for name, pos in level.inputs:
            if name in vector:
                board[pos].value = int(bool(vector[name]))
        sim.tick(settle)
        expect = {k: v for k, v in vector.items() if k in {n for n, _ in level.outputs}}
        _check_expect(level, board, expect, failures, f"vector {i} {vector}")
    return failures


def _run_sequence(level: Level, cells: Board, spec: dict) -> list[str]:
    failures: list[str] = []
    board = clone_cells(cells)
    sim = Simulator(board)
    for i, step in enumerate(spec["steps"]):
        if i == 0 or step.get("reset"):
            board = clone_cells(cells)
            sim = Simulator(board)
        for name, pos in level.inputs:
            if name in step.get("set", {}):
                board[pos].value = int(bool(step["set"][name]))
        sim.tick(int(step.get("ticks", 1)))
        _check_expect(level, board, step["expect"], failures, f"step {i}")
    return failures
