"""Wiring correctness: the exact physics agents must be able to trust."""

import pytest

from gatesmith.core import Component, Kind, Simulator, dir_from_name


def make_board(specs):
    cells = {}
    for spec in specs:
        kind = Kind(spec[0])
        x, y = spec[1], spec[2]
        kwargs = {}
        if kind.value in ("wire", "splitter", "not", "and", "or", "xor", "nand", "nor"):
            kwargs["facing"] = dir_from_name(spec[3] if len(spec) > 3 else "E")
        if kind is Kind.SWITCH:
            kwargs["value"] = spec[3] if len(spec) > 3 else 0
        if kind is Kind.SWITCH and len(spec) > 4:
            kwargs["name"] = spec[4]
        cells[(x, y)] = Component(kind, **kwargs)
    return cells


def run(specs, ticks):
    cells = make_board(specs)
    sim = Simulator(cells)
    if ticks:
        sim.tick(ticks)
    return cells, sim


def find(cells, kind, name=None):
    for comp in cells.values():
        if comp.kind is kind and (name is None or comp.name == name):
            return comp
    raise AssertionError(f"no {kind} {name} on board")


class TestPropagation:
    def test_signal_moves_one_cell_per_tick(self):
        cells, _ = run(
            [
                ("switch", 0, 0, 1, "a"),
                ("wire", 1, 0),
                ("wire", 2, 0),
                ("lamp", 3, 0, None, "out"),
            ],
            0,
        )
        sim = Simulator(cells)
        assert find(cells, Kind.WIRE).out == 0
        sim.tick(1)
        assert cells[(1, 0)].out == 1
        assert cells[(2, 0)].out == 0
        assert find(cells, Kind.LAMP).out == 0
        sim.tick(1)
        assert cells[(2, 0)].out == 1
        assert find(cells, Kind.LAMP).out == 0
        sim.tick(1)
        assert find(cells, Kind.LAMP).out == 1

    def test_pulse_drains_forward_never_backward(self):
        cells, sim = run(
            [
                ("switch", 0, 0, 0, "a"),
                ("wire", 1, 0),
                ("wire", 2, 0),
                ("wire", 3, 0),
            ],
            0,
        )
        cells[(0, 0)].value = 1
        sim.tick(3)
        assert all(cells[(x, 0)].out == 1 for x in (1, 2, 3))
        cells[(0, 0)].value = 0
        sim.tick(1)
        assert cells[(1, 0)].out == 0
        assert cells[(2, 0)].out == 1
        assert cells[(3, 0)].out == 1
        sim.tick(1)
        assert cells[(2, 0)].out == 0
        assert cells[(3, 0)].out == 1

    def test_no_backflow_into_feeder(self):
        cells, sim = run(
            [
                ("switch", 0, 0, 1, "a"),
                ("wire", 1, 0),
                ("wire", 2, 0),
            ],
            0,
        )
        sim.tick(4)
        assert cells[(1, 0)].out == 1
        assert cells[(2, 0)].out == 1
        cells[(0, 0)].value = 0
        sim.tick(3)
        assert cells[(1, 0)].out == 0
        assert cells[(2, 0)].out == 0

    def test_corner_turns_without_loss(self):
        cells, sim = run(
            [
                ("switch", 0, 0, 1, "a"),
                ("wire", 1, 0),
                ("wire", 2, 0, "S"),
                ("wire", 2, 1, "S"),
                ("lamp", 2, 2),
            ],
            0,
        )
        sim.tick(5)
        assert find(cells, Kind.LAMP).out == 1

    def test_parallel_wires_never_interfere(self):
        cells, sim = run(
            [
                ("switch", 0, 0, 1, "a"),
                ("wire", 1, 0),
                ("wire", 1, 1),
                ("wire", 2, 0),
                ("lamp", 3, 0),
            ],
            0,
        )
        sim.tick(6)
        assert cells[(1, 1)].out == 0
        assert find(cells, Kind.LAMP).out == 1

    def test_signal_dies_into_empty_cell(self):
        cells, sim = run(
            [
                ("switch", 0, 0, 1, "a"),
                ("wire", 1, 0),
                ("wire", 3, 0),
                ("lamp", 4, 0),
            ],
            0,
        )
        sim.tick(10)
        assert find(cells, Kind.LAMP).out == 0

    def test_fan_in_merges_with_or(self):
        def board(b_value):
            return [
                ("switch", 1, -1, 0, "a"),
                ("switch", 1, 1, b_value, "b"),
                ("wire", 1, 0),
                ("lamp", 2, 0),
            ]

        cells, sim = run(board(1), 0)
        sim.tick(4)
        assert find(cells, Kind.LAMP).out == 1
        cells2, sim2 = run(board(0), 0)
        sim2.tick(4)
        assert find(cells2, Kind.LAMP).out == 0


