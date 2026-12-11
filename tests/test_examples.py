"""Check the published fictional inputs and saved result documents."""
from itertools import product
from pathlib import Path
from unittest import TestCase

from ortools.sat.python import cp_model

from volunteer_scheduler.core.inferencia import inferir_com_rastro
from volunteer_scheduler.core.modelo import construir_modelo, resolver
from volunteer_scheduler.core.tipos import ErroEntrada
from volunteer_scheduler.core.verificacao import verificar
from volunteer_scheduler.result_io import read_result
from volunteer_scheduler.scenario_io import read_json, read_scenario

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'
EXPECTED = {'basic': ('OPTIMAL', 0), 'preference': ('OPTIMAL', 1),
            'infeasible': ('INFEASIBLE', None), 'extra-vocal': ('OPTIMAL', 0)}


class PublicExamples(TestCase):
    def test_each_scenario_solves_with_documented_status_and_cost(self):
        for name, expected in EXPECTED.items():
            with self.subTest(scenario=name):
                scenario = read_scenario(EXAMPLES / f'{name}.json')
                inference = inferir_com_rastro(scenario.facts)
                result = resolver(scenario.facts, inference.conclusoes)
                self.assertEqual((result.estado, result.custo), expected)
                if result.alocacoes is not None:
                    self.assertTrue(verificar(scenario.facts, result.alocacoes, result.custo).valida)

    def test_exhaustive_enumeration_confirms_optima_and_infeasibility(self):
        for name, (status, expected_cost) in EXPECTED.items():
            with self.subTest(scenario=name):
                facts = read_scenario(EXAMPLES / f'{name}.json').facts
                pairs = [(c.pessoa, c.funcao) for c in facts.competencias]
                costs = []
                for bits in product((0, 1), repeat=len(pairs)):
                    schedule = [pair for pair, active in zip(pairs, bits) if active]
                    checked = verificar(facts, schedule)
                    if checked.valida:
                        costs.append(checked.custo)
                if status == 'INFEASIBLE':
                    self.assertEqual(costs, [])
                else:
                    self.assertEqual(min(costs), expected_cost)

    def test_saved_baseline_results_match_inputs_and_rule_base(self):
        for name in ('basic', 'preference', 'infeasible'):
            with self.subTest(scenario=name):
                scenario = read_scenario(EXAMPLES / f'{name}.json')
                path = EXAMPLES / 'results' / f'{name}.json'
                candidate = read_result(path, scenario)
                self.assertEqual((candidate.status, candidate.cost), EXPECTED[name])
                document = read_json(path)
                inference = inferir_com_rastro(scenario.facts)
                self.assertEqual(document['trace']['rules_sha256'], inference.base_sha256)
                self.assertEqual([c['id'] for c in document['trace']['conclusions']],
                                 [c.id for c in inference.conclusoes])
                if candidate.assignments is not None:
                    self.assertTrue(verificar(scenario.facts, candidate.assignments, candidate.cost).valida)
                else:
                    self.assertIsNone(document['verification'])

    def test_three_vocal_witness_is_conformant_at_cost_zero(self):
        scenario = read_scenario(EXAMPLES / 'extra-vocal.json')
        candidate = read_result(EXAMPLES / 'results/extra-vocal-three.json', scenario)
        self.assertEqual({person for person, role in candidate.assignments if role == 'vocal'},
                         {'B', 'D', 'E'})
        self.assertEqual(candidate.cost, 0)
        checked = verificar(scenario.facts, candidate.assignments, candidate.cost)
        self.assertTrue(checked.valida)
        self.assertIn(('vocal', 2, 3), checked.coberturas)

    def test_three_vocals_can_be_fixed_without_changing_the_objective(self):
        scenario = read_scenario(EXAMPLES / 'extra-vocal.json')
        inference = inferir_com_rastro(scenario.facts)
        model, variables, _ = construir_modelo(scenario.facts, inference.conclusoes)
        for person in ('B', 'D', 'E'):
            model.add(variables[(person, 'vocal')] == 1)
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 30
        solver.parameters.num_search_workers = 1
        solver.parameters.random_seed = 42
        self.assertEqual(solver.status_name(solver.solve(model)), 'OPTIMAL')
        self.assertEqual(solver.objective_value, 0)

    def test_negative_fixture_fails_despite_saved_success_claim(self):
        scenario = read_scenario(EXAMPLES / 'basic.json')
        path = EXAMPLES / 'results/basic-missing-vocal.json'
        self.assertTrue(read_json(path)['verification']['conformant'])
        candidate = read_result(path, scenario)
        checked = verificar(scenario.facts, candidate.assignments, candidate.cost)
        self.assertFalse(checked.valida)
        self.assertIn(('vocal', 2, 1), checked.coberturas)
        self.assertTrue(any('RC06' in violation for violation in checked.violacoes))

    def test_result_from_another_example_is_rejected(self):
        scenario = read_scenario(EXAMPLES / 'preference.json')
        with self.assertRaisesRegex(ErroEntrada, 'scenario version'):
            read_result(EXAMPLES / 'results/basic.json', scenario)
