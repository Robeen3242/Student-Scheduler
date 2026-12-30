"""Next-calendar-day labels and causal, semester-local wellness features.

Recorded means present in an unfilled source file, not verified real observation.
The legacy cleaner and its artificial semester-gap defaults are never called here.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import features as ft
from .batches import semesterSortKey
from .paths import NEXT_DAY_BATCHES_DIR, RAW_RATINGS_DIR, RAW_TASKS_DIR

TARGET = 'target_burnout_tomorrow'
TARGET_DATE = 'target_burnout_tomorrow_date'
WELLNESS = ('stress', 'energy', 'mood', 'burnout', 'sleep', 'time_spent')
FEATURE_COLUMNS = [f'{name}_wma_{days}' for name in WELLNESS for days in (3, 7)] + ['burnout']


def flag_column(frame, name, default=False):
    """Read explicit provenance booleans without treating the string False as true."""
    if name not in frame:
        return pd.Series(default, index=frame.index, dtype=bool)
    values = frame[name].fillna(default).astype(str).str.strip().str.lower()
    if not values.isin(['true', 'false', '1', '0', '1.0', '0.0']).all():
        raise ValueError(f'Invalid provenance flag: {name}')
    return values.isin(['true', '1', '1.0'])


def _prepare_input_history(raw, semester):
    """Prepare causal inputs/provenance only; no future target lookup is needed."""
    missing = set(('date', *WELLNESS)) - set(raw.columns)
    if missing:
        raise ValueError(f'{semester}: missing columns {sorted(missing)}')
    source = raw.copy(deep=True)
    source['date'] = pd.to_datetime(source['date'], errors='raise').dt.normalize()
    if source.date.isna().any() or source.date.duplicated().any():
        raise ValueError(f'{semester}: dates must be valid and unique')
    source = source.sort_values('date').set_index('date')
    source_inserted = pd.Series(False, index=source.index)
    for name in ['row_inserted', 'is_inserted', 'isInserted', 'is_gap']:
        source_inserted |= flag_column(source, name)
    real_rows = source.index[~source_inserted]
    if len(real_rows) == 0:
        raise ValueError(f'{semester}: no non-inserted source rows')
    # Reindex each semester separately. Never build a calendar across semesters.
    calendar = pd.date_range(real_rows.min(), real_rows.max(), freq='D', name='date')
    frame = source.reindex(calendar)
    present = pd.Series(calendar.isin(source.index), index=calendar)
    inserted = ~present | source_inserted.reindex(calendar, fill_value=False)
    result = pd.DataFrame(index=calendar)
    result['semester'] = semester
    result['source_row_present'] = present
    result['row_inserted'] = inserted
    result['source_kind'] = frame.get('source_kind', pd.Series('unknown', index=calendar)).fillna('unknown')
    result['source_is_known_synthetic'] = (
        flag_column(frame, 'source_is_synthetic') |
        result.source_kind.astype(str).str.lower().isin(['synthetic', 'known_synthetic'])
    )
    recorded_values = {}
    for feature in WELLNESS:
        original = pd.to_numeric(frame[feature], errors='coerce')
        cell_inserted = inserted | flag_column(frame, f'{feature}_inserted')
        supplied_imputed = flag_column(frame, f'{feature}_imputed')
        recorded = (np.isfinite(original) & ~cell_inserted & ~supplied_imputed &
                    flag_column(frame, f'{feature}_recorded', default=True))
        if f'{feature}_provenance' in frame:
            status = frame[f'{feature}_provenance'].fillna('missing').astype(str).str.lower()
            valid = ['recorded', 'imputed', 'inserted', 'missing']
            if not status.isin(valid).all():
                raise ValueError(f'{semester}: unknown {feature}_provenance')
            recorded &= status.eq('recorded')
            cell_inserted |= status.eq('inserted')
            supplied_imputed |= status.eq('imputed')
        recorded_values[feature] = original.where(recorded)
        result[f'prov_{feature}_source_value'] = original
        # Pre-imputed/inserted supplied numbers are not trusted anchors. Recompute
        # causal ffill from the original recorded cells, with no initial default.
        result[feature] = recorded_values[feature].ffill()
        result[f'prov_{feature}_recorded'] = recorded
        result[f'prov_{feature}_imputed'] = result[feature].notna() & ~recorded
        result[f'prov_{feature}_inserted'] = cell_inserted
        result[f'prov_{feature}_source_imputed'] = supplied_imputed
        result[f'prov_{feature}_source_date'] = pd.Series(calendar, index=calendar).where(recorded).ffill()
    return result


def prepare_semester_inputs(raw, semester):
    """Target-free feature input preparation, also used by live application inference."""
    return _prepare_input_history(raw, semester).reset_index()


def prepare_semester(raw, semester):
    """Attach labels from original recorded cells, never from the filled inputs."""
    result = _prepare_input_history(raw, semester)
    calendar = result.index
    original_burnout = result.prov_burnout_source_value.where(result.prov_burnout_recorded)
    present = result.source_row_present
    # Exact calendar lookup within THIS original semester, never shift(-1) by row.
    tomorrow = calendar + pd.Timedelta(days=1)
    target_values = original_burnout.reindex(tomorrow).to_numpy()
    result[TARGET_DATE] = tomorrow
    result[TARGET] = target_values
    result['target_recorded'] = np.isfinite(target_values)
    result['target_imputed'] = False
    result['target_inserted'] = result.prov_burnout_inserted.reindex(tomorrow, fill_value=False).to_numpy()
    result['target_source_row_present'] = present.reindex(tomorrow, fill_value=False).to_numpy()
    result['target_source_imputed'] = result.prov_burnout_source_imputed.reindex(tomorrow, fill_value=False).to_numpy()
    result['target_source_kind'] = result.source_kind.reindex(tomorrow).fillna('outside_semester').to_numpy()
    result['target_source_is_known_synthetic'] = result.source_is_known_synthetic.reindex(tomorrow, fill_value=False).to_numpy()
    result['target_exclusion_reason'] = np.where(
        result.target_recorded, '', np.where(
            tomorrow > calendar.max(),
            'outside_semester', np.where(result.target_inserted, 'inserted_target_day', 'missing_or_unrecorded_target')))
    return result.reset_index()


def build_semester_examples(raw, semester):
    """Return all in-semester dates with provenance and eligibility, including rejects."""
    result = prepare_semester(raw, semester)
    derived = {}
    for feature in WELLNESS:
        # An inserted date can have a causal last-known input for inference, but
        # never becomes a new wellness-history observation in moving averages.
        usable = result.loc[~result[f'prov_{feature}_inserted'] & result[feature].notna()]
        for days in (3, 7):
            name = f'{feature}_wma_{days}'
            values, recorded_counts, imputed_counts = [], [], []
            for today in result.date:
                window = usable.loc[(usable.date >= today - pd.Timedelta(days=days - 1)) & (usable.date <= today)]
                value = ft.getWeightedMovingAverage(feature, today, days, window)
                values.append(np.nan if value is None else value)
                recorded_counts.append(int(window[f'prov_{feature}_recorded'].sum()))
                imputed_counts.append(int(window[f'prov_{feature}_imputed'].sum()))
            derived[name] = values
            derived[f'prov_{name}_recorded_count'] = recorded_counts
            derived[f'prov_{name}_imputed_count'] = imputed_counts
            derived[f'prov_{name}_inserted_count'] = 0
    result = pd.concat([result, pd.DataFrame(derived, index=result.index)], axis=1)
    result['inputs_complete'] = np.isfinite(result[FEATURE_COLUMNS]).all(axis=1)
    result['example_eligible'] = result.target_recorded & ~result.target_inserted & result.inputs_complete
    return result


def features_as_of(raw, semester, as_of):
    """Construct one inference row using only source rows at or before today."""
    today = pd.Timestamp(as_of).normalize()
    dates = pd.to_datetime(raw.date).dt.normalize()
    past = raw.loc[dates <= today].copy()
    if past.empty:
        raise ValueError('No semester rating history available by the prediction date')
    # Query from existing history without adding an observation, even when today's
    # supplied row is explicitly inserted and lies outside recorded-row bounds.
    return _features_for_query(past, semester, today)


def _features_for_query(past, semester, today):
    history = prepare_semester_inputs(past, semester)
    output = {}
    for feature in WELLNESS:
        usable = history.loc[~history[f'prov_{feature}_inserted'] & history[feature].notna()]
        for days in (3, 7):
            value = ft.getWeightedMovingAverage(feature, today, days, usable)
            output[f'{feature}_wma_{days}'] = np.nan if value is None else value
    output['burnout'] = history.burnout.iloc[-1]
    if not np.isfinite(list(output.values())).all():
        raise ValueError('Insufficient causal wellness history; no zero/default filling')
    return pd.DataFrame([output], columns=FEATURE_COLUMNS)


def build_next_day_batches(ratings_dir=None):
    directory = Path(ratings_dir) if ratings_dir is not None else RAW_RATINGS_DIR
    paths = sorted(directory.glob('*ratings.csv'), key=semesterSortKey)
    if not paths:
        raise ValueError(f'No unfilled semester ratings found in {directory}')
    frames = [build_semester_examples(pd.read_csv(path), path.name.replace('_ratings.csv', '')) for path in paths]
    eligible = [frame.loc[frame.example_eligible].copy() for frame in frames]
    groups = {'heap': [pd.concat(eligible[:i], ignore_index=True) for i in range(1, len(eligible) + 1)],
              'stack': [pd.concat(eligible[i:i+2], ignore_index=True) for i in range(len(eligible)-1)]}
    return frames, groups, paths


def export_next_day_batches(output_dir=None, ratings_dir=None):
    destination = Path(output_dir) if output_dir is not None else NEXT_DAY_BATCHES_DIR
    if destination.exists():
        raise FileExistsError(f'Use a fresh next-day output directory: {destination}')
    frames, groups, paths = build_next_day_batches(ratings_dir)
    manifest = {
        'target': TARGET, 'target_horizon_days': 1, 'feature_columns': FEATURE_COLUMNS,
        'input_policy': 'causal ffill from original recorded cells, separately within each semester; no initial defaults',
        'target_policy': 'original unfilled next-calendar-day recorded burnout in the same semester; never imputed or inserted',
        'history_policy': 'inserted calendar/source rows never contribute wellness-history observations; no between-semester rows',
        'recorded_is_not_verified_observed': True,
        'schedule_features': 'excluded: supplied task files lack as-of knowledge timestamps',
        'rating_source_provenance': 'unknown unless explicitly supplied in source_kind/source_is_synthetic',
        'sources': [{'file': p.name, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths],
        'semesters': [{'semester': f.semester.iloc[0], 'calendar_rows': len(f),
                       'inserted_rows': int(f.row_inserted.sum()), 'eligible_examples': int(f.example_eligible.sum()),
                       'excluded_targets': int((~f.target_recorded).sum()),
                       'incomplete_inputs': int((~f.inputs_complete).sum()),
                       'recorded_synthetic_rows': int(f.source_is_known_synthetic.sum())} for f in frames],
        'known_synthetic_source_data': [],
    }
    for path in sorted(RAW_TASKS_DIR.glob('*tasks.csv')):
        tasks = pd.read_csv(path).fillna('').astype(str).agg(' '.join, axis=1)
        manifest['known_synthetic_source_data'].append({
            'file': path.name, 'explicit_synthetic_task_rows': int(tasks.str.contains('synthetic', case=False).sum()),
            'reconstructed_or_estimated_task_rows': int(tasks.str.contains('reconstruct|estimat', case=False, regex=True).sum()),
            'used_in_next_day_features': False})
    destination.mkdir(parents=True)
    pd.concat(frames, ignore_index=True).to_csv(destination / 'semester_rows.csv', index=False)
    for kind, batches in groups.items():
        for number, frame in enumerate(batches, 1):
            frame.to_csv(destination / f'{kind}_batch_{number}.csv', index=False)
    (destination / 'provenance.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(f'Next-day data: {destination}; {sum(int(f.example_eligible.sum()) for f in frames)} unique eligible semester examples')
    return manifest
