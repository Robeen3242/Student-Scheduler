# Local baseline after tracking removal — 2026-12-26

<!-- local-baseline-20261226 -->

This is a new experiment entry, appended after the original pre-correction findings. Earlier cells and outputs are retained unchanged; their tracking commands describe the historical environment and are superseded by the local commands here. The archived notebook's original path references still describe its original location.

**Actual experiment:** one fit of each current model on each of five Heap and four Stack batches (27 planned fits), with current saved CSV bytes. No batch regeneration, target shift, feature removal, imputation, clipping, tuning, final model selection or test scoring. Target = same-row `burnout`, horizon = 0, purge = 0, chronological 70/15/15 splits. The current empty-workload correction predates this run; six failures in the original run remain historical findings, not current results.

**Interpretation warning:** burnout weighted averages contain the same-day label. Scores below measure behavior on contaminated processed data and cannot establish next-day forecasting skill. Nonmissing raw ratings do not establish observed origin. Labels are forward-filled upstream; gap rows are explicitly synthetic zeros. Whole-semester course counts and reconstructed task schedules have unverified historical availability.

Recorded runtime: 2026-12-26T20:55:59.216122+00:00 through 2026-12-26T20:56:05.646537+00:00. The heading uses the requested session date; JSON preserves the machine's actual UTC clock independently. Code revision: `c06256a95fdd856ab2f3fae8b79b8860b0c0b58c` with uncommitted changes; exact code/input SHA256 values and working-tree status are saved in `run_config.json`.

Packages: {"numpy": "2.4.6", "pandas": "3.0.5", "scikit-learn": "1.9.0", "xgboost": "3.2.0", "matplotlib": "3.11.2"}. Stochastic estimator seeds are 42; linear regression has no random seed. Scaling is fitted on training data only in its existing pipeline. Tree defaults are unchanged; full effective parameters, not just explicitly provided arguments, are saved in JSON.


## Reproduction and saved evidence

Run from the repository root in PowerShell. Choose a fresh output directory; the trainer refuses to overwrite evidence. The report command loads saved predictions and never trains.

```powershell
.\.venv\Scripts\python.exe -m pip install -r "Models and Motivations/Burnout Score Prediction/Models/requirements.txt"
.\.venv\Scripts\python.exe -B "Models and Motivations/Burnout Score Prediction/Models/train.py" --output-dir "Models and Motivations/Burnout Score Prediction/local_results/baseline_reproduction"
.\.venv\Scripts\python.exe -B "Models and Motivations/Burnout Score Prediction/Models/report_baseline.py" --output-dir "Models and Motivations/Burnout Score Prediction/local_results/baseline_reproduction"
```

The trainer reuses `get_models`, `clone`, `split_batch_by_date`, `get_xy`, and `evaluate_regression`. It converts only training/validation X/y; test data is limited to date/count metadata and input hashes. Metrics use raw predictions and sklearn's finite R² convention.

Artifacts for this execution: `Models and Motivations/Burnout Score Prediction/local_results/baseline_20261226/`:

- `metrics.csv`: training/validation MAE, RMSE and R² per model/batch, plus explicitly labeled diagnostic persistence.
- `run_config.json`: target, horizon, parameters, seeds, feature order/dtypes, dates/counts, revision, versions, source inventory, warnings and limitations.
- `validation_predictions.csv`: every validation date, processed actual, prediction and signed residual; no test predictions.
- `split_audit.csv` and `cross_batch_overlaps.csv`: input validity, label/gap summaries for training/validation, and date-only cross-batch overlaps.
- `largest_validation_errors.csv`, `evidence_checks.csv`, `*_validation.png`, and `report.md`: reporting evidence derived from saved predictions.

Minimal execution changes: removed remote tracking import/initialization/logging/options/dependency; added local artifacts and failure/warning capture; used existing split/get_xy modules without preparing test arrays; added the prior-day diagnostic; installed matplotlib (initially missing) for plots. No methodological problem was repaired. The sandbox initially reported `Unable to create process using ... PythonSoftwareFoundation.Python.3.11 ...`; the same existing interpreter worked outside it. The initial dependency probe then reported `ModuleNotFoundError: No module named 'matplotlib'`; installing matplotlib resolved plotting support.


Recorded execution/export changes:

- Removed external tracking imports, initialization, logging and CLI/environment configuration.
- Added local CSV/JSON exports, validation predictions, warning/error capture and date-only overlap audit.
- Reused split_batch_by_date and get_xy on training/validation only, without converting test X/y.
- Added prior-calendar-day processed-label diagnostic; no target, feature, split or model changes.
- Installed matplotlib for reporting; initial sandbox Python launch failed, existing interpreter worked outside sandbox.
- Post-run export-only fix: encode XGBoost missing=NaN as the string nan in strict JSON; estimator behavior unchanged, no refit. Plot labels shortened and notebook cell IDs added for format compatibility.

