# Next-calendar-day baseline — 2026-12-26

<!-- next-day-run:next_day_20261226T220505Z -->

Run: `next_day_20261226T220505Z`. This is a new forecast experiment, appended after the historical same-day findings; their cells and outputs remain unchanged. Recorded execution: 2026-12-26T22:05:16.781172+00:00 to 2026-12-26T22:05:21.461330+00:00.

**Actual setup:** the current Linear Regression/StandardScaler pipeline, Random Forest and XGBoost settings were fitted once on each of five Heap and four Stack batches. Random Forest/XGBoost seeds remain 42; no models, hyperparameters, features, targets or split rules were changed for this run. 27/27 model fits completed. Persistence is evaluated separately on the identical validation examples.

The target is original, unfilled `burnout(t + 1 calendar day)` within each semester. Missing/imputed/inserted targets are excluded. Features are twelve 3/7-day wellness weighted averages plus today's last-known burnout, using causal semester-local filling. No artificial between-semester zeros or inserted wellness-history observations enter the new data. Schedule features remain withheld because historical as-of availability is unverified. Provenance and target metadata are excluded from X.

**Provenance limit:** these are recorded source targets, not verified real observations. Origin of the supplied ratings remains unknown. Explicit synthetic/reconstructed task-note evidence is documented in the data manifest, but those tasks are not inputs to this run. Five semesters yield 441 eligible unique examples; 96 missing targets and five semester-end targets were excluded.

Chronological 70/15/15 proportions are followed by horizon-aware purging: retained training targets precede validation as-of dates, and retained validation targets precede test as-of dates. Only training and validation are predicted/scored. No test X/y, predictions, target summaries, or plots are produced. Overlapping batches still lack one globally frozen final holdout.

Code revision: `c06256a95fdd856ab2f3fae8b79b8860b0c0b58c` with recorded working-tree state and exact file hashes in `run_config.json`. Current recorded-code differences during reporting: none. Parameters, seeds, feature names, package versions, input hashes, source provenance, split dates/counts and purge counts are saved locally. Metrics are on raw, unclipped predictions.

## Reproduction and artifacts

From the repository root; use a fresh destination to preserve evidence:

```powershell
.\.venv\Scripts\python.exe -B "Models and Motivations/Burnout Score Prediction/Models/train.py" --task next-day --output-dir "Models and Motivations/Burnout Score Prediction/local_results/next_day_reproduction"
.\.venv\Scripts\python.exe -B "Models and Motivations/Burnout Score Prediction/Models/report_next_day.py" --run-dir "Models and Motivations/Burnout Score Prediction/local_results/next_day_reproduction"
```

This execution's artifacts are in `Models and Motivations/Burnout Score Prediction/local_results/next_day_20261226T220505Z/`: `metrics.csv`, `run_config.json`, `validation_predictions.csv`, split/overlap audits, paired comparisons, top-error records, evidence checks and nine figures. The report command reads saved results without training. No source CSVs or old experiment artifacts were replaced.


## Dates, sample counts and target audit

