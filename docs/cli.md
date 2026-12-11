# Command-line interface

Install the project with Python 3.12 using the [installation guide](installation.md). With that environment active, the command is `volunteer-scheduler`. The module form is also available. From the repository root in PowerShell, using the environment created by the guide:

```powershell
.\.venv\Scripts\volunteer-scheduler.exe --help
```

## Solve

```powershell
.\.venv\Scripts\volunteer-scheduler.exe solve examples/basic.json --output schedule.json
```

`solve` reads and validates the scenario, applies the rules, runs CP-SAT, independently checks any generated schedule, and writes the result JSON. If a generated schedule fails conformance or cost verification, the command fails before writing it.

The terminal summary includes the solver status, cost when a solution exists, assignments grouped by person, and category coverage. The result file also contains the scenario digest, parameters, verification report, and rule trace described in the [JSON contract](json-format.md).

| Option | Meaning | Default |
|---|---|---|
| `--output PATH`, `-o PATH` | Destination result JSON; required | None |
| `--time-limit SECONDS` | Positive finite solver time limit | 30 |
| `--seed INTEGER` | Random seed from 0 to 2147483647 | 42 |
| `--workers INTEGER` | Positive number of search workers | 1 |
| `--force` | Allow replacing an existing output file | Disabled |

The output directory must already exist. The input scenario is protected from replacement, including through another path to the same file, even with `--force`. Existing outputs otherwise require `--force`.

A completed solver run saves its result even if no solution was found. `INFEASIBLE` means the live run proved that the mandatory constraints cannot all be satisfied. `UNKNOWN` means no solution was obtained and infeasibility was not proved. Both use null solution fields. `MODEL_INVALID` produces an application failure.

`FEASIBLE` and `OPTIMAL` are displayed separately. Both return success if the schedule passes independent verification; success alone does not imply optimality. Time, seed, and workers are recorded, but the interface does not promise one particular schedule among tied optima or identical timings between runs.

## Verify

```powershell
.\.venv\Scripts\volunteer-scheduler.exe verify examples/basic.json schedule.json
.\.venv\Scripts\volunteer-scheduler.exe verify examples/extra-vocal.json examples/results/extra-vocal-three.json
```

`verify` checks the result format and scenario identity, then recalculates conformance and cost from facts and assignments. It does not run CP-SAT, infer rule conclusions, or trust the saved verification report. The terminal labels the saved solver status as a claim that has not been proved again.

Verification checks the candidate schedule, not optimality. A result with no assignments is rejected as having no schedule to verify; a saved `INFEASIBLE` label is not treated as a new proof.

The negative example is expected to fail with exit code 5:

```powershell
.\.venv\Scripts\volunteer-scheduler.exe verify examples/basic.json examples/results/basic-missing-vocal.json
```

Its terminal output shows vocal coverage `1 / 2` and an `RC06` violation. The three-vocal example passes with coverage `3 / 2`. English violation summaries identify the affected rule; the JSON report retains the original core diagnostic messages.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | `solve` produced a checked solution, or `verify` approved conformance and cost |
| 1 | Application failure, unavailable runtime dependency, invalid model, or inconsistent generated result |
| 2 | Invalid arguments, malformed or mismatched input, or an input/output file error |
| 3 | A live `solve` run proved infeasibility |
| 4 | A live `solve` run ended without a solution or an infeasibility proof |
| 5 | `verify` rejected the schedule or found no schedule to verify |

Summaries go to standard output. Errors, constraint violation summaries, and no-solution diagnostics go to standard error. `--help` is available for the root command and each subcommand.