## Split boundaries and input audit

| Batch | train n | train dates | validation n | validation dates | test n | test dates |
| --- | --- | --- | --- | --- | --- | --- |
| heap_1 | 75 | 2023-09-05 .. 2023-11-18 | 16 | 2023-11-19 .. 2023-12-04 | 17 | 2023-12-05 .. 2023-12-21 |
| heap_2 | 161 | 2023-09-05 .. 2024-02-12 | 34 | 2024-02-13 .. 2024-03-17 | 36 | 2024-03-18 .. 2024-04-22 |
| heap_3 | 330 | 2023-09-05 .. 2024-07-30 | 70 | 2024-07-31 .. 2024-10-08 | 72 | 2024-10-09 .. 2024-12-19 |
| heap_4 | 419 | 2023-09-05 .. 2024-10-27 | 89 | 2024-10-28 .. 2025-01-24 | 91 | 2025-01-25 .. 2025-04-25 |
| heap_5 | 674 | 2023-09-05 .. 2025-07-09 | 144 | 2025-07-10 .. 2025-11-30 | 145 | 2025-12-01 .. 2026-04-24 |
| stack_1 | 161 | 2023-09-05 .. 2024-02-12 | 34 | 2024-02-13 .. 2024-03-17 | 36 | 2024-03-18 .. 2024-04-22 |
| stack_2 | 242 | 2024-01-08 .. 2024-09-05 | 52 | 2024-09-06 .. 2024-10-27 | 53 | 2024-10-28 .. 2024-12-19 |
| stack_3 | 164 | 2024-09-03 .. 2025-02-13 | 35 | 2025-02-14 .. 2025-03-20 | 36 | 2025-03-21 .. 2025-04-25 |
| stack_4 | 331 | 2025-01-06 .. 2025-12-02 | 71 | 2025-12-03 .. 2026-02-11 | 72 | 2026-02-12 .. 2026-04-24 |

| batch | split | samples | start | end | nonfinite_features | missing_features | non_numeric_columns | rows_outside_source_rating_dates | target_variance | target_unique_values | target_min | target_max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| heap_1 | train | 75 | 2023-09-05 | 2023-11-18 | 0 | 0 | [] | 0 | 1.775289 | 8 | 0.000000 | 8.000000 |
| heap_1 | validation | 16 | 2023-11-19 | 2023-12-04 | 0 | 0 | [] | 0 | 1.027344 | 4 | 3.000000 | 6.000000 |
| heap_2 | train | 161 | 2023-09-05 | 2024-02-12 | 0 | 0 | [] | 17 | 4.058254 | 9 | 0.000000 | 9.000000 |
| heap_2 | validation | 34 | 2024-02-13 | 2024-03-17 | 0 | 0 | [] | 0 | 1.221453 | 6 | 3.000000 | 8.000000 |
| heap_3 | train | 330 | 2023-09-05 | 2024-07-30 | 0 | 0 | [] | 116 | 6.569109 | 9 | 0.000000 | 9.000000 |
| heap_3 | validation | 70 | 2024-07-31 | 2024-10-08 | 0 | 0 | [] | 34 | 1.665510 | 5 | 0.000000 | 4.000000 |
| heap_4 | train | 419 | 2023-09-05 | 2024-10-27 | 0 | 0 | [] | 150 | 5.948747 | 10 | 0.000000 | 9.000000 |
| heap_4 | validation | 89 | 2024-10-28 | 2025-01-24 | 0 | 0 | [] | 17 | 3.702815 | 7 | 0.000000 | 7.000000 |
| heap_5 | train | 674 | 2023-09-05 | 2025-07-09 | 0 | 0 | [] | 242 | 7.120158 | 11 | 0.000000 | 10.000000 |
| heap_5 | validation | 144 | 2025-07-10 | 2025-11-30 | 0 | 0 | [] | 144 | 0.000000 | 1 | 0.000000 | 0.000000 |
| stack_1 | train | 161 | 2023-09-05 | 2024-02-12 | 0 | 0 | [] | 17 | 4.058254 | 9 | 0.000000 | 9.000000 |
| stack_1 | validation | 34 | 2024-02-13 | 2024-03-17 | 0 | 0 | [] | 0 | 1.221453 | 6 | 3.000000 | 8.000000 |
| stack_2 | train | 242 | 2024-01-08 | 2024-09-05 | 0 | 0 | [] | 133 | 6.492470 | 10 | 0.000000 | 9.000000 |
| stack_2 | validation | 52 | 2024-09-06 | 2024-10-27 | 0 | 0 | [] | 0 | 0.649038 | 5 | 1.000000 | 5.000000 |
| stack_3 | train | 164 | 2024-09-03 | 2025-02-13 | 0 | 0 | [] | 17 | 2.726205 | 8 | 0.000000 | 7.000000 |
| stack_3 | validation | 35 | 2025-02-14 | 2025-03-20 | 0 | 0 | [] | 0 | 0.788571 | 4 | 4.000000 | 7.000000 |
| stack_4 | train | 331 | 2025-01-06 | 2025-12-02 | 0 | 0 | [] | 221 | 8.903241 | 9 | 0.000000 | 10.000000 |
| stack_4 | validation | 71 | 2025-12-03 | 2026-02-11 | 0 | 0 | [] | 33 | 7.285856 | 5 | 0.000000 | 7.000000 |

