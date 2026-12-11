"""Casos de domínio e comparação do CP-SAT com enumeração fictícia."""
from dataclasses import replace
from datetime import date
from itertools import product
from unittest import TestCase
from unittest.mock import Mock

from volunteer_scheduler.validation import validar_fatos
from tests.fixtures import evento_referencia
from volunteer_scheduler.core.inferencia import inferir
from volunteer_scheduler.core.modelo import construir_modelo, extrair_resultado, resolver
from volunteer_scheduler.core.tipos import Competencia, Disponibilidade, ErroEntrada, Parametros, Pessoa
from volunteer_scheduler.core.verificacao import verificar



def nova_competencia(fatos, pessoa, funcao):
    return Competencia(pessoa, funcao, fatos.inicio_base, fatos.fim_base, None, 0, 'ficticio')


class ValidacaoEConferencia(TestCase):
    def setUp(self):
        self.f = evento_referencia()
        self.escala = (('A', 'percussao'), ('B', 'piano'), ('B', 'vocal'),
                       ('C', 'guitarra'), ('D', 'vocal'))

    def test_solucao_referencia_e_custo(self):
        self.assertTrue(verificar(self.f, self.escala, 0).valida)
        self.assertTrue(verificar(evento_referencia(True), self.escala, 1).valida)
        self.assertFalse(verificar(self.f, self.escala, 1).valida)

    def test_verificador_detecta_violacoes(self):
        cenarios = [
            (self.escala + (('A', 'vocal'),), 'RC03'),
            (self.escala + (('B', 'violao'),), 'RC04'),
            (self.escala + (('A', 'vocal'),), 'RC05'),
            (self.escala[:-1], 'RC06'),
            (self.escala + (self.escala[0],), 'duplicado'),
            (self.escala + (('X', 'vocal'),), 'desconhecido'),
        ]
        for escala, esperado in cenarios:
            with self.subTest(esperado=esperado):
                self.assertTrue(any(esperado in v for v in verificar(self.f, escala).violacoes))

    def test_indisponibilidade_e_elegibilidade(self):
        f = replace(self.f, disponibilidades=(replace(self.f.disponibilidades[0],
                    restricao_ativa=True, disponivel=False),) + self.f.disponibilidades[1:])
        self.assertTrue(any('RC02' in v for v in verificar(f, self.escala).violacoes))
        p = replace(self.f.pessoas[0], inicio=date(2026, 10, 2))
        cs = tuple(replace(c, inicio=p.inicio) if c.pessoa == 'A' else c for c in self.f.competencias)
        f = replace(self.f, pessoas=(p,) + self.f.pessoas[1:], competencias=cs,
                    disponibilidades=(replace(self.f.disponibilidades[0], elegivel=False, disponivel=False),)
                    + self.f.disponibilidades[1:])
        self.assertTrue(any('RC01' in v for v in verificar(f, self.escala).violacoes))

    def test_datas_inclusivas(self):
        validar_fatos(replace(self.f, data=self.f.inicio_base))
        validar_fatos(replace(self.f, data=self.f.fim_base))
        with self.assertRaises(ErroEntrada):
            validar_fatos(replace(self.f, data=date(2027, 1, 1)))

    def test_dados_invalidos(self):
        for f in [replace(self.f, disponibilidades=self.f.disponibilidades[:-1]),
                  replace(self.f, competencias=self.f.competencias + (self.f.competencias[0],)),
                  replace(self.f, competencias=(replace(self.f.competencias[0], penalidade=1),)
                          + self.f.competencias[1:]),
                  replace(self.f, disponibilidades=(replace(self.f.disponibilidades[0], disponivel=False),)
                          + self.f.disponibilidades[1:])]:
            with self.subTest(f=f), self.assertRaises(ErroEntrada):
                validar_fatos(f)

    def test_custos_e_procedencia(self):
        conclusoes = inferir(evento_referencia(True))
        custos = {c.pares[0]: c.valor for c in conclusoes if c.tipo == 'custo'}
        self.assertEqual(custos[('B', 'piano')], 0)
        self.assertEqual(custos[('B', 'vocal')], 1)
        self.assertEqual(len({c.id for c in conclusoes}), len(conclusoes))
        self.assertTrue(all(c.fontes and c.evento == 'F001' for c in conclusoes))

    def test_parametros_invalidos(self):
        for p in (Parametros(0), Parametros(float('nan')), Parametros(float('inf')),
                  Parametros(semente=-1), Parametros(trabalhadores=0)):
            with self.assertRaises(ErroEntrada):
                p.validar()

    def test_estados_sem_solucao_nao_leem_valores(self):
        for estado in ('UNKNOWN', 'INFEASIBLE', 'MODEL_INVALID'):
            solver = Mock()
            r = extrair_resultado(solver, estado, {('A', 'vocal'): object()}, (), 0.1)
            self.assertIsNone(r.alocacoes)
            self.assertIsNone(r.custo)
            self.assertIsNone(r.limite_inferior)
            solver.value.assert_not_called()


