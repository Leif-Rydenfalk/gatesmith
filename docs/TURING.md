# Turing completeness in gatesmith

## The claim

An agent with the bundled primitives — `wire`, `splitter`, `crossover`,
`not`, `and`, `or`, `xor`, `nand`, `nor`, feedback, and an unbounded grid —
can build a universal Turing machine. Therefore the game is Turing complete.

## The construction ladder

Each step is standard digital logic; the simulator supports all of them, and
the engine places no limit on grid size, component count (beyond a level's
budget) or loop length.

1. **NAND is functionally complete.** NOT, AND, OR are directly bundled
   anyway; the point is the primitive set is more than sufficient.
2. **SR latch** — two cross-coupled NOR gates with feedback. This is *bundled
   as level `sr_latch` with a tested reference solution*: the simulator
   demonstrably holds one bit of state indefinitely across input changes
   (set -> hold -> reset -> hold, judged by a timed sequence).
3. **Gated D latch** — SR latch + enable gating from AND gates.
4. **Edge-triggered D flip-flop** — master/slave gated latches, or an enable
   pulse from `clk AND NOT(clk delayed one cell)`. This is challenge level
   `d_flip_flop`; the sequence spec pins down rising-edge semantics exactly.
5. **Registers** — n flip-flops sharing a clock; a write pulse gates the D
   inputs.
6. **Finite state machine** — next-state logic (combinational) + state
   register (flip-flops). The FSM table of any Turing machine control unit is
   hard-wired into gates exactly as in real hardware.
7. **Tape** — the grid's horizontal axis is unbounded, so implement the tape
   as a band of 1-bit tape cells (flip-flop + select logic) and extend the
   band as the head walks. Halting-problem caveats apply to *us*, not to the
   machine: the construction needs only "enough tape for the run", and the
   grid supplies it.
8. **Universal machine** — hard-wire a universal control unit (a small UTM
   with a few dozen states; standard constructions exist, e.g. Minsky 4/7
   state machines over 2-symbol tapes) and encode the simulated machine in
   the tape band.

Steps 2 is executed and judged in CI today; steps 3-5 are the bundled
challenge levels; step 8 is the `universal_machine` capstone.

## What the simulator guarantees the construction needs

| requirement | where it comes from |
|---|---|
| functional completeness | gates (and NAND alone) |
| state | feedback is fully supported (`sr_latch` level, tested) |
| clocking | `clock` component + `d_flip_flop` level semantics |
| routing without interference | directional broadcasts; parallel wires never couple (tested) |
| planar crossing | one-way crossover arms (tested) |
| unbounded memory | unbounded grid, no global cell limit in the core simulator |
| deterministic timing | synchronous update, 1 tick per cell (tested) |

## Honest caveats

- "Turing complete" means: for any Turing machine and input, *there exists a
  finite gatesmith circuit* that simulates it. Levels impose budgets for
  gameplay; the *core simulator* imposes none.
- In practice an agent builds a finite approximation of the infinite tape and
  extends it on demand — the same thing physical computers do.
- The bundled reference solution proves state storage; nobody has yet
  submitted a UTM. That is the point of the capstone.
