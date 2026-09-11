"""ASCII rendering of a board.

Legend
------
.  empty                    -> <-  ^  v   wire facing E W N S
├ ┤ ┬ ┴  splitter f E W S N   ╳  crossover
+  source                   ~  clock
s  switch (input) off, S on    o  lamp (output) off, O on
&  AND    |  OR   ⊕  XOR   !  NOT   N  NAND   R  NOR

Gate facings are not visible in the ASCII map; read them from the
``cells`` list in the observation.
"""

from __future__ import annotations

from .core.components import Kind

_WIRE = {(1, 0): "→", (-1, 0): "←", (0, -1): "↑", (0, 1): "↓"}
_SPLITTER = {(1, 0): "├", (-1, 0): "┤", (0, 1): "┬", (0, -1): "┴"}
_GATE = {
    Kind.AND: "&",
    Kind.OR: "≥",
    Kind.XOR: "⊕",
    Kind.NOT: "!",
    Kind.NAND: "N",
    Kind.NOR: "R",
}


def _char(comp) -> str:
    k = comp.kind
    if k is Kind.WIRE:
        return _WIRE[comp.facing]
    if k is Kind.SPLITTER:
        return _SPLITTER[comp.facing]
    if k is Kind.CROSSOVER:
        return "╳"
    if k is Kind.SOURCE:
        return "+"
    if k is Kind.CLOCK:
        return "~"
    if k is Kind.SWITCH:
        return "S" if comp.value else "s"
    if k is Kind.LAMP:
        return "O" if comp.out else "o"
    return _GATE[k]


def render_ascii(cells: dict, padding: int = 1) -> str:
    if not cells:
        return "."
    xs = [x for x, _ in cells]
    ys = [y for _, y in cells]
    x0, x1 = min(xs) - padding, max(xs) + padding
    y0, y1 = min(ys) - padding, max(ys) + padding
    rows = []
    for y in range(y0, y1 + 1):
        rows.append("".join(_char(cells[(x, y)]) if (x, y) in cells else "." for x in range(x0, x1 + 1)))
    return "\n".join(rows)
