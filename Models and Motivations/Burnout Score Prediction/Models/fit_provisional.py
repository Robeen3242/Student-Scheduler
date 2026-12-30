"""Fit one unchanged Linear Regression pipeline before the reserved final holdout."""
import argparse
from datetime import date, datetime, timedelta, timezone
import hashlib
from importlib.metadata import version
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.base import clone

from models import get_models
from preprocessing import RAW_RATINGS_DIR, SOURCE_DIR
from data_processing.next_day import FEATURE_COLUMNS, TARGET, TARGET_DATE, build_semester_examples
from train import git_output, json_parameters

ROOT = Path(__file__).resolve().parents[3]
HOLDOUT_START = date(2026, 2, 11)
DEFAULT_DESTINATION = ROOT / 'backend' / 'model_artifacts' / 'provisional_linear_v1'


def feature_fingerprints():
    return {name: hashlib.sha256((SOURCE_DIR / name).read_bytes()).hexdigest()
            for name in ['next_day.py', 'features.py']}


def fit_provisional(destination=DEFAULT_DESTINATION, target_cutoff=HOLDOUT_START-timedelta(days=1)):
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError('Choose a new model directory; saved bundles are immutable')
    if target_cutoff >= HOLDOUT_START:
        raise ValueError('Training labels must precede reserved holdout start 2026-02-11')
    frames, sources = [], []
    for path in sorted(RAW_RATINGS_DIR.glob('*ratings.csv')):
        raw = pd.read_csv(path, parse_dates=['date'])
        # Truncate ORIGINAL data before any feature/label construction, including
        # before causal filling. No reserved-period values can enter this fit.
        prefix = raw.loc[raw.date.dt.date <= target_cutoff].copy()
        sources.append({'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                        'raw_rows_available_before_cutoff': len(prefix)})
        if prefix.empty:
            continue
        semester = path.name.replace('_ratings.csv', '')
        examples = build_semester_examples(prefix, semester)
        frames.append(examples.loc[examples.example_eligible & (examples[TARGET_DATE].dt.date <= target_cutoff)])
    training = pd.concat(frames, ignore_index=True).sort_values(['date', 'semester']).reset_index(drop=True)
    if len(training) < 2:
        raise ValueError('Insufficient eligible training examples before cutoff')
    pipeline = clone(get_models()['linear_regression'])
    pipeline.fit(training[FEATURE_COLUMNS], training[TARGET])
    fingerprints = feature_fingerprints()
    training_bytes = training[['date', 'semester', *FEATURE_COLUMNS, TARGET_DATE, TARGET]].to_csv(index=False).encode()
    training_digest = hashlib.sha256(training_bytes).hexdigest()
    digest = hashlib.sha256(json.dumps({'training': training_digest, 'code': fingerprints,
                                        'cutoff': target_cutoff.isoformat()}, sort_keys=True).encode()).hexdigest()[:12]
    metadata = {
        'model_version': f'lr-next-day-{target_cutoff:%Y%m%d}-{digest}', 'experimental': True,
        'created_at_utc': datetime.now(timezone.utc).isoformat(), 'target': TARGET, 'target_horizon_days': 1,
        'feature_schema': FEATURE_COLUMNS, 'feature_code_sha256': fingerprints,
        'training_target_cutoff': target_cutoff.isoformat(), 'reserved_holdout_as_of_start': HOLDOUT_START.isoformat(),
        'training_as_of_start': training.date.min().date().isoformat(),
        'training_as_of_end': training.date.max().date().isoformat(),
        'training_target_end': training[TARGET_DATE].max().date().isoformat(),
        'training_samples': len(training), 'history_policy': 'all available semesters before fixed cutoff; no gap rows',
        'training_frame_sha256': training_digest, 'source_files': sources,
        'parameters': json_parameters(json.loads(json.dumps(pipeline.get_params(deep=True), default=str))),
        'packages': {name: version(name) for name in ['numpy', 'pandas', 'scikit-learn', 'joblib']},
        'code_revision': git_output('rev-parse', 'HEAD'), 'working_tree_status': git_output('status', '--short'),
        'display_policy': 'Raw prediction returned unchanged; display clips to [0,10] then Python round(value,1).',
        'missing_policy': 'Shared semester-local causal input fill, partial windows, no zero/default fill; no target required for inference.',
        'holdout_limit': 'This fit excludes reserved dates. Earlier overlapping batch evaluations prevent a retroactive globally untouched holdout claim.',
        'provenance_limit': 'Recorded ratings have unknown real/synthetic origin; not a generalized or clinical model.',
        'tuning_performed': False, 'holdout_predictions_or_metrics': False,
    }
    destination.mkdir(parents=True)
    joblib.dump({'artifact_schema_version': 1, 'pipeline': pipeline,
                 'feature_schema': FEATURE_COLUMNS, 'metadata': metadata}, destination / 'bundle.joblib')
    (destination / 'metadata.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
    print(json.dumps({'model_version': metadata['model_version'], 'training_samples': len(training),
                      'target_cutoff': target_cutoff.isoformat(), 'bundle': str(destination / 'bundle.joblib')}, indent=2))
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=DEFAULT_DESTINATION)
    parser.add_argument('--target-cutoff', type=date.fromisoformat, default=HOLDOUT_START-timedelta(days=1))
    args = parser.parse_args()
    fit_provisional(args.output_dir, args.target_cutoff)


if __name__ == '__main__':
    main()