Ordered input features (same for all current batches):

`stress_wma_3`, `stress_wma_7`, `energy_wma_3`, `energy_wma_7`, `mood_wma_3`, `mood_wma_7`, `burnout_wma_3`, `burnout_wma_7`, `sleep_wma_3`, `sleep_wma_7`, `time_spent_wma_3`, `time_spent_wma_7`, `days_until_next_exam`, `tasks_in3`, `tasks_in7`, `exams_in3`, `exams_in7`, `priority_sum7`, `avgppt7`, `max_priority7`, `course_count`, `course_count7`, `course_priority_load7`

Moving averages end at the current date, use calendar-distance weights, and accept partial history. Workload windows include today through today + 3/7 days, exclude cancelled items, and separate exams for counts. No upcoming exam is encoded as −1; zero means an exam today. Empty workload priority averages/max/load now equal zero. Unknown priorities in nonempty windows remain distinct. `break_day` is skipped upstream. Date, selected target, recognized future targets and target-date metadata are excluded from X. The current batches contain no future-target columns. Split boundaries have no horizon purge; none was added.

## Data provenance: established facts and unknowns

| File | Rows | Missing burnout | Missing cells |
| --- | --- | --- | --- |
| fall_2023_ratings.csv | 108 | 28 | 196 |
| fall_2024_ratings.csv | 108 | 18 | 126 |
| winter_2024_ratings.csv | 106 | 24 | 168 |
| winter_2025_ratings.csv | 110 | 18 | 126 |
| winter_2026_ratings.csv | 110 | 8 | 56 |

| file | rows | synthetic_note_rows | reconstructed_or_estimated_note_rows |
| --- | --- | --- | --- |
| fall_2023_tasks.csv | 76 | 0 | 31 |
| fall_2024_tasks.csv | 58 | 3 | 38 |
| winter_2024_tasks.csv | 63 | 0 | 20 |
| winter_2025_tasks.csv | 71 | 3 | 44 |
| winter_2026_tasks.csv | 42 | 0 | 38 |

Task descriptions/notes explicitly identify synthetic tasks and reconstructed/estimated dates; counts can overlap. The generator inserts fixed defaults with burnout = 0 between semesters. Dates absent from source rating files are reported as gap rows in the audit, consistent with that generator; date membership alone is not proof of an observed rating. Cleaning forward-fills missing values including burnout and applies selected first-row defaults. There are no per-rating observed/imputed/synthetic flags or collection provenance establishing the origin of nonmissing ratings. Do not call all supplied ratings observed, or infer that all are synthetic. The current processed labels include artificial data.

## Heap batch 1: actual results

Validation: 2023-11-19 .. 2023-12-04; 16 rows, 0 outside source-rating dates, target variance 1.027344. All rows below are affected by same-day target contamination and uncertain/processed provenance.

| model | status | train_samples | validation_samples | train_mae | train_rmse | train_r2 | validation_mae | validation_rmse | validation_r2 | MAE gap val minus train | val MAE minus persistence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear_regression | completed | 75 | 16 | 0.305304 | 0.399927 | 0.909907 | 0.422274 | 0.537843 | 0.718424 | 0.116970 | -0.452726 |
| random_forest | completed | 75 | 16 | 0.195333 | 0.267425 | 0.959716 | 0.490625 | 0.607572 | 0.640681 | 0.295292 | -0.384375 |
| xgboost | completed | 75 | 16 | 0.000480 | 0.000674 | 1.000000 | 0.651487 | 0.849775 | 0.297102 | 0.651008 | -0.223513 |
| processed_label_persistence | completed | 0 | 16 | — | — | — | 0.875000 | 1.118034 | -0.216730 | — | 0.000000 |

Lowest numerical validation MAE in this batch: Linear Regression (0.422274); this is descriptive, not a deployment selection. Processed-label persistence MAE is 0.875000. See paired differences: negative favors the fitted model. Different batches cannot be ranked as independent trials.