| batch | split | samples | as_of_start | as_of_end | target_start | target_end | target_variance | recorded_targets | imputed_targets | inserted_targets |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| heap_1 | train | 54 | 2023-09-05 | 2023-11-18 | 2023-09-06 | 2023-11-19 | 2.061728 | 54.000000 | 0.000000 | 0.000000 |
| heap_1 | validation | 11 | 2023-11-20 | 2023-12-03 | 2023-11-21 | 2023-12-04 | 0.925620 | 11.000000 | 0.000000 | 0.000000 |
| heap_1 | test | 13 | 2023-12-05 | 2023-12-20 | — | — | — | — | — | — |
| heap_2 | train | 111 | 2023-09-05 | 2024-02-17 | 2023-09-06 | 2024-02-18 | 2.697995 | 111.000000 | 0.000000 | 0.000000 |
| heap_2 | validation | 23 | 2024-02-19 | 2024-03-21 | 2024-02-20 | 2024-03-22 | 1.274102 | 23.000000 | 0.000000 | 0.000000 |
| heap_2 | test | 24 | 2024-03-23 | 2024-04-21 | — | — | — | — | — | — |
| heap_3 | train | 173 | 2023-09-05 | 2024-09-20 | 2023-09-06 | 2024-09-21 | 3.036052 | 173.000000 | 0.000000 | 0.000000 |
| heap_3 | validation | 37 | 2024-09-22 | 2024-11-02 | 2024-09-23 | 2024-11-03 | 0.566837 | 37.000000 | 0.000000 | 0.000000 |
| heap_3 | test | 38 | 2024-11-04 | 2024-12-18 | — | — | — | — | — | — |
| heap_4 | train | 236 | 2023-09-05 | 2024-12-01 | 2023-09-06 | 2024-12-02 | 2.683047 | 236.000000 | 0.000000 | 0.000000 |
| heap_4 | validation | 50 | 2024-12-04 | 2025-02-17 | 2024-12-05 | 2025-02-18 | 0.867600 | 50.000000 | 0.000000 | 0.000000 |
| heap_4 | test | 52 | 2025-02-19 | 2025-04-23 | — | — | — | — | — | — |
| heap_5 | train | 307 | 2023-09-05 | 2025-03-11 | 2023-09-06 | 2025-03-12 | 2.449257 | 307.000000 | 0.000000 | 0.000000 |
| heap_5 | validation | 65 | 2025-03-13 | 2026-02-09 | 2025-03-14 | 2026-02-10 | 2.254675 | 65.000000 | 0.000000 | 0.000000 |
| heap_5 | test | 67 | 2026-02-11 | 2026-04-23 | — | — | — | — | — | — |
| stack_1 | train | 111 | 2023-09-05 | 2024-02-17 | 2023-09-06 | 2024-02-18 | 2.697995 | 111.000000 | 0.000000 | 0.000000 |
| stack_1 | validation | 23 | 2024-02-19 | 2024-03-21 | 2024-02-20 | 2024-03-22 | 1.274102 | 23.000000 | 0.000000 | 0.000000 |
| stack_1 | test | 24 | 2024-03-23 | 2024-04-21 | — | — | — | — | — | — |
| stack_2 | train | 118 | 2024-01-08 | 2024-10-17 | 2024-01-09 | 2024-10-18 | 2.880207 | 118.000000 | 0.000000 | 0.000000 |
| stack_2 | validation | 24 | 2024-10-20 | 2024-11-14 | 2024-10-21 | 2024-11-15 | 0.567708 | 24.000000 | 0.000000 | 0.000000 |
| stack_2 | test | 27 | 2024-11-16 | 2024-12-18 | — | — | — | — | — | — |
| stack_3 | train | 124 | 2024-09-03 | 2025-02-14 | 2024-09-04 | 2025-02-15 | 1.599636 | 124.000000 | 0.000000 | 0.000000 |
| stack_3 | validation | 26 | 2025-02-16 | 2025-03-16 | 2025-02-17 | 2025-03-17 | 0.486686 | 26.000000 | 0.000000 | 0.000000 |
| stack_3 | test | 28 | 2025-03-18 | 2025-04-23 | — | — | — | — | — | — |
| stack_4 | train | 133 | 2025-01-06 | 2026-02-18 | 2025-01-07 | 2026-02-19 | 1.934649 | 133.000000 | 0.000000 | 0.000000 |
| stack_4 | validation | 27 | 2026-02-20 | 2026-03-20 | 2026-02-21 | 2026-03-21 | 1.728395 | 27.000000 | 0.000000 | 0.000000 |
| stack_4 | test | 30 | 2026-03-23 | 2026-04-23 | — | — | — | — | — | — |

| batch | eligible_rows | purged_rows |
| --- | --- | --- |
| heap_1 | 79 | 1 |
| heap_2 | 160 | 2 |
| heap_3 | 249 | 1 |
| heap_4 | 340 | 2 |
| heap_5 | 441 | 2 |
| stack_1 | 160 | 2 |
| stack_2 | 170 | 1 |
| stack_3 | 180 | 2 |
| stack_4 | 192 | 2 |

