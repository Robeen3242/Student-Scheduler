from datetime import date
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import joblib
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend import main
from backend.prediction import DEFAULT_MODEL_PATH, PredictionService, display_prediction
from backend.tests.fixtures import synthetic_ratings
from data_processing import next_day
from data_processing.paths import NEXT_DAY_BATCHES_DIR, RAW_RATINGS_DIR


class PredictionTests(unittest.TestCase):
    def setUp(self):
        self.previous = main.daily_ratings
        main.daily_ratings = {}
        self.directory = tempfile.TemporaryDirectory()
        self.persistence = patch.object(main, 'RATINGS_FILE', str(Path(self.directory.name)/'ratings.csv'))
        self.persistence.start()
        self.client = TestClient(main.app)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.persistence.stop()
        main.daily_ratings = self.previous
        self.directory.cleanup()

    def add_ratings(self, rows=None):
        for row in rows or synthetic_ratings():
            response = self.client.post('/ratings', json=row)
            self.assertEqual(response.status_code, 200, response.text)

    def test_full_application_rating_to_prediction_flow(self):
        self.add_ratings()
        response = self.client.get('/predictions/burnout', params={'as_of': '2001-01-10'})
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body['status'], 'success')
        self.assertEqual(body['target_date'], '2001-01-11')
        self.assertEqual(body['persistence_prediction'], 5)
        self.assertEqual(body['input_history']['state'], 'current')
        self.assertEqual(body['input_history']['rows_in_7_day_window'], 3)
        self.assertTrue(body['input_history']['partial_history'])
        self.assertTrue(body['experimental'])
        self.assertTrue(np.isfinite(body['predicted_burnout']))

    def test_no_history_is_a_clear_domain_response(self):
        body = self.client.get('/predictions/burnout', params={'as_of':'2001-01-10'}).json()
        self.assertEqual(body['status'], 'insufficient_history')
        self.assertEqual(body['input_history']['state'], 'insufficient')
        self.assertEqual(len(body['input_history']['missing_fields']), 6)
        self.assertNotIn('predicted_burnout', body)

    def test_one_complete_day_is_valid_partial_history(self):
        self.add_ratings(synthetic_ratings()[:1])
        body = self.client.get('/predictions/burnout', params={'as_of':'2001-01-08'}).json()
        self.assertEqual(body['status'], 'success')
        self.assertTrue(body['input_history']['partial_history'])

    def test_missing_day_uses_causal_history_and_reports_it(self):
        self.add_ratings()
        body = self.client.get('/predictions/burnout', params={'as_of':'2001-01-11'}).json()
        self.assertEqual(body['status'], 'success')
        self.assertEqual(body['input_history']['state'], 'carried_forward')
        self.assertEqual(body['persistence_prediction'], 5)
        self.assertEqual(len(body['input_history']['imputed_fields']), 6)

    def test_stale_history_has_no_prediction(self):
        self.add_ratings()
        body = self.client.get('/predictions/burnout', params={'as_of':'2001-01-13'}).json()
        self.assertEqual(body['status'], 'insufficient_history')
        self.assertEqual(body['input_history']['state'], 'stale')

    def test_no_cross_semester_history(self):
        row = {**synthetic_ratings()[0], 'date':'2001-04-30'}
        self.add_ratings([row])
        body = self.client.get('/predictions/burnout', params={'as_of':'2001-05-01'}).json()
        self.assertEqual(body['status'], 'insufficient_history')
        self.assertEqual(body['input_history']['semester_start'], '2001-05-01')

    def test_future_ratings_do_not_change_predictions(self):
        self.add_ratings()
        original = self.client.get('/predictions/burnout', params={'as_of':'2001-01-10'}).json()
        future = {**synthetic_ratings()[0], 'date':'2001-01-11', 'burnout':10, 'mood':0}
        self.add_ratings([future])
        after = self.client.get('/predictions/burnout', params={'as_of':'2001-01-10'}).json()
        self.assertEqual(original, after)

    def test_get_does_not_write_or_refit_and_reuses_loaded_model(self):
        self.add_ratings()
        path = Path(self.directory.name)/'ratings.csv'
        before = path.read_bytes()
        service = main.app.state.prediction_service
        with patch.object(service.pipeline, 'fit', side_effect=AssertionError('Inference must not fit')):
            with patch.object(PredictionService, 'load', side_effect=AssertionError('Per-request reload')):
                for _ in range(2):
                    self.assertEqual(self.client.get('/predictions/burnout', params={'as_of':'2001-01-10'}).status_code, 200)
        self.assertEqual(path.read_bytes(), before)

    def test_invalid_date_and_missing_model_errors(self):
        self.assertEqual(self.client.get('/predictions/burnout', params={'as_of':'not-a-date'}).status_code, 422)
        self.assertEqual(self.client.get('/predictions/burnout', params={'as_of':'9999-12-31'}).status_code, 422)
        main.app.state.prediction_service = None
        response = self.client.get('/predictions/burnout', params={'as_of':'2001-01-10'})
        self.assertEqual(response.status_code, 503)
        self.assertIn('unavailable', response.json()['detail'])

    def test_schema_drift_is_rejected(self):
        bundle = joblib.load(DEFAULT_MODEL_PATH)
        bundle['feature_schema'] = list(reversed(bundle['feature_schema']))
        with self.assertRaisesRegex(ValueError, 'schema'):
            PredictionService(bundle)

    def test_raw_and_display_policies_are_distinct(self):
        self.assertEqual(display_prediction(-1.234), (0., True))
        self.assertEqual(display_prediction(11.234), (10., True))
        self.assertEqual(display_prediction(5.678), (5.7, False))
        self.add_ratings()
        with patch.object(main.app.state.prediction_service.pipeline, 'predict', return_value=np.array([11.234])):
            body = self.client.get('/predictions/burnout', params={'as_of':'2001-01-10'}).json()
        self.assertEqual(body['predicted_burnout'], 11.234)
        self.assertEqual(body['displayed_burnout'], 10.)
        self.assertTrue(body['prediction_was_clipped'])


