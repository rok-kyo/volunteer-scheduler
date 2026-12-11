"""Fatos e resultados independentes da biblioteca de otimização."""
from dataclasses import dataclass
from datetime import date
import math


class ErroEntrada(ValueError):
    """Dados inválidos não são uma prova de inviabilidade do evento."""


@dataclass(frozen=True)
class Funcao:
    id: str
    categoria: str
    instrumental: bool
    permite_vocal: bool


@dataclass(frozen=True)
class Pessoa:
    id: str
    inicio: date
    fim: date
    sem_preferencia: bool
    origem: str


@dataclass(frozen=True)
class Competencia:
    pessoa: str
    funcao: str
    inicio: date
    fim: date
    preferida: bool | None
    penalidade: int
    origem: str


@dataclass(frozen=True)
class Disponibilidade:
    pessoa: str
    elegivel: bool
    restricao_ativa: bool
    disponivel: bool
    origem: tuple[str, ...]


@dataclass(frozen=True)
class Fatos:
    evento: str
    data: date
    inicio_base: date
    fim_base: date
    funcoes: tuple[Funcao, ...]
    coberturas: tuple[tuple[str, int], ...]
    pessoas: tuple[Pessoa, ...]
    competencias: tuple[Competencia, ...]
    disponibilidades: tuple[Disponibilidade, ...]


@dataclass(frozen=True)
class Conclusao:
    id: str
    regra: str
    evento: str
    tipo: str
    pares: tuple[tuple[str, str], ...]
    valor: int
    motivo: str
    fontes: tuple[str, ...]


@dataclass(frozen=True)
class Parametros:
    limite_segundos: float = 30.0
    semente: int = 42
    trabalhadores: int = 1

    def validar(self):
        if (type(self.limite_segundos) not in (int, float)
                or not math.isfinite(self.limite_segundos) or self.limite_segundos <= 0):
            raise ErroEntrada('Limite de tempo deve ser positivo e finito.')
        if type(self.semente) is not int or not 0 <= self.semente < 2**31:
            raise ErroEntrada('Semente deve ser inteiro entre 0 e 2**31-1.')
        if type(self.trabalhadores) is not int or self.trabalhadores < 1:
            raise ErroEntrada('Quantidade de trabalhadores deve ser inteira positiva.')


@dataclass(frozen=True)
class Resultado:
    estado: str
    alocacoes: tuple[tuple[str, str], ...] | None
    custo: int | None
    limite_inferior: float | None
    segundos: float
    variaveis: int
    vinculos: tuple[tuple[str, str], ...]
    diagnostico: str = ''


@dataclass(frozen=True)
class Conferencia:
    valida: bool
    violacoes: tuple[str, ...]
    custo: int
    coberturas: tuple[tuple[str, int, int], ...]
    pessoas: int
    alocacoes: int
