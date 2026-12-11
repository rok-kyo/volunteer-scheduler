"""Validate domain facts without loading research records."""
from .core.tipos import ErroEntrada


def unicos(valores, nome):
    valores = list(valores)
    if len(valores) != len(set(valores)):
        raise ErroEntrada(f'Chave duplicada em {nome}.')


def validar_fatos(fatos):
    """Valida também instâncias fictícias antes de inferir ou verificar uma escala."""
    if not fatos.inicio_base <= fatos.data <= fatos.fim_base:
        raise ErroEntrada('Evento fora da vigência da base.')
    for valores, nome in (
        ([f.id for f in fatos.funcoes], 'funções'),
        ([p.id for p in fatos.pessoas], 'pessoas'),
        ([c for c, _ in fatos.coberturas], 'categorias'),
        ([(c.pessoa, c.funcao) for c in fatos.competencias], 'competências'),
        ([d.pessoa for d in fatos.disponibilidades], 'disponibilidades'),
    ):
        unicos(valores, nome)
    funcoes = {f.id: f for f in fatos.funcoes}
    pessoas = {p.id: p for p in fatos.pessoas}
    categorias = dict(fatos.coberturas)
    if not funcoes or not categorias or any(type(m) is not int or m < 0 for m in categorias.values()):
        raise ErroEntrada('Funções/coberturas ausentes ou inválidas.')
    if 'vocal' not in funcoes or funcoes['vocal'].instrumental:
        raise ErroEntrada('É necessária a função vocal não instrumental.')
    for f in fatos.funcoes:
        if (f.categoria not in categorias or type(f.instrumental) is not bool
                or type(f.permite_vocal) is not bool):
            raise ErroEntrada(f'Função inválida: {f.id}.')
        if f.id != 'vocal' and not f.instrumental:
            raise ErroEntrada('Função não instrumental desconhecida.')
    if {d.pessoa for d in fatos.disponibilidades} != set(pessoas):
        raise ErroEntrada('Exigir exatamente uma disponibilidade por pessoa.')
    for p in fatos.pessoas:
        if p.inicio > p.fim or type(p.sem_preferencia) is not bool:
            raise ErroEntrada(f'Cadastro inválido: {p.id}.')
    for d in fatos.disponibilidades:
        p = pessoas[d.pessoa]
        elegivel = p.inicio <= fatos.data <= p.fim
        if any(type(x) is not bool for x in (d.elegivel, d.restricao_ativa, d.disponivel)):
            raise ErroEntrada('Disponibilidade deve ter valores booleanos.')
        if d.elegivel != elegivel or d.disponivel != (elegivel and not d.restricao_ativa):
            raise ErroEntrada(f'Disponibilidade incoerente: {p.id}.')
    for c in fatos.competencias:
        if c.pessoa not in pessoas or c.funcao not in funcoes or c.inicio > c.fim:
            raise ErroEntrada('Competência com vínculo/vigência inválida.')
        p = pessoas[c.pessoa]
        if not p.inicio <= c.inicio <= c.fim <= p.fim:
            raise ErroEntrada('Competência fora do intervalo de elegibilidade.')
        if (p.sem_preferencia and c.preferida is not None) or (
                not p.sem_preferencia and type(c.preferida) is not bool):
            raise ErroEntrada('Preferência ausente ou incompatível com sem_preferencia.')
        esperado = 0 if p.sem_preferencia or c.preferida else 1
        if type(c.penalidade) is not int or c.penalidade != esperado:
            raise ErroEntrada('Penalidade não corresponde à regra R08.')
    for p in fatos.pessoas:
        cadastro = [c for c in fatos.competencias if c.pessoa == p.id]
        if not cadastro or (not p.sem_preferencia and not any(c.preferida for c in cadastro)):
            raise ErroEntrada(f'Cadastro de competências/preferência incompleto: {p.id}.')