class TrainingServingParityTests(unittest.TestCase):
    def test_no_future_target_builder_is_needed_for_inference(self):
        with patch.object(next_day, 'build_semester_examples', side_effect=AssertionError('No target builder')):
            with patch.object(next_day, 'prepare_semester', side_effect=AssertionError('No target lookup')):
                result = next_day.features_as_of(pd.DataFrame(synthetic_ratings()), 'synthetic', date(2001,1,10))
        self.assertEqual(len(result.columns), 13)

    def test_features_match_training_examples_on_synthetic_missing_inputs(self):
        raw = pd.DataFrame(synthetic_ratings())
        raw.loc[1, 'mood'] = np.nan
        supervised = next_day.build_semester_examples(raw, 'synthetic')
        for index in [0,1,2]:
            today = supervised.date.iloc[index]
            features = next_day.features_as_of(raw, 'synthetic', today)
            np.testing.assert_allclose(features.iloc[0], supervised.loc[index, next_day.FEATURE_COLUMNS].astype(float), rtol=1e-12, atol=1e-12)

    def test_real_training_prefix_features_match_saved_examples(self):
        cutoff = pd.Timestamp('2026-02-10')
        saved = pd.read_csv(NEXT_DAY_BATCHES_DIR/'semester_rows.csv', parse_dates=['date'])
        verified = 0
        for path in RAW_RATINGS_DIR.glob('*ratings.csv'):
            raw = pd.read_csv(path, parse_dates=['date'])
            raw = raw.loc[raw.date <= cutoff]
            if raw.empty:
                continue
            semester = path.name.replace('_ratings.csv','')
            examples = saved.loc[saved.semester.eq(semester) & saved.date.le(cutoff) & saved.inputs_complete]
            for index in [examples.index[0], examples.index[-1]]:
                today = examples.loc[index, 'date']
                actual = next_day.features_as_of(raw, semester, today).iloc[0].to_numpy()
                expected = examples.loc[index, next_day.FEATURE_COLUMNS].to_numpy(dtype=float)
                np.testing.assert_allclose(actual, expected, rtol=1e-12, atol=1e-12)
                verified += 1
        self.assertEqual(verified, 10)

    def test_bundle_preserves_the_reserved_holdout_cutoff(self):
        metadata = joblib.load(DEFAULT_MODEL_PATH)['metadata']
        self.assertEqual(metadata['training_samples'], 373)
        self.assertLess(metadata['training_target_end'], metadata['reserved_holdout_as_of_start'])
        self.assertEqual(metadata['training_as_of_end'], '2026-02-09')
        self.assertFalse(metadata['holdout_predictions_or_metrics'])


if __name__ == '__main__':
    unittest.main()