Test cells in the target-summary columns are intentionally absent. Training/validation targets are recorded and never imputed/inserted.

## Heap batch 1

Validation target variance: 0.925620; n=11. Lowest numerical validation MAE: Linear Regression (0.864463). This is a per-period description, not deployment model selection. Negative MAE-minus-persistence favors the fitted model.

| model | status | train_samples | validation_samples | train_mae | train_rmse | train_r2 | validation_mae | validation_rmse | validation_r2 | validation_minus_training_mae | validation_mae_minus_persistence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear_regression | completed | 54 | 11 | 0.799026 | 1.028364 | 0.487065 | 0.864463 | 1.122716 | -0.361782 | 0.065436 | -0.226447 |
| random_forest | completed | 54 | 11 | 0.324815 | 0.443145 | 0.904751 | 1.125455 | 1.277668 | -0.763614 | 0.800640 | 0.034545 |
| xgboost | completed | 54 | 11 | 0.000489 | 0.000701 | 1.000000 | 1.496871 | 1.686403 | -2.072487 | 1.496382 | 0.405962 |
| persistence | completed | 0 | 11 | — | — | — | 1.090909 | 1.206045 | -0.571429 | — | 0.000000 |

Largest absolute validation error per estimator:

| model | date | target_date | actual | predicted | residual |
| --- | --- | --- | --- | --- | --- |
| xgboost | 2023-12-02 00:00:00 | 2023-12-03 00:00:00 | 5.000000 | 2.235886 | 2.764114 |
| linear_regression | 2023-11-27 00:00:00 | 2023-11-28 00:00:00 | 5.000000 | 2.640332 | 2.359668 |
| random_forest | 2023-11-24 00:00:00 | 2023-11-25 00:00:00 | 3.000000 | 5.160000 | -2.160000 |
| persistence | 2023-11-28 00:00:00 | 2023-11-29 00:00:00 | 3.000000 | 5.000000 | -2.000000 |

Positive residual means underprediction. Each model/persistence row uses exactly the same dates and recorded targets.

## Heap batch 2

Validation target variance: 1.274102; n=23. Lowest numerical validation MAE: Linear Regression (1.080394). This is a per-period description, not deployment model selection. Negative MAE-minus-persistence favors the fitted model.

| model | status | train_samples | validation_samples | train_mae | train_rmse | train_r2 | validation_mae | validation_rmse | validation_r2 | validation_minus_training_mae | validation_mae_minus_persistence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear_regression | completed | 111 | 23 | 0.841307 | 1.083366 | 0.564980 | 1.080394 | 1.388190 | -0.512494 | 0.239087 | -0.136997 |
| random_forest | completed | 111 | 23 | 0.333694 | 0.423999 | 0.933367 | 1.159565 | 1.464919 | -0.684313 | 0.825872 | -0.057826 |
| xgboost | completed | 111 | 23 | 0.000521 | 0.000721 | 1.000000 | 1.268780 | 1.634745 | -1.097469 | 1.268259 | 0.051389 |
| persistence | completed | 0 | 23 | — | — | — | 1.217391 | 1.532262 | -0.842730 | — | 0.000000 |

Largest absolute validation error per estimator:

| model | date | target_date | actual | predicted | residual |
| --- | --- | --- | --- | --- | --- |
| xgboost | 2024-02-25 00:00:00 | 2024-02-26 00:00:00 | 8.000000 | 3.173248 | 4.826752 |
| random_forest | 2024-02-25 00:00:00 | 2024-02-26 00:00:00 | 8.000000 | 3.760000 | 4.240000 |
| persistence | 2024-02-25 00:00:00 | 2024-02-26 00:00:00 | 8.000000 | 4.000000 | 4.000000 |
| linear_regression | 2024-02-25 00:00:00 | 2024-02-26 00:00:00 | 8.000000 | 4.030910 | 3.969090 |