class TestSplitter:
    def test_fans_out_to_three_sides(self):
        cells, sim = run(
            [
                ("switch", 0, 0, 1, "a"),
                ("splitter", 1, 0),
                ("wire", 2, 0),
                ("lamp", 3, 0),
                ("wire", 1, -1),
                ("lamp", 2, -1),
                ("wire", 1, 1),
                ("lamp", 2, 1),
            ],
            0,
        )
        sim.tick(6)
        for lamp in [c for c in cells.values() if c.kind is Kind.LAMP]:
            assert lamp.out == 1

    def test_splitter_does_not_listen_sideways(self):
        cells, sim = run(
            [
                ("switch", 1, -1, 1, "a"),
                ("splitter", 1, 0),
                ("lamp", 2, 0),
            ],
            0,
        )
        sim.tick(6)
        assert find(cells, Kind.LAMP).out == 0


class TestCrossover:
    SPECS = [
        ("switch", 0, 0, 0, "h"),
        ("wire", 1, 0),
        ("crossover", 2, 0),
        ("wire", 3, 0),
        ("lamp", 4, 0),
        ("switch", 2, -2, 0, "v"),
        ("wire", 2, -1, "S"),
        ("wire", 2, 1, "S"),
        ("lamp", 2, 2),
    ]

    def test_horizontal_channel_only(self):
        cells, sim = run(self.SPECS, 0)
        cells[(0, 0)].value = 1
        sim.tick(8)
        lamps = [c for c in cells.values() if c.kind is Kind.LAMP]
        assert [l.out for l in lamps] == [1, 0]

    def test_vertical_channel_only(self):
        cells, sim = run(self.SPECS, 0)
        cells[(2, -2)].value = 1
        sim.tick(8)
        lamps = [c for c in cells.values() if c.kind is Kind.LAMP]
        assert [l.out for l in lamps] == [0, 1]

    def test_channels_simultaneous_and_independent(self):
        cells, sim = run(self.SPECS, 0)
        cells[(0, 0)].value = 1
        cells[(2, -2)].value = 1
        sim.tick(8)
        lamps = [c for c in cells.values() if c.kind is Kind.LAMP]
        assert [l.out for l in lamps] == [1, 1]

    def test_crossover_cannot_latch(self):
        cells, sim = run(self.SPECS, 0)
        cells[(0, 0)].value = 1
        sim.tick(8)
        cross = cells[(2, 0)]
        assert cross.out_e == 1
        cells[(0, 0)].value = 0
        sim.tick(8)
        assert cross.out_e == 0
        assert cross.out_w == 0
        assert cross.out_n == 0
        assert cross.out_s == 0
        lamps = [c for c in cells.values() if c.kind is Kind.LAMP]
        assert [l.out for l in lamps] == [0, 0]


class TestClock:
    def test_period_and_phase(self):
        cells = make_board([("clock", 0, 0)])
        clock = cells[(0, 0)]
        clock.period = 3
        clock.phase = 0
        sim = Simulator(cells)
        seq = []
        for _ in range(6):
            seq.append(clock.out)
            sim.tick(1)
        assert seq == [1, 0, 0, 1, 0, 0]

    def test_clock_drives_wire(self):
        cells, sim = run(
            [
                ("clock", 0, 0),
                ("wire", 1, 0),
                ("lamp", 2, 0),
            ],
            0,
        )
        cells[(0, 0)].period = 2
        seen = []
        for _ in range(4):
            sim.tick(1)
            seen.append(find(cells, Kind.LAMP).out)
        assert seen == [0, 1, 0, 1]


class TestSynchronousUpdate:
    def test_all_cells_update_simultaneously(self):
        cells, sim = run(
            [
                ("switch", 0, 0, 1, "a"),
                ("wire", 1, 0),
                ("wire", 2, 0),
                ("wire", 3, 0),
                ("wire", 4, 0),
            ],
            0,
        )
        sim.tick(1)
        assert cells[(1, 0)].out == 1
        assert cells[(4, 0)].out == 0
        sim.tick(3)
        assert cells[(4, 0)].out == 1
        assert cells[(1, 0)].out == 1
        assert cells[(2, 0)].out == 1

    def test_identical_runs_are_identical(self):
        spec = [
            ("switch", 0, 0, 1, "a"),
            ("wire", 1, 0),
            ("not", 2, 0),
            ("wire", 3, 0),
            ("lamp", 4, 0),
        ]
        cells_a, sim_a = run(spec, 0)
        cells_b, sim_b = run(spec, 0)
        sim_a.tick(7)
        sim_b.tick(7)
        assert sim_a.snapshot() == sim_b.snapshot()