Largest absolute validation error per estimator (all top-three records retained in CSV):

| model | date | actual | predicted | residual | outside_source_rating_dates |
| --- | --- | --- | --- | --- | --- |
| processed_label_persistence | 2023-11-29 00:00:00 | 3.000000 | 5.000000 | -2.000000 | False |
| xgboost | 2023-11-29 00:00:00 | 3.000000 | 4.866006 | -1.866006 | False |
| random_forest | 2023-11-29 00:00:00 | 3.000000 | 4.120000 | -1.120000 | False |
| linear_regression | 2023-11-20 00:00:00 | 6.000000 | 4.939572 | 1.060428 | False |

Positive residual means underprediction. The model-specific plots use all validation dates; no test data appears.


## Heap batch 2: actual results

Validation: 2024-02-13 .. 2024-03-17; 34 rows, 0 outside source-rating dates, target variance 1.221453. All rows below are affected by same-day target contamination and uncertain/processed provenance.

| model | status | train_samples | validation_samples | train_mae | train_rmse | train_r2 | validation_mae | validation_rmse | validation_r2 | MAE gap val minus train | val MAE minus persistence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear_regression | completed | 161 | 34 | 0.289595 | 0.413101 | 0.957949 | 0.491313 | 0.653440 | 0.650430 | 0.201718 | -0.361628 |
| random_forest | completed | 161 | 34 | 0.164224 | 0.229639 | 0.987006 | 0.511176 | 0.691031 | 0.609053 | 0.346953 | -0.341765 |
| xgboost | completed | 161 | 34 | 0.000535 | 0.000753 | 1.000000 | 0.601726 | 0.828743 | 0.437707 | 0.601191 | -0.251215 |
| processed_label_persistence | completed | 0 | 34 | — | — | — | 0.852941 | 1.294786 | -0.372521 | — | 0.000000 |

Lowest numerical validation MAE in this batch: Linear Regression (0.491313); this is descriptive, not a deployment selection. Processed-label persistence MAE is 0.852941. See paired differences: negative favors the fitted model. Different batches cannot be ranked as independent trials.

Largest absolute validation error per estimator (all top-three records retained in CSV):

| model | date | actual | predicted | residual | outside_source_rating_dates |
| --- | --- | --- | --- | --- | --- |
| processed_label_persistence | 2024-02-26 00:00:00 | 8.000000 | 4.000000 | 4.000000 | False |
| xgboost | 2024-02-13 00:00:00 | 5.000000 | 7.883230 | -2.883230 | False |
| random_forest | 2024-02-13 00:00:00 | 5.000000 | 7.250000 | -2.250000 | False |
| linear_regression | 2024-02-13 00:00:00 | 5.000000 | 6.867148 | -1.867148 | False |

Positive residual means underprediction. The model-specific plots use all validation dates; no test data appears.


## Heap batch 3: actual results

Validation: 2024-07-31 .. 2024-10-08; 70 rows, 34 outside source-rating dates, target variance 1.665510. All rows below are affected by same-day target contamination and uncertain/processed provenance.

| model | status | train_samples | validation_samples | train_mae | train_rmse | train_r2 | validation_mae | validation_rmse | validation_r2 | MAE gap val minus train | val MAE minus persistence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear_regression | completed | 330 | 70 | 0.236237 | 0.390765 | 0.976755 | 0.210093 | 0.332601 | 0.933580 | -0.026144 | -0.047050 |
| random_forest | completed | 330 | 70 | 0.115030 | 0.188702 | 0.994579 | 0.196143 | 0.340544 | 0.930370 | 0.081113 | -0.061000 |
| xgboost | completed | 330 | 70 | 0.000459 | 0.000766 | 1.000000 | 0.392728 | 0.633132 | 0.759319 | 0.392269 | 0.135585 |
| processed_label_persistence | completed | 0 | 70 | — | — | — | 0.257143 | 0.585540 | 0.794143 | — | 0.000000 |

Lowest numerical validation MAE in this batch: Random Forest (0.196143); this is descriptive, not a deployment selection. Processed-label persistence MAE is 0.257143. See paired differences: negative favors the fitted model. Different batches cannot be ranked as independent trials.

Largest absolute validation error per estimator (all top-three records retained in CSV):

| model | date | actual | predicted | residual | outside_source_rating_dates |
| --- | --- | --- | --- | --- | --- |
| processed_label_persistence | 2024-09-23 00:00:00 | 4.000000 | 2.000000 | 2.000000 | False |
| xgboost | 2024-09-07 00:00:00 | 2.000000 | 0.086504 | 1.913496 | False |
| random_forest | 2024-09-07 00:00:00 | 2.000000 | 0.910000 | 1.090000 | False |
| linear_regression | 2024-10-07 00:00:00 | 4.000000 | 3.132176 | 0.867824 | False |

