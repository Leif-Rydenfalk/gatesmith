"""The tick engine.

``Simulator`` implements the synchronous update rule: on every tick,
each cell's next output is computed from the outputs its neighbours
broadcast on the current tick, and all new outputs are applied at once.
Nothing is order-dependent and nothing is random.
"""

from __future__ import annotations

from .components import Component, Kind

Pos = tuple[int, int]
Board = dict[Pos, Component]


class Simulator:
    """Runs a fixed board through discrete time.

    The simulator reads the live ``cells`` mapping, so callers may place
    or remove components between ticks; the next tick picks the change
    up with no extra bookkeeping.
    """

    def __init__(self, cells: Board):
        self.cells = cells
        self.t = 0
        for comp in self.cells.values():
            comp.init_state()

    def tick(self, n: int = 1) -> None:
        if n < 1:
            raise ValueError("tick count must be >= 1")
        for _ in range(n):
            self._step()

    def _step(self) -> None:
        t_next = self.t + 1
        updates: list[tuple[Component, list[int], dict[tuple, int]]] = []
        for pos, comp in self.cells.items():
            x, y = pos
            arms = {}
            if comp.kind is Kind.CROSSOVER:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nb = self.cells.get((x + dx, y + dy))
                    if nb is not None:
                        arms[(dx, dy)] = nb.broadcast_towards((-dx, -dy))
                updates.append((comp, [], arms))
                continue
            received = []
            for d in comp.listen_dirs():
                dx, dy = d
                nb = self.cells.get((x + dx, y + dy))
                if nb is not None:
                    received.append(nb.broadcast_towards((-dx, -dy)))
            updates.append((comp, received, arms))
        for comp, received, arms in updates:
            comp.advance(received, arms, t_next)
        self.t = t_next

    def snapshot(self) -> dict:
        """Hashable summary of every output, used for determinism checks."""
        return {
            pos: comp.to_dict()
            for pos, comp in sorted(self.cells.items())
        }
