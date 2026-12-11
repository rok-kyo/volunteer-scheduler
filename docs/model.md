# Scheduling model

The implementation is in [modelo.py](../src/volunteer_scheduler/core/modelo.py). It creates the assignment variables from the facts and translates conclusions emitted by the [rule base](../src/volunteer_scheduler/config/rules.json) into CP-SAT constraints and objective terms.

## Variables and facts

Let `P` be the people, `R` the roles, `I` the instrumental roles, and `C` the coverage categories. Each role belongs to one category. The scenario supplies a minimum `m[c]` for each category.

For every person and role, the model creates a binary variable:

```text
x[p,r] = 1 when person p is assigned to role r; otherwise 0
```

Variables are created even for forbidden pairs, then constrained to zero. A person may remain unassigned. Eligibility and competence validity use inclusive date intervals evaluated on the event date.

## Mandatory rules

| Family | Condition or constraint |
| --- | --- |
| RC01 | An ineligible person's assignment variables equal zero. |
| RC02 | An unavailable person's assignment variables equal zero. |
| RC03 | A person-role pair without valid competence equals zero. |
| RC04 | For each person, `sum(x[p,r] for r in I) <= 1`. |
| RC05 | For each instrument that disallows vocals, `x[p,instrument] + x[p,vocal] <= 1`. |
| RC06 | For each category c, `sum(x[p,r] for p in P, r in category c) >= m[c]`. |

An instrumental role that allows vocals can be combined with singing. In the basic example, B plays piano and sings: one person contributes two assignments in different categories.

Coverage sets a minimum, with no corresponding maximum. Mandatory constraints are never relaxed to reduce preference cost. If they cannot all be met, the scenario is infeasible.

## Preference cost

RC07 assigns cost zero when a person declares no preference or the role is preferred. Another role with valid competence costs one. The objective is:

```text
minimize sum(c[p,r] * x[p,r])
```

A zero cost does not override a prohibition. Non-preferred assignments remain permitted when the other rules allow them. Cost counts assignments, so a person assigned to two non-preferred roles would contribute two units.

In [preference.json](../examples/preference.json), B prefers piano but is needed on vocals as well. The optimal cost is one. In [extra-vocal.json](../examples/extra-vocal.json), three vocalists can be assigned at zero cost. The objective is nonnegative, so this conformant zero-cost witness is also optimal. The [example guide](../examples/README.md) describes the additional fixing constraints used to prepare that particular witness; they are absent from the normal solve path.

There is no secondary objective to reduce participant count. Ties can produce different assignments. The model does not measure satisfaction, rotation, fairness between events, or changes from a historical schedule.

## From conclusions to CP-SAT

Each conclusion carries an ID, rule, event, type, person-role pairs, value, reason, and source labels. The adapter uses these types:

| Type | Translation |
| --- | --- |
| `proibicao` | Sum of the listed variables equals the value, zero in this rule base. |
| `limite_instrumental` | Sum is at most the value. |
| `incompatibilidade` | Sum is at most the value. |
| `cobertura` | Sum is at least the value. |
| `custo` | Value multiplied by the sum becomes an objective term. |

The adapter rejects duplicate conclusion IDs, conclusions for another event, unknown pairs, and unsupported types. It names constraints using conclusion IDs and records links to their model positions or to the objective. Rule firing priorities do not become optimization weights.

Before solving, the adapter validates the model. Parameters specify a time limit, random seed, and worker count. Assignments are read only for `OPTIMAL` and `FEASIBLE`. Other states carry no assignments or cost; the [CLI reference](cli.md) explains their exit codes.

## Independent conformance check

[verificacao.py](../src/volunteer_scheduler/core/verificacao.py) checks the input facts and assignments directly. It does not use inferred conclusions, CP-SAT constraints, or the saved verification report. It checks duplicate and unknown pairs, eligibility, availability, competence, instrument limits, vocal compatibility, and minimum coverage. It also recomputes preference cost and compares it with the reported value.

The checker shares the domain facts and validation contract with the solver path. Its agreement with the solver does not prove that all relevant real-world requirements have been captured. It checks conformance and cost, without proving optimality.

The [core tests](../tests/test_core.py) enumerate competence-based assignment subsets on small instances, filter them through the verifier, and compare the resulting minimum or infeasibility with CP-SAT. This comparison depends on the verifier's correctness. Separate violation tests exercise the individual checks; the [example tests](../tests/test_examples.py) cover the public fixtures.
