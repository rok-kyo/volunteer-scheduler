"""Read versioned JSON scenarios and adapt them to the domain contracts."""
from dataclasses import dataclass
from datetime import date
import hashlib
import json
import math
from pathlib import Path
import re

from .core.tipos import Competencia, Disponibilidade, ErroEntrada, Fatos, Funcao, Pessoa
from .validation import validar_fatos

SCHEMA_VERSION = 1
_IDENTIFIER = re.compile(r'[A-Za-z][A-Za-z0-9_-]*\Z')


@dataclass(frozen=True)
class Scenario:
    facts: Fatos
    sha256: str


def _object(value, fields, path):
    if type(value) is not dict:
        raise ErroEntrada(f'{path}: expected an object.')
    missing, extra = set(fields) - value.keys(), value.keys() - set(fields)
    if missing or extra:
        raise ErroEntrada(f'{path}: missing fields {sorted(missing)}; unknown fields {sorted(extra)}.')
    return value


def _list(value, path):
    if type(value) is not list:
        raise ErroEntrada(f'{path}: expected an array.')
    return value


def _string(value, path):
    if type(value) is not str or not value:
        raise ErroEntrada(f'{path}: expected a nonempty string.')
    return value


def _id(value, path):
    if type(value) is not str or not _IDENTIFIER.fullmatch(value):
        raise ErroEntrada(f'{path}: expected an identifier matching [A-Za-z][A-Za-z0-9_-]*.')
    return value


def _bool(value, path):
    if type(value) is not bool:
        raise ErroEntrada(f'{path}: expected a boolean.')
    return value


def _int(value, path):
    if type(value) is not int or value < 0:
        raise ErroEntrada(f'{path}: expected a nonnegative integer.')
    return value


def _number(value, path):
    if type(value) not in (int, float):
        raise ErroEntrada(f'{path}: expected a finite number.')
    try:
        finite = math.isfinite(value)
    except OverflowError:
        finite = False
    if not finite:
        raise ErroEntrada(f'{path}: expected a finite number.')
    return value


def _date(value, path):
    try:
        if type(value) is not str:
            raise ValueError
        parsed = date.fromisoformat(value)
        if parsed.isoformat() != value:
            raise ValueError
        return parsed
    except ValueError as exc:
        raise ErroEntrada(f'{path}: expected a valid YYYY-MM-DD date.') from exc


def _unique(values, path):
    if len(values) != len(set(values)):
        raise ErroEntrada(f'{path}: duplicate identifier or pair.')


def _version(value):
    if type(value) is not int or value != SCHEMA_VERSION:
        raise ErroEntrada(f'$.schema_version: only version {SCHEMA_VERSION} is supported.')


def _pairs_hook(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ErroEntrada(f'JSON: duplicate object key {key!r}.')
        result[key] = value
    return result


def _reject_constant(value):
    raise ErroEntrada(f'JSON: non-finite number {value!r} is not allowed.')


def read_json(path):
    """Reject duplicate keys, invalid UTF-8, and nonstandard JSON constants."""
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'),
                          object_pairs_hook=_pairs_hook, parse_constant=_reject_constant)
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        if isinstance(exc, ErroEntrada):
            raise
        raise ErroEntrada(f'Cannot read JSON: {exc}.') from exc


def write_json(path, document, *, overwrite=False):
    """Serialize before opening; create exclusively unless replacement is requested."""
    try:
        content = json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
        with Path(path).open('w' if overwrite else 'x', encoding='utf-8', newline='\n') as stream:
            stream.write(content)
    except (OSError, ValueError, TypeError) as exc:
        raise ErroEntrada(f'Cannot write JSON: {exc}.') from exc


