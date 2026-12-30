# Feature-validation references

This directory holds historical supporting material. Active processing remains
in `Models and Motivations/Data Processing/data_processing/`; reusable validation
lives in its `validation/` subpackage. Tests remain in `tests/`, and generated
audit reports remain in `reports/`.

## Archived one-off helper

[`feature_finalize.py.txt`](feature_finalize.py.txt) preserves the exact original
bytes of the repository-root `.feature_finalize.py`. It is obsolete reference
text, not an executable entry point. It was inspected and archived without being
run or rewritten. Its SHA256 is:

```text
f2263d50160068fe84103fed8ed525995d4233701a2b092169411b2631dea48a
```

The original helper checked a specific historical correction: 162 missing cells
in `avgppt7`, `max_priority7`, and `course_priority_load7` became zero only for
empty upcoming-workload windows. It checked original/corrected CSV hashes,
compared feature-design and pipeline notebooks with Git HEAD, and executed
reporting cells to replace notebook outputs. Its final statement deletes its own
file with `Path(__file__).unlink()`.

Those assumptions belong to the old `Data/` layout and the old notebook locations
and cell counts. The helper is not imported by the active pipeline. Its paths,
notebook-writing logic and self-deletion statement are intentionally preserved
inside the `.txt` archive as historical evidence. Do not rename it to `.py` or
use it to refresh current notebooks.

## Reusable checks and current commands

- [`validation/audit.py`](../../Models%20and%20Motivations/Data%20Processing/data_processing/validation/audit.py)
  is the active reusable implementation. Its checks, correction scope, snapshot
  handling and CLI arguments are unchanged by this relocation. Without `--apply`
  it reconstructs and checks data, writing an audit report without replacing
  batches. A distinct `--output` path preserves an existing report.
- [`audit_features.py`](../../Models%20and%20Motivations/Data%20Processing/audit_features.py)
  remains the public audit command. `data_processing.audit` remains an import
  and module-command compatibility wrapper for the same implementation.
- [`generate_batches.py`](../../Models%20and%20Motivations/Data%20Processing/generate_batches.py)
  remains the generation entry point. Feature calculations, cleaning, labels,
  missing-value rules and Heap/Stack behavior are unchanged.
- The [data-processing guide](../../Models%20and%20Motivations/Data%20Processing/README.md)
  contains the existing commands, output destinations and integration checks.

The audit is specific to the original empty-workload correction and baseline
snapshot. It is not a general validator that accepts arbitrary feature changes.

## Historical investigation records retained in place

The following documents mix feature-design decisions with the earlier
missing-value investigation. They are preserved in `Legacy/` as source review
records rather than split, rewritten or relocated during this refactor:

- [Feature windows and missing-value policy](../../Legacy/Models%20and%20Motivations/Burnout%20Score%20Prediction/01_Burnout_Feature_Design.md)
- [Batch generation and missing-value validation](../../Legacy/Models%20and%20Motivations/Burnout%20Score%20Prediction/03_Data_Pipeline_Design.md)
- [Original and appended experiment notebook](../../Legacy/Models%20and%20Motivations/Burnout%20Score%20Prediction/04_Testing_and_Validation.ipynb)

Their old paths and commands describe their historical context. The current
guide above is the command reference. Existing notebook cells, outputs, baseline
snapshots, generated audit reports and experiment artifacts remain unchanged.
