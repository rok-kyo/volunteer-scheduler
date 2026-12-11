"""Terminal commands for fictional scheduling scenarios and saved results."""
import argparse
from collections import defaultdict
import math
from pathlib import Path
import sys

from .application import solve_scenario, verify_candidate
from .core.tipos import ErroEntrada, Parametros
from .result_io import read_result, write_result
from .scenario_io import read_scenario

SUCCESS = 0
APPLICATION_ERROR = 1
INPUT_ERROR = 2
INFEASIBLE = 3
NO_SOLUTION = 4
REJECTED = 5

_VIOLATIONS = {
    'RC01': 'An assigned person is outside their eligibility period.',
    'RC02': 'An assigned person is unavailable for the event.',
    'RC03': 'An assignment lacks a valid competence.',
    'RC04': 'A person is assigned more than one instrument.',
    'RC05': 'An instrument and vocal assignment cannot be combined.',
    'RC06': 'A category is below its minimum coverage.',
    'RC07': 'The reported cost differs from the recomputed cost.',
}


def _positive_time(value):
    try:
        number = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError('expected a positive finite number') from exc
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError('expected a positive finite number')
    return number


def _seed(value):
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError('expected an integer from 0 to 2147483647') from exc
    if not 0 <= number < 2**31:
        raise argparse.ArgumentTypeError('expected an integer from 0 to 2147483647')
    return number


def _workers(value):
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError('expected a positive integer') from exc
    if number < 1:
        raise argparse.ArgumentTypeError('expected a positive integer')
    return number


def _parser():
    parser = argparse.ArgumentParser(
        prog='volunteer-scheduler',
        description='Schedule volunteers with explicit domain rules and CP-SAT.',
        epilog='Exit codes: 0 success; 1 application failure; 2 input error; '
               '3 proven infeasibility; 4 no solution found; 5 verification rejected.')
    commands = parser.add_subparsers(dest='command', required=True)
    solve = commands.add_parser('solve', help='Solve a JSON scenario and save a checked result.')
    solve.add_argument('scenario', type=Path, help='Scenario JSON file (format version 1).')
    solve.add_argument('--output', '-o', type=Path, required=True, help='Destination result JSON file.')
    solve.add_argument('--time-limit', type=_positive_time, default=30.0, metavar='SECONDS',
                       help='Positive solver time limit in seconds (default: 30).')
    solve.add_argument('--seed', type=_seed, default=42, help='Solver random seed (default: 42).')
    solve.add_argument('--workers', type=_workers, default=1,
                       help='Solver search workers (default: 1).')
    solve.add_argument('--force', action='store_true', help='Allow replacing an existing output file.')
    verify = commands.add_parser('verify', help='Recheck a saved schedule without running the solver.')
    verify.add_argument('scenario', type=Path, help='The original scenario JSON file.')
    verify.add_argument('result', type=Path, help='Saved result JSON file bound to that scenario.')
    return parser


def _check_destination(source, output, force):
    try:
        same = source.resolve() == output.resolve()
        if output.exists() and source.exists():
            same = same or source.samefile(output)
        if same:
            raise ErroEntrada('Output must not replace the input scenario, even with --force.')
        if output.exists() and not force:
            raise ErroEntrada('Output already exists; choose another path or use --force.')
    except OSError as exc:
        raise ErroEntrada(f'Cannot inspect output path: {exc}.') from exc


def _show_assignments(assignments):
    grouped = defaultdict(list)
    for person, role in assignments:
        grouped[person].append(role)
    print('Assignments:')
    if not grouped:
        print('  (empty schedule)')
    for person, roles in sorted(grouped.items()):
        print(f'  {person}: {", ".join(sorted(roles))}')


def _show_coverage(coverage):
    print('Coverage (assigned / minimum):')
    for category, minimum, actual in coverage:
        print(f'  {category}: {actual} / {minimum}')


def _violation_summary(violation):
    rule = violation.split(':', 1)[0]
    if rule in _VIOLATIONS:
        return f'{rule}: {_VIOLATIONS[rule]}'
    if violation == 'Par pessoa–função duplicado.':
        return 'Duplicate person-role assignment.'
    if violation.startswith('Identificador desconhecido:'):
        return 'Unknown person or role:' + violation.split(':', 1)[1]
    return 'Schedule violates a domain requirement; inspect the result and rule descriptions.'


def _solve(args):
    _check_destination(args.scenario, args.output, args.force)
    scenario = read_scenario(args.scenario)
    parameters = Parametros(args.time_limit, args.seed, args.workers)
    document = solve_scenario(scenario, parameters)
    write_result(args.output, document, scenario, overwrite=args.force)
    status = document['solver']['status']
    print(f'Scenario: {scenario.facts.evento}')
    print(f'Solver status: {status}')
    if document['assignments'] is not None:
        print(f'Cost: {document["solver"]["cost"]}')
        print('Verification: PASS')
        _show_assignments([(pair['person'], pair['role']) for pair in document['assignments']])
        _show_coverage([(row['category'], row['minimum'], row['actual'])
                        for row in document['verification']['coverage']])
    print(f'Result saved: {args.output}')
    if status in ('OPTIMAL', 'FEASIBLE'):
        return SUCCESS
    if status == 'INFEASIBLE':
        print('No schedule satisfies all mandatory constraints.', file=sys.stderr)
        return INFEASIBLE
    if status == 'UNKNOWN':
        print('No solution found; infeasibility was not proved.', file=sys.stderr)
        return NO_SOLUTION
    print('Model validation failed; no schedule was produced.', file=sys.stderr)
    return APPLICATION_ERROR


def _verify(args):
    scenario = read_scenario(args.scenario)
    candidate = read_result(args.result, scenario)
    checked = verify_candidate(scenario, candidate)
    print(f'Scenario: {scenario.facts.evento}')
    print(f'Saved solver status: {candidate.status} (not re-proved)')
    if checked is None:
        print('No assignments to verify. A saved status does not prove infeasibility.', file=sys.stderr)
        return REJECTED
    print(f'Recomputed cost: {checked.custo}')
    print(f'Reported cost: {candidate.cost}')
    _show_assignments(candidate.assignments)
    _show_coverage(checked.coberturas)
    if not checked.valida:
        print('Verification: FAIL', file=sys.stderr)
        for violation in checked.violacoes:
            print('  ' + _violation_summary(violation), file=sys.stderr)
        return REJECTED
    print('Verification: PASS (conformance and cost only)')
    return SUCCESS


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        return _solve(args) if args.command == 'solve' else _verify(args)
    except ErroEntrada as exc:
        print(f'Input error: {exc}', file=sys.stderr)
        return INPUT_ERROR
    except ImportError as exc:
        print(f'Runtime dependency unavailable: {exc}. Check the active Python environment.', file=sys.stderr)
        return APPLICATION_ERROR
    except Exception as exc:
        print(f'Application error: {exc}', file=sys.stderr)
        return APPLICATION_ERROR
