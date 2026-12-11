"""Base externa e adaptação dos fatos tipados para a memória do SE."""
import json
from pathlib import Path

from ..validation import validar_fatos
from .motor_regras import validar_base

BASE_PADRAO = Path(__file__).resolve().parents[1] / 'config/rules.json'

def carregar_base(caminho=BASE_PADRAO):
    base = json.loads(Path(caminho).read_text(encoding='utf-8'))
    validar_base(base)
    return base


def memoria_inicial(fatos):
    """Expõe os atributos já validados, sem decidir proibições ou penalidades."""
    validar_fatos(fatos)
    memoria = []

    def adicionar(predicado, campos, fontes):
        memoria.append({'predicado': predicado, 'campos': campos, 'fontes': list(fontes)})

    disp = {d.pessoa: d for d in fatos.disponibilidades}
    cadastro = {(c.pessoa, c.funcao): c for c in fatos.competencias
                if c.inicio <= fatos.data <= c.fim}
    for f in fatos.funcoes:
        adicionar('funcao', {'funcao': f.id, 'categoria': f.categoria,
                             'instrumental': f.instrumental, 'permite_vocal': f.permite_vocal},
                  [f'fatos:{fatos.evento}:funcoes:{f.id}'])
    for p in fatos.pessoas:
        d = disp[p.id]
        adicionar('pessoa', {'pessoa': p.id, 'elegivel': d.elegivel,
                             'restricao_ativa': d.restricao_ativa,
                             'sem_preferencia': p.sem_preferencia,
                             'inicio': p.inicio.isoformat(), 'fim': p.fim.isoformat()},
                  [p.origem, *d.origem])
        for f in fatos.funcoes:
            c = cadastro.get((p.id, f.id))
            adicionar('par', {'pessoa': p.id, 'funcao': f.id, 'data': fatos.data.isoformat(),
                              'habilitado': c is not None, 'sem_preferencia': p.sem_preferencia,
                              'preferida': c.preferida if c else None},
                      [p.origem, c.origem if c else
                       f'fatos:{fatos.evento}:sem_habilitacao_vigente:{p.id}/{f.id}'])
        adicionar('grupo_instrumental', {'pessoa': p.id,
                  'pares': [[p.id, f.id] for f in fatos.funcoes if f.instrumental]}, [p.origem])
    for categoria, minimo in fatos.coberturas:
        adicionar('cobertura', {'categoria': categoria, 'minimo': minimo,
                  'pares': [[p.id, f.id] for p in fatos.pessoas for f in fatos.funcoes
                            if f.categoria == categoria]},
                  [f'fatos:{fatos.evento}:coberturas:{categoria}'])
    return memoria
