# Volunteer scheduling with explicit rules

[English](README.md) | [Português brasileiro](README.pt-BR.md)

This prototype assigns volunteers to musical roles for one event. A rule engine derives constraints and preference costs, a CP-SAT model selects a schedule, and a separate verifier checks the assignments against the domain facts.

This repository presents a software extract from Caio Vilela da Rocha's undergraduate thesis, a case study on scheduling volunteers in a music group. The research retrospectively evaluated historical schedules under reconstructed attributes. This public version contains only fictional examples to demonstrate and test the model; the study's data and empirical results are not included. The examples are small enough for their expected costs to be checked by enumeration.

## Run an example

Use Python 3.12. From this directory in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\volunteer-scheduler.exe solve examples/basic.json --output schedule.json
.\.venv\Scripts\volunteer-scheduler.exe verify examples/basic.json schedule.json
```

The solve command reports these values alongside the assignments and coverage:

```text
Solver status: OPTIMAL
Cost: 0
Verification: PASS
```

The [installation guide](docs/installation.md) covers package installation and module execution. OR-Tools 9.14.6206 is a declared dependency, and the package includes its rule file. After installation, `src` does not need to be on the import path. The [CLI reference](docs/cli.md) describes options and exit codes. Existing output files require `--force` to replace.

## What the examples demonstrate

| Scenario | Expected solver status | Optimal cost | Behavior |
| --- | --- | --- | --- |
| [Basic](examples/basic.json) | OPTIMAL | 0 | Coverage can be met without a preference penalty. |
| [Preference](examples/preference.json) | OPTIMAL | 1 | B must sing despite preferring piano. |
| [Infeasible](examples/infeasible.json) | INFEASIBLE | No solution | An unavailable vocalist leaves insufficient vocal coverage. |
| [Extra vocal](examples/extra-vocal.json) | OPTIMAL | 0 | A third eligible vocalist can be assigned without adding cost. |

Vocal coverage is a minimum of two. The model has no headcount objective or maximum of two vocalists, so schedules with two or three can tie at cost zero. A [saved three-vocalist schedule](examples/results/extra-vocal-three.json) provides a concrete witness; the [example guide](examples/README.md) explains how it was prepared. Other optimal assignments may differ.

The examples also include an altered schedule that retains its producer's success claim but fails verification because a vocalist was removed. `verify` recomputes conformance and cost from the assignments. It does not prove optimality or certify a saved infeasibility claim.

## Reading the implementation

Start with [application.py](src/volunteer_scheduler/application.py), which coordinates solving and verification. Internal identifiers retain their original Portuguese names; the public JSON fields and CLI are in English.

| Question | Where to look |
| --- | --- |
| What is constrained and minimized? | [Model](docs/model.md) and [seven rule families](docs/rules.md) |
| How do facts become constraints? | [Architecture](docs/architecture.md) and [CP-SAT adapter](src/volunteer_scheduler/core/modelo.py) |
| Why these boundaries and interfaces? | [Implementation decisions](docs/decisions.md) |
| What can I put in a scenario or result? | [JSON contract](docs/json-format.md) |
| How were the saved examples checked? | [Example guide](examples/README.md) |

The executable [rule base](src/volunteer_scheduler/config/rules.json) contains eleven productions across seven rule families. Rule priority controls the firing order; preference penalties determine the optimization objective.

## Tests

From this directory, using the environment installed above:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -t . -v
.\.venv\Scripts\python.exe -m pip check
```

The 62 tests cover rule chaining, domain violations, JSON contracts, CLI behavior, and optimal costs compared with enumeration of small instances. Enumeration uses the verifier to filter candidate schedules, so its conclusions depend on that verifier. Separate tests exercise the violation checks.

CP-SAT tests require OR-Tools and are not skipped when it is absent. Subprocess tests check that verification works with solver and inference imports blocked. The suite also passed against a wheel installed in a clean virtual environment, from a folder containing only tests and examples. Installation from a standalone source copy was checked separately. The tested platform is Windows x64 with Python 3.12.14 and OR-Tools 9.14.6206.

## Scope and relationship to the thesis

The thesis evaluated historical schedules under reconstructed attributes. These fictional examples exercise the software's behavior; they do not reproduce the study's empirical results. Real records, pseudonymized study data, participant mappings, and research execution outputs are outside this demonstration.

The model handles one event at a time. It does not implement rotation, fairness across events, or minimization of participant count. Its cost counts non-preferred assignments and does not measure satisfaction. The examples provide no scaling benchmark or evidence of operational readiness. The separate verifier shares the input facts and domain definitions with the solver path, so agreement does not establish that the requirements are complete.

## Authorship and AI assistance

I designed the CSP formulation, domain rules, project scope and limitations, selected the technology stack, defined the system architecture, and made the development decisions. I used AI as a development assistant to help implement the code from that design and run automated tests.

## License

The source code, tests, and executable rules are released under the [MIT License](LICENSE).

The thesis manuscript, the article prepared for university proceedings, and institutional names, logos, and marks are not covered by this software license. Third-party software and datasets retain their own terms; this license grants no rights to redistribute them.
