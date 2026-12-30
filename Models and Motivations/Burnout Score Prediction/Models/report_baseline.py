"""Render saved local validation evidence; this module never fits a model."""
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
from preprocessing import RAW_RATINGS_DIR
from data_processing.paths import resolve_recorded_path

ROOT = Path(__file__).resolve().parents[3]
MODEL_NAMES = {
    'linear_regression': 'Linear Regression',
    'random_forest': 'Random Forest',
    'xgboost': 'XGBoost',
    'processed_label_persistence': 'Processed-label persistence (diagnostic)',
}


def table(frame):
    def format_value(value):
        if pd.isna(value):
            return '—'
        if isinstance(value, (float, np.floating)):
            return f'{value:.6f}'
        return str(value).replace('|', '\\|').replace('\n', ' ')
    return '\n'.join([
        '| ' + ' | '.join(map(str, frame.columns)) + ' |',
        '| ' + ' | '.join(['---'] * len(frame.columns)) + ' |',
        *['| ' + ' | '.join(format_value(v) for v in row) + ' |'
          for row in frame.itertuples(index=False, name=None)],
    ])


def plot_batch(predictions, kind, number, destination):
    subset = predictions[(predictions.batch_type == kind) & (predictions.batch_number == number)]
    available = [name for name in MODEL_NAMES if name in set(subset.model)]
    fig, axes = plt.subplots(len(available), 3, figsize=(15, 2.8 * len(available)), squeeze=False)
    for row, name in enumerate(available):
        data = subset[subset.model == name].sort_values('date')
        a, b, c = axes[row]
        a.plot(data.date, data.actual, color='#222222', label='Processed actual', linewidth=1.4)
        a.plot(data.date, data.predicted, color='#2563eb', label='Predicted', linewidth=1.1)
        plot_name = 'Persistence diagnostic' if name == 'processed_label_persistence' else MODEL_NAMES[name]
        a.set_ylabel(plot_name + '\nBurnout points', fontsize=9)
        a.legend(fontsize=7, loc='best')
        b.scatter(data.actual, data.predicted, s=15, alpha=.65, color='#2563eb')
        low = min(data.actual.min(), data.predicted.min())
        high = max(data.actual.max(), data.predicted.max())
        pad = max(.25, (high - low) * .05)
        b.plot([low-pad, high+pad], [low-pad, high+pad], '--', color='#666666')
        b.set(xlim=(low-pad, high+pad), ylim=(low-pad, high+pad),
              xlabel='Processed actual', ylabel='Predicted')
        c.scatter(data.date, data.residual, s=15, alpha=.7, color='#b45309')
        c.axhline(0, color='#666666', linewidth=.8)
        c.set_ylabel('Residual (actual − predicted)')
        for ax in [a, c]:
            ax.tick_params(axis='x', rotation=25, labelsize=7)
        for ax in [a, b, c]:
            ax.grid(alpha=.2)
    axes[0, 0].set_title('Validation time series')
    axes[0, 1].set_title('Actual versus predicted (dashed = identity)')
    axes[0, 2].set_title('Validation residuals: positive = underprediction')
    fig.suptitle(f'{kind.title()} {number}: same-day diagnostic; target contamination and processed labels', fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, .97))
    fig.savefig(destination, dpi=130)
    plt.close(fig)


def verify_recorded_files(config):
    """Verify input bytes after relocation; report source drift without refitting."""
    code_changes = []
    for item in config['code_and_input_files']:
        path = resolve_recorded_path(item['path'])
        expected = item['sha256']
        if path.name == 'train.py' and config.get('post_run_export_code_sha256'):
            expected = config['post_run_export_code_sha256']
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected:
            if path.suffix == '.py':
                code_changes.append(item['path'])
            else:
                raise ValueError(f'Recorded input bytes changed: {path}')
    return code_changes


