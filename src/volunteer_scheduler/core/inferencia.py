"""Integra fatos e base declarativa ao motor; a busca da escala cabe ao CP-SAT."""
from .conhecimento import BASE_PADRAO, carregar_base, memoria_inicial
from .motor_regras import MotorRegras


def inferir_com_rastro(fatos, caminho_base=BASE_PADRAO):
    return MotorRegras(carregar_base(caminho_base)).executar(fatos.evento, memoria_inicial(fatos))


def inferir(fatos, caminho_base=BASE_PADRAO):
    """Contrato anterior preservado para os clientes que só precisam das conclusões."""
    return inferir_com_rastro(fatos, caminho_base).conclusoes
