# Implementation decisions

This document explains the choices present in the demonstration and their consequences for its scope.

## Solve one event at a time

Each scenario describes one event, its people, roles, and minimum coverage. This keeps each result tied to a specific set of facts. It excludes dependencies between events, such as rotation, workload balance, and limits on consecutive participation. Historical schedules and research execution outputs are outside the demonstration.

## Keep the objective explicit

Binary person-role variables and a single sum of preference penalties make each cost term inspectable. OR-Tools CP-SAT handles the resulting optimization problem. A non-preferred competent assignment costs one; the objective does not count people or measure satisfaction.

There is no secondary headcount objective. Additional zero-cost coverage can therefore appear in an optimal schedule. The three-vocalist fixture documents that behavior. `FEASIBLE` and `OPTIMAL` remain distinct because finding a conformant schedule does not by itself establish the best possible cost.

## Derive constraints through a bounded rule engine

The JSON rule base separates executable domain conditions from the CP-SAT adapter. The small Python engine supports positive pattern matching, variable bindings, fact assertions, and typed conclusions. Its recorded premises and derivations allow a reviewer to inspect how an input fact leads to a model instruction.

This is a restricted rule language with simple template fields, without evaluation of arbitrary Python expressions. Refraction and firing limits control execution. Rule priority orders activations and does not set objective weights. Supporting a new conclusion type requires extending the model adapter as well as the rule base.

## Maintain a separate verifier

The verifier implements the conformance checks directly from facts and assignments. It can reject an altered schedule even if the file still claims successful verification, and it can run without importing the solver or rule engine.

This separation adds maintenance work: changes to domain rules must be reflected in the verifier and tests. Both paths share the domain facts and their validation. Enumeration tests also use this verifier to select conformant candidates, so they cannot independently prove the verifier correct. Individual violation tests provide additional checks.

## Use JSON and a small CLI

The standard-library `argparse` interface exposes two operations, `solve` and `verify`. JSON inputs reject unknown fields, duplicate object keys, and invalid values. Derived facts such as preference penalties are calculated from the input declarations, avoiding a second user-supplied representation of the same decision.

Results carry an event ID and scenario digest to detect accidental pairing with another input. This identity check does not authenticate the producer. Verification recomputes conformance and cost; it does not certify stored solver claims.

The CLI refuses existing output files unless replacement is requested, and protects its input even when `--force` is used. Exit codes distinguish input errors, infeasibility, an unknown solver outcome, and failed verification. The [CLI reference](cli.md) defines them.

## Preserve the core while making installation independent

The internal Portuguese identifiers preserve the connection with the thesis implementation. Public JSON fields, commands, and documentation use English. The standalone validation module replaces imports from the study-data loader, and public rule source labels point to the rule documentation.

The package declares OR-Tools and includes the JSON rules as package data. Its source archive includes examples, tests, and documentation. Regular installation from both a wheel and a standalone source copy was checked outside the thesis directory; the test suite ran against the installed wheel without a source tree. The checked platform is Windows x64 with Python 3.12.14. Other platforms have not been verified.

## Record authorship and development assistance

The author defined the CSP formulation, domain rules, scope and limitations, technology stack, architecture, and development decisions. AI assisted with implementing code from that design and running automated tests. The [README disclosure](../README.md#authorship-and-ai-assistance) records that division of work. Runtime scheduling uses the rule engine and CP-SAT, with no AI service in the execution path.
