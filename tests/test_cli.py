"""Terminal execution, exit codes, output protection, and application failures."""
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest import TestCase
from unittest.mock import patch

from volunteer_scheduler.application import solve_scenario
from volunteer_scheduler.cli import main
from volunteer_scheduler.core.inferencia import inferir_com_rastro
from volunteer_scheduler.core.modelo import resolver
from volunteer_scheduler.core.tipos import Parametros
from volunteer_scheduler.result_io import read_result
from volunteer_scheduler.scenario_io import read_json, read_scenario

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / 'examples'


class TerminalCommands(TestCase):
    def run_cli(self, *arguments):
        environment = dict(os.environ, PYTHONIOENCODING='utf-8')
        if (ROOT / 'src').is_dir():
            environment['PYTHONPATH'] = str(ROOT / 'src')
        else:
            environment.pop('PYTHONPATH', None)
        return subprocess.run([sys.executable, '-m', 'volunteer_scheduler', *map(str, arguments)],
                              cwd=ROOT, env=environment, capture_output=True, text=True,
                              encoding='utf-8', timeout=30)

    def test_help_and_missing_arguments(self):
        for arguments in (('--help',), ('solve', '--help'), ('verify', '--help')):
            process = self.run_cli(*arguments)
            self.assertEqual(process.returncode, 0, process.stderr)
            self.assertTrue(process.stdout)
        for arguments in ((), ('solve',), ('verify',), ('unknown',)):
            self.assertEqual(self.run_cli(*arguments).returncode, 2)

    def test_solve_then_verify_from_terminal(self):
        with tempfile.TemporaryDirectory() as directory:
            for name, expected in (('basic', 0), ('preference', 1), ('extra-vocal', 0)):
                path = Path(directory) / f'{name}.json'
                process = self.run_cli('solve', EXAMPLES / f'{name}.json', '--output', path,
                                       '--time-limit', '10', '--seed', '7', '--workers', '1')
                self.assertEqual(process.returncode, 0, process.stderr)
                self.assertEqual(process.stderr, '')
                self.assertIn('Solver status: OPTIMAL', process.stdout)
                self.assertIn(f'Cost: {expected}', process.stdout)
                document = read_json(path)
                self.assertEqual(document['solver']['parameters'],
                                 {'time_limit_seconds': 10.0, 'seed': 7, 'workers': 1})
                candidate = read_result(path, read_scenario(EXAMPLES / f'{name}.json'))
                self.assertEqual(candidate.cost, expected)
                checked = self.run_cli('verify', EXAMPLES / f'{name}.json', path)
                self.assertEqual(checked.returncode, 0, checked.stderr)
                self.assertIn('PASS (conformance and cost only)', checked.stdout)

    def test_live_infeasibility_returns_three_and_saves_null_schedule(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'result.json'
            process = self.run_cli('solve', EXAMPLES / 'infeasible.json', '-o', output)
            self.assertEqual(process.returncode, 3, process.stderr)
            self.assertIn('INFEASIBLE', process.stdout)
            self.assertIn('No schedule satisfies', process.stderr)
            document = read_json(output)
            self.assertIsNone(document['assignments'])
            self.assertIsNone(document['verification'])

    def test_saved_infeasibility_is_not_reproved_by_verify(self):
        process = self.run_cli('verify', EXAMPLES / 'infeasible.json', EXAMPLES / 'results/infeasible.json')
        self.assertEqual(process.returncode, 5, process.stderr)
        self.assertIn('No assignments to verify', process.stderr)
        self.assertNotIn('Verification: PASS', process.stdout)

    def test_saved_extra_vocal_and_negative_examples(self):
        good = self.run_cli('verify', EXAMPLES / 'extra-vocal.json', EXAMPLES / 'results/extra-vocal-three.json')
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertIn('vocal: 3 / 2', good.stdout)
        bad = self.run_cli('verify', EXAMPLES / 'basic.json', EXAMPLES / 'results/basic-missing-vocal.json')
        self.assertEqual(bad.returncode, 5, bad.stderr)
        self.assertIn('Verification: FAIL', bad.stderr)
        self.assertIn('RC06', bad.stderr)
        self.assertIn('vocal: 1 / 2', bad.stdout)

    def test_invalid_arguments_cannot_produce_output(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'result.json'
            for option, value in (('--time-limit', 'nan'), ('--time-limit', '0'), ('--time-limit', 'inf'),
                                  ('--seed', '-1'), ('--seed', '2147483648'),
                                  ('--workers', '0'), ('--workers', '1.5')):
                with self.subTest(option=option, value=value):
                    process = self.run_cli('solve', EXAMPLES / 'basic.json', '-o', output, option, value)
                    self.assertEqual(process.returncode, 2, process.stderr)
                    self.assertFalse(output.exists())

    def test_input_errors_and_mismatched_scenario(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / 'missing.json'
            bad = Path(directory) / 'bad.json'
            bad.write_text('{invalid', encoding='utf-8')
            for scenario in (missing, bad):
                process = self.run_cli('solve', scenario, '-o', Path(directory) / 'result.json')
                self.assertEqual(process.returncode, 2, process.stderr)
                self.assertIn('Input error:', process.stderr)
                self.assertNotIn('Traceback', process.stderr)
            mismatch = self.run_cli('verify', EXAMPLES / 'preference.json', EXAMPLES / 'results/basic.json')
            self.assertEqual(mismatch.returncode, 2, mismatch.stderr)

    def test_output_requires_explicit_force_and_input_is_protected(self):
        with tempfile.TemporaryDirectory() as directory:
            scenario = Path(directory) / 'scenario.json'
            scenario.write_bytes((EXAMPLES / 'basic.json').read_bytes())
            before = scenario.read_bytes()
            for force in ((), ('--force',)):
                blocked = self.run_cli('solve', scenario, '-o', scenario, *force)
                self.assertEqual(blocked.returncode, 2, blocked.stderr)
                self.assertEqual(scenario.read_bytes(), before)
            output = Path(directory) / 'result.json'
            output.write_text('keep me', encoding='utf-8')
            blocked = self.run_cli('solve', scenario, '-o', output)
            self.assertEqual(blocked.returncode, 2, blocked.stderr)
            self.assertEqual(output.read_text(encoding='utf-8'), 'keep me')
            replaced = self.run_cli('solve', scenario, '-o', output, '--force')
            self.assertEqual(replaced.returncode, 0, replaced.stderr)
            self.assertEqual(read_json(output)['solver']['cost'], 0)

    def test_output_with_missing_parent_returns_input_error(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'missing/result.json'
            process = self.run_cli('solve', EXAMPLES / 'basic.json', '-o', output)
            self.assertEqual(process.returncode, 2, process.stderr)
            self.assertFalse(output.exists())

    def test_verify_runs_with_solver_and_inference_imports_blocked(self):
        launcher = '''
import importlib.abc
import runpy
import sys
sys.path.insert(0, sys.argv[1])
class DenyOptimization(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in ('ortools', 'prototipo') or fullname in (
            'volunteer_scheduler.core.modelo', 'volunteer_scheduler.core.inferencia',
            'volunteer_scheduler.core.motor_regras', 'volunteer_scheduler.core.conhecimento'):
            raise AssertionError('Verification imported optimization or inference')
sys.meta_path.insert(0, DenyOptimization())
sys.argv = ['volunteer-scheduler', 'verify', sys.argv[2], sys.argv[3]]
runpy.run_module('volunteer_scheduler', run_name='__main__')
'''
        for result, expected in (('basic.json', 0), ('basic-missing-vocal.json', 5)):
            process = subprocess.run([sys.executable, '-I', '-X', 'utf8', '-c', launcher,
                                      str(ROOT / 'src'), str(EXAMPLES / 'basic.json'),
                                      str(EXAMPLES / 'results' / result)],
                                     cwd=ROOT, capture_output=True, text=True, encoding='utf-8', timeout=30)
            self.assertEqual(process.returncode, expected, process.stderr)


class ApplicationOutcomes(TestCase):
    def call_main(self, arguments):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(list(map(str, arguments)))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_feasible_unknown_and_invalid_model_keep_distinct_exit_codes(self):
        scenario = read_scenario(EXAMPLES / 'basic.json')
        inference = inferir_com_rastro(scenario.facts)
        solved = resolver(scenario.facts, inference.conclusoes)
        with tempfile.TemporaryDirectory() as directory:
            for status, expected in (('FEASIBLE', 0), ('UNKNOWN', 4), ('MODEL_INVALID', 1)):
                altered = replace(solved, estado=status)
                if status != 'FEASIBLE':
                    altered = replace(altered, alocacoes=None, custo=None, limite_inferior=None)
                path = Path(directory) / f'{status}.json'
                with patch('volunteer_scheduler.core.modelo.resolver', return_value=altered):
                    code, stdout, stderr = self.call_main(['solve', EXAMPLES / 'basic.json', '-o', path])
                self.assertEqual(code, expected, stderr)
                self.assertIn(f'Solver status: {status}', stdout)
                self.assertEqual(read_json(path)['solver']['status'], status)
                if status == 'UNKNOWN':
                    self.assertIn('infeasibility was not proved', stderr)

    def test_generated_nonconformant_schedule_is_not_saved(self):
        scenario = read_scenario(EXAMPLES / 'basic.json')
        inference = inferir_com_rastro(scenario.facts)
        solved = resolver(scenario.facts, inference.conclusoes)
        altered = replace(solved, alocacoes=tuple(p for p in solved.alocacoes if p[0] != 'D'))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'bad.json'
            with patch('volunteer_scheduler.core.modelo.resolver', return_value=altered):
                code, _, stderr = self.call_main(['solve', EXAMPLES / 'basic.json', '-o', path])
            self.assertEqual(code, 1, stderr)
            self.assertIn('failed independent verification', stderr)
            self.assertFalse(path.exists())

    def test_inconsistent_solver_metadata_is_application_error(self):
        scenario = read_scenario(EXAMPLES / 'basic.json')
        inference = inferir_com_rastro(scenario.facts)
        solved = resolver(scenario.facts, inference.conclusoes)
        with patch('volunteer_scheduler.core.modelo.resolver', return_value=replace(solved, custo=1)):
            with self.assertRaisesRegex(RuntimeError, 'inconsistent'):
                solve_scenario(scenario, Parametros())

    def test_runtime_dependency_failure_returns_one(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'result.json'
            with patch('volunteer_scheduler.cli.solve_scenario', side_effect=ImportError('ortools')):
                code, _, stderr = self.call_main(['solve', EXAMPLES / 'basic.json', '-o', path])
            self.assertEqual(code, 1, stderr)
            self.assertIn('Runtime dependency unavailable', stderr)
            self.assertFalse(path.exists())
