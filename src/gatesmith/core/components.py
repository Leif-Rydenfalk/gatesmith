"""Component definitions and exact signal semantics.

The world is an unbounded integer grid. Each cell holds at most one
component. Time advances in discrete ticks. On every tick, all cells
compute their next output simultaneously from the outputs their
neighbours broadcast on the previous tick, then all outputs are applied
at once. There is no randomness anywhere; identical boards and identical
action sequences always produce identical results.

Signal model
------------
Every component broadcasts at most one bit (the crossover broadcasts
two independent bits). Broadcasts are directional:

* ``wire`` and gates broadcast only into the cell they face (forward).
* ``splitter`` broadcasts forward, left and right.
* ``source``, ``clock``, ``switch`` and ``lamp`` broadcast to all four
  neighbours.
* ``crossover`` is four independent one-way arms that pass straight
  through: a signal entering from the west exits east, one entering
  from the east exits west, one entering from the north exits south,
  one entering from the south exits north. Arms never mix, and each
  side is either an input or an output per axis, never both, so a
  crossover can never latch or feed itself back.

Every component also listens on a fixed set of sides:

* ``wire`` and gates listen from behind, left and right (everything
  except the side they drive). Because broadcasts are forward-only,
  parallel wires never interfere and signals never flow backwards.
* ``splitter`` listens from behind only.
* ``lamp`` listens from all four sides (it is a probe with fan-in).
* ``crossover`` listens on all four sides; whatever enters an arm
  exits the opposite side (W in -> E out, E in -> W out, N in -> S out,
  S in -> N out).

Gates treat every present neighbour on a listened side as an input.
An empty neighbouring cell is not an input; a connected wire carrying
0 is an input with value 0. Propagation latency is one tick per cell.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

N = (0, -1)
S = (0, 1)
E = (1, 0)
W = (-1, 0)
ALL_DIRS = (N, S, E, W)
DIR_NAMES = {N: "N", S: "S", E: "E", W: "W"}
NAME_DIRS = {v: k for k, v in DIR_NAMES.items()}


def dir_from_name(name: str) -> tuple:
    if not isinstance(name, str) or name not in NAME_DIRS:
        raise ValueError(f"invalid facing {name!r}; expected one of N, E, S, W")
    return NAME_DIRS[name]


def dir_name(d: tuple) -> str:
    return DIR_NAMES[d]


def behind(f: tuple) -> tuple:
    return (-f[0], -f[1])


def left_of(f: tuple) -> tuple:
    return (f[1], -f[0])


def right_of(f: tuple) -> tuple:
    return (-f[1], f[0])


class Kind(str, Enum):
    WIRE = "wire"
    SPLITTER = "splitter"
    CROSSOVER = "crossover"
    SOURCE = "source"
    CLOCK = "clock"
    SWITCH = "switch"
    LAMP = "lamp"
    NOT = "not"
    AND = "and"
    OR = "or"
    XOR = "xor"
    NAND = "nand"
    NOR = "nor"


DIRECTIONAL = {
    Kind.WIRE,
    Kind.SPLITTER,
    Kind.NOT,
    Kind.AND,
    Kind.OR,
    Kind.XOR,
    Kind.NAND,
    Kind.NOR,
}
PINS = {Kind.SWITCH, Kind.LAMP}
GATES = {Kind.NOT, Kind.AND, Kind.OR, Kind.XOR, Kind.NAND, Kind.NOR}

_LISTEN_SIDES = {
    Kind.WIRE: lambda f: (behind(f), left_of(f), right_of(f)),
    Kind.SPLITTER: lambda f: (behind(f),),
    Kind.NOT: lambda f: (behind(f), left_of(f), right_of(f)),
    Kind.AND: lambda f: (behind(f), left_of(f), right_of(f)),
    Kind.OR: lambda f: (behind(f), left_of(f), right_of(f)),
    Kind.XOR: lambda f: (behind(f), left_of(f), right_of(f)),
    Kind.NAND: lambda f: (behind(f), left_of(f), right_of(f)),
    Kind.NOR: lambda f: (behind(f), left_of(f), right_of(f)),
    Kind.LAMP: lambda f: ALL_DIRS,
}


@dataclass
class Component:
    kind: Kind
    facing: tuple = E
    name: str | None = None
    period: int = 2
    phase: int = 0
    value: int = 0
    out: int = 0
    out_e: int = 0
    out_w: int = 0
    out_n: int = 0
    out_s: int = 0

    def __post_init__(self):
        if not isinstance(self.kind, Kind):
            self.kind = Kind(self.kind)
        if self.kind in DIRECTIONAL and self.facing not in DIR_NAMES:
            raise ValueError(f"component {self.kind.value} needs a facing in N/E/S/W")

    @property
    def directional(self) -> bool:
        return self.kind in DIRECTIONAL

    def listen_dirs(self) -> tuple:
        if self.kind is Kind.CROSSOVER or self.kind not in _LISTEN_SIDES:
            return ()
        return _LISTEN_SIDES[self.kind](self.facing)

    def broadcast_towards(self, delta: tuple) -> int:
        """Value this component sends into the cell at ``delta`` from itself."""
        k = self.kind
        if k is Kind.CROSSOVER:
            return {
                (1, 0): self.out_e,
                (-1, 0): self.out_w,
                (0, -1): self.out_n,
                (0, 1): self.out_s,
            }[delta]
        if k is Kind.SOURCE:
            return 1
        if k is Kind.CLOCK:
            return self.out
        if k is Kind.SWITCH:
            return self.value
        if k is Kind.LAMP:
            return self.out
        if k is Kind.SPLITTER:
            if delta in (self.facing, left_of(self.facing), right_of(self.facing)):
                return self.out
            return 0
        if k in (Kind.WIRE, Kind.NOT, Kind.AND, Kind.OR, Kind.XOR, Kind.NAND, Kind.NOR):
            return self.out if delta == self.facing else 0
        return 0

    def clock_on(self, t: int) -> int:
        return 1 if (t + self.phase) % self.period == 0 else 0

    def init_state(self) -> None:
        """Set the component's output to its value at t=0."""
        self.out = 0
        self.out_e = 0
        self.out_w = 0
        self.out_n = 0
        self.out_s = 0
        if self.kind is Kind.SOURCE:
            self.out = 1
        elif self.kind is Kind.CLOCK:
            self.out = self.clock_on(0)
        elif self.kind is Kind.SWITCH:
            self.out = self.value

    def advance(self, received: list[int], arms: dict[tuple, int], t_next: int) -> None:
        """Compute this component's output for tick ``t_next``.

        ``received`` holds the broadcast values of every present
        neighbour on a listened side, in no particular order. ``arms``
        maps each direction to the value broadcast into this cell from
        that side (only used by the crossover).
        """
        k = self.kind
        if k is Kind.CROSSOVER:
            self.out_e = arms.get((-1, 0), 0)
            self.out_w = arms.get((1, 0), 0)
            self.out_s = arms.get((0, -1), 0)
            self.out_n = arms.get((0, 1), 0)
            return
        if k is Kind.SOURCE:
            self.out = 1
        elif k is Kind.CLOCK:
            self.out = self.clock_on(t_next)
        elif k is Kind.SWITCH:
            self.out = self.value
        elif k in (Kind.WIRE, Kind.SPLITTER, Kind.LAMP, Kind.OR):
            self.out = 1 if any(received) else 0
        elif k is Kind.NOT:
            self.out = 0 if any(received) else 1
        elif k is Kind.AND:
            self.out = 1 if received and all(received) else 0
        elif k is Kind.NAND:
            self.out = 0 if received and all(received) else 1
        elif k is Kind.XOR:
            self.out = sum(received) % 2
        elif k is Kind.NOR:
            self.out = 0 if any(received) else 1
        else:
            raise AssertionError(f"unhandled kind {k}")

    def to_dict(self) -> dict:
        d = {"kind": self.kind.value}
        if self.directional:
            d["facing"] = dir_name(self.facing)
        if self.name is not None:
            d["name"] = self.name
        if self.kind is Kind.SWITCH:
            d["value"] = self.value
        if self.kind is Kind.CLOCK:
            d["period"] = self.period
            d["phase"] = self.phase
        if self.kind is Kind.CROSSOVER:
            d = {"out_e": self.out_e, "out_w": self.out_w, "out_n": self.out_n, "out_s": self.out_s}
            d["out"] = self.out_e | self.out_w | self.out_n | self.out_s
            return d
        else:
            d["out"] = self.out
        return d

    def copy(self) -> "Component":
        return Component(
            kind=self.kind,
            facing=self.facing,
            name=self.name,
            period=self.period,
            phase=self.phase,
            value=self.value,
            out=self.out,
            out_e=self.out_e,
            out_w=self.out_w,
            out_n=self.out_n,
            out_s=self.out_s,
        )
