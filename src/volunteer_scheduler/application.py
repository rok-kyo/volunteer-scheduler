"""Coordinate scheduling and verification without terminal or file operations."""
from .core.tipos import ErroEntrada, Parametros
from .core.verificacao import verificar
from .result_io import result_document


def solve_scenario(scenario, parameters=Parametros()):
    """Infer, solve, and reject any generated schedule that fails verification."""
    from .core.inferencia import inferir_com_rastro
    from .core.modelo import resolver

    parameters.validar()
    inference = inferir_com_rastro(scenario.facts)
    result = resolver(scenario.facts, inference.conclusoes, parameters)
    try:
        document = result_document(scenario, result, parameters, inference)
    except ErroEntrada as exc:
        raise RuntimeError(f'Solver output is inconsistent with the result contract: {exc}') from exc
    if document['verification'] is not None and not document['verification']['conformant']:
        raise RuntimeError('Generated schedule failed independent verification; no result was saved.')
    return document


def verify_candidate(scenario, candidate):
    """Recompute conformance and cost, or return None when there is no schedule."""
    if candidate.assignments is None:
        return None
    return verificar(scenario.facts, candidate.assignments, candidate.cost)
