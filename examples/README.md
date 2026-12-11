# Fictional examples

All people, events, and assignments in this directory are fictional. These files demonstrate the model's behavior; they do not reproduce the empirical results of the thesis.

| Scenario | Expected solver state | Optimal cost | What changes |
|---|---|---|---|
| [basic.json](basic.json) | `OPTIMAL` | 0 | Four available people cover the required music categories |
| [preference.json](preference.json) | `OPTIMAL` | 1 | B prefers piano but must also sing to satisfy vocal coverage |
| [infeasible.json](infeasible.json) | `INFEASIBLE` | None | D is unavailable, leaving only one available competent vocalist |
| [extra-vocal.json](extra-vocal.json) | `OPTIMAL` | 0 | E is added as an available competent vocalist |

The tests check these costs by exhaustive enumeration of the small scenarios and by solving the CP-SAT models. They do not require the solver to return one particular assignment when several optimal schedules exist.

## Basic coverage and preference

The basic scenario has these competencies:

| Person | Roles |
|---|---|
| A | Percussion (`percussao`) |
| B | Piano (`piano`) and vocals (`vocal`) |
| C | Guitar (`guitarra`) |
| D | Vocals (`vocal`) |

The minimum coverage is one rhythm, one harmonic, one melodic, and two vocal assignments. B can combine piano and vocals. A's percussion role cannot be combined with vocals.

In `basic.json`, nobody has a role preference, so every competent assignment costs zero. In `preference.json`, B's preferred role list becomes `["piano"]`. The two vocal assignments still require B and D. B's vocal assignment costs one; piano remains zero. This preference is a penalty, not a prohibition.

In `infeasible.json`, D has an active availability restriction. The input is structurally valid, but vocal coverage cannot be met. The solver returns no schedule; mandatory coverage is not relaxed.

## A third vocalist is allowed

`extra-vocal.json` adds E, whose only competence is vocals. The vocal requirement remains a minimum of two. There is no category maximum and no secondary objective to minimize participants.

[results/extra-vocal-three.json](results/extra-vocal-three.json) contains a conformant schedule with B, D, and E on vocals, five people, six assignments, and cost zero. To prepare this witness, a copy of the model was solved with those three vocal assignments fixed to one. These fixings are only part of preparing the witness file; they are not rules in the scenario or the default solver path. The trace records the original rule conclusions and does not include those three preparation fixings.

The witness is also optimal for the unmodified scenario: it is conformant, costs zero, and the objective is a sum of nonnegative penalties. A normal solve may return a different zero-cost schedule with only two vocalists.

## Saved result documents

| File | Scenario | Expected independent verification |
|---|---|---|
| [results/basic.json](results/basic.json) | `basic.json` | Pass, cost 0 |
| [results/preference.json](results/preference.json) | `preference.json` | Pass, cost 1 |
| [results/infeasible.json](results/infeasible.json) | `infeasible.json` | No schedule to verify |
| [results/extra-vocal-three.json](results/extra-vocal-three.json) | `extra-vocal.json` | Pass, cost 0, three vocalists |
| [results/basic-missing-vocal.json](results/basic-missing-vocal.json) | `basic.json` | Fail: vocal coverage is 1, below the minimum of 2 |

The first three files are saved solver results. Elapsed times are observations from the preparation run, not performance targets. The three-vocal file was prepared with the additional fixings described above.

`basic-missing-vocal.json` is an intentionally altered copy of the basic result: D's assignment was removed while the original producer claims, including the successful verification report, were retained. It is a negative fixture, not a valid solver result. Reading the file checks its structure and scenario identity; recalculating conformance detects the missing coverage. This demonstrates why the saved verification report must not be trusted as evidence for edited assignments.

Each result is bound to the corresponding scenario ID and document digest. If you edit a scenario, generate a new result rather than trying to verify its old snapshot against the changed document. The [format documentation](../docs/json-format.md) explains this binding.

## Inspecting a saved schedule in Python

After [installing the package](../docs/installation.md), run with that Python environment from the repository root:

```python
from volunteer_scheduler.scenario_io import read_scenario
from volunteer_scheduler.result_io import read_result
from volunteer_scheduler.core.verificacao import verificar

scenario = read_scenario("examples/extra-vocal.json")
candidate = read_result("examples/results/extra-vocal-three.json", scenario)
check = verificar(scenario.facts, candidate.assignments, candidate.cost)
print(check.valida, check.custo)  # True 0
```

The [CLI reference](../docs/cli.md) includes terminal commands for solving and verifying these examples. The test command in the main README checks the files and CLI behavior.
