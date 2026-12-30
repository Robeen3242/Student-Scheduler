"""Integration checks for relocation; never fit models or replace saved evidence."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

PROCESSING_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROCESSING_DIR))
sys.path.insert(0, str(PROCESSING_DIR.parent / 'Burnout Score Prediction' / 'Models'))

from data_processing import audit, batches
from data_processing.paths import BATCHES_DIR, RAW_RATINGS_DIR, RAW_TASKS_DIR, resolve_recorded_path
import preprocessing
from report_baseline import verify_recorded_files
from train import source_inventory


class PipelineLayoutTests(unittest.TestCase):
    def test_command_entry_points_from_another_working_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in ['generate_batches.py', 'audit_features.py']:
                completed = subprocess.run(
                    [sys.executable, '-B', str(PROCESSING_DIR / name), '--help'],
                    cwd=directory, text=True, capture_output=True,
                )
                self.assertEqual(completed.returncode, 0, completed.stderr)
                self.assertIn('usage:', completed.stdout)

    def test_loaders_and_inventory_from_another_working_directory(self):
        import os
        original = Path.cwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                self.assertEqual(len(preprocessing.get_batches('heap')), 5)
                self.assertEqual(len(preprocessing.get_batches('stack')), 4)
                dates, inventory = source_inventory()
                self.assertTrue(dates)
                self.assertEqual(len(inventory['ratings']), 5)
                self.assertEqual(len(inventory['task_note_evidence']), 5)
                for frame in preprocessing.get_batches('heap') + preprocessing.get_batches('stack'):
                    X, y = preprocessing.get_xy(frame)
                    self.assertEqual(X.shape[1], 23)
                    self.assertEqual(len(X), len(y))
            finally:
                os.chdir(original)
        for path in RAW_RATINGS_DIR.glob('*_ratings.csv'):
            self.assertTrue((RAW_TASKS_DIR / path.name.replace('_ratings.csv', '_tasks.csv')).is_file())

    def test_readonly_audit_reconstructs_all_nine_batches(self):
        hashes = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in BATCHES_DIR.glob('*.csv')}
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'nested' / 'audit.json'
            with patch.object(sys, 'argv', ['audit_features.py', '--output', str(output)]):
                with contextlib.redirect_stdout(io.StringIO()):
                    audit.main()
            report = json.loads(output.read_text(encoding='utf-8'))
            self.assertFalse(report['applied'])
            self.assertEqual(len(report['batches']), 9)
            self.assertEqual(report['total_filled_cells_vs_initial_baseline'], 162)
        self.assertEqual(hashes, {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in hashes})

    def test_export_uses_explicit_destination_and_validates_before_writing(self):
        from datetime import date
        sample = {date(2024, 1, 1): batches.SEMESTER_GAP_DEFAULTS.copy()}
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / 'nested' / 'batches'
            with contextlib.redirect_stdout(io.StringIO()):
                result = batches.saveBatches([sample], 'heap_batch', destination)
            self.assertEqual(result, destination)
            frame = pd.read_csv(destination / 'heap_batch_1.csv')
            self.assertEqual(frame.date.tolist(), ['2024-01-01'])
            bad = {date(2024, 1, 2): {**batches.SEMESTER_GAP_DEFAULTS, 'avgppt7': None}}
            with self.assertRaises(ValueError):
                batches.saveBatches([sample, bad], 'invalid_batch', destination)
            self.assertFalse((destination / 'invalid_batch_1.csv').exists())

    def test_historical_run_inputs_resolve_with_unchanged_bytes(self):
        run = PROCESSING_DIR.parent / 'Burnout Score Prediction' / 'local_results' / 'baseline_20261226'
        config = json.loads((run / 'run_config.json').read_text(encoding='utf-8'))
        changed_code = verify_recorded_files(config)
        self.assertTrue(any(path.endswith('preprocessing.py') for path in changed_code))
        self.assertEqual(resolve_recorded_path('Models and Motivations/Data Processing/Data/Batches/heap_batch_1.csv'),
                         BATCHES_DIR / 'heap_batch_1.csv')


if __name__ == '__main__':
    unittest.main()