Positive residual means underprediction. The model-specific plots use all validation dates; no test data appears.


## Heap batch 4: actual results

Validation: 2024-10-28 .. 2025-01-24; 89 rows, 17 outside source-rating dates, target variance 3.702815. All rows below are affected by same-day target contamination and uncertain/processed provenance.

| model | status | train_samples | validation_samples | train_mae | train_rmse | train_r2 | validation_mae | validation_rmse | validation_r2 | MAE gap val minus train | val MAE minus persistence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear_regression | completed | 419 | 89 | 0.225829 | 0.375193 | 0.976336 | 0.224083 | 0.313655 | 0.973431 | -0.001746 | -0.214119 |
| random_forest | completed | 419 | 89 | 0.103842 | 0.173279 | 0.994953 | 0.268876 | 0.348523 | 0.967196 | 0.165034 | -0.169326 |
| xgboost | completed | 419 | 89 | 0.000502 | 0.000866 | 1.000000 | 0.250902 | 0.358551 | 0.965281 | 0.250400 | -0.187301 |
| processed_label_persistence | completed | 0 | 89 | — | — | — | 0.438202 | 0.905663 | 0.778486 | — | 0.000000 |

Lowest numerical validation MAE in this batch: Linear Regression (0.224083); this is descriptive, not a deployment selection. Processed-label persistence MAE is 0.438202. See paired differences: negative favors the fitted model. Different batches cannot be ranked as independent trials.

Largest absolute validation error per estimator (all top-three records retained in CSV):

| model | date | actual | predicted | residual | outside_source_rating_dates |
| --- | --- | --- | --- | --- | --- |
| processed_label_persistence | 2024-12-20 00:00:00 | 0.000000 | 5.000000 | -5.000000 | True |
| xgboost | 2024-12-12 00:00:00 | 7.000000 | 5.958879 | 1.041121 | False |
| linear_regression | 2024-12-02 00:00:00 | 5.000000 | 4.084093 | 0.915907 | False |
| random_forest | 2024-10-30 00:00:00 | 3.000000 | 3.910000 | -0.910000 | False |

Positive residual means underprediction. The model-specific plots use all validation dates; no test data appears.


## Heap batch 5: actual results

Validation: 2025-07-10 .. 2025-11-30; 144 rows, 144 outside source-rating dates, target variance 0.000000. All rows below are affected by same-day target contamination and uncertain/processed provenance.

| model | status | train_samples | validation_samples | train_mae | train_rmse | train_r2 | validation_mae | validation_rmse | validation_r2 | MAE gap val minus train | val MAE minus persistence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear_regression | completed | 674 | 144 | 0.203612 | 0.340838 | 0.983684 | 0.002807 | 0.002807 | 0.000000 | -0.200805 | 0.002807 |
| random_forest | completed | 674 | 144 | 0.089199 | 0.156410 | 0.996564 | 0.000000 | 0.000000 | 1.000000 | -0.089199 | 0.000000 |
| xgboost | completed | 674 | 144 | 0.001569 | 0.002826 | 0.999999 | 0.000009 | 0.000009 | 0.000000 | -0.001560 | 0.000009 |
| processed_label_persistence | completed | 0 | 144 | — | — | — | 0.000000 | 0.000000 | 1.000000 | — | 0.000000 |

Validation truth is constant. Near-zero errors reflect this artificial constant period, not real forecasting. R² is undefined mathematically for constant truth; sklearn substitutes 1 for exact predictions and 0 for imperfect predictions, even for tiny errors.

Largest absolute validation error per estimator (all top-three records retained in CSV):

| model | date | actual | predicted | residual | outside_source_rating_dates |
| --- | --- | --- | --- | --- | --- |
| linear_regression | 2025-07-14 00:00:00 | 0.000000 | 0.002807 | -0.002807 | True |
| xgboost | 2025-08-17 00:00:00 | 0.000000 | -0.000009 | 0.000009 | True |
| random_forest | 2025-09-29 00:00:00 | 0.000000 | 0.000000 | 0.000000 | True |
| processed_label_persistence | 2025-07-10 00:00:00 | 0.000000 | 0.000000 | 0.000000 | True |

Positive residual means underprediction. The model-specific plots use all validation dates; no test data appears.


## Stack batch 1: actual results

Validation: 2024-02-13 .. 2024-03-17; 34 rows, 0 outside source-rating dates, target variance 1.221453. All rows below are affected by same-day target contamination and uncertain/processed provenance.

