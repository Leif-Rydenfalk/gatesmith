# Level format

A level is one JSON file in `src/gatesmith/levels/`. The file stem is the
level name. Full examples: [`sr_latch.json`](../src/gatesmith/levels/sr_latch.json),
[`universal_machine.json`](../src/gatesmith/levels/universal_machine.json).

```jsonc
{
  "name": "and_gate",                    // must match the file stem
  "title": "Conjunction",
  "description": "shown to the agent at the start",
  "hints": ["optional string list"],

  "budget": {
    "max_components": 24,                // agent-placed components; omit for unlimited
    "max_ticks": 400                     // episode tick budget (default 600)
  },
  "par_components": 9,                   // reference size; score = 1000 * min(1, par/used)

  "inputs":  [ { "name": "a", "x": 0, "y": -1 } ],   // switch pins, pre-placed
  "outputs": [ { "name": "out", "x": 6, "y": 0 } ],  // lamp pins, pre-placed

  "initial": [                           // optional pre-placed components (non-pins)
    { "kind": "clock", "x": 4, "y": 4, "period": 4, "phase": 0 }
  ],

  "open": false,                         // true => submit returns correct: null

  "spec": {                              // omit only when "open" is true
    "type": "truth_table",
    "settle": 12,                        // ticks simulated per row
    "vectors": [
      { "a": 0, "b": 0, "out": 0 },
      { "a": 1, "b": 1, "out": 1 }
    ]
  }
}
```

## Spec types

### `truth_table`
Each vector is an independent experiment: a **fresh simulation** is built from
the agent's board, the named inputs are set, the sim runs `settle` ticks, and
the named outputs are compared exactly. Rows are independent, so combinational
logic is judged without history effects.

### `sequence`
```json
{
  "type": "sequence",
  "steps": [
    { "set": { "s": 1 },          "ticks": 20, "expect": { "q": 1, "qbar": 0 } },
    { "set": { "s": 0 },          "ticks": 20, "expect": { "q": 1, "qbar": 0 } }
  ]
}
```
One continuous simulation runs through all steps: inputs persist between
steps, expectations are checked at each step's end. Optional `"reset": true`
on a step restarts the simulation from the board's initial state. This is how
stateful circuits (latches, counters) are judged.

## Judging semantics

- The judge re-simulates from scratch on every submit. Nothing an agent did
  while experimenting affects the result — the board is the only artifact.
- Inputs are 0 unless the vector/step sets them.
- Switch values take effect from the next tick after they are set.
- `components` counts agent-placed cells plus pre-placed non-pin cells; pins
  are free.
- Score: `round(1000 * min(1, par_components / components))` when correct,
  with `par_components: null` meaning a flat 1000.

## Design guidance

- Give combinational levels a `settle` comfortably above the longest
  input-to-output path (1 tick per cell).
- Give sequential levels steps of at least twice the longest feedback loop.
- Keep pin cells at least 2 cells apart so agents can attach to any side.
- A good challenge level is one where the spec is easy to state and the
  machine is genuinely hard to build.
