"""Serialize solver output and read candidate schedules without trusting their claims."""
from dataclasses import dataclass
import re

from .core.tipos import ErroEntrada
from .core.verificacao import verificar
from .scenario_io import (SCHEMA_VERSION, _bool, _id, _int, _list, _number, _object,
                          _string, _version, read_json, write_json)

_STATUSES = {'OPTIMAL', 'FEASIBLE', 'INFEASIBLE', 'UNKNOWN', 'MODEL_INVALID'}
_SOLUTIONS = {'OPTIMAL', 'FEASIBLE'}
_HASH = re.compile(r'[a-f0-9]{64}\Z')


@dataclass(frozen=True)
class CandidateSchedule:
    status: str
    assignments: tuple[tuple[str, str], ...] | None
    cost: int | None


def _hash(value, path):
    if type(value) is not str or not _HASH.fullmatch(value):
        raise ErroEntrada(path + ': expected a lowercase SHA-256 digest.')
    return value


def _pairs(value, path):
    pairs = []
    for index, pair in enumerate(_list(value, path)):
        at = f'{path}[{index}]'
        _object(pair, ('person', 'role'), at)
        pairs.append((_id(pair['person'], at + '.person'), _id(pair['role'], at + '.role')))
    return tuple(pairs)


def _pair_documents(pairs):
    return [{'person': person, 'role': role} for person, role in pairs]


def parse_result(document, scenario):
    """Validate structure and scenario identity; do not certify assignments or optimality."""
    _object(document, ('schema_version', 'scenario', 'solver', 'assignments', 'verification', 'trace'), '$')
    _version(document['schema_version'])
    identity = _object(document['scenario'], ('id', 'sha256'), '$.scenario')
    _id(identity['id'], '$.scenario.id')
    _hash(identity['sha256'], '$.scenario.sha256')
    if identity['id'] != scenario.facts.evento or identity['sha256'] != scenario.sha256:
        raise ErroEntrada('$.scenario: result does not belong to the supplied scenario version.')
    solver = _object(document['solver'], ('status', 'cost', 'best_bound', 'seconds', 'parameters'), '$.solver')
    status = _string(solver['status'], '$.solver.status')
    if status not in _STATUSES:
        raise ErroEntrada('$.solver.status: unknown solver state.')
    seconds = _number(solver['seconds'], '$.solver.seconds')
    if seconds < 0:
        raise ErroEntrada('$.solver.seconds: expected a nonnegative duration.')
    parameters = _object(solver['parameters'], ('time_limit_seconds', 'seed', 'workers'), '$.solver.parameters')
    limit = _number(parameters['time_limit_seconds'], '$.solver.parameters.time_limit_seconds')
    seed = _int(parameters['seed'], '$.solver.parameters.seed')
    workers = _int(parameters['workers'], '$.solver.parameters.workers')
    if limit <= 0 or seed >= 2**31 or workers < 1:
        raise ErroEntrada('$.solver.parameters: require positive time/workers and seed < 2**31.')

    if status in _SOLUTIONS:
        assignments = _pairs(document['assignments'], '$.assignments')
        cost = _int(solver['cost'], '$.solver.cost')
        bound = _number(solver['best_bound'], '$.solver.best_bound')
        if bound > cost or (status == 'OPTIMAL' and bound != cost):
            raise ErroEntrada('$.solver.best_bound: inconsistent with cost and status.')
        check = _object(document['verification'], ('conformant', 'cost', 'violations', 'coverage',
                                                  'people', 'assignments'), '$.verification')
        _bool(check['conformant'], '$.verification.conformant')
        for field in ('cost', 'people', 'assignments'):
            _int(check[field], '$.verification.' + field)
        for violation in _list(check['violations'], '$.verification.violations'):
            _string(violation, '$.verification.violations[]')
        for row in _list(check['coverage'], '$.verification.coverage'):
            _object(row, ('category', 'minimum', 'actual'), '$.verification.coverage[]')
            _id(row['category'], '$.verification.coverage[].category')
            _int(row['minimum'], '$.verification.coverage[].minimum')
            _int(row['actual'], '$.verification.coverage[].actual')
    else:
        assignments, cost = None, None
        if any(value is not None for value in (document['assignments'], solver['cost'],
                                               solver['best_bound'], document['verification'])):
            raise ErroEntrada('$.solver: a state without a solution requires null assignments, cost, bound, verification.')

    trace = _object(document['trace'], ('rules_sha256', 'fired_rules', 'conclusions'), '$.trace')
    _hash(trace['rules_sha256'], '$.trace.rules_sha256')
    for rule in _list(trace['fired_rules'], '$.trace.fired_rules'):
        _string(rule, '$.trace.fired_rules[]')
    for conclusion in _list(trace['conclusions'], '$.trace.conclusions'):
        _object(conclusion, ('id', 'rule', 'type', 'pairs', 'value', 'reason', 'sources', 'model_target'),
                '$.trace.conclusions[]')
        for field in ('id', 'rule', 'type', 'reason', 'model_target'):
            _string(conclusion[field], '$.trace.conclusions[].' + field)
        _int(conclusion['value'], '$.trace.conclusions[].value')
        _pairs(conclusion['pairs'], '$.trace.conclusions[].pairs')
        for source in _list(conclusion['sources'], '$.trace.conclusions[].sources'):
            _string(source, '$.trace.conclusions[].sources[]')
    return CandidateSchedule(status, assignments, cost)


def result_document(scenario, result, parameters, inference):
    """Recompute verification when building a result; leave no-solution fields null."""
    parameters.validar()
    check = None
    if result.alocacoes is not None:
        checked = verificar(scenario.facts, result.alocacoes, result.custo)
        check = {'conformant': checked.valida, 'cost': checked.custo,
                 'violations': list(checked.violacoes),
                 'coverage': [{'category': category, 'minimum': minimum, 'actual': actual}
                              for category, minimum, actual in checked.coberturas],
                 'people': checked.pessoas, 'assignments': checked.alocacoes}
    targets = dict(result.vinculos)
    document = {
        'schema_version': SCHEMA_VERSION,
        'scenario': {'id': scenario.facts.evento, 'sha256': scenario.sha256},
        'solver': {'status': result.estado, 'cost': result.custo, 'best_bound': result.limite_inferior,
                   'seconds': result.segundos,
                   'parameters': {'time_limit_seconds': parameters.limite_segundos,
                                  'seed': parameters.semente, 'workers': parameters.trabalhadores}},
        'assignments': None if result.alocacoes is None else _pair_documents(result.alocacoes),
        'verification': check,
        'trace': {'rules_sha256': inference.base_sha256,
                  'fired_rules': [firing.regra for firing in inference.disparos],
                  'conclusions': [{'id': c.id, 'rule': c.regra, 'type': c.tipo,
                                   'pairs': _pair_documents(c.pares), 'value': c.valor,
                                   'reason': c.motivo, 'sources': list(c.fontes),
                                   'model_target': targets[c.id]} for c in inference.conclusoes]},
    }
    parse_result(document, scenario)
    return document


def read_result(path, scenario):
    return parse_result(read_json(path), scenario)


def write_result(path, document, scenario, *, overwrite=False):
    parse_result(document, scenario)
    write_json(path, document, overwrite=overwrite)
