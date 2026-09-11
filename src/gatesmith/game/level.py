"""Level definition, loading and validation."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

from ..core.components import DIRECTIONAL, GATES, Component, Kind, dir_from_name


class LevelError(ValueError):
    pass


@dataclass
class Level:
    name: str
    title: str
    description: str
    inputs: list[tuple[str, tuple[int, int]]]
    outputs: list[tuple[str, tuple[int, int]]]
    budget_max_components: int | None = None
    budget_max_ticks: int = 600
    par_components: int | None = None
    hints: list[str] = field(default_factory=list)
    initial: list[dict] = field(default_factory=list)
    spec: dict | None = None
    open_challenge: bool = False

    @property
    def pin_positions(self) -> dict[tuple[int, int], str]:
        pins = {}
        for name, pos in self.inputs:
            pins[pos] = f"input:{name}"
        for name, pos in self.outputs:
            pins[pos] = f"output:{name}"
        return pins

    def initial_cells(self) -> dict[tuple[int, int], Component]:
        cells: dict[tuple[int, int], Component] = {}
        for name, (x, y) in self.inputs:
            cells[(x, y)] = Component(Kind.SWITCH, name=name)
        for name, (x, y) in self.outputs:
            cells[(x, y)] = Component(Kind.LAMP, name=name)
        for raw in self.initial:
            comp = _component_from_dict(raw, context=f"level {self.name!r} initial cell")
            pos = (raw["x"], raw["y"])
            if pos in cells:
                raise LevelError(f"level {self.name!r}: initial cell at {pos} collides with a pin")
            cells[pos] = comp
        return cells

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "open": self.open_challenge,
            "budget": {
                "max_components": self.budget_max_components,
                "max_ticks": self.budget_max_ticks,
            },
            "par_components": self.par_components,
            "hints": list(self.hints),
            "inputs": [{"name": n, "x": x, "y": y} for n, (x, y) in self.inputs],
            "outputs": [{"name": n, "x": x, "y": y} for n, (x, y) in self.outputs],
            "initial": list(self.initial),
            "spec": self.spec,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Level":
        if not isinstance(data, dict):
            raise LevelError("level JSON must be an object")
        for key in ("name", "title", "description", "inputs", "outputs"):
            if key not in data:
                raise LevelError(f"level is missing required field {key!r}")
        inputs = _parse_pins(data["inputs"], "input")
        outputs = _parse_pins(data["outputs"], "output")
        input_names = [n for n, _ in inputs]
        output_names = [n for n, _ in outputs]
        if len(set(input_names)) != len(input_names):
            raise LevelError("duplicate input names")
        if len(set(output_names)) != len(output_names):
            raise LevelError("duplicate output names")
        positions = [pos for _, pos in inputs + outputs]
        if len(set(positions)) != len(positions):
            raise LevelError("two pins share the same cell")

        budget = data.get("budget") or {}
        max_components = budget.get("max_components")
        if max_components is not None and (not isinstance(max_components, int) or max_components < 1):
            raise LevelError("budget.max_components must be a positive integer")
        max_ticks = budget.get("max_ticks", 600)
        if not isinstance(max_ticks, int) or max_ticks < 1:
            raise LevelError("budget.max_ticks must be a positive integer")

        spec = data.get("spec")
        if spec is not None:
            _validate_spec(spec)

        initial = data.get("initial", [])
        if not isinstance(initial, list):
            raise LevelError("initial must be a list of cells")
        for raw in initial:
            if not isinstance(raw, dict) or "x" not in raw or "y" not in raw:
                raise LevelError("each initial cell needs kind, x and y")
            _component_from_dict(raw, context="initial cell")

        return cls(
            name=data["name"],
            title=data.get("title", data["name"]),
            description=data.get("description", ""),
            inputs=inputs,
            outputs=outputs,
            budget_max_components=max_components,
            budget_max_ticks=max_ticks,
            par_components=data.get("par_components"),
            hints=list(data.get("hints", [])),
            initial=list(initial),
            spec=spec,
            open_challenge=bool(data.get("open", False)),
        )

    @classmethod
    def from_file(cls, path: str | Path) -> "Level":
        path = Path(path)
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        level = cls.from_dict(data)
        if level.name != path.stem:
            level.name = path.stem
        return level


def _component_from_dict(raw: dict, context: str) -> Component:
    try:
        kind = Kind(raw.get("kind"))
    except ValueError:
        raise LevelError(f"{context}: unknown kind {raw.get('kind')!r}") from None
    facing = (1, 0)
    if kind in DIRECTIONAL:
        facing = dir_from_name(raw.get("facing", "E"))
    kwargs = {}
    if kind is Kind.CLOCK:
        period = raw.get("period", 2)
        phase = raw.get("phase", 0)
        if not isinstance(period, int) or period < 1:
            raise LevelError(f"{context}: clock period must be an integer >= 1")
        if not isinstance(phase, int) or phase < 0:
            raise LevelError(f"{context}: clock phase must be a non-negative integer")
        kwargs = {"period": period, "phase": phase}
    if kind is Kind.SWITCH:
        kwargs = {"value": int(raw.get("value", 0))}
    return Component(kind, facing=facing, name=raw.get("name"), **kwargs)


def _parse_pins(raw: object, what: str) -> list[tuple[str, tuple[int, int]]]:
    if not isinstance(raw, list) or not raw:
        raise LevelError(f"a level needs at least one {what}")
    pins = []
    for entry in raw:
        if not isinstance(entry, dict) or "name" not in entry or "x" not in entry or "y" not in entry:
            raise LevelError(f"each {what} needs name, x and y")
        pins.append((str(entry["name"]), (int(entry["x"]), int(entry["y"]))))
    return pins


def _validate_spec(spec: dict) -> None:
    kind = spec.get("type")
    if kind == "truth_table":
        vectors = spec.get("vectors")
        if not isinstance(vectors, list) or not vectors:
            raise LevelError("truth_table spec needs a non-empty vectors list")
        return
    if kind == "sequence":
        steps = spec.get("steps")
        if not isinstance(steps, list) or not steps:
            raise LevelError("sequence spec needs a non-empty steps list")
        for step in steps:
            if not isinstance(step, dict):
                raise LevelError("each sequence step must be an object")
            if "expect" not in step:
                raise LevelError("each sequence step needs an expect object")
        return
    raise LevelError(f"unknown spec type {kind!r}; expected truth_table or sequence")


def _levels_dir() -> Path:
    return Path(str(resources.files("gatesmith") / "levels"))


def all_level_names() -> list[str]:
    return sorted(p.stem for p in _levels_dir().glob("*.json"))


def load_level(name: str) -> Level:
    path = _levels_dir() / f"{name}.json"
    if not path.exists():
        raise LevelError(f"unknown level {name!r}; bundled levels: {', '.join(all_level_names())}")
    return Level.from_file(path)
