"""Conferência direta dos requisitos, independente do modelo e suas conclusões."""
from collections import Counter

from ..validation import validar_fatos
from .tipos import Conferencia


def verificar(fatos, alocacoes, custo_informado=None):
    validar_fatos(fatos)
    pessoas = {p.id: p for p in fatos.pessoas}
    funcoes = {f.id: f for f in fatos.funcoes}
    disp = {d.pessoa: d for d in fatos.disponibilidades}
    competencias = {(c.pessoa, c.funcao): c for c in fatos.competencias
                    if c.inicio <= fatos.data <= c.fim}
    violacoes = []
    pares = list(alocacoes)
    if len(pares) != len(set(pares)):
        violacoes.append('Par pessoa–função duplicado.')
    instrumentos = Counter()
    por_pessoa = {}
    cobertura = Counter()
    custo = 0
    for v, f in set(pares):
        if v not in pessoas or f not in funcoes:
            violacoes.append(f'Identificador desconhecido: {v}/{f}.')
            continue
        p = pessoas[v]
        if not p.inicio <= fatos.data <= p.fim:
            violacoes.append(f'RC01: {v} fora da elegibilidade.')
        if disp[v].restricao_ativa:
            violacoes.append(f'RC02: {v} indisponível.')
        c = competencias.get((v, f))
        if c is None:
            violacoes.append(f'RC03: {v}/{f} sem habilitação vigente.')
        else:
            # Recalcular R08 a partir da declaração, sem usar o termo do modelo.
            custo += 0 if p.sem_preferencia or c.preferida else 1
        instrumentos[v] += int(funcoes[f].instrumental)
        por_pessoa.setdefault(v, set()).add(f)
        cobertura[funcoes[f].categoria] += 1
    for v, quantidade in instrumentos.items():
        if quantidade > 1:
            violacoes.append(f'RC04: {v} em mais de um instrumento.')
    for v, exercidas in por_pessoa.items():
        if 'vocal' in exercidas:
            for f in exercidas:
                if funcoes[f].instrumental and not funcoes[f].permite_vocal:
                    violacoes.append(f'RC05: {v} acumula {f} e vocal.')
    contagens = []
    for categoria, minimo in fatos.coberturas:
        obtida = cobertura[categoria]
        contagens.append((categoria, minimo, obtida))
        if obtida < minimo:
            violacoes.append(f'RC06: cobertura {categoria} {obtida} < {minimo}.')
    if custo_informado is not None and custo_informado != custo:
        violacoes.append(f'RC07: custo informado {custo_informado} difere do recalculado {custo}.')
    return Conferencia(not violacoes, tuple(sorted(violacoes)), custo, tuple(contagens),
                       len({v for v, _ in pares}), len(pares))
