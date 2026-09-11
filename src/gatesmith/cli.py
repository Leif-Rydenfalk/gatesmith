"""Command line interface.

Subcommands
-----------
levels    list bundled levels
show      print a level's brief and its initial board
run       play a level with an agent or an ops file, then submit
verify    apply an ops file to a level and evaluate the spec
solution  print the bundled reference solution for a tutorial level
"""

from __future__ import annotations

import argparse
import json
import sys

from .agents import RandomAgent, ScriptedAgent
from .game import Game, Level, LevelError, all_level_names, load_level
from .gym_env import make_env
from .solutions import SOLUTIONS


def _load_level_arg(name: str) -> Level:
    try:
        return load_level(name)
    except LevelError as exc:
        raise SystemExit(f"error: {exc}") from None


def _load_ops(path: str) -> list[dict]:
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        data = data.get("ops", [data])
    if not isinstance(data, list):
        raise SystemExit("error: ops file must be a JSON list of actions")
    return data


def cmd_levels(_args) -> None:
    for name in all_level_names():
        level = load_level(name)
        kind = "open" if level.open_challenge else ("challenge" if name not in SOLUTIONS else "tutorial")
        print(f"{name:20s} {kind:10s} {level.title}")


def cmd_show(args) -> None:
    level = _load_level_arg(args.level)
    print(f"{level.title} ({level.name})")
    print(level.description)
    print()
    print(f"inputs : {', '.join(f'{n}@({x},{y})' for n, (x, y) in level.inputs)}")
    print(f"outputs: {', '.join(f'{n}@({x},{y})' for n, (x, y) in level.outputs)}")
    if level.par_components:
        print(f"par    : {level.par_components} components")
    game = Game(level)
    print()
    print(game.render())


def cmd_run(args) -> None:
    level = _load_level_arg(args.level)
    if args.ops:
        agent = ScriptedAgent(_load_ops(args.ops))
    elif args.agent == "random":
        agent = RandomAgent(seed=args.seed)
    else:
        agent = ScriptedAgent(SOLUTIONS.get(args.level, build_nothing)())
    game = Game(level)
    obs = game.reset()
    steps = 0
    while not obs["done"] and steps < args.max_steps:
        obs, reward, done, info = game.step(agent.act(obs))
        steps += 1
    if args.render:
        print(game.render())
        print()
    print(game.summary())
    if "result" in info:
        print(json.dumps(info["result"], indent=2))


def build_nothing() -> list[dict]:
    return []


def cmd_verify(args) -> None:
    level = _load_level_arg(args.level)
    from .game import run_solution

    result = run_solution(level, _load_ops(args.ops))
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["correct"] else 1)


def cmd_solution(args) -> None:
    if args.level not in SOLUTIONS:
        raise SystemExit(f"error: no bundled solution for {args.level!r}")
    print(json.dumps(SOLUTIONS[args.level](), indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="gatesmith", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("levels", help="list bundled levels").set_defaults(func=cmd_levels)

    p = sub.add_parser("show", help="show a level")
    p.add_argument("level")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("run", help="play a level")
    p.add_argument("level")
    p.add_argument("--ops", help="JSON file of actions to replay")
    p.add_argument("--agent", choices=["scripted", "random"], default="scripted")
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--max-steps", type=int, default=500)
    p.add_argument("--render", action="store_true", help="print the final board")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("verify", help="verify an ops file against a level")
    p.add_argument("level")
    p.add_argument("--ops", required=True)
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("solution", help="print a bundled reference solution")
    p.add_argument("level")
    p.set_defaults(func=cmd_solution)

    args = parser.parse_args(argv)
    try:
        args.func(args)
    except SystemExit:
        raise
    except BrokenPipeError:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
