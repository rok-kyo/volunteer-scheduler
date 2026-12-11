"""Exemplos sem dados do estudo real, usados na verificação do núcleo."""
from datetime import date

from volunteer_scheduler.core.tipos import Competencia, Disponibilidade, Fatos, Funcao, Pessoa


def evento_referencia(preferencia_piano=False):
    inicio, fim = date(2026, 2, 1), date(2026, 12, 27)
    funcoes = (
        Funcao('percussao', 'ritmo', True, False), Funcao('piano', 'harmonico', True, True),
        Funcao('violao', 'harmonico', True, True), Funcao('guitarra', 'melodico', True, True),
        Funcao('baixo', 'melodico', True, True), Funcao('vocal', 'vocal', False, False))
    pessoas = tuple(Pessoa(v, inicio, fim, not (v == 'B' and preferencia_piano), 'ficticio')
                    for v in 'ABCD')
    pares = [('A', 'percussao'), ('B', 'piano'), ('B', 'vocal'), ('C', 'guitarra'), ('D', 'vocal')]
    competencias = tuple(Competencia(v, f, inicio, fim,
                                      f == 'piano' if v == 'B' and preferencia_piano else None,
                                      int(v == 'B' and f == 'vocal' and preferencia_piano), 'ficticio')
                         for v, f in pares)
    return Fatos('F001', date(2026, 10, 1), inicio, fim, funcoes,
                  (('ritmo', 1), ('harmonico', 1), ('melodico', 1), ('vocal', 2)),
                  pessoas, competencias,
                  tuple(Disponibilidade(p.id, True, False, True, ('ficticio',)) for p in pessoas))


def evento_demonstracao_se():
    """Seis pessoas fictícias: bloqueios, acúmulos e preferência necessária."""
    referencia = evento_referencia()
    inicio, fim = referencia.inicio_base, referencia.fim_base
    entrada_felipe = date(2026, 10, 8)
    pessoas = (
        Pessoa('Ana', inicio, fim, False, 'ficticio:cadastro:Ana'),
        Pessoa('Bruno', inicio, fim, True, 'ficticio:cadastro:Bruno'),
        Pessoa('Carla', inicio, fim, True, 'ficticio:cadastro:Carla'),
        Pessoa('Diego', inicio, fim, True, 'ficticio:cadastro:Diego'),
        Pessoa('Elisa', inicio, fim, True, 'ficticio:cadastro:Elisa'),
        Pessoa('Felipe', entrada_felipe, fim, True, 'ficticio:cadastro:Felipe'))
    competencias = tuple(Competencia(v, f, entrada_felipe if v == 'Felipe' else inicio, fim,
                                     f == 'piano' if v == 'Ana' else None,
                                     int(v == 'Ana' and f == 'vocal'), f'ficticio:competencia:{v}/{f}')
                         for v, f in [('Ana', 'piano'), ('Ana', 'vocal'),
                                      ('Bruno', 'percussao'), ('Bruno', 'vocal'),
                                      ('Carla', 'baixo'), ('Diego', 'vocal'),
                                      ('Elisa', 'violao'), ('Felipe', 'vocal')])
    disponibilidades = tuple(Disponibilidade(p.id, p.id != 'Felipe', p.id == 'Elisa',
                                            p.id not in ('Elisa', 'Felipe'),
                                            (f'ficticio:disponibilidade:{p.id}',)) for p in pessoas)
    return Fatos('FSE001', date(2026, 10, 1), inicio, fim, referencia.funcoes,
                  referencia.coberturas, pessoas, competencias, disponibilidades)


def scenario_document(preference=False):
    """Represent the existing fictional reference using the public JSON contract."""
    facts = evento_referencia(preference)
    return {
        'schema_version': 1,
        'event': {'id': facts.evento, 'date': facts.data.isoformat()},
        'period': {'start': facts.inicio_base.isoformat(), 'end': facts.fim_base.isoformat()},
        'roles': [{'id': r.id, 'category': r.categoria, 'instrumental': r.instrumental,
                   'allows_vocals': r.permite_vocal} for r in facts.funcoes],
        'coverage': dict(facts.coberturas),
        'people': [{'id': p.id, 'eligible_from': p.inicio.isoformat(), 'eligible_until': p.fim.isoformat(),
                    'unavailable': False,
                    'preferred_roles': None if p.sem_preferencia else [
                        c.funcao for c in facts.competencias if c.pessoa == p.id and c.preferida]}
                   for p in facts.pessoas],
        'competencies': [{'person': c.pessoa, 'role': c.funcao, 'valid_from': c.inicio.isoformat(),
                          'valid_until': c.fim.isoformat()} for c in facts.competencias],
    }
