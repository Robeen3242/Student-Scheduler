"""Read-only parity check for every pre-holdout row used by the saved model."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.prediction import PredictionService
from data_processing.next_day import FEATURE_COLUMNS, TARGET, TARGET_DATE, build_semester_examples, features_as_of
from data_processing.paths import RAW_RATINGS_DIR


def verify(output):
    output = Path(output)
    if output.exists():
        raise FileExistsError('Use a new parity-report path')
    metadata = PredictionService.load().metadata
    cutoff = pd.Timestamp(metadata['training_target_cutoff'])
    frames, count, max_difference = [], 0, 0.
    for source in metadata['source_files']:
        path = RAW_RATINGS_DIR / source['file']
        assert hashlib.sha256(path.read_bytes()).hexdigest() == source['sha256']
        raw = pd.read_csv(path, parse_dates=['date'])
        raw = raw.loc[raw.date <= cutoff]
        if raw.empty:
            continue
        semester = path.name.replace('_ratings.csv','')
        examples = build_semester_examples(raw, semester)
        examples = examples.loc[examples.example_eligible & examples[TARGET_DATE].le(cutoff)]
        frames.append(examples)
        for row in examples.itertuples():
            live = features_as_of(raw, semester, row.date).iloc[0].to_numpy(dtype=float)
            trained = np.asarray([getattr(row, column) for column in FEATURE_COLUMNS], dtype=float)
            np.testing.assert_allclose(live, trained, rtol=1e-12, atol=1e-12)
            max_difference = max(max_difference, float(np.abs(live-trained).max()))
            count += 1
    training = pd.concat(frames, ignore_index=True).sort_values(['date','semester']).reset_index(drop=True)
    digest = hashlib.sha256(training[['date','semester',*FEATURE_COLUMNS,TARGET_DATE,TARGET]].to_csv(index=False).encode()).hexdigest()
    assert count == metadata['training_samples']
    assert digest == metadata['training_frame_sha256']
    result = {'model_version':metadata['model_version'], 'training_rows_checked':count,
              'features_per_row':len(FEATURE_COLUMNS), 'maximum_absolute_difference':max_difference,
              'training_frame_sha256_reproduced':True, 'no_future_targets_needed_for_inference':True,
              'training_target_cutoff':metadata['training_target_cutoff'],
              'holdout_predictions_or_metrics':False, 'models_fitted_in_check':0}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    verify(parser.parse_args().output)
