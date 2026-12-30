"""Append visual comparisons of saved next-day results; never train models."""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import uuid

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

from evaluate import evaluate_regression

ROOT = Path(__file__).resolve().parents[3]
MODELS = ['linear_regression', 'random_forest', 'xgboost', 'persistence']
NAMES = {'linear_regression': 'Linear Regression', 'random_forest': 'Random Forest',
         'xgboost': 'XGBoost', 'persistence': 'Persistence'}
COLORS = {'linear_regression': '#0072B2', 'random_forest': '#E69F00',
          'xgboost': '#009E73', 'persistence': '#666666'}
DUPLICATES = [('heap', 2), ('stack', 1)]
FOOTNOTE = ('† Heap 2 and Stack 1 are the same evaluation (n=23), not independent evidence.\n'
            'Other histories also overlap; all comparisons are within batch. No pooled headline score.')


def percentage_improvement(model_mae, persistence_mae):
    """Positive means lower MAE; a zero reference yields undefined, including 0/0."""
    error, reference = np.broadcast_arrays(np.asarray(model_mae, dtype=float),
                                           np.asarray(persistence_mae, dtype=float))
    return 100 * np.divide(reference-error, reference,
                           out=np.full(error.shape, np.nan), where=reference != 0)


def verify_saved_results(run_dir):
    metrics = pd.read_csv(run_dir / 'metrics.csv')
    predictions = pd.read_csv(run_dir / 'validation_predictions.csv', parse_dates=['date', 'target_date'])
    config = json.loads((run_dir / 'run_config.json').read_text(encoding='utf-8'))
    if config['target'] != 'target_burnout_tomorrow':
        raise ValueError('Expected saved next-calendar-day results')
    if not metrics.status.eq('completed').all():
        raise ValueError('Handle unavailable models explicitly before comparing this run')
    if metrics.duplicated(['batch_type', 'batch_number', 'model']).any():
        raise ValueError('Duplicate metric rows')
    keys = sorted(set(zip(metrics.batch_type, metrics.batch_number)), key=lambda key: (key[0] != 'heap', key[1]))
    checks = []
    for kind, number in keys:
        rows = metrics[(metrics.batch_type == kind) & (metrics.batch_number == number)]
        if set(rows.model) != set(MODELS):
            raise ValueError(f'{kind} {number}: expected three models and persistence')
        reference = predictions[(predictions.batch_type == kind) & (predictions.batch_number == number) &
                                predictions.model.eq('persistence')].sort_values('date')
        expected = reference[['date', 'target_date', 'actual']].reset_index(drop=True)
        for row in rows.itertuples():
            data = predictions[(predictions.batch_type == kind) & (predictions.batch_number == number) &
                               predictions.model.eq(row.model)].sort_values('date')
            pd.testing.assert_frame_equal(expected, data[['date', 'target_date', 'actual']].reset_index(drop=True))
            assert not data.date.duplicated().any()
            assert len(data) == row.validation_samples
            assert data.target_date.eq(data.date + pd.Timedelta(days=1)).all()
            for metric, value in evaluate_regression(data.actual, data.predicted).items():
                assert np.isclose(value, getattr(row, 'validation_' + metric), rtol=1e-8, atol=1e-10)
            checks.append({'batch': f'{kind}_{number}', 'model': row.model, 'validation_n': len(data),
                           'identical_examples': True, 'validation_metrics_reproduced': True})
    # Establish the duplicate label from the actual saved evaluations, not just batch names.
    for model in MODELS:
        selections = []
        for kind, number in DUPLICATES:
            data = predictions[(predictions.batch_type == kind) & (predictions.batch_number == number) &
                               predictions.model.eq(model)].sort_values('date')
            selections.append(data.drop(columns=['batch_type', 'batch_number', 'model']).reset_index(drop=True))
        pd.testing.assert_frame_equal(*selections)
        rows = [metrics[(metrics.batch_type == kind) & (metrics.batch_number == number) & metrics.model.eq(model)].iloc[0]
                for kind, number in DUPLICATES]
        columns = ['train_samples', 'validation_samples', 'train_mae', 'train_rmse', 'train_r2',
                   'validation_mae', 'validation_rmse', 'validation_r2']
        assert np.allclose(rows[0][columns].astype(float), rows[1][columns].astype(float), equal_nan=True)
    return metrics, config, keys, checks


