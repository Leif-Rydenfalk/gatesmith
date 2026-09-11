"""CLI smoke tests."""

import json

import pytest

from gatesmith import cli
from gatesmith.solutions import SOLUTIONS


def test_levels_command(capsys):
    assert cli.main(["levels"]) == 0
    out = capsys.readouterr().out
    assert "wire" in out
    assert "universal_machine" in out


def test_show_command(capsys):
    assert cli.main(["show", "sr_latch"]) == 0
    out = capsys.readouterr().out
    assert "SR" in out or "Latch" in out or "Memory" in out
    assert "R" in out


def test_solution_command_prints_json(capsys):
    assert cli.main(["solution", "wire"]) == 0
    ops = json.loads(capsys.readouterr().out)
    assert ops == SOLUTIONS["wire"]()


def test_verify_command_with_reference(tmp_path, capsys):
    ops_file = tmp_path / "ops.json"
    ops_file.write_text(json.dumps(SOLUTIONS["half_adder"]()))
    with pytest.raises(SystemExit) as exc:
        cli.main(["verify", "half_adder", "--ops", str(ops_file)])
    assert exc.value.code == 0
    result = json.loads(capsys.readouterr().out)
    assert result["correct"] is True


def test_verify_command_fails_bad_solution(tmp_path):
    ops_file = tmp_path / "ops.json"
    ops_file.write_text(json.dumps([]))
    with pytest.raises(SystemExit) as exc:
        cli.main(["verify", "and_gate", "--ops", str(ops_file)])
    assert exc.value.code == 1


def test_run_command_with_ops(tmp_path, capsys):
    ops = SOLUTIONS["not_gate"]()
    ops.append({"op": "submit"})
    ops_file = tmp_path / "ops.json"
    ops_file.write_text(json.dumps(ops))
    assert cli.main(["run", "not_gate", "--ops", str(ops_file)]) == 0
    out = capsys.readouterr().out
    assert '"correct": true' in out
