# JSON formats, version 1

The public formats use English field names. The core retains its original Portuguese identifiers. All fields listed below are required; additional fields are rejected. Files use UTF-8 JSON. Duplicate object keys, `NaN`, and `Infinity` are rejected.

## Scenario

| Field | Contents |
|---|---|
| `schema_version` | Integer `1` |
| `event` | Object with `id` and `date` |
| `period` | Object with `start` and `end`, containing the event date |
| `roles` | Array of role objects |
| `coverage` | Nonempty object mapping category IDs to nonnegative integer minimums |
| `people` | Array of person objects |
| `competencies` | Array of competence objects |

Dates must use `YYYY-MM-DD`, and interval endpoints are inclusive. Identifiers match `[A-Za-z][A-Za-z0-9_-]*`. Each role and person ID must be unique; each person-role competence pair can occur only once. Boolean fields require JSON `true` or `false`, rather than integers or strings.

A role has these fields:

| Field | Meaning |
|---|---|
| `id` | Role ID |
| `category` | Category with an entry in `coverage` |
| `instrumental` | Whether the role is an instrument |
| `allows_vocals` | Whether this instrument can be combined with vocals |

The model requires the non-instrumental role ID `vocal`. All other roles must be instrumental. Role and category names in fictional test fixtures retain the original Portuguese vocabulary.

A person has these fields:

| Field | Meaning |
|---|---|
| `id` | Person ID |
| `eligible_from`, `eligible_until` | Eligibility interval, with start no later than end |
| `unavailable` | Boolean indicating an active restriction for this event |
| `preferred_roles` | `null` for no preference, or a nonempty array of distinct role IDs |

Every preferred role must have a registered competence for that person. Preferences do not create competence. A person may have several preferred roles. Each person must have at least one registered competence, even when they are unavailable for the event.

A competence has `person`, `role`, `valid_from`, and `valid_until`. Its identifiers must reference an existing person and role, and its interval must be inside the person's eligibility interval. A competence that does not cover the event date cannot authorize an assignment on that date.

The input omits derived fields:

- Eligibility on the event date is calculated from the person's interval.
- Availability is eligibility combined with the absence of an active restriction.
- A competent assignment costs zero for a preferred role or a person with no preference; otherwise it costs one.
- Provenance labels are constructed from the event and entity IDs. Input file paths are not included in those labels.

The adapter produces the existing `Fatos`, `Pessoa`, `Funcao`, `Competencia`, and `Disponibilidade` contracts. It validates the structure and cross-references before passing facts to domain validation. An unfillable coverage requirement is valid input: its infeasibility is decided by the solver.

## Scenario identity

The adapter computes SHA-256 over the complete scenario document serialized with sorted object keys, compact separators, UTF-8, and unescaped Unicode. Whitespace and object key order do not change this digest. Array order remains significant. This is a document identity, not a claim that two differently ordered scenarios have different scheduling semantics.

A result must contain both the event ID and this digest. Reading it against a different scenario version fails. The digest detects a mismatch; it is not a signature and does not authenticate who produced a result.

## Result

| Field | Contents |
|---|---|
| `schema_version` | Integer `1` |
| `scenario` | Object with the scenario `id` and `sha256` |
| `solver` | Status, cost, bound, elapsed time, and parameters |
| `assignments` | Array of objects with `person` and `role`, or `null` without a solution |
| `verification` | Recomputed conformance report when writing a solution, or `null` |
| `trace` | Rule-base digest, fired rule IDs, and conclusions linked to model targets |

`solver` contains:

| Field | Meaning |
|---|---|
| `status` | `OPTIMAL`, `FEASIBLE`, `INFEASIBLE`, `UNKNOWN`, or `MODEL_INVALID` |
| `cost` | Nonnegative integer objective value, or `null` |
| `best_bound` | Finite lower bound no greater than the cost, or `null`; must equal the cost for `OPTIMAL` |
| `seconds` | Finite nonnegative elapsed time |
| `parameters` | `time_limit_seconds` (positive finite number), `seed` (integer from 0 to 2³¹−1), and `workers` (positive integer) |

`OPTIMAL` and `FEASIBLE` require assignments, cost, bound, and verification. The other states require all four to be `null`. An empty assignment array is distinct from no solution: a valid scenario with zero coverage may admit an empty schedule.

`verification` contains `conformant` (boolean), `cost` (recomputed integer), `violations` (array of messages), `coverage` (array of `category`, `minimum`, and `actual` objects), `people` (number assigned), and `assignments` (number of person-role pairs).

`trace` contains `rules_sha256`, `fired_rules` (IDs in firing order), and `conclusions`. Each conclusion contains `id`, `rule`, `type`, `pairs`, `value`, `reason`, `sources`, and `model_target`. Pairs use the same person-role objects as assignments. Conclusion types and model target labels retain their core identifiers. Source labels refer to the public rule descriptions and scenario entities.

The reader checks the format and scenario identity. It treats solver status, trace, and the saved verification report as producer claims. Assignment competence, coverage, duplicate pairs, and cost must be checked again by the independent verifier. That check establishes conformance and recalculates cost; it does not prove a saved claim of optimality or infeasibility.

## Python API

`scenario_io.py` provides `parse_scenario(document)` and `read_scenario(path)`, returning a `Scenario` with `facts` and `sha256`. `read_json(path)` and `write_json(path, document)` handle file encoding and serialization. The generic writer does not validate a scenario; call `parse_scenario` before writing scenario data.

`result_io.py` provides:

- `result_document(scenario, result, parameters, inference)` to serialize a solver result and recompute its verification report.
- `parse_result(document, scenario)` and `read_result(path, scenario)` to return a `CandidateSchedule` with `status`, `assignments`, and `cost`.
- `write_result(path, document, scenario)` to check the result structure and identity before writing it.

File writers refuse to replace existing files by default. Replacement requires the explicit keyword `overwrite=True`. Serialization completes before the output is opened, so invalid numeric values do not truncate an existing file.

These modules use the Python standard library and the existing domain contracts. Importing the JSON reader or verifier does not import OR-Tools. The [fictional examples](../examples/README.md) include scenario and result files with documented expectations. The [CLI reference](cli.md) explains how to solve and verify them from the terminal.