def labels_for(metrics, keys):
    labels = []
    for kind, number in keys:
        count = int(metrics[(metrics.batch_type == kind) & (metrics.batch_number == number)].validation_samples.iloc[0])
        dagger = ' †' if (kind, number) in DUPLICATES else ''
        labels.append(f'{kind.title()} {number}{dagger}\nn={count}')
    return labels


def series_for(metrics, keys, model, field):
    lookup = metrics[metrics.model.eq(model)].set_index(['batch_type', 'batch_number'])[field]
    return np.asarray([lookup.loc[key] for key in keys], dtype=float)


def style_batch_axis(ax, keys, labels):
    ax.set_xticks(np.arange(len(keys)), labels, fontsize=9)
    for i, key in enumerate(keys):
        if key in DUPLICATES:
            ax.axvspan(i-.47, i+.47, color='#ded8ef', alpha=.4, zorder=0)
    ax.axvline(4.5, color='#aaaaaa', linewidth=.7)
    ax.grid(axis='y', alpha=.2)
    ax.set_axisbelow(True)


def grouped_metric(metrics, keys, field, destination):
    fig, ax = plt.subplots(figsize=(14, 6.6))
    x, width = np.arange(len(keys)), .19
    for i, model in enumerate(MODELS):
        values = series_for(metrics, keys, model, 'validation_' + field)
        ax.bar(x + (i-1.5)*width, values, width, color=COLORS[model], label=NAMES[model], zorder=3)
    style_batch_axis(ax, keys, labels_for(metrics, keys))
    ax.set_ylabel(f'Validation {field.upper()} (burnout points; lower is better)')
    ax.set_title(f'Next-calendar-day validation {field.upper()} by batch', pad=43)
    ax.legend(ncol=4, loc='upper center', bbox_to_anchor=(.5, 1.11), frameon=False)
    ax.set_ylim(bottom=0)
    fig.text(.08, .025, FOOTNOTE, fontsize=9)
    fig.tight_layout(rect=(0, .10, 1, .96))
    fig.savefig(destination, dpi=150)
    plt.close(fig)


def paired_mae(metrics, keys, destination):
    fig, axes = plt.subplots(2, 2, figsize=(15, 9.3), sharey=True)
    x, labels = np.arange(len(keys)), labels_for(metrics, keys)
    maximum = float(metrics[['train_mae', 'validation_mae']].max().max())
    for ax, model in zip(axes.flat, MODELS):
        val = series_for(metrics, keys, model, 'validation_mae')
        if model != 'persistence':
            train = series_for(metrics, keys, model, 'train_mae')
            ax.vlines(x, train, val, color=COLORS[model], linewidth=1.8, alpha=.65)
            ax.scatter(x, train, facecolors='white', edgecolors=COLORS[model], s=48, linewidths=1.5, zorder=4)
        else:
            ax.text(.02, .95, 'Training MAE is not defined for persistence.', transform=ax.transAxes, fontsize=9, va='top')
        ax.scatter(x, val, marker='D', color=COLORS[model], s=34, zorder=5)
        style_batch_axis(ax, keys, labels)
        ax.set_title(NAMES[model], color=COLORS[model], fontweight='bold')
        ax.set_ylim(-.035, maximum*1.13)
        ax.set_ylabel('MAE (burnout points)')
    fig.legend(handles=[Line2D([], [], marker='o', markerfacecolor='white', color='#333333', linestyle='None', label='Training MAE'),
                        Line2D([], [], marker='D', color='#333333', linestyle='None', label='Validation MAE')],
               loc='upper center', bbox_to_anchor=(.5, .955), ncol=2, frameon=False)
    fig.suptitle('Paired training and validation MAE — one pair per model and batch', y=.99)
    fig.text(.06, .025, FOOTNOTE, fontsize=9)
    fig.tight_layout(rect=(0, .09, 1, .92))
    fig.savefig(destination, dpi=150)
    plt.close(fig)