def build_report(output_dir, notebook=None):
    output_dir = Path(output_dir).resolve()
    metrics = pd.read_csv(output_dir / 'metrics.csv')
    predictions = pd.read_csv(output_dir / 'validation_predictions.csv', parse_dates=['date'])
    audit = pd.read_csv(output_dir / 'split_audit.csv')
    def reject_nonfinite(token):
        raise ValueError(f'Nonstandard JSON number: {token}')
    config = json.loads((output_dir / 'run_config.json').read_text(encoding='utf-8'),
                        parse_constant=reject_nonfinite)
    assert len(config['batches']) == 9
    assert not any(column.startswith('test_') for column in metrics.columns)
    code_changes = verify_recorded_files(config)
    if code_changes:
        print('Reporting stored predictions; current source differs from the recorded run:',
              ', '.join(code_changes))
    raw_dates = set()
    for source in RAW_RATINGS_DIR.glob('*ratings.csv'):
        raw_dates.update(pd.read_csv(source, usecols=['date'], parse_dates=['date']).date)
    predictions['outside_source_rating_dates'] = ~predictions.date.isin(raw_dates)
    predictions['absolute_error'] = predictions.residual.abs()
    verification = []
    for (kind, number), group in predictions.groupby(['batch_type', 'batch_number']):
        row_sets = []
        for name, data in group.groupby('model'):
            assert not data.date.duplicated().any()
            assert np.allclose(data.residual, data.actual - data.predicted)
            row_sets.append(tuple(data.sort_values('date').date))
            record = metrics[(metrics.batch_type == kind) & (metrics.batch_number == number) & (metrics.model == name)].iloc[0]
            assert len(data) == record.validation_samples
            for metric, value in evaluate_regression(data.actual, data.predicted).items():
                assert np.isclose(value, record['validation_' + metric], rtol=1e-8, atol=1e-10)
            verification.append({'batch': f'{kind}_{number}', 'model': name,
                                 'validation_rows': len(data), 'metric_recalculation': 'passed'})
        assert len(set(row_sets)) == 1, 'Models and diagnostic must use identical validation dates'
        # Same-row labels also agree exactly across all model/diagnostic records.
        assert group.groupby('date').actual.nunique().max() == 1
    pd.DataFrame(verification).to_csv(output_dir / 'evidence_checks.csv', index=False)
    biggest = predictions.sort_values('absolute_error', ascending=False).groupby(
        ['batch_type', 'batch_number', 'model'], sort=True).head(3)
    biggest.to_csv(output_dir / 'largest_validation_errors.csv', index=False)

    def markdown(content, attachments=None):
        cell = {'cell_type': 'markdown', 'id': uuid.uuid4().hex[:12], 'metadata': {},
                'source': content.splitlines(keepends=True)}
        if attachments:
            cell['attachments'] = attachments
        return cell

    entry = 'local-baseline-20261226'
    cells = [markdown(f'''# Local baseline after tracking removal — 2026-12-26

<!-- {entry} -->

This is a new experiment entry, appended after the original pre-correction findings. Earlier cells and outputs are retained unchanged; their tracking commands describe the historical environment and are superseded by the local commands here. The archived notebook's original path references still describe its original location.

**Actual experiment:** one fit of each current model on each of five Heap and four Stack batches (27 planned fits), with current saved CSV bytes. No batch regeneration, target shift, feature removal, imputation, clipping, tuning, final model selection or test scoring. Target = same-row `burnout`, horizon = 0, purge = 0, chronological 70/15/15 splits. The current empty-workload correction predates this run; six failures in the original run remain historical findings, not current results.

**Interpretation warning:** burnout weighted averages contain the same-day label. Scores below measure behavior on contaminated processed data and cannot establish next-day forecasting skill. Nonmissing raw ratings do not establish observed origin. Labels are forward-filled upstream; gap rows are explicitly synthetic zeros. Whole-semester course counts and reconstructed task schedules have unverified historical availability.

Recorded runtime: {config['started_at_utc']} through {config.get('finished_at_utc', 'not completed')}. The heading uses the requested session date; JSON preserves the machine's actual UTC clock independently. Code revision: `{config['code_revision']}` with uncommitted changes; exact code/input SHA256 values and working-tree status are saved in `run_config.json`. Reporting checks recorded input bytes at their current locations. Current source differences: {code_changes or 'none'}. Stored predictions are not recomputed when source files change.

Packages: {json.dumps(config['packages'])}. Stochastic estimator seeds are 42; linear regression has no random seed. Scaling is fitted on training data only in its existing pipeline. Tree defaults are unchanged; full effective parameters, not just explicitly provided arguments, are saved in JSON.
''')]
    output_relative = output_dir.relative_to(ROOT).as_posix()
    cells.append(markdown('''## Reproduction and saved evidence

Run from the repository root in PowerShell. Choose a fresh output directory; the trainer refuses to overwrite evidence. The report command loads saved predictions and never trains.

```powershell
.\\.venv\\Scripts\\python.exe -m pip install -r "Models and Motivations/Burnout Score Prediction/Models/requirements.txt"
.\\.venv\\Scripts\\python.exe -B "Models and Motivations/Burnout Score Prediction/Models/train.py" --output-dir "Models and Motivations/Burnout Score Prediction/local_results/baseline_reproduction"
.\\.venv\\Scripts\\python.exe -B "Models and Motivations/Burnout Score Prediction/Models/report_baseline.py" --output-dir "Models and Motivations/Burnout Score Prediction/local_results/baseline_reproduction"
```

The trainer reuses `get_models`, `clone`, `split_batch_by_date`, `get_xy`, and `evaluate_regression`. It converts only training/validation X/y; test data is limited to date/count metadata and input hashes. Metrics use raw predictions and sklearn's finite R² convention.

Artifacts for this execution: `''' + output_relative + '''/`:

- `metrics.csv`: training/validation MAE, RMSE and R² per model/batch, plus explicitly labeled diagnostic persistence.
- `run_config.json`: target, horizon, parameters, seeds, feature order/dtypes, dates/counts, revision, versions, source inventory, warnings and limitations.
- `validation_predictions.csv`: every validation date, processed actual, prediction and signed residual; no test predictions.
- `split_audit.csv` and `cross_batch_overlaps.csv`: input validity, label/gap summaries for training/validation, and date-only cross-batch overlaps.
- `largest_validation_errors.csv`, `evidence_checks.csv`, `*_validation.png`, and `report.md`: reporting evidence derived from saved predictions.

Minimal execution changes: removed remote tracking import/initialization/logging/options/dependency; added local artifacts and failure/warning capture; used existing split/get_xy modules without preparing test arrays; added the prior-day diagnostic; installed matplotlib (initially missing) for plots. No methodological problem was repaired. The sandbox initially reported `Unable to create process using ... PythonSoftwareFoundation.Python.3.11 ...`; the same existing interpreter worked outside it. The initial dependency probe then reported `ModuleNotFoundError: No module named 'matplotlib'`; installing matplotlib resolved plotting support.
'''))
    cells.append({'cell_type': 'code', 'id': uuid.uuid4().hex[:12], 'metadata': {}, 'execution_count': None, 'outputs': [],
                  'source': ("# Read saved evidence only; this cell never fits models.\n"
                             "from pathlib import Path\nimport json\nimport pandas as pd\n"
                             "root = Path.cwd().resolve()\n"
                             "while not (root / 'Models and Motivations').is_dir() and root != root.parent:\n"
                             "    root = root.parent\n"
                             f"run_dir = root / {output_relative!r}\n"
                             "local_metrics = pd.read_csv(run_dir / 'metrics.csv')\n"
                             "local_config = json.loads((run_dir / 'run_config.json').read_text(encoding='utf-8'))\n"
                             "display(local_metrics.sort_values(['batch_type', 'batch_number', 'model']))\n"
                             ).splitlines(keepends=True)})
    cells.append(markdown('Recorded execution/export changes:\n\n' +
                          '\n'.join('- ' + change for change in config['execution_changes'])))

    split_rows = []
    for batch in config['batches']:
        row = {'Batch': batch['batch']}
        for name, data in batch['splits'].items():
            row[name + ' n'] = data['samples']
            row[name + ' dates'] = data['start'][:10] + ' .. ' + data['end'][:10]
        split_rows.append(row)
    cells.append(markdown('## Split boundaries and input audit\n\n' + table(pd.DataFrame(split_rows)) +
                          '\n\n' + table(audit) + '\n\nOrdered input features (same for all current batches):\n\n`' +
                          '`, `'.join(config['batches'][0]['feature_names']) + '`\n\n' +
                          'Moving averages end at the current date, use calendar-distance weights, and accept partial history. '
                          'Workload windows include today through today + 3/7 days, exclude cancelled items, and separate exams for counts. '
                          'No upcoming exam is encoded as −1; zero means an exam today. Empty workload priority averages/max/load now equal zero. '
                          'Unknown priorities in nonempty windows remain distinct. `break_day` is skipped upstream. '
                          'Date, selected target, recognized future targets and target-date metadata are excluded from X. '
                          'The current batches contain no future-target columns. Split boundaries have no horizon purge; none was added.'))
    inventory_rows = [{'File': row['file'], 'Rows': row['rows'],
                       'Missing burnout': row['missing_by_column'].get('burnout', 0),
                       'Missing cells': sum(row['missing_by_column'].values())}
                      for row in config['source_inventory']['ratings']]
    cells.append(markdown('## Data provenance: established facts and unknowns\n\n' + table(pd.DataFrame(inventory_rows)) +
                          '\n\n' + table(pd.DataFrame(config['source_inventory']['task_note_evidence'])) + '\n\n' +
                          'Task descriptions/notes explicitly identify synthetic tasks and reconstructed/estimated dates; counts can overlap. '
                          'The generator inserts fixed defaults with burnout = 0 between semesters. Dates absent from source rating files '
                          'are reported as gap rows in the audit, consistent with that generator; date membership alone is not proof of an observed rating. '
                          'Cleaning forward-fills missing values including burnout and applies selected first-row defaults. '
                          'There are no per-rating observed/imputed/synthetic flags or collection provenance establishing the origin of nonmissing ratings. '
                          'Do not call all supplied ratings observed, or infer that all are synthetic. The current processed labels include artificial data.'))

    comparison_rows = []
    for kind, number in metrics[['batch_type', 'batch_number']].drop_duplicates().itertuples(index=False, name=None):
        batch = f'{kind}_{number}'
        rows = metrics[(metrics.batch_type == kind) & (metrics.batch_number == number)].copy()
        diagnostic = rows[rows.model == 'processed_label_persistence'].iloc[0]
        rows['val MAE minus persistence'] = rows.validation_mae - diagnostic.validation_mae
        rows['MAE gap val minus train'] = rows.validation_mae - rows.train_mae
        comparison_rows.append(rows)
        summary = audit[(audit.batch == batch) & (audit.split == 'validation')].iloc[0]
        columns = ['model', 'status', 'train_samples', 'validation_samples', 'train_mae', 'train_rmse', 'train_r2',
                   'validation_mae', 'validation_rmse', 'validation_r2', 'MAE gap val minus train', 'val MAE minus persistence']
        largest = biggest[(biggest.batch_type == kind) & (biggest.batch_number == number)].sort_values(
            'absolute_error', ascending=False).groupby('model').head(1)
        top_columns = ['model', 'date', 'actual', 'predicted', 'residual', 'outside_source_rating_dates']
        fitted = rows[(rows.model != 'processed_label_persistence') & (rows.status == 'completed')]
        if summary.target_variance == 0:
            interpretation = ('Validation truth is constant. Near-zero errors reflect this artificial constant period, '
                              'not real forecasting. R² is undefined mathematically for constant truth; sklearn substitutes 1 '
                              'for exact predictions and 0 for imperfect predictions, even for tiny errors.')
        elif len(fitted):
            best = fitted.sort_values('validation_mae').iloc[0]
            interpretation = (f"Lowest numerical validation MAE in this batch: {MODEL_NAMES[best.model]} "
                              f"({best.validation_mae:.6f}); this is descriptive, not a deployment selection. "
                              f"Processed-label persistence MAE is {diagnostic.validation_mae:.6f}. "
                              'See paired differences: negative favors the fitted model. Different batches cannot be ranked as independent trials.')
        else:
            interpretation = 'No fitted model completed; inspect the recorded failure tracebacks.'
        text = (f'## {kind.title()} batch {number}: actual results\n\n'
                f"Validation: {summary.start} .. {summary.end}; {summary.samples} rows, "
                f"{summary.rows_outside_source_rating_dates} outside source-rating dates, "
                f"target variance {summary.target_variance:.6f}. All rows below are affected by same-day target contamination and uncertain/processed provenance.\n\n" +
                table(rows[columns]) + '\n\n' + interpretation + '\n\n'
                'Largest absolute validation error per estimator (all top-three records retained in CSV):\n\n' +
                table(largest[top_columns]) + '\n\n'
                'Positive residual means underprediction. The model-specific plots use all validation dates; no test data appears.\n')
        cells.append(markdown(text))
        image_path = output_dir / f'{batch}_validation.png'
        plot_batch(predictions, kind, number, image_path)
        cells.append(markdown(f'![{batch}: validation predictions and residuals](attachment:{image_path.name})',
                              {image_path.name: {'image/png': base64.b64encode(image_path.read_bytes()).decode('ascii')}}))

    comparison = pd.concat(comparison_rows, ignore_index=True)
    comparison.to_csv(output_dir / 'paired_comparisons.csv', index=False)
    fitted = comparison[comparison.model != 'processed_label_persistence']
    complete = fitted[fitted.status == 'completed']
    failures = fitted[fitted.status != 'completed']
    gap_summary = complete.groupby('model').agg(train_mae_min=('train_mae', 'min'),
                                               train_mae_max=('train_mae', 'max'),
                                               validation_mae_min=('validation_mae', 'min'),
                                               validation_mae_max=('validation_mae', 'max'))
    overlap = pd.DataFrame(config['cross_batch_test_date_overlaps'])
    nonconstant_batches = set(audit[(audit.split == 'validation') & (audit.target_variance > 0)].batch)
    losing = complete[(complete['val MAE minus persistence'] > 0) &
                      complete.apply(lambda r: f'{r.batch_type}_{r.batch_number}' in nonconstant_batches, axis=1)]
    large = biggest[biggest.model != 'processed_label_persistence'].sort_values('absolute_error', ascending=False).iloc[0]
    cells.append(markdown('## Numerical observations from this run\n\n' +
                          'Linear Regression has the lowest validation MAE among the three fitted models in Heap 1, Heap 2, '
                          'Heap 4, Stack 1, Stack 3 and Stack 4; Random Forest has the lowest in Heap 3 and Stack 2. '
                          'Heap 5 is constant synthetic truth and is excluded from this interpretation. Heap 2/Stack 1 duplicate history, '
                          'so these are descriptions of individual periods, not a count of independent wins.\n\n' +
                          'On nonconstant validation periods, the following fitted model/batch pairs have higher MAE than the '
                          'processed-label persistence diagnostic:\n\n' +
                          table(losing[['batch_type', 'batch_number', 'model', 'validation_mae', 'val MAE minus persistence']]) +
                          '\n\n' +
                          f"The largest fitted-model absolute error is {large.absolute_error:.6f} burnout points: "
                          f"{large.batch_type.title()} {large.batch_number}, {MODEL_NAMES[large.model]}, "
                          f"{large.date.date()}, actual {large.actual:.6f}, predicted {large.predicted:.6f}. "
                          'The same event is repeated in Heap 2 and Stack 1 and must not be counted twice as independent evidence. '
                          'All three models overpredict the first validation day there (2024-02-13); XGBoost also underpredicts '
                          'several early September 2024 dates in Heap 3. These are observed error locations, not established causes.\n\n' +
                          'Linear Regression has lower validation MAE than training MAE in Heap 3, Heap 4 and Heap 5. '
                          'That is compatible with an easier validation mix; Heap 3 includes 34/70 gap rows, Heap 4 includes 17/89, '
                          'and Heap 5 is 144/144 synthetic gap rows. Stack 4 includes 33/71 gap rows. '
                          'XGBoost training MAE is below 0.002 on every batch while nonconstant validation MAE remains substantially larger. '
                          'The Heap 4 plots visibly show the artificial flat zero period and the prior-day diagnostic lag at its boundaries. '
                          'These facts motivate provenance/alignment checks before attributing errors to estimator capacity.'))
    cells.append(markdown(f'''## Interpretation, uncertainty, and next experiment

**Execution:** {len(complete)} of {len(fitted)} model/batch fits completed; {len(failures)} failed. Every completed validation metric was recalculated from saved predictions, and validation date/label equality across models and diagnostic persistence was verified. No model was tuned, selected for deployment, or evaluated on test arrays. All results are per batch; there is no mean R² or pooled headline score.

**Training/validation gaps:**

{table(gap_summary.reset_index())}

The per-batch tables above show validation-minus-training MAE. Near-zero XGBoost training error alongside nonconstant-period validation error is consistent with high fitting capacity, but leakage and artificial labels confound an overfitting diagnosis. Larger validation errors also occur for other models; no ablation establishes their cause. Compare estimators only on the same dates, not through raw differences between different batch periods. Heap 2 and Stack 1 contain the same history and reproduce the same evidence.

**Large errors:** the top-error tables and `largest_validation_errors.csv` identify actual dates and signed errors. RMSE gives larger misses more weight than MAE; an RMSE/MAE gap signals uneven error sizes, not their cause. Plot residuals for timing, direction and scale; isolated errors or apparent bursts do not establish causal workload effects. Gap-boundary discontinuities, noisy ratings and stale history are hypotheses for a later controlled experiment.

**R²:** compare with target variance and MAE/RMSE. Negative R² means worse squared error than the validation-mean reference, not necessarily worse than persistence. Constant-target R² has sklearn's special finite convention. In particular, Heap 5's synthetic all-zero validation period cannot support forecasting claims even with perfect-looking scores.

**Persistence:** this implementation does not predict next-day burnout, so an observed next-day tomorrow-equals-today evaluation is not claimed. The additional diagnostic uses the preceding calendar day's processed burnout to estimate the current processed label, on exactly the same validation rows. For the first validation day the prior label comes from training; later validation labels enter history only after that preceding day is known (rolling one-step, not fixed-origin multi-day prediction). No test label is used. Training persistence metrics are deliberately absent, not zero. Forward-filled and synthetic labels are included; the same-day fitted models also see current-target information, so beating this diagnostic is not proof of genuine forecasting improvement. Paired MAE differences for each model/batch are saved in `paired_comparisons.csv`.

**Overlap and final holdout:** {len(overlap)} cross-batch reserved-test/use relationships are recorded in `cross_batch_overlaps.csv`. A batch's test dates can occur in another batch's train or validation split. This is an existing methodological limitation, not silently fixed here; it prevents describing every per-batch test interval as globally untouched. The latest common unscored tail is {config['latest_common_unscored_tail']}. Only dates/counts were examined for test splits, with no test predictions, metrics, plots or target summaries. A globally consistent holdout must be specified before final evaluation.

**What the evidence supports:** the current three-model pipeline can be exercised locally on the supplied processed batches, with reproducible per-batch metrics and validation errors. It does not demonstrate real observed next-day skill, cross-student generalization, clinical validity, causation, or an overall winning model.

**Prioritized next changes (proposals only):**

1. Establish source-rating provenance and preserve observed/imputed/synthetic flags. Separate real observations from generated gap labels before defining future targets.
2. Run the next controlled experiment on actual next-calendar-day observed burnout, constructed upstream before filling inputs. Keep today's burnout as a valid historical input at the agreed end-of-day timestamp; exclude future labels/metadata and verify as-of schedule availability.
3. Freeze one global final holdout and common chronological validation dates across Heap/Stack. Purge split boundaries by the target horizon. Keep the same three default estimators and compare tomorrow-equals-today persistence on exactly the eligible observed validation rows. This is the recommended next experiment; do not tune yet.
4. Only after alignment/provenance/splits are trustworthy, inspect date-level residuals, perform targeted feature/leakage ablations, then investigate capacity limits or narrow tuning. No such follow-up ran in this pass.
'''))
    report = '\n\n'.join(''.join(c['source']) for c in cells if c['cell_type'] == 'markdown' and not c.get('attachments'))
    (output_dir / 'report.md').write_text(report + '\n', encoding='utf-8')
    if notebook:
        notebook = Path(notebook)
        nb = json.loads(notebook.read_text(encoding='utf-8'))
        if any(f'<!-- {entry} -->' in ''.join(c.get('source', [])) for c in nb['cells']):
            raise ValueError('This experiment entry is already present; refusing to append twice')
        original_cells = nb['cells'][:]
        nb['cells'].extend(cells)
        notebook.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
        check = json.loads(notebook.read_text(encoding='utf-8'))
        assert check['cells'][:len(original_cells)] == original_cells, 'Historical cells changed'
    print(f'Built report and nine validation figures from saved predictions: {output_dir}')
    print(f'Model fits: {len(complete)} completed, {len(failures)} failed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--append-notebook', type=Path)
    args = parser.parse_args()
    build_report(args.output_dir, args.append_notebook)


if __name__ == '__main__':
    main()
