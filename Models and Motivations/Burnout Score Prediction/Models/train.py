"""Run one local baseline pass without scoring or tuning on test data."""
import argparse
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import math
from pathlib import Path
import platform
import subprocess
import traceback
import warnings

import numpy as np
import pandas as pd
from sklearn.base import clone
from evaluate import evaluate_regression
from models import get_models
from preprocessing import (BATCHES_DIR, RAW_RATINGS_DIR, RAW_TASKS_DIR, SOURCE_DIR,
                           batch_sort_key, get_batches, get_xy, split_batch_by_date)

ROOT = Path(__file__).resolve().parents[3]
TARGET = 'burnout'
SPLITS = {'train': 70, 'validation': 15, 'test': 15}
LIMITATIONS = [
    'Same-row burnout target, not next-day forecasting.',
    'burnout_wma_3 and burnout_wma_7 contain the same-day target (target contamination).',
    'Upstream burnout labels are forward-filled; inter-semester labels are synthetic zeros.',
    'Nonmissing source ratings have unknown observed/synthetic provenance.',
    'Whole-semester course counts and reconstructed schedules have unverified as-of availability.',
    'Overlapping batches and different validation dates do not provide independent trials.',
    'Per-batch chronological 70/15/15 split; no purge or global holdout enforcement.',
    'Prior-calendar-day processed-label persistence is diagnostic, not observed next-day skill.',
]