def improvement_chart(metrics, keys, destination):
    fig, ax = plt.subplots(figsize=(14, 7))
    x, width = np.arange(len(keys)), .24
    reference = series_for(metrics, keys, 'persistence', 'validation_mae')
    all_values = []
    previous = None
    for i, model in enumerate(MODELS[:-1]):
        improvement = percentage_improvement(series_for(metrics, keys, model, 'validation_mae'), reference)
        all_values.extend(improvement[np.isfinite(improvement)])
        positions = x + (i-1)*width
        bars = ax.bar(positions, improvement, width, color=COLORS[model], label=NAMES[model], zorder=3)
        annotations = ax.bar_label(bars, labels=[f'{value:+.1f}%' if np.isfinite(value) else '' for value in improvement], padding=3, fontsize=7)
        if previous is not None:
            for value, neighbor, annotation in zip(improvement, previous, annotations):
                if np.isfinite(value) and np.isfinite(neighbor) and value*neighbor > 0 and abs(value-neighbor) < 4:
                    annotation.set_position((0, 16 if value > 0 else -16))
        previous = improvement
        for position, value in zip(positions, improvement):
            if not np.isfinite(value):
                ax.scatter(position, 0, marker='x', s=50, color=COLORS[model], zorder=5)
    for i in np.flatnonzero(reference == 0):
        ax.annotate('Undefined\npersistence MAE = 0', (i, 0), xytext=(0, 15),
                    textcoords='offset points', ha='center', fontsize=8)
    style_batch_axis(ax, keys, labels_for(metrics, keys))
    low, high = min([0, *all_values]), max([0, *all_values])
    span = max(20, high-low)
    ax.set_ylim(low-.15*span, high+.23*span)
    ax.axhline(0, color='#222222', linewidth=1.2)
    ax.set_ylabel('MAE improvement over persistence (%)\nPositive = lower MAE; negative = higher MAE')
    ax.set_title('Within-batch percentage MAE improvement over persistence', pad=43)
    ax.legend(ncol=3, loc='upper center', bbox_to_anchor=(.5, 1.10), frameon=False)
    fig.text(.08, .025, FOOTNOTE + '\n× = undefined when persistence MAE is zero; no such case occurs in this saved run.', fontsize=9)
    fig.tight_layout(rect=(0, .13, 1, .96))
    fig.savefig(destination, dpi=150)
    plt.close(fig)


def markdown_table(frame):
    return '\n'.join(['| ' + ' | '.join(frame.columns) + ' |', '| ' + ' | '.join(['---']*len(frame.columns)) + ' |',
                      *['| ' + ' | '.join(str(value) for value in row) + ' |' for row in frame.itertuples(index=False, name=None)]])