| model | status | train_samples | validation_samples | train_mae | train_rmse | train_r2 | validation_mae | validation_rmse | validation_r2 | MAE gap val minus train | val MAE minus persistence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear_regression | completed | 161 | 34 | 0.289595 | 0.413101 | 0.957949 | 0.491313 | 0.653440 | 0.650430 | 0.201718 | -0.361628 |
| random_forest | completed | 161 | 34 | 0.164224 | 0.229639 | 0.987006 | 0.511176 | 0.691031 | 0.609053 | 0.346953 | -0.341765 |
| xgboost | completed | 161 | 34 | 0.000535 | 0.000753 | 1.000000 | 0.601726 | 0.828743 | 0.437707 | 0.601191 | -0.251215 |
| processed_label_persistence | completed | 0 | 34 | — | — | — | 0.852941 | 1.294786 | -0.372521 | — | 0.000000 |

Lowest numerical validation MAE in this batch: Linear Regression (0.491313); this is descriptive, not a deployment selection. Processed-label persistence MAE is 0.852941. See paired differences: negative favors the fitted model. Different batches cannot be ranked as independent trials.

Largest absolute validation error per estimator (all top-three records retained in CSV):

| model | date | actual | predicted | residual | outside_source_rating_dates |
| --- | --- | --- | --- | --- | --- |
| processed_label_persistence | 2024-02-26 00:00:00 | 8.000000 | 4.000000 | 4.000000 | False |
| xgboost | 2024-02-13 00:00:00 | 5.000000 | 7.883230 | -2.883230 | False |
| random_forest | 2024-02-13 00:00:00 | 5.000000 | 7.250000 | -2.250000 | False |
| linear_regression | 2024-02-13 00:00:00 | 5.000000 | 6.867148 | -1.867148 | False |

Positive residual means underprediction. The model-specific plots use all validation dates; no test data appears.


## Stack batch 2: actual results

Validation: 2024-09-06 .. 2024-10-27; 52 rows, 0 outside source-rating dates, target variance 0.649038. All rows below are affected by same-day target contamination and uncertain/processed provenance.

| model | status | train_samples | validation_samples | train_mae | train_rmse | train_r2 | validation_mae | validation_rmse | validation_r2 | MAE gap val minus train | val MAE minus persistence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear_regression | completed | 242 | 52 | 0.163038 | 0.320062 | 0.984222 | 0.511147 | 0.649968 | 0.349102 | 0.348109 | -0.008084 |
| random_forest | completed | 242 | 52 | 0.087562 | 0.175012 | 0.995282 | 0.403846 | 0.542069 | 0.547271 | 0.316284 | -0.115385 |
| xgboost | completed | 242 | 52 | 0.000281 | 0.000581 | 1.000000 | 0.546930 | 0.685007 | 0.277031 | 0.546649 | 0.027699 |
| processed_label_persistence | completed | 0 | 52 | — | — | — | 0.519231 | 0.843527 | -0.096296 | — | 0.000000 |

Lowest numerical validation MAE in this batch: Random Forest (0.403846); this is descriptive, not a deployment selection. Processed-label persistence MAE is 0.519231. See paired differences: negative favors the fitted model. Different batches cannot be ranked as independent trials.

Largest absolute validation error per estimator (all top-three records retained in CSV):

| model | date | actual | predicted | residual | outside_source_rating_dates |
| --- | --- | --- | --- | --- | --- |
| processed_label_persistence | 2024-09-23 00:00:00 | 4.000000 | 2.000000 | 2.000000 | False |
| linear_regression | 2024-10-22 00:00:00 | 3.000000 | 4.800715 | -1.800715 | False |
| xgboost | 2024-09-13 00:00:00 | 3.000000 | 1.209997 | 1.790003 | False |
| random_forest | 2024-10-07 00:00:00 | 4.000000 | 2.610000 | 1.390000 | False |

Positive residual means underprediction. The model-specific plots use all validation dates; no test data appears.


## Stack batch 3: actual results

Validation: 2025-02-14 .. 2025-03-20; 35 rows, 0 outside source-rating dates, target variance 0.788571. All rows below are affected by same-day target contamination and uncertain/processed provenance.

| model | status | train_samples | validation_samples | train_mae | train_rmse | train_r2 | validation_mae | validation_rmse | validation_r2 | MAE gap val minus train | val MAE minus persistence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear_regression | completed | 164 | 35 | 0.218333 | 0.289672 | 0.969221 | 0.284255 | 0.353592 | 0.841451 | 0.065922 | -0.201459 |
| random_forest | completed | 164 | 35 | 0.110549 | 0.161576 | 0.990424 | 0.531429 | 0.662394 | 0.443594 | 0.420880 | 0.045714 |
| xgboost | completed | 164 | 35 | 0.000547 | 0.000781 | 1.000000 | 0.538643 | 0.662087 | 0.444110 | 0.538096 | 0.052929 |
| processed_label_persistence | completed | 0 | 35 | — | — | — | 0.485714 | 0.774597 | 0.239130 | — | 0.000000 |

