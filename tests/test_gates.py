"""Gate semantics, including the presence rule for unconnected sides.

Micro-board layout (gate facing east at (4,0)):

    a ────────────┐        (switch at (0,0), wires (1..3,0) E)
                  ▼
    b ────→ gate ──→ lamp   (b switch at (4,-3), wires (4,-2),(4,-1) S)
"""

import pytest

from gatesmith.core import Component, Kind, Simulator, dir_from_name


def gate_output(gate: str, a: int, b: int | None = None, settle: int = 8) -> int:
    cells = {
        (0, 0): Component(Kind.SWITCH, value=a, name="a"),
        (1, 0): Component(Kind.WIRE, facing=dir_from_name("E")),
        (2, 0): Component(Kind.WIRE, facing=dir_from_name("E")),
        (3, 0): Component(Kind.WIRE, facing=dir_from_name("E")),
        (4, 0): Component(Kind(gate), facing=dir_from_name("E")),
        (5, 0): Component(Kind.WIRE, facing=dir_from_name("E")),
        (6, 0): Component(Kind.LAMP, name="out"),
    }
    if b is not None:
        cells[(4, -3)] = Component(Kind.SWITCH, value=b, name="b")
        cells[(4, -2)] = Component(Kind.WIRE, facing=dir_from_name("S"))
        cells[(4, -1)] = Component(Kind.WIRE, facing=dir_from_name("S"))
    sim = Simulator(cells)
    sim.tick(settle)
    return cells[(6, 0)].out


@pytest.mark.parametrize(
    "gate,table",
    [
        ("not", {(0, None): 1, (1, None): 0}),
        ("and", {(0, 0): 0, (0, 1): 0, (1, 0): 0, (1, 1): 1}),
        ("or", {(0, 0): 0, (0, 1): 1, (1, 0): 1, (1, 1): 1}),
        ("xor", {(0, 0): 0, (0, 1): 1, (1, 0): 1, (1, 1): 0}),
        ("nand", {(0, 0): 1, (0, 1): 1, (1, 0): 1, (1, 1): 0}),
        ("nor", {(0, 0): 1, (0, 1): 0, (1, 0): 0, (1, 1): 0}),
    ],
)
def test_gate_truth_table(gate, table):
    for (a, b), expected in table.items():
        assert gate_output(gate, a, b) == expected, f"{gate}(a={a}, b={b})"


def test_gate_counts_only_present_neighbours():
    assert gate_output("and", 1) == 1
    assert gate_output("and", 0) == 0
    assert gate_output("or", 1) == 1
    assert gate_output("xor", 1) == 1


def test_connected_zero_wire_is_a_zero_input():
    assert gate_output("and", 1, 0) == 0
    assert gate_output("nand", 0, 0) == 1
    assert gate_output("nor", 0, 0) == 1


def test_not_with_no_input_is_constant_one():
    cells = {
        (0, 0): Component(Kind.NOT, facing=dir_from_name("E")),
        (1, 0): Component(Kind.WIRE, facing=dir_from_name("E")),
        (2, 0): Component(Kind.LAMP),
    }
    Simulator(cells).tick(4)
    assert cells[(2, 0)].out == 1