def parse_scenario(document):
    """Validate the public format before invoking domain validation or inference."""
    _object(document, ('schema_version', 'event', 'period', 'roles', 'coverage',
                       'people', 'competencies'), '$')
    _version(document['schema_version'])
    event = _object(document['event'], ('id', 'date'), '$.event')
    event_id = _id(event['id'], '$.event.id')
    event_date = _date(event['date'], '$.event.date')
    period = _object(document['period'], ('start', 'end'), '$.period')
    start, end = (_date(period[k], '$.period.' + k) for k in ('start', 'end'))
    if not start <= event_date <= end:
        raise ErroEntrada('$.event.date: must be inside $.period, with start <= end.')

    roles = []
    for index, item in enumerate(_list(document['roles'], '$.roles')):
        path = f'$.roles[{index}]'
        _object(item, ('id', 'category', 'instrumental', 'allows_vocals'), path)
        roles.append(Funcao(_id(item['id'], path + '.id'), _id(item['category'], path + '.category'),
                            _bool(item['instrumental'], path + '.instrumental'),
                            _bool(item['allows_vocals'], path + '.allows_vocals')))
    _unique([r.id for r in roles], '$.roles')
    role_ids = {r.id for r in roles}
    coverage = document['coverage']
    if type(coverage) is not dict or not coverage:
        raise ErroEntrada('$.coverage: expected a nonempty category-to-minimum object.')
    minima = tuple((_id(k, '$.coverage key'), _int(v, f'$.coverage.{k}')) for k, v in coverage.items())
    if not roles or any(r.categoria not in coverage for r in roles):
        raise ErroEntrada('$.roles: require roles and a coverage entry for every category.')
    if 'vocal' not in role_ids or next(r for r in roles if r.id == 'vocal').instrumental:
        raise ErroEntrada('$.roles: require the non-instrumental role "vocal".')
    if any(r.id != 'vocal' and not r.instrumental for r in roles):
        raise ErroEntrada('$.roles: only "vocal" may be non-instrumental.')

    people, availability, preferences = [], [], {}
    for index, item in enumerate(_list(document['people'], '$.people')):
        path = f'$.people[{index}]'
        _object(item, ('id', 'eligible_from', 'eligible_until', 'unavailable', 'preferred_roles'), path)
        person_id = _id(item['id'], path + '.id')
        first, last = (_date(item[k], path + '.' + k) for k in ('eligible_from', 'eligible_until'))
        if first > last:
            raise ErroEntrada(path + ': eligible_from must not follow eligible_until.')
        blocked = _bool(item['unavailable'], path + '.unavailable')
        preferred = item['preferred_roles']
        if preferred is not None:
            preferred = [_id(v, path + '.preferred_roles') for v in _list(preferred, path + '.preferred_roles')]
            _unique(preferred, path + '.preferred_roles')
            if not preferred or not set(preferred) <= role_ids:
                raise ErroEntrada(path + '.preferred_roles: require known roles or null for no preference.')
        origin = f'scenario:{event_id}:people:{person_id}'
        people.append(Pessoa(person_id, first, last, preferred is None, origin))
        eligible = first <= event_date <= last
        availability.append(Disponibilidade(person_id, eligible, blocked, eligible and not blocked, (origin,)))
        preferences[person_id] = preferred
    _unique([p.id for p in people], '$.people')
    persons = {p.id: p for p in people}

    competencies = []
    for index, item in enumerate(_list(document['competencies'], '$.competencies')):
        path = f'$.competencies[{index}]'
        _object(item, ('person', 'role', 'valid_from', 'valid_until'), path)
        person_id, role_id = (_id(item[k], path + '.' + k) for k in ('person', 'role'))
        if person_id not in persons or role_id not in role_ids:
            raise ErroEntrada(path + ': unknown person or role.')
        first, last = (_date(item[k], path + '.' + k) for k in ('valid_from', 'valid_until'))
        person = persons[person_id]
        if not person.inicio <= first <= last <= person.fim:
            raise ErroEntrada(path + ': competence validity must be inside person eligibility.')
        preference = preferences[person_id]
        preferred = None if preference is None else role_id in preference
        competencies.append(Competencia(person_id, role_id, first, last, preferred,
                                        int(preferred is False),
                                        f'scenario:{event_id}:competencies:{person_id}/{role_id}'))
    _unique([(c.pessoa, c.funcao) for c in competencies], '$.competencies')
    for person in people:
        competent_roles = {c.funcao for c in competencies if c.pessoa == person.id}
        if not competent_roles:
            raise ErroEntrada(f'$.competencies: no competence registered for {person.id}.')
        if preferences[person.id] is not None and not set(preferences[person.id]) <= competent_roles:
            raise ErroEntrada(f'$.people ({person.id}).preferred_roles: preference requires a registered competence.')

    facts = Fatos(event_id, event_date, start, end, tuple(roles), minima,
                  tuple(people), tuple(competencies), tuple(availability))
    validar_fatos(facts)
    canonical = json.dumps(document, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    return Scenario(facts, hashlib.sha256(canonical.encode('utf-8')).hexdigest())


def read_scenario(path):
    return parse_scenario(read_json(path))