class SolverFicticio(TestCase):
    def resolver(self, f):
        r = resolver(f, inferir(f))
        if r.alocacoes is not None:
            self.assertTrue(verificar(f, r.alocacoes, r.custo).valida)
        return r

    def test_otimo_contra_enumeracao(self):
        for prefere in (False, True):
            f = evento_referencia(prefere)
            pares = [(c.pessoa, c.funcao) for c in f.competencias]
            custos = []
            for bits in product((0, 1), repeat=len(pares)):
                conferencia = verificar(f, [par for par, ativo in zip(pares, bits) if ativo])
                if conferencia.valida:
                    custos.append(conferencia.custo)
            r = self.resolver(f)
            self.assertEqual(r.estado, 'OPTIMAL')
            self.assertEqual(r.custo, min(custos))

    def test_falta_de_candidatos_e_indisponibilidade(self):
        f = evento_referencia()
        # A passa a ter apenas vocal: categoria ritmo fica sem habilitados.
        sem_ritmo = replace(f, competencias=(replace(f.competencias[0], funcao='vocal'),) + f.competencias[1:])
        self.assertEqual(self.resolver(sem_ritmo).estado, 'INFEASIBLE')
        indisponivel = replace(f, disponibilidades=(replace(f.disponibilidades[0],
                              restricao_ativa=True, disponivel=False),) + f.disponibilidades[1:])
        self.assertEqual(self.resolver(indisponivel).estado, 'INFEASIBLE')
        inicio = date(2026, 10, 2)
        inelegivel = replace(f, pessoas=(replace(f.pessoas[0], inicio=inicio),) + f.pessoas[1:],
                            competencias=(replace(f.competencias[0], inicio=inicio),) + f.competencias[1:],
                            disponibilidades=(replace(f.disponibilidades[0], elegivel=False, disponivel=False),)
                            + f.disponibilidades[1:])
        self.assertEqual(self.resolver(inelegivel).estado, 'INFEASIBLE')

    def test_cobertura_vocal(self):
        f = evento_referencia()
        f = replace(f, pessoas=f.pessoas[:-1], competencias=f.competencias[:-1],
                    disponibilidades=f.disponibilidades[:-1])
        self.assertEqual(self.resolver(f).estado, 'INFEASIBLE')

    def test_acumulos_proibidos(self):
        from ortools.sat.python import cp_model
        for pessoa, funcao in (('B', 'violao'), ('A', 'vocal')):
            f = evento_referencia()
            f = replace(f, competencias=f.competencias + (nova_competencia(f, pessoa, funcao),))
            modelo, ys, _ = construir_modelo(f, inferir(f))
            modelo.add(ys[(pessoa, funcao)] == 1)
            modelo.add(ys[(pessoa, 'piano' if pessoa == 'B' else 'percussao')] == 1)
            solver = cp_model.CpSolver()
            self.assertEqual(solver.status_name(solver.solve(modelo)), 'INFEASIBLE')

    def test_habilitacao_ausente_nao_pode_ser_forcada(self):
        from ortools.sat.python import cp_model
        f = evento_referencia()
        modelo, ys, _ = construir_modelo(f, inferir(f))
        modelo.add(ys[('D', 'guitarra')] == 1)
        s = cp_model.CpSolver()
        self.assertEqual(s.status_name(s.solve(modelo)), 'INFEASIBLE')

    def test_multiplas_preferencias(self):
        f = evento_referencia()
        f = replace(f, pessoas=tuple(replace(p, sem_preferencia=False) if p.id == 'B' else p
                                     for p in f.pessoas),
                    competencias=tuple(replace(c, preferida=True) if c.pessoa == 'B' else c
                                        for c in f.competencias))
        self.assertEqual(self.resolver(f).custo, 0)

    def test_alocacao_extra_custo_zero_permitida(self):
        from ortools.sat.python import cp_model
        f = evento_referencia()
        f = replace(f, pessoas=f.pessoas + (Pessoa('E', f.inicio_base, f.fim_base, True, 'ficticio'),),
                    competencias=f.competencias + (nova_competencia(f, 'E', 'vocal'),),
                    disponibilidades=f.disponibilidades + (Disponibilidade('E', True, False, True, ('ficticio',)),))
        modelo, ys, _ = construir_modelo(f, inferir(f))
        for v in 'BDE':
            modelo.add(ys[(v, 'vocal')] == 1)
        s = cp_model.CpSolver()
        self.assertEqual(s.status_name(s.solve(modelo)), 'OPTIMAL')
        self.assertEqual(round(s.objective_value), 0)
