"""Verify and report saved next-day predictions without fitting any model."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import uuid

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from evaluate import evaluate_regression
from preprocessing import get_next_day_batches, split_next_day_batch, RAW_RATINGS_DIR
from data_processing.next_day import TARGET, TARGET_DATE
from report_baseline import table, verify_recorded_files

ROOT = Path(__file__).resolve().parents[3]
NAMES = {'linear_regression': 'Linear Regression', 'random_forest': 'Random Forest',
         'xgboost': 'XGBoost', 'persistence': 'Persistence'}


def plot_validation(predictions, destination, kind, number):
    subset = predictions[(predictions.batch_type == kind) & (predictions.batch_number == number)]
    names = [name for name in NAMES if name in set(subset.model)]
    fig, axes = plt.subplots(len(names), 3, figsize=(15, 2.7 * len(names)), squeeze=False)
    for row, name in enumerate(names):
        data = subset[subset.model == name].sort_values('target_date')
        a, b, c = axes[row]
        a.plot(data.target_date, data.actual, color='#222222', label='Recorded next-day target')
        a.plot(data.target_date, data.predicted, color='#2563eb', label='Predicted', linewidth=1.1)
        a.set_ylabel(NAMES[name] + '\nBurnout points', fontsize=9)
        a.legend(fontsize=7, loc='best')
        low, high = min(data.actual.min(), data.predicted.min()), max(data.actual.max(), data.predicted.max())
        pad = max(.25, .05 * (high-low))
        b.scatter(data.actual, data.predicted, s=15, alpha=.65, color='#2563eb')
        b.plot([low-pad, high+pad], [low-pad, high+pad], '--', color='#666666')
        b.set(xlim=(low-pad, high+pad), ylim=(low-pad, high+pad), xlabel='Recorded next-day target', ylabel='Predicted')
        c.scatter(data.target_date, data.residual, s=15, color='#b45309', alpha=.7)
        c.axhline(0, color='#666666', linewidth=.8)
        c.set_ylabel('Actual − predicted')
        for ax in [a, c]:
            ax.tick_params(axis='x', rotation=25, labelsize=7)
        for ax in axes[row]:
            ax.grid(alpha=.2)
    for ax, title in zip(axes[0], ['Next-day validation time series', 'Actual versus predicted', 'Validation residuals']):
        ax.set_title(title)
    fig.suptitle(f'{kind.title()} {number}: next-calendar-day burnout; recorded source origin unverified', fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, .97))
    fig.savefig(destination, dpi=130)
    plt.close(fig)


def build_report(run_dir, notebook=None):
    run_dir = Path(run_dir).resolve()
    config = json.loads((run_dir / 'run_config.json').read_text(encoding='utf-8'))
    if config['target'] != TARGET:
        raise ValueError('This reporter only accepts next-calendar-day experiments')
    marker = f'<!-- next-day-run:{run_dir.name} -->'
    nb, original_cells = None, None
    if notebook:
        notebook = Path(notebook)
        nb = json.loads(notebook.read_text(encoding='utf-8'))
        if any(marker in ''.join(c.get('source', [])) for c in nb['cells']):
            raise ValueError('This run is already in the notebook; refusing to append duplicate findings')
        original_cells = nb['cells'][:]
    code_changes = verify_recorded_files(config)
    # Verify raw sources against the generation manifest, not a filled batch label.
    raw = {}
    for source in config['data_provenance']['sources']:
        path = RAW_RATINGS_DIR / source['file']
        assert hashlib.sha256(path.read_bytes()).hexdigest() == source['sha256']
        raw[path.name.replace('_ratings.csv', '')] = pd.read_csv(path, parse_dates=['date']).set_index('date')
    metrics = pd.read_csv(run_dir / 'metrics.csv')
    predictions = pd.read_csv(run_dir / 'validation_predictions.csv', parse_dates=['date', 'target_date'])
    assert not any(column.startswith('test_') for column in metrics)
    audit, verified, dates, paired = [], [], {}, []
    for kind in ['heap', 'stack']:
        for number, batch in enumerate(get_next_day_batches(kind), 1):
            key = f'{kind}_{number}'
            train, val, test = split_next_day_batch(batch)
            dates[key] = {name: set(frame.date) for name, frame in [('train', train), ('validation', val), ('test', test)]}
            assert train[TARGET_DATE].max() < val.date.min()
            assert val[TARGET_DATE].max() < test.date.min()
            # Test arrays/labels are not inspected: only test split dates/counts below.
            for name, frame in [('train', train), ('validation', val), ('test', test)]:
                row = {'batch': key, 'split': name, 'samples': len(frame),
                       'as_of_start': frame.date.min().date(), 'as_of_end': frame.date.max().date()}
                if name != 'test':
                    row.update(target_start=frame[TARGET_DATE].min().date(), target_end=frame[TARGET_DATE].max().date(),
                               target_variance=float(frame[TARGET].var(ddof=0)),
                               recorded_targets=int(frame.target_recorded.sum()),
                               imputed_targets=int(frame.target_imputed.sum()), inserted_targets=int(frame.target_inserted.sum()))
                audit.append(row)
            for record in metrics[(metrics.batch_type == kind) & (metrics.batch_number == number)].itertuples():
                if record.status != 'completed':
                    continue
                data = predictions[(predictions.batch_type == kind) & (predictions.batch_number == number) &
                                   (predictions.model == record.model)].sort_values('date')
                expected = val.sort_values('date')
                assert data.date.tolist() == expected.date.tolist()
                assert data.target_date.tolist() == expected[TARGET_DATE].tolist()
                assert np.allclose(data.actual, expected[TARGET])
                assert np.allclose(data.residual, data.actual - data.predicted)
                for row in expected.itertuples():
                    assert getattr(row, TARGET_DATE) == row.date + pd.Timedelta(days=1)
                    assert getattr(row, TARGET) == raw[row.semester].loc[getattr(row, TARGET_DATE), 'burnout']
                if record.model == 'persistence':
                    assert np.allclose(data.predicted, expected.burnout)
                for metric, value in evaluate_regression(data.actual, data.predicted).items():
                    assert np.isclose(value, getattr(record, 'validation_' + metric), atol=1e-10, rtol=1e-8)
                verified.append({'batch': key, 'model': record.model, 'rows': len(data),
                                 'next_day_raw_alignment': 'passed', 'metric_recalculation': 'passed',
                                 'identical_validation_rows': 'passed'})
            rows = metrics[(metrics.batch_type == kind) & (metrics.batch_number == number)].copy()
            persistence = rows.loc[rows.model.eq('persistence'), 'validation_mae'].iloc[0]
            rows['validation_mae_minus_persistence'] = rows.validation_mae - persistence
            rows['validation_minus_training_mae'] = rows.validation_mae - rows.train_mae
            paired.append(rows)
    overlaps = []
    for reserved, splits in dates.items():
        for other, other_splits in dates.items():
            if reserved == other:
                continue
            for used in ['train', 'validation']:
                shared = splits['test'] & other_splits[used]
                if shared:
                    overlaps.append({'reserved_test_batch': reserved, 'used_in_batch': other, 'used_split': used,
                                     'shared_as_of_dates': len(shared), 'start': min(shared).date(), 'end': max(shared).date()})
    audit = pd.DataFrame(audit)
    comparison = pd.concat(paired, ignore_index=True)
    predictions['absolute_error'] = predictions.residual.abs()
    largest = predictions.sort_values('absolute_error', ascending=False).groupby(
        ['batch_type', 'batch_number', 'model'], sort=True).head(3)
    for filename, frame in [('split_audit.csv', audit), ('evidence_checks.csv', pd.DataFrame(verified)),
                             ('paired_comparisons.csv', comparison), ('largest_validation_errors.csv', largest),
                             ('cross_batch_overlaps.csv', pd.DataFrame(overlaps))]:
        frame.to_csv(run_dir / filename, index=False)

    def markdown(text, attachments=None):
        cell = {'cell_type': 'markdown', 'id': uuid.uuid4().hex[:12], 'metadata': {}, 'source': text.splitlines(keepends=True)}
        if attachments:
            cell['attachments'] = attachments
        return cell

    relative = run_dir.relative_to(ROOT).as_posix()
    fitted = metrics[metrics.model.ne('persistence')]
    cells = [markdown(f'''# Next-calendar-day baseline — {config['started_at_utc'][:10]}

{marker}

Run: `{run_dir.name}`. This is a new forecast experiment, appended after the historical same-day findings; their cells and outputs remain unchanged. Recorded execution: {config['started_at_utc']} to {config.get('finished_at_utc')}.

**Actual setup:** the current Linear Regression/StandardScaler pipeline, Random Forest and XGBoost settings were fitted once on each of five Heap and four Stack batches. Random Forest/XGBoost seeds remain 42; no models, hyperparameters, features, targets or split rules were changed for this run. {int(fitted.status.eq('completed').sum())}/{len(fitted)} model fits completed. Persistence is evaluated separately on the identical validation examples.

The target is original, unfilled `burnout(t + 1 calendar day)` within each semester. Missing/imputed/inserted targets are excluded. Features are twelve 3/7-day wellness weighted averages plus today's last-known burnout, using causal semester-local filling. No artificial between-semester zeros or inserted wellness-history observations enter the new data. Schedule features remain withheld because historical as-of availability is unverified. Provenance and target metadata are excluded from X.

**Provenance limit:** these are recorded source targets, not verified real observations. Origin of the supplied ratings remains unknown. Explicit synthetic/reconstructed task-note evidence is documented in the data manifest, but those tasks are not inputs to this run. Five semesters yield 441 eligible unique examples; 96 missing targets and five semester-end targets were excluded.

Chronological 70/15/15 proportions are followed by horizon-aware purging: retained training targets precede validation as-of dates, and retained validation targets precede test as-of dates. Only training and validation are predicted/scored. No test X/y, predictions, target summaries, or plots are produced. Overlapping batches still lack one globally frozen final holdout.

Code revision: `{config['code_revision']}` with recorded working-tree state and exact file hashes in `run_config.json`. Current recorded-code differences during reporting: {code_changes or 'none'}. Parameters, seeds, feature names, package versions, input hashes, source provenance, split dates/counts and purge counts are saved locally. Metrics are on raw, unclipped predictions.

## Reproduction and artifacts

From the repository root; use a fresh destination to preserve evidence:

```powershell
.\\.venv\\Scripts\\python.exe -B "Models and Motivations/Burnout Score Prediction/Models/train.py" --task next-day --output-dir "Models and Motivations/Burnout Score Prediction/local_results/next_day_reproduction"
.\\.venv\\Scripts\\python.exe -B "Models and Motivations/Burnout Score Prediction/Models/report_next_day.py" --run-dir "Models and Motivations/Burnout Score Prediction/local_results/next_day_reproduction"
```

This execution's artifacts are in `{relative}/`: `metrics.csv`, `run_config.json`, `validation_predictions.csv`, split/overlap audits, paired comparisons, top-error records, evidence checks and nine figures. The report command reads saved results without training. No source CSVs or old experiment artifacts were replaced.
''')]
    cells.append({'cell_type': 'code', 'id': uuid.uuid4().hex[:12], 'metadata': {}, 'execution_count': None, 'outputs': [],
                  'source': ("# Read this recorded run only; no training or test scoring.\n"
                             "from pathlib import Path\nimport json\nimport pandas as pd\n"
                             "root = Path.cwd().resolve()\n"
                             "while not (root / 'Models and Motivations').is_dir() and root != root.parent:\n"
                             "    root = root.parent\n"
                             f"next_day_run = root / {relative!r}\n"
                             "next_day_metrics = pd.read_csv(next_day_run / 'metrics.csv')\n"
                             "next_day_config = json.loads((next_day_run / 'run_config.json').read_text(encoding='utf-8'))\n"
                             "display(next_day_metrics.sort_values(['batch_type', 'batch_number', 'model']))\n").splitlines(keepends=True)})
    cells.append(markdown('## Dates, sample counts and target audit\n\n' + table(audit) + '\n\n' +
                          table(pd.DataFrame([{'batch': b['batch'], 'eligible_rows': b['eligible_rows'],
                                                'purged_rows': b['purged_rows']} for b in config['batches']])) +
                          '\n\nTest cells in the target-summary columns are intentionally absent. Training/validation targets are recorded and never imputed/inserted.'))
    display_columns = ['model', 'status', 'train_samples', 'validation_samples', 'train_mae', 'train_rmse', 'train_r2',
                       'validation_mae', 'validation_rmse', 'validation_r2', 'validation_minus_training_mae',
                       'validation_mae_minus_persistence']
    for kind, number in comparison[['batch_type', 'batch_number']].drop_duplicates().itertuples(index=False, name=None):
        group = comparison[(comparison.batch_type == kind) & (comparison.batch_number == number)]
        summary = audit[(audit.batch == f'{kind}_{number}') & (audit.split == 'validation')].iloc[0]
        best = group[group.status.eq('completed')].sort_values('validation_mae').iloc[0]
        errors = largest[(largest.batch_type == kind) & (largest.batch_number == number)].sort_values(
            'absolute_error', ascending=False).groupby('model').head(1)
        cells.append(markdown(f'## {kind.title()} batch {number}\n\n'
                              f"Validation target variance: {summary.target_variance:.6f}; n={summary.samples}. "
                              f"Lowest numerical validation MAE: {NAMES[best.model]} ({best.validation_mae:.6f}). "
                              'This is a per-period description, not deployment model selection. Negative MAE-minus-persistence favors the fitted model.\n\n' +
                              table(group[display_columns]) + '\n\nLargest absolute validation error per estimator:\n\n' +
                              table(errors[['model', 'date', 'target_date', 'actual', 'predicted', 'residual']]) +
                              '\n\nPositive residual means underprediction. Each model/persistence row uses exactly the same dates and recorded targets.'))
        image = run_dir / f'{kind}_{number}_validation.png'
        plot_validation(predictions, image, kind, number)
        cells.append(markdown(f'![{kind} {number}: next-day validation predictions and residuals](attachment:{image.name})',
                              {image.name: {'image/png': base64.b64encode(image.read_bytes()).decode('ascii')}}))
    complete = comparison[comparison.model.ne('persistence') & comparison.status.eq('completed')]
    negative = complete[complete.validation_r2 < 0]
    worse = complete[complete.validation_mae_minus_persistence > 0]
    maximum = largest[largest.model.ne('persistence')].sort_values('absolute_error', ascending=False).iloc[0]
    cells.append(markdown(f'''## Evidence and limits

**Persistence:** {len(worse)} of {len(complete)} fitted-model/batch comparisons have higher validation MAE than persistence. These counts are descriptive, not independent trials: Heap 2 and Stack 1 repeat the same history and results. Persistence has the lowest MAE across all four candidates in Heap 4, Heap 5 and Stack 3. Linear Regression is close to persistence in Heap 3 and close to XGBoost in Stack 4; small differences on small validation samples do not establish a reliable advantage.

**Training versus validation:** XGBoost training MAE is below 0.002 on every batch, whereas its validation MAE ranges from {complete[complete.model.eq('xgboost')].validation_mae.min():.6f} to {complete[complete.model.eq('xgboost')].validation_mae.max():.6f}. Random Forest also shows substantial training/validation gaps. These patterns are consistent with high fitting capacity on a small dependent sample; no tuning/ablation was run to establish a cause. Some Linear Regression validation periods are easier than its training periods, so a negative gap alone does not prove unusual model quality.

**R²:** {len(negative)} fitted-model/batch validation values are negative, meaning squared error exceeds the validation-mean reference on those periods. This is not the same comparison as persistence. Read R² alongside MAE/RMSE and each period's target variance. No R² values are averaged into a headline score.

**Large errors:** the largest fitted-model absolute error is {maximum.absolute_error:.6f} points: {maximum.batch_type.title()} {maximum.batch_number}, {NAMES[maximum.model]}, as-of {maximum.date.date()}, target {maximum.target_date.date()}, actual {maximum.actual:.6f}, prediction {maximum.predicted:.6f}. Top-three errors per model/batch are saved in CSV. RMSE emphasizes these large misses; the residual plots show their dates and signs. Abrupt rating changes, small samples, older-history mismatch and correlated wellness features are possible explanations, not demonstrated causes.

**Comparability:** these future-target results must not be interpreted as a direct accuracy drop from the old contaminated same-day task. The target, valid rows, available features and validation periods differ. No artificial all-zero gap validation period is present in this new dataset. The source ratings still have unknown real/synthetic provenance.

**Split limitations:** within-batch horizon checks passed, but {len(overlaps)} date-only cross-batch reserved-test/use relationships are listed in `cross_batch_overlaps.csv`. Each batch's test split was never explicitly scored, while some of its dates may be train/validation dates in another overlapping batch. This run does not establish a globally untouched final holdout. No final test claim or deployment winner is justified.

**Recommended next experiment:** establish source-rating provenance and freeze a single global holdout with common walk-forward validation dates for selected Heap/Stack history comparisons. Keep persistence and a simple linear baseline; assess consistency of paired improvements before changing estimator capacity. Any narrow capacity tuning should follow that controlled evaluation. No follow-up experiment ran here.
'''))
    report_text = '\n\n'.join(''.join(c['source']) for c in cells if c['cell_type'] == 'markdown' and not c.get('attachments'))
    (run_dir / 'report.md').write_text(report_text + '\n', encoding='utf-8')
    (run_dir / 'report_metadata.json').write_text(json.dumps({
        'report_code_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'verified_validation_records': len(verified), 'model_fits': len(fitted),
        'completed_model_fits': int(fitted.status.eq('completed').sum()),
        'recorded_code_differences': code_changes, 'test_predictions_or_metrics': False}, indent=2), encoding='utf-8')
    if notebook:
        nb['cells'].extend(cells)
        notebook.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
        assert json.loads(notebook.read_text(encoding='utf-8'))['cells'][:len(original_cells)] == original_cells
    print(f'Verified {len(verified)} validation records; generated report and nine figures; appended {len(cells) if notebook else 0} notebook cells.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-dir', type=Path, required=True)
    parser.add_argument('--append-notebook', type=Path)
    args = parser.parse_args()
    build_report(args.run_dir, args.append_notebook)


if __name__ == '__main__':
    main()
