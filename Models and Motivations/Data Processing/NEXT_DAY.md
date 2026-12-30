# Next-calendar-day burnout data contract

Generation and the trainer CLI default to `--task next-day`. Historical same-day
generation/evaluation remain available with `--task legacy`; the existing batches,
snapshots, audit scope and experiment results remain separate and unchanged.

```powershell
# Generate NEW data; refuses to overwrite an existing destination.
.\.venv\Scripts\python.exe -B "Models and Motivations/Data Processing/generate_batches.py" --task next-day

# Run a later local experiment, without tuning or test scoring.
.\.venv\Scripts\python.exe -B "Models and Motivations/Burnout Score Prediction/Models/train.py" --task next-day --output-dir "Models and Motivations/Burnout Score Prediction/local_results/next_day_new_run"

# Verify saved predictions and append results/plots without another training run.
.\.venv\Scripts\python.exe -B "Models and Motivations/Burnout Score Prediction/Models/report_next_day.py" --run-dir "Models and Motivations/Burnout Score Prediction/local_results/next_day_new_run" --append-notebook "Models and Motivations/Burnout Score Prediction/04_Testing_and_Validation.ipynb"
```

## Labels

`target_burnout_tomorrow` comes from each original, unfilled semester rating file
by looking up exactly `date + 1 calendar day` in that same file. A later available
row is not tomorrow. Missing, explicitly imputed and inserted burnout cells are
never labels. Targets are never forward-filled or zero-filled. A recorded numeric
zero is a valid recorded label.

`data/processed/next_day/semester_rows.csv` retains all in-semester calendar rows,
including missing labels, provenance and exclusion reasons. Exported Heap/Stack
training batches contain only valid recorded next-day targets and complete causal
inputs. No labels or history cross a semester boundary.

## Causal inputs

Inputs are forward-filled from recorded source cells, separately in each semester.
There are no first-row defaults or backward fills. No artificial between-semester
rows are created. Missing within-semester calendar dates are marked inserted for
auditing and can use last-known inputs at prediction time, but never add new
wellness-history observations to moving averages. Supplied imputed/inserted numbers
are not trusted anchors: input filling is recomputed from recorded cells. Examples
with incomplete inputs are excluded rather than filled with wellness zeros.

The feature allowlist is the twelve existing 3/7-day wellness weighted averages
plus today's last-known `burnout`. The weighted-average formula and the three
estimator configurations are unchanged. Schedule/course-count features are
withheld because the supplied task files do not establish when entries became
known historically. Those features require timestamped as-of availability before
they can satisfy this experiment's causal input contract.

`data_processing.next_day.features_as_of(raw, semester, as_of)` creates one
inference feature row using only ratings through that day. Insufficient history
raises an error instead of silently supplying wellness defaults.

## Provenance

Provenance travels with the data and is excluded from model X by an explicit
feature allowlist:

- `source_row_present`, `row_inserted`, `source_kind`, and
  `source_is_known_synthetic` describe row presence and declared origin.
- `prov_<field>_source_value`, `_recorded`, `_imputed`, `_inserted`,
  `_source_imputed`, and `_source_date` retain original numeric cells, processed
  input provenance, and the dates of causal fill anchors.
- Source flags may be supplied as `<field>_recorded`, `<field>_imputed`,
  `<field>_inserted`, or `<field>_provenance` (`recorded`, `imputed`, `inserted`,
  `missing`). Row insertion aliases `is_inserted`, `isInserted`, and `is_gap` are
  recognized. Ambiguous boolean flag values are rejected.
- Moving averages retain recorded/imputed history counts and zero inserted
  history counts. `target_recorded`, `target_imputed`, `target_inserted`, target
  source fields, exclusion reasons, and `example_eligible` describe supervision.
- `provenance.json` records raw file hashes, per-semester counts, policies and
  explicit synthetic/reconstructed task-note counts. Task data is not used in the
  new wellness features.

**Recorded does not mean verified real observation.** The supplied rating files
do not establish real/synthetic collection provenance. Their nonmissing original
cells are recorded with unknown origin, not relabeled observed. Explicit
`source_kind` and `source_is_synthetic` flags are retained separately, including
for target source rows. Synthetic zero gap rows in the old generated datasets are
never read by this new feature/target builder.

## Evaluation boundary

The next-day trainer retains the existing models/settings and chronological
70/15/15 proportions. It purges training/validation labels whose next-day target
reaches the following split's as-of dates. Persistence predicts tomorrow using
today's last-known burnout on exactly the fitted models' validation rows.
Test features/labels are not prepared or scored; only dates/counts are recorded.
Overlapping Heap/Stack batches still require a globally agreed final holdout
before deployment selection. No tuning or final model selection is implied.

Building this dataset alone does not produce evaluation scores. Historical
same-day notebook entries and artifacts remain separate from appended next-day runs.

The first next-day run is documented in
[next_day_20261226T220505Z/report.md](../Burnout%20Score%20Prediction/local_results/next_day_20261226T220505Z/report.md)
and appended to the active validation notebook. It retains the current model
settings, compares persistence on the identical validation rows, and does not
score test data or select a deployment model.