Positive residual means underprediction. Each model/persistence row uses exactly the same dates and recorded targets.

## Heap batch 3

Validation target variance: 0.566837; n=37. Lowest numerical validation MAE: Random Forest (0.603243). This is a per-period description, not deployment model selection. Negative MAE-minus-persistence favors the fitted model.

| model | status | train_samples | validation_samples | train_mae | train_rmse | train_r2 | validation_mae | validation_rmse | validation_r2 | validation_minus_training_mae | validation_mae_minus_persistence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear_regression | completed | 173 | 37 | 0.865212 | 1.129614 | 0.579708 | 0.644315 | 0.792752 | -0.108706 | -0.220897 | -0.004334 |
| random_forest | completed | 173 | 37 | 0.368266 | 0.480474 | 0.923962 | 0.603243 | 0.770339 | -0.046900 | 0.234977 | -0.045405 |
| xgboost | completed | 173 | 37 | 0.000745 | 0.001079 | 1.000000 | 0.823537 | 1.050368 | -0.946367 | 0.822792 | 0.174888 |
| persistence | completed | 0 | 37 | — | — | — | 0.648649 | 0.958603 | -0.621134 | — | 0.000000 |

Largest absolute validation error per estimator:

| model | date | target_date | actual | predicted | residual |
| --- | --- | --- | --- | --- | --- |
| linear_regression | 2024-10-20 00:00:00 | 2024-10-21 00:00:00 | 5.000000 | 2.727486 | 2.272514 |
| xgboost | 2024-11-01 00:00:00 | 2024-11-02 00:00:00 | 2.000000 | 4.196251 | -2.196251 |
| persistence | 2024-10-21 00:00:00 | 2024-10-22 00:00:00 | 3.000000 | 5.000000 | -2.000000 |
| random_forest | 2024-10-06 00:00:00 | 2024-10-07 00:00:00 | 4.000000 | 2.160000 | 1.840000 |

Positive residual means underprediction. Each model/persistence row uses exactly the same dates and recorded targets.

## Heap batch 4

Validation target variance: 0.867600; n=50. Lowest numerical validation MAE: Persistence (0.540000). This is a per-period description, not deployment model selection. Negative MAE-minus-persistence favors the fitted model.

| model | status | train_samples | validation_samples | train_mae | train_rmse | train_r2 | validation_mae | validation_rmse | validation_r2 | validation_minus_training_mae | validation_mae_minus_persistence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear_regression | completed | 236 | 50 | 0.794840 | 1.037542 | 0.598779 | 0.701046 | 0.853644 | 0.160088 | -0.093795 | 0.161046 |
| random_forest | completed | 236 | 50 | 0.338771 | 0.450932 | 0.924213 | 0.654200 | 0.778657 | 0.301169 | 0.315429 | 0.114200 |
| xgboost | completed | 236 | 50 | 0.000711 | 0.001095 | 1.000000 | 0.650569 | 0.836145 | 0.194169 | 0.649858 | 0.110569 |
| persistence | completed | 0 | 50 | — | — | — | 0.540000 | 0.734847 | 0.377593 | — | 0.000000 |

Largest absolute validation error per estimator:

| model | date | target_date | actual | predicted | residual |
| --- | --- | --- | --- | --- | --- |
| xgboost | 2024-12-13 00:00:00 | 2024-12-14 00:00:00 | 7.000000 | 4.716884 | 2.283116 |
| linear_regression | 2024-12-11 00:00:00 | 2024-12-12 00:00:00 | 7.000000 | 5.034448 | 1.965552 |
| random_forest | 2025-02-09 00:00:00 | 2025-02-10 00:00:00 | 6.000000 | 4.050000 | 1.950000 |
| persistence | 2025-02-16 00:00:00 | 2025-02-17 00:00:00 | 5.000000 | 4.000000 | 1.000000 |

Positive residual means underprediction. Each model/persistence row uses exactly the same dates and recorded targets.

## Heap batch 5

