"""Tradução das conclusões para CP-SAT; sem reimplementar regras do domínio."""
from time import perf_counter

from .tipos import ErroEntrada, Parametros, Resultado


def construir_modelo(fatos, conclusoes):
    from ortools.sat.python import cp_model

    modelo = cp_model.CpModel()
    variaveis = {(p.id, f.id): modelo.new_bool_var(f'y_{p.id}_{f.id}')
                 for p in fatos.pessoas for f in fatos.funcoes}
    custos, vinculos = [], []
    ids = set()
    for c in conclusoes:
        if c.id in ids or c.evento != fatos.evento:
            raise ErroEntrada('Conclusão duplicada ou de outro evento.')
        ids.add(c.id)
        if any(par not in variaveis for par in c.pares):
            raise ErroEntrada('Conclusão referencia variável desconhecida.')
        soma = sum(variaveis[par] for par in c.pares)
        if c.tipo == 'custo':
            custos.append(c.valor * soma)
            vinculos.append((c.id, 'objetivo'))
            continue
        if c.tipo == 'proibicao':
            restricao = modelo.add(soma == c.valor)
        elif c.tipo in ('limite_instrumental', 'incompatibilidade'):
            restricao = modelo.add(soma <= c.valor)
        elif c.tipo == 'cobertura':
            restricao = modelo.add(soma >= c.valor)
        else:
            raise ErroEntrada(f'Tipo de conclusão desconhecido: {c.tipo}.')
        restricao.with_name(c.id)
        vinculos.append((c.id, f'restricao:{restricao.index}'))
    modelo.minimize(sum(custos))
    return modelo, variaveis, tuple(vinculos)


def extrair_resultado(solver, estado, variaveis, vinculos, segundos):
    """Nunca ler valores de uma execução que terminou sem solução."""
    tem_solucao = estado in ('OPTIMAL', 'FEASIBLE')
    alocacoes = tuple(sorted(par for par, var in variaveis.items() if solver.value(var))) if tem_solucao else None
    custo = round(solver.objective_value) if tem_solucao else None
    limite = solver.best_objective_bound if tem_solucao else None
    return Resultado(estado, alocacoes, custo, limite, segundos, len(variaveis), vinculos)


def resolver(fatos, conclusoes, parametros=Parametros()):
    from ortools.sat.python import cp_model

    parametros.validar()
    modelo, variaveis, vinculos = construir_modelo(fatos, conclusoes)
    erro = modelo.validate()
    if erro:
        return Resultado('MODEL_INVALID', None, None, None, 0.0, len(variaveis), vinculos, erro)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = parametros.limite_segundos
    solver.parameters.random_seed = parametros.semente
    solver.parameters.num_search_workers = parametros.trabalhadores
    inicio = perf_counter()
    estado = solver.solve(modelo)
    return extrair_resultado(solver, solver.status_name(estado), variaveis, vinculos,
                             perf_counter() - inicio)
