"""Public JSON contracts, independent verification, and file round trips."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
from unittest import TestCase

from volunteer_scheduler.core.inferencia import inferir_com_rastro
from volunteer_scheduler.core.modelo import resolver
from volunteer_scheduler.core.tipos import ErroEntrada, Parametros, Resultado
from volunteer_scheduler.core.verificacao import verificar
from volunteer_scheduler.result_io import parse_result, read_result, result_document, write_result
from volunteer_scheduler.scenario_io import parse_scenario, read_json, read_scenario, write_json
from tests.fixtures import evento_referencia, scenario_document


class ScenarioContract(TestCase):
    def test_adaptation_preserves_fictional_domain_facts(self):
        for preference in (False, True):
            expected = evento_referencia(preference)
            actual = parse_scenario(scenario_document(preference)).facts
            self.assertEqual(actual.funcoes, expected.funcoes)
            self.assertEqual(actual.coberturas, expected.coberturas)
            self.assertEqual(actual.pessoas, tuple(replace(p, origem=f'scenario:F001:people:{p.id}')
                                                 for p in expected.pessoas))
            for before, after in zip(expected.competencias, actual.competencias):
                self.assertEqual(replace(before, origem=after.origem), after)
            self.assertEqual([d.disponivel for d in actual.disponibilidades], [True] * 4)

    def test_inclusive_dates_and_derived_availability(self):
        for boundary in ('start', 'end'):
            document = scenario_document()
            document['event']['date'] = document['period'][boundary]
            scenario = parse_scenario(document)
            self.assertTrue(all(d.elegivel for d in scenario.facts.disponibilidades))
        document = scenario_document()
        document['people'][0]['unavailable'] = True
        document['people'][1]['eligible_from'] = '2026-10-02'
        for competence in document['competencies']:
            if competence['person'] == 'B':
                competence['valid_from'] = '2026-10-02'
        facts = parse_scenario(document).facts
        self.assertFalse(facts.disponibilidades[0].disponivel)
        self.assertFalse(facts.disponibilidades[1].elegivel)
        self.assertFalse(facts.disponibilidades[1].disponivel)

    def test_hash_ignores_object_order_but_detects_changed_data(self):
        document = scenario_document()
        reordered = json.loads(json.dumps(document, sort_keys=True))
        self.assertEqual(parse_scenario(document).sha256, parse_scenario(reordered).sha256)
        reordered['people'][0]['unavailable'] = True
        self.assertNotEqual(parse_scenario(document).sha256, parse_scenario(reordered).sha256)

    def test_invalid_structure_identifies_field(self):
        cases = [
            (lambda d: d.update(schema_version=True), 'schema_version'),
            (lambda d: d.update(schema_version=2), 'schema_version'),
            (lambda d: d.update(secret='unexpected'), 'unknown fields'),
            (lambda d: d['event'].update(date='20261001'), 'event.date'),
            (lambda d: d['event'].update(date='2026-02-30'), 'event.date'),
            (lambda d: d['event'].update(date='2027-01-01'), 'event.date'),
            (lambda d: d['roles'][0].update(instrumental=1), 'roles'),
            (lambda d: d['roles'].append(deepcopy(d['roles'][0])), 'duplicate'),
            (lambda d: d['roles'][0].update(category='missing'), 'roles'),
            (lambda d: d['coverage'].update(vocal=True), 'coverage.vocal'),
            (lambda d: d['coverage'].update(vocal=-1), 'coverage.vocal'),
            (lambda d: d['people'][0].update(unavailable='false'), 'unavailable'),
            (lambda d: d['people'][0].update(id='../person'), 'people'),
            (lambda d: d['people'][0].update(preferred_roles=[]), 'preferred_roles'),
            (lambda d: d['people'][0].update(preferred_roles=['piano']), 'preferred_roles'),
            (lambda d: d['people'][0].update(eligible_until='2025-01-01'), 'eligible_from'),
            (lambda d: d['people'].append(deepcopy(d['people'][0])), 'duplicate'),
            (lambda d: d['competencies'][0].update(person='Missing'), 'unknown person'),
            (lambda d: d['competencies'][0].update(valid_until='2027-01-01'), 'validity'),
            (lambda d: d['competencies'].append(deepcopy(d['competencies'][0])), 'duplicate'),
            (lambda d: d.update(competencies=[]), 'competencies'),
            (lambda d: d.update(people=None), 'people'),
        ]
        for mutate, message in cases:
            document = scenario_document()
            mutate(document)
            with self.subTest(message=message), self.assertRaisesRegex(ErroEntrada, message):
                parse_scenario(document)

    def test_unfillable_coverage_is_valid_input_not_a_parse_error(self):
        document = scenario_document()
        document['coverage']['vocal'] = 100
        scenario = parse_scenario(document)
        self.assertEqual(dict(scenario.facts.coberturas)['vocal'], 100)
        inference = inferir_com_rastro(scenario.facts)
        self.assertEqual(resolver(scenario.facts, inference.conclusoes).estado, 'INFEASIBLE')


class ResultContract(TestCase):
    def build(self, preference=False):
        scenario = parse_scenario(scenario_document(preference))
        inference = inferir_com_rastro(scenario.facts)
        parameters = Parametros()
        result = resolver(scenario.facts, inference.conclusoes, parameters)
        return scenario, result_document(scenario, result, parameters, inference)

    def test_solve_serialize_reload_and_verify_cost_zero_and_one(self):
        for preference in (False, True):
            scenario, document = self.build(preference)
            candidate = parse_result(document, scenario)
            self.assertEqual(candidate.status, 'OPTIMAL')
            self.assertEqual(candidate.cost, int(preference))
            self.assertTrue(verificar(scenario.facts, candidate.assignments, candidate.cost).valida)
            self.assertTrue(document['verification']['conformant'])
            self.assertTrue(document['trace']['conclusions'])
            self.assertTrue(all(c['model_target'] for c in document['trace']['conclusions']))
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / 'result.json'
                write_result(path, document, scenario)
                self.assertEqual(read_result(path, scenario), candidate)

    def test_modified_scenario_cannot_accept_previous_result(self):
        scenario, document = self.build()
        for modified in (scenario_document(True), scenario_document()):
            modified['event']['id'] = 'OTHER'
            with self.assertRaisesRegex(ErroEntrada, 'scenario version'):
                parse_result(document, parse_scenario(modified))
        changed = scenario_document()
        changed['people'][0]['unavailable'] = True
        with self.assertRaisesRegex(ErroEntrada, 'scenario version'):
            parse_result(document, parse_scenario(changed))

    def test_claimed_verification_does_not_certify_altered_assignments(self):
        scenario, document = self.build()
        document['assignments'] = [p for p in document['assignments'] if p['person'] != 'D']
        self.assertTrue(document['verification']['conformant'])
        candidate = parse_result(document, scenario)
        self.assertFalse(verificar(scenario.facts, candidate.assignments, candidate.cost).valida)
        document['assignments'].append({'person': 'Unknown', 'role': 'vocal'})
        candidate = parse_result(document, scenario)
        self.assertFalse(verificar(scenario.facts, candidate.assignments, candidate.cost).valida)

    def test_duplicate_assignments_are_rejected_by_independent_verifier(self):
        scenario, document = self.build()
        document['assignments'].append(deepcopy(document['assignments'][0]))
        candidate = parse_result(document, scenario)
        self.assertFalse(verificar(scenario.facts, candidate.assignments, candidate.cost).valida)

    def test_no_solution_states_have_null_solution_fields(self):
        scenario = parse_scenario(scenario_document())
        inference = inferir_com_rastro(scenario.facts)
        for status in ('INFEASIBLE', 'UNKNOWN', 'MODEL_INVALID'):
            result = Resultado(status, None, None, None, 0, 0,
                               tuple((c.id, 'restriction') for c in inference.conclusoes))
            document = result_document(scenario, result, Parametros(), inference)
            candidate = parse_result(document, scenario)
            self.assertIsNone(candidate.assignments)
            self.assertIsNone(document['verification'])
            document['assignments'] = []
            with self.assertRaisesRegex(ErroEntrada, 'without a solution'):
                parse_result(document, scenario)

    def test_feasible_is_not_relabelled_optimal(self):
        scenario, document = self.build()
        document['solver']['status'] = 'FEASIBLE'
        self.assertEqual(parse_result(document, scenario).status, 'FEASIBLE')

    def test_infeasible_result_round_trip_has_no_schedule(self):
        document = scenario_document()
        document['coverage']['vocal'] = 100
        scenario = parse_scenario(document)
        inference = inferir_com_rastro(scenario.facts)
        result = resolver(scenario.facts, inference.conclusoes)
        output = result_document(scenario, result, Parametros(), inference)
        self.assertEqual(output['solver']['status'], 'INFEASIBLE')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'infeasible.json'
            write_result(path, output, scenario)
            self.assertIsNone(read_result(path, scenario).assignments)

    def test_empty_conformant_schedule_is_distinct_from_no_solution(self):
        document = scenario_document()
        document['coverage'] = {category: 0 for category in document['coverage']}
        document['people'] = []
        document['competencies'] = []
        scenario = parse_scenario(document)
        inference = inferir_com_rastro(scenario.facts)
        result = resolver(scenario.facts, inference.conclusoes)
        output = result_document(scenario, result, Parametros(), inference)
        self.assertEqual(output['assignments'], [])
        self.assertTrue(output['verification']['conformant'])
        self.assertEqual(parse_result(output, scenario).assignments, ())

    def test_invalid_result_metadata(self):
        scenario, baseline = self.build()
        cases = [
            (lambda d: d.update(schema_version=True), 'schema_version'),
            (lambda d: d['solver'].update(status='SUCCESS'), 'status'),
            (lambda d: d['solver'].update(seconds=float('inf')), 'seconds'),
            (lambda d: d['solver'].update(best_bound=1), 'best_bound'),
            (lambda d: d['solver'].update(cost=True), 'cost'),
            (lambda d: d['solver']['parameters'].update(time_limit_seconds=0), 'parameters'),
            (lambda d: d['solver']['parameters'].update(workers=False), 'workers'),
            (lambda d: d['trace'].update(rules_sha256='bad'), 'rules_sha256'),
            (lambda d: d['assignments'][0].update(role=None), 'role'),
            (lambda d: d['verification'].update(conformant='true'), 'conformant'),
        ]
        for mutate, message in cases:
            document = deepcopy(baseline)
            mutate(document)
            with self.subTest(message=message), self.assertRaisesRegex(ErroEntrada, message):
                parse_result(document, scenario)


class JsonFiles(TestCase):
    def test_scenario_file_round_trip(self):
        document = scenario_document()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'scenario.json'
            write_json(path, document)
            self.assertEqual(read_scenario(path), parse_scenario(document))

    def test_invalid_json_and_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'scenario.json'
            with self.assertRaises(ErroEntrada):
                read_json(path)
            for content in ('{"x":1,"x":2}', '{"x":NaN}', '{"x":Infinity}', '{bad'):
                path.write_text(content, encoding='utf-8')
                with self.subTest(content=content), self.assertRaises(ErroEntrada):
                    read_json(path)
            path.write_bytes(b'\xff')
            with self.assertRaises(ErroEntrada):
                read_json(path)

    def test_existing_files_are_preserved_unless_overwrite_is_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'scenario.json'
            write_json(path, {'first': 1})
            before = path.read_bytes()
            with self.assertRaises(ErroEntrada):
                write_json(path, {'second': 2})
            self.assertEqual(path.read_bytes(), before)
            with self.assertRaises(ErroEntrada):
                write_json(path, {'invalid': float('nan')}, overwrite=True)
            self.assertEqual(path.read_bytes(), before)
            write_json(path, {'second': 2}, overwrite=True)
            self.assertEqual(read_json(path), {'second': 2})