Validation target variance: 2.254675; n=65. Lowest numerical validation MAE: Persistence (0.584615). This is a per-period description, not deployment model selection. Negative MAE-minus-persistence favors the fitted model.

| model | status | train_samples | validation_samples | train_mae | train_rmse | train_r2 | validation_mae | validation_rmse | validation_r2 | validation_minus_training_mae | validation_mae_minus_persistence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear_regression | completed | 307 | 65 | 0.748811 | 0.980812 | 0.607231 | 0.664187 | 0.812237 | 0.707395 | -0.084624 | 0.079572 |
| random_forest | completed | 307 | 65 | 0.308143 | 0.411456 | 0.930879 | 1.008923 | 1.313788 | 0.234462 | 0.700780 | 0.424308 |
| xgboost | completed | 307 | 65 | 0.001496 | 0.002188 | 0.999998 | 1.250376 | 1.639752 | -0.192539 | 1.248879 | 0.665760 |
| persistence | completed | 0 | 65 | — | — | — | 0.584615 | 0.894427 | 0.645182 | — | 0.000000 |

Largest absolute validation error per estimator:

| model | date | target_date | actual | predicted | residual |
| --- | --- | --- | --- | --- | --- |
| xgboost | 2025-04-14 00:00:00 | 2025-04-15 00:00:00 | 10.000000 | 5.529810 | 4.470190 |
| random_forest | 2025-04-14 00:00:00 | 2025-04-15 00:00:00 | 10.000000 | 6.760000 | 3.240000 |
| linear_regression | 2025-04-05 00:00:00 | 2025-04-06 00:00:00 | 8.000000 | 5.998285 | 2.001715 |
| persistence | 2025-04-03 00:00:00 | 2025-04-04 00:00:00 | 6.000000 | 8.000000 | -2.000000 |

Positive residual means underprediction. Each model/persistence row uses exactly the same dates and recorded targets.

## Stack batch 1

Validation target variance: 1.274102; n=23. Lowest numerical validation MAE: Linear Regression (1.080394). This is a per-period description, not deployment model selection. Negative MAE-minus-persistence favors the fitted model.

| model | status | train_samples | validation_samples | train_mae | train_rmse | train_r2 | validation_mae | validation_rmse | validation_r2 | validation_minus_training_mae | validation_mae_minus_persistence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear_regression | completed | 111 | 23 | 0.841307 | 1.083366 | 0.564980 | 1.080394 | 1.388190 | -0.512494 | 0.239087 | -0.136997 |
| random_forest | completed | 111 | 23 | 0.333694 | 0.423999 | 0.933367 | 1.159565 | 1.464919 | -0.684313 | 0.825872 | -0.057826 |
| xgboost | completed | 111 | 23 | 0.000521 | 0.000721 | 1.000000 | 1.268780 | 1.634745 | -1.097469 | 1.268259 | 0.051389 |
| persistence | completed | 0 | 23 | — | — | — | 1.217391 | 1.532262 | -0.842730 | — | 0.000000 |

Largest absolute validation error per estimator:

| model | date | target_date | actual | predicted | residual |
| --- | --- | --- | --- | --- | --- |
| xgboost | 2024-02-25 00:00:00 | 2024-02-26 00:00:00 | 8.000000 | 3.173248 | 4.826752 |
| random_forest | 2024-02-25 00:00:00 | 2024-02-26 00:00:00 | 8.000000 | 3.760000 | 4.240000 |
| persistence | 2024-02-25 00:00:00 | 2024-02-26 00:00:00 | 8.000000 | 4.000000 | 4.000000 |
| linear_regression | 2024-02-25 00:00:00 | 2024-02-26 00:00:00 | 8.000000 | 4.030910 | 3.969090 |

Positive residual means underprediction. Each model/persistence row uses exactly the same dates and recorded targets.

## Stack batch 2

Validation target variance: 0.567708; n=24. Lowest numerical validation MAE: Linear Regression (0.589876). This is a per-period description, not deployment model selection. Negative MAE-minus-persistence favors the fitted model.