def build_comparisons(run_dir, output_dir, notebook=None):
    run_dir, output_dir = Path(run_dir).resolve(), Path(output_dir).resolve()
    if output_dir.exists():
        raise FileExistsError('Choose a fresh comparison directory; saved outputs are not overwritten')
    marker = f'<!-- visual-model-comparisons:{run_dir.name} -->'
    nb = None
    if notebook:
        notebook = Path(notebook)
        nb = json.loads(notebook.read_text(encoding='utf-8'))
        if any(marker in ''.join(cell.get('source', [])) for cell in nb['cells']):
            raise ValueError('Comparison entry is already present')
    metrics, config, keys, checks = verify_saved_results(run_dir)
    # Exercise the undefined branch without creating any fictional result rows.
    assert np.allclose(percentage_improvement([.5, 2], [1, 1]), [50, -100])
    assert np.isnan(percentage_improvement([0, 1], [0, 0])).all()
    compact = []
    for kind, number in keys:
        rows = metrics[(metrics.batch_type == kind) & (metrics.batch_number == number)].set_index('model')
        label = f'{kind.title()} {number}' + (' †' if (kind, number) in DUPLICATES else '')
        row = {'Batch': label, 'Validation n': str(int(rows.validation_samples.iloc[0]))}
        for model in MODELS:
            row[NAMES[model] + ': MAE / RMSE / R²'] = ' / '.join(f'{rows.loc[model, "validation_" + metric]:.3f}' for metric in ['mae', 'rmse', 'r2'])
        compact.append(row)
    compact = pd.DataFrame(compact)
    reference = metrics[metrics.model.eq('persistence')][['batch_type', 'batch_number', 'validation_mae']].rename(
        columns={'validation_mae': 'persistence_mae'})
    compared = metrics.merge(reference, on=['batch_type', 'batch_number'], validate='many_to_one')
    compared['mae_improvement_percent'] = percentage_improvement(compared.validation_mae, compared.persistence_mae)
    compared['improvement_defined'] = compared.persistence_mae.ne(0)
    output_dir.mkdir(parents=True)
    compact.to_csv(output_dir / 'compact_validation_metrics.csv', index=False)
    compared.to_csv(output_dir / 'comparison_metrics.csv', index=False)
    pd.DataFrame(checks).to_csv(output_dir / 'verification.csv', index=False)
    grouped_metric(metrics, keys, 'mae', output_dir / '01_validation_mae.png')
    grouped_metric(metrics, keys, 'rmse', output_dir / '02_validation_rmse.png')
    paired_mae(metrics, keys, output_dir / '03_training_validation_mae.png')
    improvement_chart(metrics, keys, output_dir / '04_mae_improvement_over_persistence.png')

    def markdown(text, attachment=None):
        cell = {'cell_type': 'markdown', 'id': uuid.uuid4().hex[:12], 'metadata': {}, 'source': text.splitlines(keepends=True)}
        if attachment:
            cell['attachments'] = {attachment.name: {'image/png': base64.b64encode(attachment.read_bytes()).decode('ascii')}}
        return cell

    relative_run = run_dir.relative_to(ROOT).as_posix()
    relative_output = output_dir.relative_to(ROOT).as_posix()
    cells = [markdown(f'''# Visual model comparisons — saved next-day experiment

{marker}

Source: `{relative_run}/metrics.csv`, `run_config.json`, and `validation_predictions.csv`. These figures reuse the recorded next-day run; **no models were retrained** and no test predictions were read or generated. All 36 validation metric records were recalculated from saved predictions, and dates, target dates, actual labels and sample counts match persistence within every batch.

**† Heap 2 and Stack 1 are duplicate evaluations:** their validation examples, predictions and training/validation metrics match for every model. Both remain visible for traceability, with matching shaded backgrounds. Other batches overlap too. There is no pooled headline score and no averaging of R² across batches.

Colors stay fixed: blue = Linear Regression, orange = Random Forest, green = XGBoost, gray = Persistence. Every batch label includes validation sample count `n`. The source ratings are recorded values of unknown real/synthetic provenance; these graphs do not establish real-world or cross-student performance.
''')]
    captions = [
        ('01_validation_mae.png', 'Grouped validation MAE',
         'Compare bars within a batch. Lower means a smaller average absolute miss in burnout points. Gray is the persistence reference, evaluated on exactly the same examples. Differences between batches also reflect different dates, target variability and sample sizes.'),
        ('02_validation_rmse.png', 'Grouped validation RMSE',
         'Lower is better. RMSE weights large misses more heavily than MAE, so model rankings can differ between these two figures. The y-axis is in burnout points; it is not a percentage.'),
        ('03_training_validation_mae.png', 'Paired training and validation MAE',
         'Open circles show training MAE; filled diamonds show validation MAE. Each connector pairs the same fitted model and batch. A large upward gap indicates weaker performance on later examples than on training data, but is not a causal diagnosis. Persistence has validation points only; its missing training values are not zeros. All panels share the same MAE scale.'),
        ('04_mae_improvement_over_persistence.png', 'Percentage MAE improvement over persistence',
         '`100 × (persistence MAE − model MAE) / persistence MAE`, calculated separately in each batch. Positive bars mean lower MAE than persistence; negative bars mean higher MAE. +20% means 20% lower error; −100% means twice its error. The zero line is persistence. If its MAE is zero, the ratio is undefined (including 0/0) and is marked × rather than plotted as a zero improvement. All persistence MAEs in this saved run are positive.'),
    ]
    for filename, title, explanation in captions:
        image = output_dir / filename
        cells.append(markdown(f'## {title}\n\n{explanation}\n\n![{title}](attachment:{filename})', image))
    cells.append(markdown('## Compact validation metric table\n\n'
                          'Each model cell is **MAE / RMSE / R²**, rounded to three decimals; precise values remain in the saved CSV. '
                          'MAE/RMSE are burnout points. R² is dimensionless; negative means worse squared error than the validation-mean reference, not necessarily worse than persistence.\n\n' +
                          markdown_table(compact) + '\n\n† Heap 2 = Stack 1; this duplicated result must not be counted as independent support.'))
    cells.append(markdown('''## What these results show

- **MAE leaders vary by period.** Linear Regression is lowest in Heap 1, Heap 2, Stack 1, Stack 2 and Stack 4; Random Forest is lowest in Heap 3. Persistence is lowest in Heap 4, Heap 5 and Stack 3. Heap 2/Stack 1 repeat the same result, so this list is not a count of independent wins.
- **Metric choice matters.** In Heap 5, Linear Regression has higher MAE than persistence (0.664 vs 0.585), but lower RMSE (0.812 vs 0.894) and higher R² (0.707 vs 0.645). Its average absolute error is worse while its squared-error performance is better. In Stack 4, Linear Regression and XGBoost have almost identical MAE (both round to 0.899), with XGBoost slightly better on RMSE.
- **XGBoost has a substantial fitting gap.** Its training MAE is below 0.002 in every batch, whereas validation MAE is approximately 0.651–1.497. The paired plot makes this visible. Random Forest also has large positive training/validation gaps. This is consistent with high fitting capacity on a small time-dependent sample; it does not establish the cause without controlled follow-up.
- **Persistence is a meaningful benchmark.** XGBoost's Heap 5 MAE is about 114% higher than persistence. Conversely, Linear Regression's improvement in Heap 3 is only about 0.7%, and Random Forest's Stack 2 improvement is about 0.3%. Such small differences on limited validation samples do not demonstrate a stable advantage.
- **No overall deployment winner is established.** Validation n ranges from 11 to 65, histories overlap, and source provenance is unverified. Use these paired period-level comparisons to plan a common chronological evaluation and globally frozen holdout; do not turn them into an averaged headline R² or claim statistical significance. No tuning, final test evaluation or follow-up experiment was performed here.
'''))
    command = (f'.\\.venv\\Scripts\\python.exe -B "Models and Motivations/Burnout Score Prediction/Models/compare_next_day.py" '
               f'--run-dir "{relative_run}" --output-dir "Models and Motivations/Burnout Score Prediction/visualizations/next_day_comparison_reproduction"')
    cells.append(markdown(f'## Reproduction\n\nRun from the repository root, choosing a fresh output directory:\n\n```powershell\n{command}\n```\n\n'
                          f'Figures, compact/precise tables and checks from this pass are in `{relative_output}/`. '
                          'The command reads saved results only. Add `--append-notebook` with a notebook path to append the section once; duplicate sections are rejected.'))
    (output_dir / 'comparison_notes.md').write_text('\n\n'.join(''.join(c['source']) for c in cells if not c.get('attachments')), encoding='utf-8')
    (output_dir / 'verification.json').write_text(json.dumps({
        'created_at_utc': datetime.now(timezone.utc).isoformat(), 'source_run': relative_run,
        'input_hashes': {name: hashlib.sha256((run_dir/name).read_bytes()).hexdigest() for name in
                         ['metrics.csv', 'run_config.json', 'validation_predictions.csv']},
        'validation_records_checked': len(checks), 'duplicate_evaluations_verified': ['Heap 2', 'Stack 1'],
        'undefined_zero_reference_formula_checked': True, 'models_retrained': False,
        'model_colors': COLORS}, indent=2), encoding='utf-8')
    if notebook:
        old = nb['cells'][:]
        nb['cells'].extend(cells)
        notebook.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
        assert json.loads(notebook.read_text(encoding='utf-8'))['cells'][:len(old)] == old
    print(f'Created four comparison figures, verified {len(checks)} validation records and appended {len(cells) if notebook else 0} cells; no training.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-dir', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--append-notebook', type=Path)
    args = parser.parse_args()
    build_comparisons(args.run_dir, args.output_dir, args.append_notebook)


if __name__ == '__main__':
    main()
