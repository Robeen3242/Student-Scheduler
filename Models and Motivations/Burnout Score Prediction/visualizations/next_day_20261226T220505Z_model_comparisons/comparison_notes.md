# Visual model comparisons — saved next-day experiment

<!-- visual-model-comparisons:next_day_20261226T220505Z -->

Source: `Models and Motivations/Burnout Score Prediction/local_results/next_day_20261226T220505Z/metrics.csv`, `run_config.json`, and `validation_predictions.csv`. These figures reuse the recorded next-day run; **no models were retrained** and no test predictions were read or generated. All 36 validation metric records were recalculated from saved predictions, and dates, target dates, actual labels and sample counts match persistence within every batch.

**† Heap 2 and Stack 1 are duplicate evaluations:** their validation examples, predictions and training/validation metrics match for every model. Both remain visible for traceability, with matching shaded backgrounds. Other batches overlap too. There is no pooled headline score and no averaging of R² across batches.

Colors stay fixed: blue = Linear Regression, orange = Random Forest, green = XGBoost, gray = Persistence. Every batch label includes validation sample count `n`. The source ratings are recorded values of unknown real/synthetic provenance; these graphs do not establish real-world or cross-student performance.


## Compact validation metric table

Each model cell is **MAE / RMSE / R²**, rounded to three decimals; precise values remain in the saved CSV. MAE/RMSE are burnout points. R² is dimensionless; negative means worse squared error than the validation-mean reference, not necessarily worse than persistence.

| Batch | Validation n | Linear Regression: MAE / RMSE / R² | Random Forest: MAE / RMSE / R² | XGBoost: MAE / RMSE / R² | Persistence: MAE / RMSE / R² |
| --- | --- | --- | --- | --- | --- |
| Heap 1 | 11 | 0.864 / 1.123 / -0.362 | 1.125 / 1.278 / -0.764 | 1.497 / 1.686 / -2.072 | 1.091 / 1.206 / -0.571 |
| Heap 2 † | 23 | 1.080 / 1.388 / -0.512 | 1.160 / 1.465 / -0.684 | 1.269 / 1.635 / -1.097 | 1.217 / 1.532 / -0.843 |
| Heap 3 | 37 | 0.644 / 0.793 / -0.109 | 0.603 / 0.770 / -0.047 | 0.824 / 1.050 / -0.946 | 0.649 / 0.959 / -0.621 |
| Heap 4 | 50 | 0.701 / 0.854 / 0.160 | 0.654 / 0.779 / 0.301 | 0.651 / 0.836 / 0.194 | 0.540 / 0.735 / 0.378 |
| Heap 5 | 65 | 0.664 / 0.812 / 0.707 | 1.009 / 1.314 / 0.234 | 1.250 / 1.640 / -0.193 | 0.585 / 0.894 / 0.645 |
| Stack 1 † | 23 | 1.080 / 1.388 / -0.512 | 1.160 / 1.465 / -0.684 | 1.269 / 1.635 / -1.097 | 1.217 / 1.532 / -0.843 |
| Stack 2 | 24 | 0.590 / 0.742 / 0.029 | 0.748 / 0.865 / -0.317 | 0.767 / 1.008 / -0.790 | 0.750 / 0.957 / -0.615 |
| Stack 3 | 26 | 0.603 / 0.751 / -0.160 | 0.791 / 0.961 / -0.897 | 0.658 / 0.817 / -0.370 | 0.577 / 0.809 / -0.343 |
| Stack 4 | 27 | 0.899 / 1.180 / 0.195 | 1.040 / 1.343 / -0.043 | 0.899 / 1.166 / 0.213 | 0.926 / 1.171 / 0.207 |

† Heap 2 = Stack 1; this duplicated result must not be counted as independent support.

## What these results show

- **MAE leaders vary by period.** Linear Regression is lowest in Heap 1, Heap 2, Stack 1, Stack 2 and Stack 4; Random Forest is lowest in Heap 3. Persistence is lowest in Heap 4, Heap 5 and Stack 3. Heap 2/Stack 1 repeat the same result, so this list is not a count of independent wins.
- **Metric choice matters.** In Heap 5, Linear Regression has higher MAE than persistence (0.664 vs 0.585), but lower RMSE (0.812 vs 0.894) and higher R² (0.707 vs 0.645). Its average absolute error is worse while its squared-error performance is better. In Stack 4, Linear Regression and XGBoost have almost identical MAE (both round to 0.899), with XGBoost slightly better on RMSE.
- **XGBoost has a substantial fitting gap.** Its training MAE is below 0.002 in every batch, whereas validation MAE is approximately 0.651–1.497. The paired plot makes this visible. Random Forest also has large positive training/validation gaps. This is consistent with high fitting capacity on a small time-dependent sample; it does not establish the cause without controlled follow-up.
- **Persistence is a meaningful benchmark.** XGBoost's Heap 5 MAE is about 114% higher than persistence. Conversely, Linear Regression's improvement in Heap 3 is only about 0.7%, and Random Forest's Stack 2 improvement is about 0.3%. Such small differences on limited validation samples do not demonstrate a stable advantage.
- **No overall deployment winner is established.** Validation n ranges from 11 to 65, histories overlap, and source provenance is unverified. Use these paired period-level comparisons to plan a common chronological evaluation and globally frozen holdout; do not turn them into an averaged headline R² or claim statistical significance. No tuning, final test evaluation or follow-up experiment was performed here.


## Reproduction

Run from the repository root, choosing a fresh output directory:

```powershell
.\.venv\Scripts\python.exe -B "Models and Motivations/Burnout Score Prediction/Models/compare_next_day.py" --run-dir "Models and Motivations/Burnout Score Prediction/local_results/next_day_20261226T220505Z" --output-dir "Models and Motivations/Burnout Score Prediction/visualizations/next_day_comparison_reproduction"
```

Figures, compact/precise tables and checks from this pass are in `Models and Motivations/Burnout Score Prediction/visualizations/next_day_20261226T220505Z_model_comparisons/`. The command reads saved results only. Add `--append-notebook` with a notebook path to append the section once; duplicate sections are rejected.