| model | status | train_samples | validation_samples | train_mae | train_rmse | train_r2 | validation_mae | validation_rmse | validation_r2 | validation_minus_training_mae | validation_mae_minus_persistence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear_regression | completed | 118 | 24 | 0.818173 | 1.030850 | 0.631050 | 0.589876 | 0.742465 | 0.028984 | -0.228297 | -0.160124 |
| random_forest | completed | 118 | 24 | 0.319576 | 0.432067 | 0.935184 | 0.747917 | 0.864839 | -0.317483 | 0.428340 | -0.002083 |
| xgboost | completed | 118 | 24 | 0.000678 | 0.000941 | 1.000000 | 0.766830 | 1.008041 | -0.789911 | 0.766152 | 0.016830 |
| persistence | completed | 0 | 24 | — | — | — | 0.750000 | 0.957427 | -0.614679 | — | 0.000000 |

Largest absolute validation error per estimator:

| model | date | target_date | actual | predicted | residual |
| --- | --- | --- | --- | --- | --- |
| xgboost | 2024-11-05 00:00:00 | 2024-11-06 00:00:00 | 4.000000 | 1.678618 | 2.321382 |
| persistence | 2024-10-21 00:00:00 | 2024-10-22 00:00:00 | 3.000000 | 5.000000 | -2.000000 |
| random_forest | 2024-11-05 00:00:00 | 2024-11-06 00:00:00 | 4.000000 | 2.080000 | 1.920000 |
| linear_regression | 2024-10-20 00:00:00 | 2024-10-21 00:00:00 | 5.000000 | 3.425008 | 1.574992 |

Positive residual means underprediction. Each model/persistence row uses exactly the same dates and recorded targets.

## Stack batch 3

Validation target variance: 0.486686; n=26. Lowest numerical validation MAE: Persistence (0.576923). This is a per-period description, not deployment model selection. Negative MAE-minus-persistence favors the fitted model.

| model | status | train_samples | validation_samples | train_mae | train_rmse | train_r2 | validation_mae | validation_rmse | validation_r2 | validation_minus_training_mae | validation_mae_minus_persistence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear_regression | completed | 124 | 26 | 0.524215 | 0.660714 | 0.727098 | 0.602717 | 0.751490 | -0.160373 | 0.078502 | 0.025794 |
| random_forest | completed | 124 | 26 | 0.227500 | 0.277824 | 0.951748 | 0.790769 | 0.960861 | -0.897020 | 0.563269 | 0.213846 |
| xgboost | completed | 124 | 26 | 0.000645 | 0.000879 | 1.000000 | 0.658190 | 0.816643 | -0.370299 | 0.657545 | 0.081267 |
| persistence | completed | 0 | 26 | — | — | — | 0.576923 | 0.808608 | -0.343465 | — | 0.000000 |

Largest absolute validation error per estimator:

| model | date | target_date | actual | predicted | residual |
| --- | --- | --- | --- | --- | --- |
| random_forest | 2025-03-16 00:00:00 | 2025-03-17 00:00:00 | 7.000000 | 4.730000 | 2.270000 |
| persistence | 2025-02-22 00:00:00 | 2025-02-23 00:00:00 | 7.000000 | 5.000000 | 2.000000 |
| xgboost | 2025-03-16 00:00:00 | 2025-03-17 00:00:00 | 7.000000 | 5.019639 | 1.980361 |
| linear_regression | 2025-02-22 00:00:00 | 2025-02-23 00:00:00 | 7.000000 | 5.515099 | 1.484901 |

Positive residual means underprediction. Each model/persistence row uses exactly the same dates and recorded targets.

## Stack batch 4

Validation target variance: 1.728395; n=27. Lowest numerical validation MAE: Linear Regression (0.898595). This is a per-period description, not deployment model selection. Negative MAE-minus-persistence favors the fitted model.