Lowest numerical validation MAE in this batch: Linear Regression (0.284255); this is descriptive, not a deployment selection. Processed-label persistence MAE is 0.485714. See paired differences: negative favors the fitted model. Different batches cannot be ranked as independent trials.

Largest absolute validation error per estimator (all top-three records retained in CSV):

| model | date | actual | predicted | residual | outside_source_rating_dates |
| --- | --- | --- | --- | --- | --- |
| processed_label_persistence | 2025-02-23 00:00:00 | 7.000000 | 5.000000 | 2.000000 | False |
| xgboost | 2025-03-19 00:00:00 | 7.000000 | 5.391194 | 1.608806 | False |
| random_forest | 2025-03-19 00:00:00 | 7.000000 | 5.420000 | 1.580000 | False |
| linear_regression | 2025-03-11 00:00:00 | 6.000000 | 5.199009 | 0.800991 | False |

Positive residual means underprediction. The model-specific plots use all validation dates; no test data appears.


## Stack batch 4: actual results

Validation: 2025-12-03 .. 2026-02-11; 71 rows, 33 outside source-rating dates, target variance 7.285856. All rows below are affected by same-day target contamination and uncertain/processed provenance.

| model | status | train_samples | validation_samples | train_mae | train_rmse | train_r2 | validation_mae | validation_rmse | validation_r2 | MAE gap val minus train | val MAE minus persistence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear_regression | completed | 331 | 71 | 0.084975 | 0.190474 | 0.995925 | 0.175458 | 0.287816 | 0.988630 | 0.090483 | -0.134401 |
| random_forest | completed | 331 | 71 | 0.046707 | 0.114957 | 0.998516 | 0.222535 | 0.345209 | 0.983644 | 0.175828 | -0.087324 |
| xgboost | completed | 331 | 71 | 0.000246 | 0.000595 | 1.000000 | 0.249272 | 0.413988 | 0.976477 | 0.249026 | -0.060587 |
| processed_label_persistence | completed | 0 | 71 | — | — | — | 0.309859 | 0.712069 | 0.930407 | — | 0.000000 |

Lowest numerical validation MAE in this batch: Linear Regression (0.175458); this is descriptive, not a deployment selection. Processed-label persistence MAE is 0.309859. See paired differences: negative favors the fitted model. Different batches cannot be ranked as independent trials.

Largest absolute validation error per estimator (all top-three records retained in CSV):

| model | date | actual | predicted | residual | outside_source_rating_dates |
| --- | --- | --- | --- | --- | --- |
| processed_label_persistence | 2026-01-05 00:00:00 | 4.000000 | 0.000000 | 4.000000 | False |
| xgboost | 2026-01-20 00:00:00 | 6.000000 | 4.823643 | 1.176357 | False |
| random_forest | 2026-01-13 00:00:00 | 5.000000 | 4.120000 | 0.880000 | False |
| linear_regression | 2026-02-04 00:00:00 | 6.000000 | 5.134580 | 0.865420 | False |

Positive residual means underprediction. The model-specific plots use all validation dates; no test data appears.


## Numerical observations from this run

Linear Regression has the lowest validation MAE among the three fitted models in Heap 1, Heap 2, Heap 4, Stack 1, Stack 3 and Stack 4; Random Forest has the lowest in Heap 3 and Stack 2. Heap 5 is constant synthetic truth and is excluded from this interpretation. Heap 2/Stack 1 duplicate history, so these are descriptions of individual periods, not a count of independent wins.

On nonconstant validation periods, the following fitted model/batch pairs have higher MAE than the processed-label persistence diagnostic:

| batch_type | batch_number | model | validation_mae | val MAE minus persistence |
| --- | --- | --- | --- | --- |
| heap | 3 | xgboost | 0.392728 | 0.135585 |
| stack | 2 | xgboost | 0.546930 | 0.027699 |
| stack | 3 | random_forest | 0.531429 | 0.045714 |
| stack | 3 | xgboost | 0.538643 | 0.052929 |

The largest fitted-model absolute error is 2.883230 burnout points: Stack 1, XGBoost, 2024-02-13, actual 5.000000, predicted 7.883230. The same event is repeated in Heap 2 and Stack 1 and must not be counted twice as independent evidence. All three models overpredict the first validation day there (2024-02-13); XGBoost also underpredicts several early September 2024 dates in Heap 3. These are observed error locations, not established causes.

