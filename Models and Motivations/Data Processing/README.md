# Scheduler data processing

Generation and the trainer now default to next-calendar-day forecasting. See the
[next-day contract](NEXT_DAY.md) for unfilled targets, causal inputs, provenance,
feature selection and commands. New data is isolated in `data/processed/next_day/`.

```text
Data Processing/
  data_processing/          Python package
    paths.py               Shared paths and historical-path lookup
    cleaning.py            Rating cleaning
    features.py            Feature formulas
    batches.py             Semester loading and Heap/Stack generation
    next_day.py            Calendar-aligned targets and causal semester history
    audit.py               Compatibility import/module entry point
    validation/audit.py    Reusable feature and missing-value audit
  data/
    raw/ratings/           Original semester rating CSVs
    raw/tasks/             Original semester task CSVs
    processed/batches/     Historical same-day Heap and Stack CSVs
    processed/next_day/    Next-day examples and preserved provenance
  reports/                 Feature audit JSON
  tests/                   Layout and pipeline integration checks
  generate_batches.py      Generator command
  audit_features.py        Audit command
```

Paths are resolved from source-file locations, independently of the working
directory. Keep ratings and tasks paired by semester filename. The model
preprocessing, local trainer and saved-results reporter use `data_processing.paths`.

Run these commands from the repository root using the existing environment:

```powershell
# Check reconstruction without replacing saved batches; write a separate report.
.\.venv\Scripts\python.exe -B "Models and Motivations/Data Processing/audit_features.py" --output "Models and Motivations/Data Processing/reports/feature_missingness_check.json"

# Generate next-day data in a fresh destination; existing batches remain intact.
.\.venv\Scripts\python.exe -B "Models and Motivations/Data Processing/generate_batches.py"

# Alternatively, generate into a separate destination.
.\.venv\Scripts\python.exe -B "Models and Motivations/Data Processing/generate_batches.py" --output-dir "Models and Motivations/Data Processing/data/processed/review_batches"

# Apply the narrowly audited empty-workload correction, preserving the old snapshot.
.\.venv\Scripts\python.exe -B "Models and Motivations/Data Processing/audit_features.py" --apply --output "Models and Motivations/Data Processing/reports/feature_missingness_applied.json"

# Check integration without model fitting or overwriting saved data/results.
.\.venv\Scripts\python.exe -B -m unittest discover -s "Models and Motivations/Data Processing/tests" -v
```

`generate_batches.py --help` and `audit_features.py --help` describe their options.
The package also supports `python -m data_processing.batches` and
`python -m data_processing.audit` when run from this directory.

For an explicit reconstruction of the historical same-day working batches, use
`generate_batches.py --task legacy`. The legacy audit remains limited to its
original empty-workload correction; it does not audit or replace the new dataset.

The reusable audit implementation is `data_processing.validation.audit`.
`audit_features.py`, `from data_processing import audit`,
`from data_processing.audit import main`, and `python -m data_processing.audit`
remain compatible, including the existing `--apply` and `--output` arguments.
Paths and default report/snapshot destinations are unchanged. Model-run source
fingerprints include the validation subpackage as well as the compatibility module.

Historical investigation context and the obsolete one-off helper are indexed in
[references/feature_validation](../../references/feature_validation/README.md).
The helper is preserved as plain text and is not part of generation, auditing,
testing or notebook execution. Automated tests stay in `tests/`, and generated
audit JSON stays in `reports/`.

The reorganization preserves raw CSV bytes, generated batch bytes, the existing
feature audit, experiment artifacts, and the initial snapshot in
`Burnout Score Prediction/baseline_initial_inputs/Batches`. Cleaning, feature
formulas, synthetic gap defaults, history policies, labels and model split rules
are unchanged. Existing methodological limitations still apply.

Historical notebooks and run configurations retain their recorded paths.
`resolve_recorded_path` maps the previous `Data/*.csv`, `Data/Batches/*.csv`,
and processing-module paths to the current locations when checking old runs.
The reporter verifies recorded input hashes and identifies changed source code
without rerunning predictions or rewriting historical configuration.