| model | status | train_samples | validation_samples | train_mae | train_rmse | train_r2 | validation_mae | validation_rmse | validation_r2 | validation_minus_training_mae | validation_mae_minus_persistence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| linear_regression | completed | 133 | 27 | 0.563994 | 0.695594 | 0.749902 | 0.898595 | 1.179577 | 0.194974 | 0.334601 | -0.027331 |
| random_forest | completed | 133 | 27 | 0.252105 | 0.317825 | 0.947788 | 1.040370 | 1.342922 | -0.043419 | 0.788265 | 0.114444 |
| xgboost | completed | 133 | 27 | 0.000622 | 0.000891 | 1.000000 | 0.899222 | 1.166033 | 0.213355 | 0.898601 | -0.026704 |
| persistence | completed | 0 | 27 | — | — | — | 0.925926 | 1.170628 | 0.207143 | — | 0.000000 |

Largest absolute validation error per estimator:

| model | date | target_date | actual | predicted | residual |
| --- | --- | --- | --- | --- | --- |
| xgboost | 2026-03-06 00:00:00 | 2026-03-07 00:00:00 | 5.000000 | 8.190515 | -3.190515 |
| linear_regression | 2026-03-16 00:00:00 | 2026-03-17 00:00:00 | 10.000000 | 6.840356 | 3.159644 |
| random_forest | 2026-03-16 00:00:00 | 2026-03-17 00:00:00 | 10.000000 | 6.930000 | 3.070000 |
| persistence | 2026-02-21 00:00:00 | 2026-02-22 00:00:00 | 6.000000 | 4.000000 | 2.000000 |

Positive residual means underprediction. Each model/persistence row uses exactly the same dates and recorded targets.

## Evidence and limits

**Persistence:** 16 of 27 fitted-model/batch comparisons have higher validation MAE than persistence. These counts are descriptive, not independent trials: Heap 2 and Stack 1 repeat the same history and results. Persistence has the lowest MAE across all four candidates in Heap 4, Heap 5 and Stack 3. Linear Regression is close to persistence in Heap 3 and close to XGBoost in Stack 4; small differences on small validation samples do not establish a reliable advantage.

**Training versus validation:** XGBoost training MAE is below 0.002 on every batch, whereas its validation MAE ranges from 0.650569 to 1.496871. Random Forest also shows substantial training/validation gaps. These patterns are consistent with high fitting capacity on a small dependent sample; no tuning/ablation was run to establish a cause. Some Linear Regression validation periods are easier than its training periods, so a negative gap alone does not prove unusual model quality.

**R²:** 19 fitted-model/batch validation values are negative, meaning squared error exceeds the validation-mean reference on those periods. This is not the same comparison as persistence. Read R² alongside MAE/RMSE and each period's target variance. No R² values are averaged into a headline score.

**Large errors:** the largest fitted-model absolute error is 4.826752 points: Stack 1, XGBoost, as-of 2024-02-25, target 2024-02-26, actual 8.000000, prediction 3.173248. Top-three errors per model/batch are saved in CSV. RMSE emphasizes these large misses; the residual plots show their dates and signs. Abrupt rating changes, small samples, older-history mismatch and correlated wellness features are possible explanations, not demonstrated causes.

**Comparability:** these future-target results must not be interpreted as a direct accuracy drop from the old contaminated same-day task. The target, valid rows, available features and validation periods differ. No artificial all-zero gap validation period is present in this new dataset. The source ratings still have unknown real/synthetic provenance.

**Split limitations:** within-batch horizon checks passed, but 30 date-only cross-batch reserved-test/use relationships are listed in `cross_batch_overlaps.csv`. Each batch's test split was never explicitly scored, while some of its dates may be train/validation dates in another overlapping batch. This run does not establish a globally untouched final holdout. No final test claim or deployment winner is justified.

**Recommended next experiment:** establish source-rating provenance and freeze a single global holdout with common walk-forward validation dates for selected Heap/Stack history comparisons. Keep persistence and a simple linear baseline; assess consistency of paired improvements before changing estimator capacity. Any narrow capacity tuning should follow that controlled evaluation. No follow-up experiment ran here.