Linear Regression has lower validation MAE than training MAE in Heap 3, Heap 4 and Heap 5. That is compatible with an easier validation mix; Heap 3 includes 34/70 gap rows, Heap 4 includes 17/89, and Heap 5 is 144/144 synthetic gap rows. Stack 4 includes 33/71 gap rows. XGBoost training MAE is below 0.002 on every batch while nonconstant validation MAE remains substantially larger. The Heap 4 plots visibly show the artificial flat zero period and the prior-day diagnostic lag at its boundaries. These facts motivate provenance/alignment checks before attributing errors to estimator capacity.

## Interpretation, uncertainty, and next experiment

**Execution:** 27 of 27 model/batch fits completed; 0 failed. Every completed validation metric was recalculated from saved predictions, and validation date/label equality across models and diagnostic persistence was verified. No model was tuned, selected for deployment, or evaluated on test arrays. All results are per batch; there is no mean R² or pooled headline score.

**Training/validation gaps:**

| model | train_mae_min | train_mae_max | validation_mae_min | validation_mae_max |
| --- | --- | --- | --- | --- |
| linear_regression | 0.084975 | 0.305304 | 0.002807 | 0.511147 |
| random_forest | 0.046707 | 0.195333 | 0.000000 | 0.531429 |
| xgboost | 0.000246 | 0.001569 | 0.000009 | 0.651487 |

The per-batch tables above show validation-minus-training MAE. Near-zero XGBoost training error alongside nonconstant-period validation error is consistent with high fitting capacity, but leakage and artificial labels confound an overfitting diagnosis. Larger validation errors also occur for other models; no ablation establishes their cause. Compare estimators only on the same dates, not through raw differences between different batch periods. Heap 2 and Stack 1 contain the same history and reproduce the same evidence.

**Large errors:** the top-error tables and `largest_validation_errors.csv` identify actual dates and signed errors. RMSE gives larger misses more weight than MAE; an RMSE/MAE gap signals uneven error sizes, not their cause. Plot residuals for timing, direction and scale; isolated errors or apparent bursts do not establish causal workload effects. Gap-boundary discontinuities, noisy ratings and stale history are hypotheses for a later controlled experiment.

**R²:** compare with target variance and MAE/RMSE. Negative R² means worse squared error than the validation-mean reference, not necessarily worse than persistence. Constant-target R² has sklearn's special finite convention. In particular, Heap 5's synthetic all-zero validation period cannot support forecasting claims even with perfect-looking scores.

**Persistence:** this implementation does not predict next-day burnout, so an observed next-day tomorrow-equals-today evaluation is not claimed. The additional diagnostic uses the preceding calendar day's processed burnout to estimate the current processed label, on exactly the same validation rows. For the first validation day the prior label comes from training; later validation labels enter history only after that preceding day is known (rolling one-step, not fixed-origin multi-day prediction). No test label is used. Training persistence metrics are deliberately absent, not zero. Forward-filled and synthetic labels are included; the same-day fitted models also see current-target information, so beating this diagnostic is not proof of genuine forecasting improvement. Paired MAE differences for each model/batch are saved in `paired_comparisons.csv`.

**Overlap and final holdout:** 29 cross-batch reserved-test/use relationships are recorded in `cross_batch_overlaps.csv`. A batch's test dates can occur in another batch's train or validation split. This is an existing methodological limitation, not silently fixed here; it prevents describing every per-batch test interval as globally untouched. The latest common unscored tail is {'start': '2026-02-12T00:00:00', 'end': '2026-04-24T00:00:00', 'dates': 72}. Only dates/counts were examined for test splits, with no test predictions, metrics, plots or target summaries. A globally consistent holdout must be specified before final evaluation.

**What the evidence supports:** the current three-model pipeline can be exercised locally on the supplied processed batches, with reproducible per-batch metrics and validation errors. It does not demonstrate real observed next-day skill, cross-student generalization, clinical validity, causation, or an overall winning model.

**Prioritized next changes (proposals only):**

1. Establish source-rating provenance and preserve observed/imputed/synthetic flags. Separate real observations from generated gap labels before defining future targets.
2. Run the next controlled experiment on actual next-calendar-day observed burnout, constructed upstream before filling inputs. Keep today's burnout as a valid historical input at the agreed end-of-day timestamp; exclude future labels/metadata and verify as-of schedule availability.
3. Freeze one global final holdout and common chronological validation dates across Heap/Stack. Purge split boundaries by the target horizon. Keep the same three default estimators and compare tomorrow-equals-today persistence on exactly the eligible observed validation rows. This is the recommended next experiment; do not tune yet.
4. Only after alignment/provenance/splits are trustworthy, inspect date-level residuals, perform targeted feature/leakage ablations, then investigate capacity limits or narrow tuning. No such follow-up ran in this pass.

