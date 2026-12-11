"""Motor pequeno de produções positivas: junção, agenda e encadeamento para frente.

Não conhece voluntários, categorias ou OR-Tools. As condições e ações vêm da base JSON.
Variáveis usam $nome; mensagens admitem somente {nome}, sem eval ou acesso a atributos.
"""
from dataclasses import dataclass
import hashlib
import json
import re
from string import Formatter

from .tipos import Conclusao, ErroEntrada

VAR = re.compile(r'^\$([a-z_][a-z0-9_]*)$')
NOME = re.compile(r'^[a-z_][a-z0-9_]*$')


def canonico(valor):
    return json.dumps(valor, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def chave(valor):
    return hashlib.sha256(canonico(valor).encode()).hexdigest()


@dataclass(frozen=True)
class FatoSE:
    id: str
    predicado: str
    campos: dict
    fontes: tuple[str, ...]


@dataclass(frozen=True)
class Disparo:
    id: str
    regra: str
    rodada: int
    prioridade: int
    vinculacoes: dict
    premissas: tuple[str, ...]
    fatos_produzidos: tuple[str, ...]
    conclusoes_produzidas: tuple[str, ...]


@dataclass(frozen=True)
class InferenciaSE:
    conclusoes: tuple[Conclusao, ...]
    memoria: tuple[FatoSE, ...]
    disparos: tuple[Disparo, ...]
    derivacoes: dict
    base_sha256: str
    rodadas: int


def variaveis(valor):
    if isinstance(valor, str):
        match = VAR.fullmatch(valor)
        if match:
            return {match[1]}
        if valor.startswith('$'):
            raise ErroEntrada(f'Variável inválida: {valor}.')
        campos = set()
        try:
            for _, campo, especificador, conversao in Formatter().parse(valor):
                if campo is not None:
                    if not NOME.fullmatch(campo) or especificador or conversao:
                        raise ErroEntrada('Mensagens aceitam somente campos simples {nome}.')
                    campos.add(campo)
        except ValueError as exc:
            raise ErroEntrada('Mensagem com delimitadores inválidos.') from exc
        return campos
    if isinstance(valor, dict):
        return set().union(*(variaveis(v) for v in valor.values())) if valor else set()
    if isinstance(valor, (list, tuple)):
        return set().union(*(variaveis(v) for v in valor)) if valor else set()
    return set()


def renderizar(valor, vinculacoes):
    if isinstance(valor, str):
        match = VAR.fullmatch(valor)
        return vinculacoes[match[1]] if match else valor.format_map(vinculacoes)
    if isinstance(valor, dict):
        return {k: renderizar(v, vinculacoes) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [renderizar(v, vinculacoes) for v in valor]
    return valor


def validar_base(base):
    if set(base) != {'versao', 'regras'} or not isinstance(base['versao'], str):
        raise ErroEntrada('Base de regras exige versão e regras.')
    if not isinstance(base['regras'], list) or not base['regras']:
        raise ErroEntrada('Base de regras vazia ou inválida.')
    ids = set()
    for regra in base['regras']:
        if set(regra) != {'id', 'prioridade', 'fontes', 'quando', 'entao'}:
            raise ErroEntrada('Esquema de regra inválido.')
        if not isinstance(regra['id'], str) or regra['id'] in ids:
            raise ErroEntrada('ID de regra ausente/duplicado.')
        ids.add(regra['id'])
        if type(regra['prioridade']) is not int or not isinstance(regra['fontes'], list):
            raise ErroEntrada('Prioridade ou fontes inválidas.')
        if not regra['fontes'] or any(not isinstance(f, str) for f in regra['fontes']):
            raise ErroEntrada('Regra deve declarar sua procedência.')
        if not isinstance(regra['quando'], list) or not regra['quando']:
            raise ErroEntrada('Regra sem condições.')
        ligadas = set()
        for padrao in regra['quando']:
            if set(padrao) != {'predicado', 'campos'} or not isinstance(padrao['campos'], dict):
                raise ErroEntrada('Padrão inválido.')
            if not isinstance(padrao['predicado'], str) or not NOME.fullmatch(padrao['predicado']):
                raise ErroEntrada('Predicado inválido.')
            for valor in padrao['campos'].values():
                # Correspondência de campos inteiros; sem expressões Python nos padrões.
                if isinstance(valor, str) and VAR.fullmatch(valor):
                    ligadas.add(VAR.fullmatch(valor)[1])
                elif variaveis(valor):
                    raise ErroEntrada('Condição aceita somente literal ou variável $nome.')
        if not isinstance(regra['entao'], list) or not regra['entao']:
            raise ErroEntrada('Regra sem ações.')
        for acao in regra['entao']:
            if not isinstance(acao, dict) or acao.get('tipo') not in ('afirmar', 'concluir'):
                raise ErroEntrada('Ação desconhecida.')
            exigidos = ({'tipo', 'predicado', 'campos'} if acao['tipo'] == 'afirmar' else
                        {'tipo', 'regra', 'chave', 'classe', 'pares', 'valor', 'motivo'})
            if set(acao) != exigidos:
                raise ErroEntrada('Esquema de ação inválido.')
            if acao['tipo'] == 'afirmar' and (not isinstance(acao['predicado'], str)
                                            or not NOME.fullmatch(acao['predicado'])):
                raise ErroEntrada('Predicado da ação inválido.')
            if acao['tipo'] == 'concluir' and acao['classe'] not in (
                    'proibicao', 'limite_instrumental', 'incompatibilidade', 'cobertura', 'custo'):
                raise ErroEntrada('Classe de conclusão inválida.')
            if not variaveis(acao) <= ligadas:
                raise ErroEntrada('Ação usa variável não vinculada pelas condições.')


def combinar(padrao, fato, vinculacoes):
    novo = dict(vinculacoes)
    for campo, esperado in padrao['campos'].items():
        if campo not in fato.campos:
            return None
        valor = fato.campos[campo]
        match = VAR.fullmatch(esperado) if isinstance(esperado, str) else None
        if match:
            nome = match[1]
            if nome in novo and canonico(novo[nome]) != canonico(valor):
                return None
            novo[nome] = valor
        elif canonico(valor) != canonico(esperado):
            return None
    return novo


class MotorRegras:
    def __init__(self, base, max_disparos=10000, max_rodadas=100):
        validar_base(base)
        # Não permitir que o chamador altere a base durante uma execução.
        self.base = json.loads(canonico(base))
        if (type(max_disparos) is not int or max_disparos < 1
                or type(max_rodadas) is not int or max_rodadas < 1):
            raise ErroEntrada('Limites do motor devem ser inteiros positivos.')
        self.max_disparos = max_disparos
        self.max_rodadas = max_rodadas

    def executar(self, evento, fatos_iniciais):
        memoria, por_predicado, derivacoes = {}, {}, {}
        conclusoes, disparos, executadas = {}, [], set()

        def afirmar(predicado, campos, fontes, disparo=None):
            identificador = f'{evento}:F:{chave([predicado, campos])[:20]}'
            if identificador not in memoria:
                # Cópia JSON evita compartilhar listas mutáveis com ações/entradas.
                fato = FatoSE(identificador, predicado, json.loads(canonico(campos)), tuple(fontes))
                memoria[identificador] = fato
                por_predicado.setdefault(predicado, []).append(fato)
                derivacoes[identificador] = []
            else:
                anterior = memoria[identificador]
                unidas = tuple(dict.fromkeys(anterior.fontes + tuple(fontes)))
                if unidas != anterior.fontes:
                    fato = FatoSE(anterior.id, anterior.predicado, anterior.campos, unidas)
                    memoria[identificador] = fato
                    por_predicado[predicado] = [fato if f.id == identificador else f
                                                for f in por_predicado[predicado]]
            if disparo is not None and disparo not in derivacoes[identificador]:
                derivacoes[identificador].append(disparo)
            return identificador

        for fato in fatos_iniciais:
            afirmar(fato['predicado'], fato['campos'], fato['fontes'])

        def correspondencias(padroes, pos=0, vinculacoes=None, premissas=()):
            vinculacoes = {} if vinculacoes is None else vinculacoes
            if pos == len(padroes):
                yield vinculacoes, premissas
                return
            padrao = padroes[pos]
            for fato in por_predicado.get(padrao['predicado'], ()):
                novas = combinar(padrao, fato, vinculacoes)
                if novas is not None:
                    yield from correspondencias(padroes, pos + 1, novas, premissas + (fato.id,))

        for rodada in range(1, self.max_rodadas + 1):
            agenda = []
            for regra in self.base['regras']:
                for vinculacoes, premissas in correspondencias(regra['quando']):
                    ativacao = chave([regra['id'], vinculacoes, premissas])
                    if ativacao not in executadas:
                        agenda.append((regra, vinculacoes, premissas, ativacao))
            if not agenda:
                return InferenciaSE(tuple(sorted(conclusoes.values(), key=lambda c: c.id)),
                                    tuple(memoria.values()), tuple(disparos),
                                    {k: tuple(v) for k, v in derivacoes.items()},
                                    chave(self.base), rodada - 1)
            # Prioridade só ordena disparos; nunca altera custos ou resolve empates do solver.
            agenda.sort(key=lambda a: (-a[0]['prioridade'], a[0]['id'], a[3]))
            for regra, vinculacoes, premissas, ativacao in agenda:
                if len(disparos) >= self.max_disparos:
                    raise ErroEntrada('Limite de disparos do motor excedido; rever base de regras.')
                executadas.add(ativacao)
                did = f'{evento}:D:{ativacao[:20]}'
                fontes = tuple(dict.fromkeys([s for p in premissas for s in memoria[p].fontes]
                                            + regra['fontes']))
                novos_fatos, novas_conclusoes = [], []
                for modelo_acao in regra['entao']:
                    acao = renderizar(modelo_acao, vinculacoes)
                    if acao['tipo'] == 'afirmar':
                        novos_fatos.append(afirmar(acao['predicado'], acao['campos'], fontes, did))
                    else:
                        pares = acao['pares']
                        if (type(acao['valor']) is not int or acao['valor'] < 0
                                or not isinstance(pares, (list, tuple))
                                or any(not isinstance(p, (list, tuple)) or len(p) != 2
                                       or any(not isinstance(v, str) for v in p) for p in pares)):
                            raise ErroEntrada('Conclusão com pares/valor inválidos.')
                        cid = f"{evento}:{acao['regra']}:{acao['chave']}"
                        c = Conclusao(cid, acao['regra'], evento, acao['classe'],
                                     tuple(tuple(p) for p in pares), acao['valor'], acao['motivo'], fontes)
                        anterior = conclusoes.get(cid)
                        if anterior is not None:
                            if (anterior.tipo, anterior.pares, anterior.valor) != (c.tipo, c.pares, c.valor):
                                raise ErroEntrada(f'Conclusões contraditórias para {cid}.')
                            c = Conclusao(c.id, c.regra, c.evento, c.tipo, c.pares, c.valor,
                                         anterior.motivo, tuple(dict.fromkeys(anterior.fontes + c.fontes)))
                        conclusoes[cid] = c
                        novas_conclusoes.append(cid)
                disparos.append(Disparo(did, regra['id'], rodada, regra['prioridade'],
                                        json.loads(canonico(vinculacoes)), premissas,
                                        tuple(novos_fatos), tuple(novas_conclusoes)))
        raise ErroEntrada('Limite de rodadas do motor excedido; rever base de regras.')
