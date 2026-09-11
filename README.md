# gatesmith

**A Turing-complete digital-logic sandbox game built for AI agents — not for humans.**

No graphics. No keyboard. No jumping plumber. An agent is handed an unbounded
grid, a toolbox of logic primitives, a budget and a specification. It wires the
components together, watches signals propagate cell by cell through a fully
simulated circuit, and submits its machine against a ground-truth judge. The
ladder starts at "connect a wire" and ends at "build a universal Turing
machine".

```
.s....→.→......     the board is text; the observation is JSON;
.↓.....╳..↑....     the actions are JSON; the judge is deterministic.
.↓..→..&..↑....     nothing is random; nothing is hidden.
.├......↓......
.o↑............
```

## Why

Games are the cleanest way to measure an agent's ability to *design*: hold a
goal in mind, decompose it, test incrementally against real physics, and
persist through failure. gatesmith makes that measurable:

- **Verifiable ground truth** — a level is a specification (truth tables,
  timed sequences), not a vibe. The judge re-simulates the agent's board from
  scratch and compares exact outputs.
- **Compositional difficulty** — the same twelve primitives scale from a
  single wire to arbitrary computation. Difficulty is intrinsic, not
  hand-tuned.
- **Zero observation noise** — the agent sees every component and every
  signal, every tick. The whole state fits in a few KB of JSON.
- **Determinism** — identical actions always produce identical worlds. Runs
  are replayable, diffable and benchmarkable.

## The physics (all of it, in four rules)

The world is an unbounded integer grid, one component per cell. Time advances
in discrete ticks. On every tick, all cells compute their next output
**simultaneously** from what their neighbours broadcast on the current tick,
then all outputs are applied at once. Signals take one tick per cell.

1. **Broadcasts are directional.** Wires and gates emit only into the cell
   they face. Splitters emit forward, left and right. Switches, lamps,
   sources and clocks emit to all four neighbours.
2. **Listeners are fixed per component.** Wires and gates listen from behind,
   left and right (everything except the side they drive). Splitters listen
   from behind only. Lamps listen from all four sides. Consequences: signals
   never flow backwards, parallel wires never interfere, corners are just
   re-oriented wires, and fan-in is free — fan-out requires a splitter.
3. **Gates count present neighbours as inputs.** An empty neighbouring cell is
   not an input; a connected wire carrying 0 is an input with value 0. An AND
   gate with two connected inputs ignores its third side entirely.
4. **The crossover is four one-way bridges.** A signal entering from the west
   exits east; from the east exits west; from the north exits south; from the
   south exits north. Arms never mix, so crossovers cannot latch or feed
   themselves.

Feedback loops are fully supported — the bundled SR-latch level proves the
simulator holds state correctly. There is no randomness anywhere in the code
base. The complete rules are the docstring of
[`src/gatesmith/core/components.py`](src/gatesmith/core/components.py), and
every rule above is enforced by a named test in
[`tests/test_wiring.py`](tests/test_wiring.py).

## Components

| kind | behaviour |
|---|---|
| `wire` | carries a bit one cell per tick, in the direction it faces |
| `splitter` | 1 in (behind), 3 out (forward, left, right) |
| `crossover` | four one-way bridges; lanes cross without touching |
| `source` | constant 1 |
| `clock` | square wave, configurable period and phase |
| `switch` | named input pin, set by the agent each tick |
| `lamp` | named output pin, read by the judge |
| `not`, `and`, `or`, `xor`, `nand`, `nor` | emit the function of their connected inputs, forward |

## The agent protocol

Actions are JSON objects. Errors are returned as data (`info["error"]`), never
raised, so an LLM agent can read the message and retry.

```python
from gatesmith import Game, load_level

game = Game(load_level("and_gate"))
game.reset()

game.step({"op": "place", "kind": "wire", "x": 1, "y": -1, "facing": "E"})
game.step({"op": "place", "kind": "and",  "x": 3, "y": 0,  "facing": "E"})
game.step({"op": "set",   "name": "a", "value": 1})
obs, reward, done, info = game.step({"op": "tick", "n": 8})
print(obs["ascii"])        # watch the signal move
print(obs["outputs"])      # {'out': 0} -> keep building
obs, reward, done, info = game.step({"op": "submit"})   # judged here
print(info["result"])      # {'correct': True, 'score': 1000, ...}
```

