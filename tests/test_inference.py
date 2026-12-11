"""Inference provenance and a complete fictional scheduling case."""
from itertools import product
from unittest import TestCase

from volunteer_scheduler.core.conhecimento import carregar_base
from volunteer_scheduler.core.inferencia import inferir_com_rastro
from volunteer_scheduler.core.modelo import resolver
from volunteer_scheduler.core.verificacao import verificar
from tests.fixtures import evento_demonstracao_se


class InferenceIntegration(TestCase):
    def test_unique_fictional_solution_has_cost_one(self):
        facts = evento_demonstracao_se()
        inference = inferir_com_rastro(facts)
        result = resolver(facts, inference.conclusoes)
        self.assertEqual(result.estado, 'OPTIMAL')
        self.assertEqual(result.custo, 1)
        self.assertTrue(verificar(facts, result.alocacoes, result.custo).valida)
        pairs = [(c.pessoa, c.funcao) for c in facts.competencias]
        feasible = []
        for bits in product((0, 1), repeat=len(pairs)):
            schedule = tuple(sorted(pair for pair, active in zip(pairs, bits) if active))
            if verificar(facts, schedule).valida:
                feasible.append(schedule)
        self.assertEqual(feasible, [result.alocacoes])

    def test_unavailability_has_a_chained_trace(self):
        facts = evento_demonstracao_se()
        inference = inferir_com_rastro(facts)
        self.assertEqual(inference, inferir_com_rastro(facts))
        derived = next(f for f in inference.memoria
                       if f.predicado == 'indisponivel' and f.campos['pessoa'] == 'Elisa')
        producer = next(d for d in inference.disparos
                        if d.id in inference.derivacoes[derived.id])
        conclusion = next(c for c in inference.conclusoes
                          if c.id == 'FSE001:RC02:Elisa/violao')
        consumer = next(d for d in inference.disparos
                        if conclusion.id in d.conclusoes_produzidas)
        self.assertEqual(producer.regra, 'RC02_constatar')
        self.assertIn(derived.id, consumer.premissas)
        self.assertGreater(consumer.rodada, producer.rodada)
        self.assertIn('docs/rules.md#rc02', conclusion.fontes)
        self.assertTrue(any('ficticio:disponibilidade:Elisa' in s for s in conclusion.fontes))
        self.assertEqual(len(carregar_base()['regras']), 11)