def git_output(*args):
    try:
        return subprocess.check_output(['git', *args], cwd=ROOT, text=True,
                                       stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def file_record(path):
    return {'path': str(path.relative_to(ROOT)),
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}


def json_parameters(value):
    """Represent nonfinite estimator defaults explicitly in standards-compliant JSON."""
    if isinstance(value, dict):
        return {key: json_parameters(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_parameters(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    return value


def source_inventory():
    dates, ratings, tasks = set(), [], []
    for path in sorted(RAW_RATINGS_DIR.glob('*ratings.csv')):
        raw = pd.read_csv(path, parse_dates=['date'])
        dates.update(raw.date)
        ratings.append({'file': path.name, 'rows': len(raw),
                        'missing_by_column': raw.isna().sum().to_dict(),
                        'provenance': 'unknown; nonmissing does not establish observed origin'})
    for path in sorted(RAW_TASKS_DIR.glob('*tasks.csv')):
        raw = pd.read_csv(path).fillna('')
        text = raw.astype(str).agg(' '.join, axis=1)
        tasks.append({'file': path.name, 'rows': len(raw),
                      'synthetic_note_rows': int(text.str.contains('synthetic', case=False).sum()),
                      'reconstructed_or_estimated_note_rows': int(
                          text.str.contains('reconstruct|estimat', case=False, regex=True).sum())})
    return dates, {'ratings': ratings, 'task_note_evidence': tasks}


def add_predictions(records, kind, number, model, frame, actual, predicted):
    records.extend({'batch_type': kind, 'batch_number': number, 'model': model,
                    'date': d.isoformat(), 'actual': float(y), 'predicted': float(p),
                    'residual': float(y-p)}
                   for d, y, p in zip(frame.date, actual, predicted))


def run_baseline(output_dir, results_path=None):
    """Reuse current models, split implementation and metrics; save new evidence only."""
    output_dir = Path(output_dir)
    if output_dir.exists():
        raise FileExistsError(f'Use a new output directory to preserve results: {output_dir}')
    if results_path and Path(results_path).exists():
        raise FileExistsError(f'Refusing to overwrite existing results: {results_path}')
    output_dir.mkdir(parents=True)
    raw_dates, inventory = source_inventory()
    templates = get_models()
    code_paths = sorted(Path(__file__).parent.glob('*.py'))
    code_paths += sorted(SOURCE_DIR.rglob('*.py'))
    data_paths = (sorted(BATCHES_DIR.glob('*.csv')) + sorted(RAW_RATINGS_DIR.glob('*.csv'))
                  + sorted(RAW_TASKS_DIR.glob('*.csv')))
    config = {
        'started_at_utc': datetime.now(timezone.utc).isoformat(),
        'target': TARGET, 'target_horizon_days': 0, 'purge_days': 0,
        'split_percentages': SPLITS, 'code_revision': git_output('rev-parse', 'HEAD'),
        'working_tree_status': git_output('status', '--short'), 'python': platform.python_version(),
        'packages': {p: version(p) for p in ['numpy', 'pandas', 'scikit-learn', 'xgboost', 'matplotlib']},
        'model_parameters': {k: json_parameters(json.loads(json.dumps(m.get_params(deep=True), default=str)))
                             for k, m in templates.items()},
        'random_seeds': {k: {p: v for p, v in m.get_params(deep=True).items()
                             if p.endswith('random_state')} for k, m in templates.items()},
        'preprocessing': {'drop_missing_targets': True, 'feature_imputation': None,
                          'linear_scaler': 'StandardScaler fitted on training only',
                          'shuffle': False, 'prediction_clipping': False},
        'code_and_input_files': [file_record(p) for p in code_paths + data_paths],
        'limitations': LIMITATIONS, 'source_inventory': inventory, 'batches': [],
        'test_policy': 'Only test split dates/counts and file hashes recorded; no test X/y prepared or scored.',
        'execution_changes': [
            'Removed external tracking imports, initialization, logging and CLI/environment configuration.',
            'Added local CSV/JSON exports, validation predictions, warning/error capture and date-only overlap audit.',
            'Reused split_batch_by_date and get_xy on training/validation only, without converting test X/y.',
            'Added prior-calendar-day processed-label diagnostic; no target, feature, split or model changes.',
            'Installed matplotlib for reporting; initial sandbox Python launch failed, existing interpreter worked outside sandbox.',
        ],
    }
    results, predictions, audit_rows, split_dates = [], [], [], {}
    # Write initial configuration even if execution is interrupted before the final export.
    config_path = output_dir / 'run_config.json'
    config_path.write_text(json.dumps(config, indent=2, default=str), encoding='utf-8')
    for kind in ['heap', 'stack']:
        paths = sorted(BATCHES_DIR.glob(f'{kind}_batch_*.csv'), key=batch_sort_key)
        batches = get_batches(kind)
        if not batches:
            raise ValueError(f'No {kind} batches found in {BATCHES_DIR}')
        for number, (batch, path) in enumerate(zip(batches, paths), 1):
            train, val, test = split_batch_by_date(batch.dropna(subset=[TARGET]), 70, 15, 15)
            Xtr, ytr = get_xy(train, TARGET)
            Xv, yv = get_xy(val, TARGET)
            key = f'{kind}_{number}'
            metadata = {'batch': key, 'file': file_record(path), 'feature_names': Xtr.columns.tolist(),
                        'feature_dtypes': Xtr.dtypes.astype(str).to_dict(),
                        'target_rows_dropped': int(batch[TARGET].isna().sum()),
                        'duplicate_dates': int(batch.date.duplicated().sum()),
                        'splits': {name: {'samples': len(f),
                                         'start': f.date.min().isoformat() if len(f) else None,
                                         'end': f.date.max().isoformat() if len(f) else None}
                                   for name, f in zip(SPLITS, [train, val, test])},
                        'warnings_by_model': {}}
            split_dates[key] = {name: set(f.date) for name, f in zip(SPLITS, [train, val, test])}
            for name, frame, X, y in [('train', train, Xtr, ytr), ('validation', val, Xv, yv)]:
                numeric = X.apply(pd.to_numeric, errors='coerce')
                audit_rows.append({'batch': key, 'split': name, 'samples': len(frame),
                                   'start': frame.date.min().date(), 'end': frame.date.max().date(),
                                   'nonfinite_features': int((~np.isfinite(numeric)).sum().sum()),
                                   'missing_features': int(X.isna().sum().sum()),
                                   'non_numeric_columns': json.dumps(X.select_dtypes(exclude='number').columns.tolist()),
                                   'rows_outside_source_rating_dates': int((~frame.date.isin(raw_dates)).sum()),
                                   'target_variance': float(y.var(ddof=0)), 'target_unique_values': int(y.nunique()),
                                   'target_min': float(y.min()), 'target_max': float(y.max())})
            common = {'batch_type': kind, 'batch_number': number, 'target': TARGET,
                      'train_samples': len(train), 'validation_samples': len(val),
                      'interpretation': 'same-day contaminated target; processed/synthetic labels'}
            for name, template in templates.items():
                row, caught = {**common, 'model': name}, []
                try:
                    model = clone(template)
                    with warnings.catch_warnings(record=True) as caught:
                        warnings.simplefilter('always')
                        model.fit(Xtr, ytr)
                        ptr, pv = model.predict(Xtr), model.predict(Xv)
                        row.update({f'train_{k}': v for k, v in evaluate_regression(ytr, ptr).items()})
                        row.update({f'validation_{k}': v for k, v in evaluate_regression(yv, pv).items()})
                    row['status'] = 'completed'
                    add_predictions(predictions, kind, number, name, val, yv, pv)
                except Exception:
                    row.update(status='failed', error=traceback.format_exc())
                    print(row['error'], flush=True)
                metadata['warnings_by_model'][name] = [str(w.message) for w in caught]
                results.append(row)
                print(key, name, row, flush=True)
            # Same-day target: this is explicitly NOT an observed next-day forecast baseline.
            history = pd.concat([train, val]).set_index('date')[TARGET]
            prior = history.reindex(val.date - pd.Timedelta(days=1)).to_numpy()
            diagnostic = {**common, 'model': 'processed_label_persistence', 'train_samples': 0}
            if pd.isna(prior).any():
                diagnostic.update(status='unavailable', error='Prior day absent; no subset comparison.')
            else:
                diagnostic.update(status='completed', **{
                    f'validation_{k}': v for k, v in evaluate_regression(yv, prior).items()})
                add_predictions(predictions, kind, number, diagnostic['model'], val, yv, prior)
            results.append(diagnostic)
            config['batches'].append(metadata)
            pd.DataFrame(results).to_csv(output_dir / 'metrics.csv', index=False)
            pd.DataFrame(predictions).to_csv(output_dir / 'validation_predictions.csv', index=False)
            pd.DataFrame(audit_rows).to_csv(output_dir / 'split_audit.csv', index=False)
            config_path.write_text(json.dumps(config, indent=2, default=str), encoding='utf-8')
    overlaps = []
    for reserved, splits in split_dates.items():
        for other, other_splits in split_dates.items():
            if reserved == other:
                continue
            for used in ['train', 'validation']:
                shared = splits['test'] & other_splits[used]
                if shared:
                    overlaps.append({'reserved_test_batch': reserved, 'used_in_batch': other,
                                     'used_split': used, 'shared_dates': len(shared),
                                     'start': min(shared).isoformat(), 'end': max(shared).isoformat()})
    config['cross_batch_test_date_overlaps'] = overlaps
    used_dates = set().union(*(s['train'] | s['validation'] for s in split_dates.values()))
    latest_end = max(max(s['test']) for s in split_dates.values())
    latest_sets = [s['test'] for s in split_dates.values() if max(s['test']) == latest_end]
    common_tail = set.intersection(*latest_sets) - used_dates
    config['latest_common_unscored_tail'] = {
        'start': min(common_tail).isoformat() if common_tail else None,
        'end': max(common_tail).isoformat() if common_tail else None, 'dates': len(common_tail)}
    config['finished_at_utc'] = datetime.now(timezone.utc).isoformat()
    pd.DataFrame(overlaps).to_csv(output_dir / 'cross_batch_overlaps.csv', index=False)
    config_path.write_text(json.dumps(config, indent=2, default=str), encoding='utf-8')
    if results_path:
        Path(results_path).parent.mkdir(parents=True, exist_ok=True)
        Path(results_path).write_text(json.dumps(results, indent=2), encoding='utf-8')
    print(f'Local artifacts: {output_dir}', flush=True)
    return pd.DataFrame(results), config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task', choices=['next-day', 'legacy'], default='next-day',
                        help='Next-calendar-day forecasting (default), or historical same-day baseline')
    parser.add_argument('--output-dir', type=Path, default=Path(__file__).resolve().parents[1] /
                        'local_results' / datetime.now(timezone.utc).strftime('baseline_%Y%m%dT%H%M%SZ'))
    parser.add_argument('--results-path', type=Path, help='Optional additional JSON metrics export; new file only.')
    args = parser.parse_args()
    if args.task == 'next-day':
        from next_day_training import run_next_day_baseline
        run_next_day_baseline(args.output_dir, args.results_path)
    else:
        run_baseline(args.output_dir, args.results_path)


if __name__ == '__main__':
    main()
