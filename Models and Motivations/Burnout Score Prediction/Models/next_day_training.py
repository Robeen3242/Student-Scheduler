"""Local next-day model evaluation using the provenance-preserving dataset."""
from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path
import traceback

import numpy as np
import pandas as pd
from sklearn.base import clone

from evaluate import evaluate_regression
from models import get_models
from preprocessing import (NEXT_DAY_BATCHES_DIR, SOURCE_DIR, get_next_day_batches,
                           get_xy, split_next_day_batch)
from data_processing.next_day import FEATURE_COLUMNS, TARGET, TARGET_DATE
from train import file_record, git_output, json_parameters


def run_next_day_baseline(output_dir, results_path=None):
    output_dir = Path(output_dir)
    if output_dir.exists() or (results_path and Path(results_path).exists()):
        raise FileExistsError('Use fresh output paths to preserve existing experiment evidence')
    manifest_path = NEXT_DAY_BATCHES_DIR / 'provenance.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if manifest['target'] != TARGET or manifest['feature_columns'] != FEATURE_COLUMNS:
        raise ValueError('Next-day data contract does not match the current feature/target contract')
    groups = {kind: get_next_day_batches(kind) for kind in ['heap', 'stack']}
    templates = get_models()
    config = {
        'started_at_utc': datetime.now(timezone.utc).isoformat(),
        'target': TARGET, 'target_horizon_days': 1, 'purge_days': 1,
        'feature_names': FEATURE_COLUMNS, 'split_percentages': {'train': 70, 'validation': 15, 'test': 15},
        'code_revision': git_output('rev-parse', 'HEAD'), 'working_tree_status': git_output('status', '--short'),
        'packages': {name: version(name) for name in ['numpy', 'pandas', 'scikit-learn', 'xgboost']},
        'model_parameters': {name: json_parameters(json.loads(json.dumps(model.get_params(deep=True), default=str)))
                             for name, model in templates.items()},
        'random_seeds': {name: {key: value for key, value in model.get_params(deep=True).items()
                                if key.endswith('random_state')} for name, model in templates.items()},
        'preprocessing': {'input_imputation': 'causal semester-local ffill upstream', 'target_imputation': None,
                          'linear_scaling': 'existing StandardScaler pipeline; training data only',
                          'shuffle': False, 'tuning': False},
        'data_provenance': manifest,
        'code_and_input_files': [file_record(path) for path in
                                 sorted(Path(__file__).parent.glob('*.py')) + sorted(SOURCE_DIR.rglob('*.py')) +
                                 sorted(NEXT_DAY_BATCHES_DIR.glob('*.csv')) + [manifest_path]],
        'test_policy': 'Date/count metadata only; no test X/y preparation, predictions or metrics.',
        'limitations': ['Recorded source ratings are not verified real observations.',
                        'Explicit synthetic sources are identified in provenance, not relabeled observed.',
                        'Schedule features withheld because historical knowledge timestamps are unavailable.',
                        'Heap/Stack histories overlap; per-batch holdouts are not a globally frozen holdout.'],
        'batches': [],
    }
    rows, predictions = [], []
    output_dir.mkdir(parents=True)
    for kind, batches in groups.items():
        for number, batch in enumerate(batches, 1):
            train, val, test = split_next_day_batch(batch)
            if len(train) < 2 or len(val) < 2:
                raise ValueError(f'{kind} {number}: insufficient eligible chronological training/validation rows')
            Xtr, ytr = get_xy(train, TARGET)
            Xv, yv = get_xy(val, TARGET)
            if not np.isfinite(Xtr).all().all() or not np.isfinite(Xv).all().all():
                raise ValueError('Unexpected incomplete causal inputs; no generic zero imputation is allowed')
            config['batches'].append({
                'batch': f'{kind}_{number}', 'eligible_rows': len(batch),
                'purged_rows': len(batch) - len(train) - len(val) - len(test),
                'splits': {name: {'samples': len(frame), 'start': frame.date.min().isoformat() if len(frame) else None,
                                  'end': frame.date.max().isoformat() if len(frame) else None}
                           for name, frame in [('train', train), ('validation', val), ('test', test)]}})
            common = {'batch_type': kind, 'batch_number': number, 'target': TARGET,
                      'train_samples': len(train), 'validation_samples': len(val)}
            candidates = [(name, template) for name, template in templates.items()] + [('persistence', None)]
            for name, template in candidates:
                record = {**common, 'model': name}
                try:
                    if template is None:
                        # Today's last known burnout predicts tomorrow, on the EXACT model rows.
                        predicted = val.burnout.to_numpy()
                        record['train_samples'] = 0
                    else:
                        model = clone(template)
                        model.fit(Xtr, ytr)
                        record.update({f'train_{key}': value for key, value in
                                       evaluate_regression(ytr, model.predict(Xtr)).items()})
                        predicted = model.predict(Xv)
                    record.update({f'validation_{key}': value for key, value in evaluate_regression(yv, predicted).items()})
                    record['status'] = 'completed'
                    predictions.extend({'batch_type': kind, 'batch_number': number, 'model': name,
                                        'date': date.isoformat(), 'target_date': target_date.isoformat(),
                                        'actual': float(actual), 'predicted': float(prediction),
                                        'residual': float(actual - prediction)}
                                       for date, target_date, actual, prediction in zip(val.date, val[TARGET_DATE], yv, predicted))
                except Exception:
                    record.update(status='failed', error=traceback.format_exc())
                rows.append(record)
                print(record, flush=True)
            pd.DataFrame(rows).to_csv(output_dir / 'metrics.csv', index=False)
            pd.DataFrame(predictions).to_csv(output_dir / 'validation_predictions.csv', index=False)
            (output_dir / 'run_config.json').write_text(json.dumps(config, indent=2), encoding='utf-8')
    config['finished_at_utc'] = datetime.now(timezone.utc).isoformat()
    (output_dir / 'run_config.json').write_text(json.dumps(config, indent=2), encoding='utf-8')
    if results_path:
        Path(results_path).parent.mkdir(parents=True, exist_ok=True)
        Path(results_path).write_text(json.dumps(rows, indent=2), encoding='utf-8')
    return pd.DataFrame(rows), config