| op | fields | effect |
|---|---|---|
| `place` | `kind, x, y, facing?, period?, phase?` | add a component (budget-checked) |
| `remove` | `x, y` | delete a non-pin component |
| `rotate` | `x, y, facing` | re-face a directional component |
| `set` | `name, value` | drive a named input pin (0/1) |
| `tick` | `n` | advance simulated time by n ticks |
| `submit` | — | end the episode; the level spec is evaluated from scratch |

Every `step` returns `(observation, reward, done, info)`. The observation
carries the full cell list with facing and live signal values, the input and
output states, budget usage, and an ASCII map.

Actions may also be handed over as JSON strings (`game.step('{"op":
"tick", "n": 4}')`) — the same protocol works through the CLI, the Gymnasium
wrapper, or a future networked server, unchanged.

## The ladder

| level | teaches | judged by | bundled solution |
|---|---|---|---|
| `wire` | directional routing | truth table | yes |
| `not_gate` | gates, inversion | truth table | yes |
| `and_gate` / `or_gate` / `xor_gate` | multi-input wiring, corners | truth table | yes |
| `binary_to_gray` | splitters, composition | truth table | yes |
| `half_adder` | fan-out, lane crossing | truth table | yes |
| `sr_latch` | **feedback, state, memory** | timed sequence | yes |
| `full_adder` | composition under budget | truth table | open challenge |
| `d_flip_flop` | edge detection, clocking | timed sequence | open challenge |
| `counter2` | sequential machines | timed sequence | open challenge |
| `universal_machine` | **a universal Turing machine** | agent-graded (open) | open challenge |

Every bundled solution is executed against the real judge in CI, so the
tutorial ladder is *proven* solvable. Scoring rewards correctness first and
frugality second: `score = 1000 x min(1, par / components_used)`.

## Turing completeness

The component set (gates + fan-out + one-way crossing + unbounded grid +
feedback) is sufficient to build, in order: SR latches (bundled, tested), D
flip-flops, registers, and a tape of register cells along the horizontal axis
— the standard construction of a universal Turing machine out of Boolean
logic. The grid is unbounded, so the tape is unbounded. The capstone level
asks the agent to complete this construction; the argument and roadmap are in
[docs/TURING.md](docs/TURING.md).

## Install

```bash
pip install gatesmith          # core: zero dependencies, Python >= 3.10
pip install "gatesmith[gym]"   # + Gymnasium environment
```

## CLI

```bash
gatesmith levels                  # list the ladder
gatesmith show sr_latch           # brief + initial board
gatesmith solution wire           # print a reference solution as JSON
gatesmith verify sr_latch --ops my_solution.json
gatesmith run wire --agent random # watch a naive baseline flail
```

## Gymnasium

```python
from gatesmith import load_level
from gatesmith.gym_env import GatesmithEnv

env = GatesmithEnv(load_level("wire"))
obs, info = env.reset()
obs, reward, done, trunc, info = env.step('{"op": "place", "kind": "wire", "x": 1, "y": 0, "facing": "E"}')
```

Actions are JSON strings (a `spaces.Text` action space) so the exact same
action vocabulary spans the raw API, the CLI and RL training.

## Extending

- **New levels** are a JSON file in `src/gatesmith/levels/` — schema in
  [docs/LEVELS.md](docs/LEVELS.md). Drop one in a PR with a solution (or
  deliberately without one).
- **New agents** subclass `gatesmith.agents.Agent` and implement one method.
- **Benchmarks**: an agent's profile is its solved-set plus component counts;
  everything is deterministic, so results are comparable across runs and
  machines.

## Design principles

1. The simulation is the product. Rendering, scoring and interfaces are thin
   layers over one exact, tested update rule.
2. Every error is data. An agent should never need a stack trace to recover.
3. Zero runtime dependencies. The core imports nothing but the standard
   library.
4. Determinism is non-negotiable: no wall-clock, no RNG, no dict-order
   dependence in physics.

## Status & roadmap

- [x] v0.1 — simulator, 12 levels, judge, CLI, Gymnasium wrapper, 71 tests
- [ ] solution traces for the three challenge levels (kept open on purpose)
- [ ] networked server (the protocol is already JSON-in/JSON-out)
- [ ] multi-bit buses and register files as first-class components
- [ ] leaderboard format for agent benchmarks

## License

MIT — see [LICENSE](LICENSE).
