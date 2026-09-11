"""Reference solutions for the bundled tutorial levels.

Each builder returns a list of engine ops that solves its level. The
test suite runs every one of these through the real validator, so these
solutions double as executable proofs that the levels are solvable and
that the simulator's wiring rules behave as documented. Agents are
encouraged to read this file and beat the par component counts.
"""

from __future__ import annotations


def _place(kind: str, x: int, y: int, facing: str = "E") -> dict:
    return {"op": "place", "kind": kind, "x": x, "y": y, "facing": facing}


def build_wire() -> list[dict]:
    return [_place("wire", x, 0) for x in (1, 2, 3, 4)]


def build_not_gate() -> list[dict]:
    return [_place("wire", 1, 0), _place("not", 2, 0), _place("wire", 3, 0), _place("wire", 4, 0)]


def _dual_input_gate(gate: str) -> list[dict]:
    ops = [
        _place("wire", 1, -1),
        _place("wire", 2, -1),
        _place("wire", 3, -1, "S"),
        _place(gate, 3, 0),
        _place("wire", 1, 1),
        _place("wire", 2, 1),
        _place("wire", 3, 1, "N"),
        _place("wire", 4, 0),
        _place("wire", 5, 0),
    ]
    return ops


def build_and_gate() -> list[dict]:
    return _dual_input_gate("and")


def build_or_gate() -> list[dict]:
    return _dual_input_gate("or")


def build_xor_gate() -> list[dict]:
    return _dual_input_gate("xor")


def build_binary_to_gray() -> list[dict]:
    ops = [_place("splitter", 1, 0)]
    ops += [_place("wire", x, 0) for x in (2, 3, 4, 5)]
    ops += [
        _place("wire", 1, 1),
        _place("wire", 2, 1),
        _place("wire", 3, 1, "S"),
        _place("wire", 3, 2, "S"),
        _place("wire", 3, 3, "S"),
        _place("wire", 1, 4),
        _place("wire", 2, 4),
        _place("xor", 3, 4),
        _place("wire", 4, 4),
        _place("wire", 5, 4),
    ]
    return ops


def build_half_adder() -> list[dict]:
    ops = [_place("splitter", 1, 0)]
    ops += [_place("wire", x, 0) for x in (2, 3, 4, 5)]
    ops += [_place("crossover", 6, 0)]
    ops += [_place("wire", x, 0) for x in (7, 8, 9)]
    ops += [
        _place("wire", 1, 1, "S"),
        _place("wire", 1, 2),
    ]
    ops += [_place("wire", x, 2) for x in (2, 3, 4, 5)]
    ops += [_place("crossover", 6, 2)]
    ops += [_place("wire", x, 2) for x in (7, 8, 9)]
    ops += [_place("wire", 10, 2, "S"), _place("wire", 10, 3, "S")]
    ops += [_place("splitter", 1, 6)]
    ops += [_place("wire", x, 6) for x in (2, 3, 4, 5, 6, 7)]
    ops += [
        _place("wire", 8, 6, "N"),
        _place("wire", 8, 5, "N"),
        _place("wire", 8, 4),
        _place("wire", 9, 4),
        _place("wire", 1, 5),
    ]
    ops += [_place("wire", x, 5) for x in (2, 3, 4, 5)]
    ops += [
        _place("wire", 6, 5, "N"),
        _place("wire", 6, 4, "N"),
        _place("wire", 6, 3, "N"),
        _place("wire", 6, 1, "N"),
        _place("wire", 6, -1),
    ]
    ops += [_place("wire", x, -1) for x in (7, 8, 9)]
    ops += [
        _place("wire", 10, -1, "S"),
        _place("xor", 10, 0),
        _place("and", 10, 4),
        _place("wire", 11, 0),
        _place("wire", 11, 4),
    ]
    return ops


def build_sr_latch() -> list[dict]:
    return [
        _place("nor", 3, 0),
        _place("nor", 3, 4),
        _place("splitter", 4, 0),
        _place("wire", 4, 1, "W"),
        _place("wire", 3, 1, "S"),
        _place("wire", 3, 2, "S"),
        _place("wire", 3, 3, "S"),
        _place("crossover", 5, 0),
        _place("wire", 6, 0),
        _place("wire", 7, 0),
        _place("wire", 4, 4),
        _place("splitter", 5, 4),
        _place("wire", 6, 4),
        _place("wire", 7, 4),
        _place("wire", 5, 3, "N"),
        _place("wire", 5, 2, "N"),
        _place("wire", 5, 1, "N"),
        _place("wire", 5, -1, "N"),
        _place("wire", 5, -2, "W"),
        _place("wire", 4, -2, "W"),
        _place("wire", 3, -2, "S"),
        _place("wire", 3, -1, "S"),
    ]


SOLUTIONS = {
    "wire": build_wire,
    "not_gate": build_not_gate,
    "and_gate": build_and_gate,
    "or_gate": build_or_gate,
    "xor_gate": build_xor_gate,
    "binary_to_gray": build_binary_to_gray,
    "half_adder": build_half_adder,
    "sr_latch": build_sr_latch,
}
