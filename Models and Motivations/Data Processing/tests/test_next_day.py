"""Calendar alignment, causal history and provenance regression checks."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd

PROCESSING = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROCESSING))
sys.path.insert(0, str(PROCESSING.parent / 'Burnout Score Prediction' / 'Models'))
from data_processing.next_day import (FEATURE_COLUMNS, TARGET, TARGET_DATE, WELLNESS,
                                      build_next_day_batches, build_semester_examples,
                                      export_next_day_batches, features_as_of, prepare_semester)
from preprocessing import get_xy, split_next_day_batch


def ratings(dates, burnout=None):
    frame = pd.DataFrame({'date': dates, **{name: [4.] * len(dates) for name in WELLNESS}})
    if burnout is not None:
        frame['burnout'] = burnout
    return frame


class NextDayTests(unittest.TestCase):
    def test_missing_target_stays_missing_while_inputs_can_be_filled(self):
        raw = ratings(['2024-01-01', '2024-01-02', '2024-01-03'], [6, np.nan, 2])
        original = raw.copy(deep=True)
        frame = build_semester_examples(raw, 'winter_2024')
        self.assertTrue(pd.isna(frame.loc[0, TARGET]))
        self.assertFalse(frame.loc[0, 'example_eligible'])
        self.assertEqual(frame.loc[1, 'burnout'], 6)
        self.assertTrue(frame.loc[1, 'prov_burnout_imputed'])
        self.assertEqual(frame.loc[1, TARGET], 2)
        self.assertTrue(frame.loc[1, 'example_eligible'])
        self.assertTrue(pd.isna(frame.loc[2, TARGET]))
        self.assertFalse(frame.target_imputed.any())
        pd.testing.assert_frame_equal(raw, original)

    def test_calendar_gap_never_uses_the_next_available_row_as_tomorrow(self):
        frame = build_semester_examples(ratings(['2024-01-01', '2024-01-03'], [2, 8]), 'winter_2024')
        self.assertTrue(pd.isna(frame.loc[0, TARGET]))
        self.assertTrue(frame.loc[0, 'target_inserted'])
        self.assertEqual(frame.loc[0, TARGET_DATE], pd.Timestamp('2024-01-02'))
        self.assertTrue(frame.loc[1, 'row_inserted'])
        self.assertEqual(frame.loc[1, TARGET], 8)
        # The inserted Jan 2 has a last-known input, but does not add a new WMA observation.
        self.assertAlmostEqual(frame.loc[2, 'burnout_wma_3'], (1*2 + 3*8)/4)
        self.assertEqual(frame.loc[2, 'prov_burnout_wma_3_inserted_count'], 0)
        self.assertEqual(frame.loc[2, 'prov_burnout_wma_3_recorded_count'], 2)

    def test_explicit_gap_zeros_are_not_targets_or_history_anchors(self):
        raw = ratings(['2024-01-01', '2024-01-02', '2024-01-03'], [6, 0, 8])
        raw['row_inserted'] = [False, True, False]
        frame = build_semester_examples(raw, 'winter_2024')
        self.assertTrue(pd.isna(frame.loc[0, TARGET]))
        self.assertEqual(frame.loc[1, 'burnout'], 6)
        self.assertEqual(frame.loc[1, 'prov_burnout_source_value'], 0)
        self.assertTrue(frame.loc[1, 'prov_burnout_inserted'])
        self.assertAlmostEqual(frame.loc[2, 'burnout_wma_3'], (6 + 3*8)/4)

    def test_preimputed_supplied_values_are_not_targets(self):
        raw = ratings(['2024-01-01', '2024-01-02', '2024-01-03'], [6, 99, 8])
        raw['burnout_imputed'] = [False, True, False]
        frame = build_semester_examples(raw, 'winter_2024')
        self.assertTrue(pd.isna(frame.loc[0, TARGET]))
        self.assertTrue(frame.loc[0, 'target_source_imputed'])
        self.assertEqual(frame.loc[1, 'burnout'], 6)
        self.assertFalse(frame.loc[1, 'prov_burnout_recorded'])

    def test_explicit_cell_provenance_excludes_inserted_or_imputed_labels(self):
        raw = ratings(['2024-01-01', '2024-01-02', '2024-01-03'], [6, 0, 8])
        raw['burnout_provenance'] = ['recorded', 'inserted', 'recorded']
        frame = build_semester_examples(raw, 'winter_2024')
        self.assertTrue(frame.loc[0, 'target_inserted'])
        self.assertFalse(frame.loc[0, 'target_recorded'])
        self.assertEqual(frame.loc[2, 'prov_burnout_wma_3_recorded_count'], 2)

    def test_recorded_zero_is_a_valid_unfilled_label(self):
        frame = build_semester_examples(ratings(['2024-01-01', '2024-01-02'], [6, 0]), 'winter_2024')
        self.assertEqual(frame.loc[0, TARGET], 0)
        self.assertTrue(frame.loc[0, 'target_recorded'])
        self.assertTrue(frame.loc[0, 'example_eligible'])

    def test_initial_missing_inputs_have_no_zero_or_backward_default(self):
        raw = ratings(['2024-01-01', '2024-01-02'], [2, 6])
        raw.loc[0, 'mood'] = np.nan
        frame = build_semester_examples(raw, 'winter_2024')
        self.assertTrue(pd.isna(frame.loc[0, 'mood']))
        self.assertTrue(pd.isna(frame.loc[0, 'mood_wma_7']))
        self.assertFalse(frame.loc[0, 'inputs_complete'])
        self.assertFalse(frame.loc[0, 'example_eligible'])

    def test_features_are_invariant_to_future_rating_changes(self):
        raw = ratings(pd.date_range('2024-01-01', periods=5), [2, 3, 4, 5, 6])
        before = build_semester_examples(raw, 'winter_2024')
        raw.loc[3:, list(WELLNESS)] = 999
        after = build_semester_examples(raw, 'winter_2024')
        pd.testing.assert_frame_equal(before.loc[:2, FEATURE_COLUMNS], after.loc[:2, FEATURE_COLUMNS])
        self.assertEqual(after.loc[2, TARGET], 999)

    def test_inference_uses_only_history_and_does_not_insert_a_rating(self):
        raw = ratings(['2024-01-01', '2024-01-03'], [2, 8])
        feature_row = features_as_of(raw, 'winter_2024', '2024-01-02')
        self.assertEqual(feature_row.burnout.iloc[0], 2)
        self.assertEqual(feature_row.burnout_wma_3.iloc[0], 2)
        raw.loc[1, list(WELLNESS)] = 1000
        pd.testing.assert_frame_equal(feature_row, features_as_of(raw, 'winter_2024', '2024-01-02'))

    def test_provenance_is_preserved_but_never_enters_X(self):
        frame = build_semester_examples(ratings(['2024-01-01', '2024-01-02'], [6, 8]), 'winter_2024')
        X, y = get_xy(frame.loc[frame.example_eligible], TARGET)
        self.assertEqual(list(X.columns), FEATURE_COLUMNS)
        self.assertEqual(y.tolist(), [8])
        self.assertFalse(any(name.startswith('prov_') or 'target' in name for name in X.columns))

    def test_inference_on_explicit_inserted_today_ignores_its_zero(self):
        raw = ratings(['2024-01-01', '2024-01-02'], [6, 0])
        raw['row_inserted'] = [False, True]
        frame = features_as_of(raw, 'winter_2024', '2024-01-02')
        self.assertEqual(frame.burnout.iloc[0], 6)
        self.assertEqual(frame.burnout_wma_3.iloc[0], 6)

    def test_string_false_flags_are_not_treated_as_inserted(self):
        raw = ratings(['2024-01-01', '2024-01-02'], [6, 0])
        raw['row_inserted'] = ['False', 'False']
        frame = build_semester_examples(raw, 'winter_2024')
        self.assertFalse(frame.row_inserted.any())
        self.assertTrue(frame.loc[0, 'target_recorded'])

    def test_recorded_does_not_mean_observed_and_synthetic_flag_is_separate(self):
        raw = ratings(['2024-01-01', '2024-01-02'], [6, 8])
        raw['source_kind'] = ['unknown', 'synthetic']
        frame = build_semester_examples(raw, 'winter_2024')
        self.assertTrue(frame.loc[0, 'target_recorded'])
        self.assertTrue(frame.loc[0, 'target_source_is_known_synthetic'])
        self.assertEqual(frame.loc[0, 'target_source_kind'], 'synthetic')

    def test_semester_isolation_heap_stack_and_export(self):
        with tempfile.TemporaryDirectory() as directory:
            raw_dir = Path(directory) / 'raw'
            raw_dir.mkdir()
            ratings(['2024-01-01', '2024-01-02'], [9, 9]).to_csv(raw_dir / 'winter_2024_ratings.csv', index=False)
            ratings(['2024-09-01', '2024-09-02'], [2, 3]).to_csv(raw_dir / 'fall_2024_ratings.csv', index=False)
            frames, groups, _ = build_next_day_batches(raw_dir)
            self.assertTrue(pd.isna(frames[0].iloc[-1][TARGET]))
            self.assertEqual(frames[1].iloc[0].burnout_wma_7, 2)
            self.assertEqual(len(groups['heap'][-1]), 2)
            self.assertEqual(len(groups['stack'][0]), 2)
            self.assertFalse(groups['heap'][-1].row_inserted.any())
            output = Path(directory) / 'export'
            manifest = export_next_day_batches(output, raw_dir)
            self.assertEqual(manifest['target'], TARGET)
            self.assertTrue(manifest['recorded_is_not_verified_observed'])
            with self.assertRaises(FileExistsError):
                export_next_day_batches(output, raw_dir)
            self.assertEqual(len(pd.read_csv(output / 'semester_rows.csv')), 4)

    def test_horizon_purging_prevents_cross_boundary_targets(self):
        frame = build_semester_examples(ratings(pd.date_range('2024-01-01', periods=31)), 'winter_2024')
        train, val, test = split_next_day_batch(frame)
        self.assertLess(train[TARGET_DATE].max(), val.date.min())
        self.assertLess(val[TARGET_DATE].max(), test.date.min())
        self.assertTrue(train.example_eligible.all())

    def test_invalid_dates_and_provenance_flags_fail_visibly(self):
        raw = ratings(['2024-01-01', '2024-01-01'])
        with self.assertRaises(ValueError):
            prepare_semester(raw, 'winter_2024')
        raw = ratings(['2024-01-01', '2024-01-02'])
        raw['row_inserted'] = ['False', 'invalid']
        with self.assertRaises(ValueError):
            prepare_semester(raw, 'winter_2024')


if __name__ == '__main__':
    unittest.main()
