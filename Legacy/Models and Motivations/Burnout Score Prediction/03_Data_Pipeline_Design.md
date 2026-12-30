# Batch generation and missing-value validation

This is the Markdown companion to `03_Data_Pipeline_Design.ipynb`. It records the implemented missing-value correction following the first baseline pass.

## Where the correction belongs

Apply the empty-window rule during feature generation in `Data Processing/Data/Data_FeaTuring.py`, before saving Heap/Stack CSVs. `getAveragePriority` and `getMaxPriority` now return 0 for an empty upcoming window. `getCoursePriorityLoad` already multiplies course count by the average, so it consequently becomes 0 too. The two functions still return `None` when tasks exist but no priority is numeric. No generic imputer, forward-fill of task features, target shift, or new model feature was added.

Only rating moving averages depend on past ratings; they accept partial history and include today. The task/priority features depend on known upcoming due dates. The complete per-feature policy and exact affected dates are in [01_Burnout_Feature_Design.md](01_Burnout_Feature_Design.md).

Existing data flow remains: read semester ratings/tasks → existing rating cleaning → per-day feature construction → chronological cumulative Heap / adjacent-pair Stack histories with existing synthetic gap defaults → validate all 23 inputs → save batches. Training still reads saved CSVs and uses its existing chronological 70/15/15 split. Rating cleaning and synthetic gap labels are not redesigned in this change.

## Automation and checks

`Semester_HeapAndStack.py` now validates the required 23 feature columns before exporting a batch group. Unexpected missing, nonnumeric, or infinite inputs raise an error naming the batch, feature, and dates. No target values are filled by that validator. The whole group is checked before any group files are overwritten. Missing initial mood, invalid source priorities, or similar unexpected problems remain visible rather than being disguised as zero workload.

Run the audited regeneration from the repository root in PowerShell:

```powershell
.\.venv\Scripts\python.exe -B "Models and Motivations/Data Processing/Data/audit_feature_missingness.py" --apply
```

Without `--apply`, the command checks the reconstruction and writes an audit report without replacing the batch CSVs. The usual generator also uses the corrected formulas and validation:

```powershell
.\.venv\Scripts\python.exe -B "Models and Motivations/Data Processing/Data/Semester_HeapAndStack.py"
```

The audit checks every feature on every regenerated row. It also exercises partial first-day history, missing calendar days, exclusion of future ratings, due-date window boundaries, cancelled tasks, no-exam sentinels, empty workload and unknown-priority behavior. Every changed data cell must have been missing in the initial batches, belong to the three approved workload fields, become zero, and correspond to an actually empty source-task window. All other numeric values, target values, dates, row counts, column order and batch membership must agree with the original batches. A source-data change beyond this correction intentionally requires a separate review rather than passing this comparison automatically.

The machine-readable report is `Data Processing/Data/feature_missingness_audit.json`. It records per-feature before/after missing counts, exact filled cells, checksums and validation status. This is a feature/data audit; it performs no fitting, prediction, metric calculation, or test-set scoring.

## Preserve the initial experiment

Before replacing any batch CSV, the audited regeneration keeps byte-for-byte initial files in `baseline_initial_inputs/Batches` beside the validation notebook. It does not overwrite that snapshot on later runs. `04_Testing_and_Validation.ipynb` remains the initial, pre-correction experiment and uses the preserved batch snapshot for its audit/persistence cells and optional reproduction. Its recorded failures and model metrics must not be replaced with corrected-data results.

| Batch | Rows with three blanks in initial files | Cells corrected |
|---|---:|---:|
| Heap 1 | 0 | 0 |
| Heap 2 | 0 | 0 |
| Heap 3 | 8 | 24 |
| Heap 4 | 9 | 27 |
| Heap 5 | 14 | 42 |
| Stack 1 | 0 | 0 |
| Stack 2 | 8 | 24 |
| Stack 3 | 9 | 27 |
| Stack 4 | 6 | 18 |

There are 54 affected batch rows and 162 filled cells, representing 14 distinct calendar dates repeated in overlapping batches. After correction all 23 feature columns should be finite in all nine supplied batches. Rewriting generated CSVs may also normalize float formatting; the audit checks numeric equality for nonmissing values rather than requiring identical CSV text.

The correction applies consistently to generated feature rows, including held-out periods, but does not inspect test prediction errors or change test labels/splits. No new training experiment or W&B run is part of this update. The baseline methodological limitations and the need for a globally consistent final holdout still apply.
