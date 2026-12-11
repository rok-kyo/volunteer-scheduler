# Architecture

The solve path derives model instructions from domain facts. Verification reads the facts and assignments directly.

```mermaid
flowchart TD
    Input[Scenario JSON] --> Reader[Scenario reader and validation]
    Reader --> Facts[Typed facts]
    Facts --> Adapt[Fact adaptation]
    Adapt --> Engine[Rule engine]
    Engine --> Conclusions[Conclusions]
    Facts --> Model[CP-SAT adapter]
    Conclusions --> Model
    Model --> Solver[CP-SAT]
    Solver --> Schedule[Assignments and reported cost]
    Facts --> Verify[Independent verifier]
    Schedule --> Verify
    Saved[Saved result with matching scenario identity] --> Verify
    Verify --> Report[Conformance and recomputed cost]
```

## Files to read

| File | Responsibility |
| --- | --- |
| [application.py](../src/volunteer_scheduler/application.py) | Coordinates solving and verification, rejecting inconsistent generated results. |
| [scenario_io.py](../src/volunteer_scheduler/scenario_io.py) | Reads the JSON contract, derives input facts, and fingerprints the scenario. |
| [validation.py](../src/volunteer_scheduler/validation.py) | Validates domain facts without loading study records. |
| [tipos.py](../src/volunteer_scheduler/core/tipos.py) | Defines domain facts, conclusions, solver results, and verification reports. |
| [conhecimento.py](../src/volunteer_scheduler/core/conhecimento.py) | Loads the rule base and builds initial working memory. |
| [motor_regras.py](../src/volunteer_scheduler/core/motor_regras.py) | Matches conditions, orders activations, fires rules, and records derivations. |
| [inferencia.py](../src/volunteer_scheduler/core/inferencia.py) | Connects fact adaptation and rule execution. |
| [modelo.py](../src/volunteer_scheduler/core/modelo.py) | Translates conclusions and invokes CP-SAT. |
| [verificacao.py](../src/volunteer_scheduler/core/verificacao.py) | Checks assignments and recomputes cost directly from facts. |
| [result_io.py](../src/volunteer_scheduler/result_io.py) | Writes results and reads candidate schedules tied to a scenario. |
| [cli.py](../src/volunteer_scheduler/cli.py) | Parses commands, protects output paths, and reports outcomes. |

## Solve flow

1. The CLI reads the scenario, validates its contract, and protects the input and existing output files from replacement.
2. The application runs inference. Initial memory contains eligibility, availability, competence, preference, and coverage facts.
3. The engine emits conclusions. The CP-SAT adapter creates variables from the facts and constraints or costs from those conclusions.
4. The adapter validates and solves the model using the requested parameters.
5. For a solution, result construction independently checks assignments and cost. The application rejects an inconsistent generated result before writing it.
6. The CLI writes the result and prints a summary. A state without a solution has null assignments, cost, and verification.

## Verify flow

Verification checks the scenario identity and result structure, then passes candidate assignments and reported cost to the direct verifier. Saved solver states, success flags, and trace records do not substitute for this check. A saved result without assignments cannot establish conformance or prove infeasibility.

The verifier path does not import the solver, inference wrapper, rule engine, or rule loader. [CLI tests](../tests/test_cli.py) block those imports, including OR-Tools, and verify conformant and altered fixtures in subprocesses. Both paths still share scenario parsing and domain definitions.

## Following one cost term

The [preference scenario](../examples/preference.json) makes B competent in piano and vocals, with piano as the declared preference. Follow B's vocal assignment through the [saved result](../examples/results/preference.json):

| Step | Evidence |
| --- | --- |
| Input facts | B has valid vocal competence, and vocals are not preferred. |
| Production | `RC07_nao_preferida` emits a cost conclusion. |
| Conclusion | `DEMO_PREFERENCE:RC07:B/vocal`, type `custo`, value `1`. |
| Model | The term is `1 * x[B,vocal]`, with model target `objetivo`. |
| Coverage | B and D are the available competent vocalists needed for the minimum of two. |
| Direct check | The verifier reads the preference declaration and recomputes cost one. |

RC01 and RC02 also illustrate chaining: one production derives a person's restriction fact, and another consumes it to prohibit assignments in a later round. [Rule-engine tests](../tests/test_rule_engine.py) cover chaining and provenance.

## Trace boundaries

In memory, rule execution retains working memory, fired activations and their premises, produced facts and conclusions, derivation links, the rule-base digest, and round count. Refraction prevents the same activation from firing again. Conflicting conclusions with the same ID are rejected. Firing and round limits bound execution.

The result JSON exports a summary: rule-base digest, fired rule IDs, conclusions, source labels, and model links. It omits the complete working memory and derivation graph. There is no CLI command for exporting the full in-memory trace.

The scenario digest identifies the parsed JSON content, with object keys normalized and array order preserved. It is not an authenticity guarantee. Verification does not establish whether a saved solver status or bound was obtained from an actual optimization run.
