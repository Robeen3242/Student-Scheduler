# Feature windows and missing-value policy

This is the Markdown companion to `01_Burnout_Feature_Design.ipynb`. The notebook retains the earlier design discussion. This update documents the implemented feature formulas and the correction following the initial baseline experiment.

## Why the blanks appeared

Missing history is not the cause of the observed priority-feature blanks. All 14 distinct affected dates have **zero noncancelled task/exam occurrences due from t through t + 7 days**. The feature functions previously returned `None` for an empty window, creating CSV blanks in `avgppt7`, `max_priority7`, and `course_priority_load7`.

Recommendation implemented: encode these three values as **0 only for an empty upcoming workload window**. Here zero means no scheduled priority load; it is an explicit encoding convention for otherwise undefined empty-set averages/maxima. Do not carry yesterday's priority into a date with no upcoming work. Do not fill every missing feature with zero.

An existing task with an unknown priority is a different condition. Average/max/load still return missing when the nonempty window contains no valid numeric priorities; export validation rejects the resulting missing input. Existing partial-priority handling (ignoring invalid entries for average/max and treating them as zero in sums) is unchanged; supplied task CSV priorities are checked by the audit. Missing schedule coverage cannot be inferred from an empty task window.

## Check of every model input

The 23 actual inputs are listed below. Windows are calendar-date based, not a fixed number of rows. All current rating inputs had finite moving averages before this change.

| Feature | Information window | Empty/short-window rule |
|---|---|---|
| `stress_wma_3` | t - 2 through t | Normalize over available rating rows; no padding |
| `stress_wma_7` | t - 6 through t | Same |
| `energy_wma_3` | t - 2 through t | Same |
| `energy_wma_7` | t - 6 through t | Same |
| `mood_wma_3` | t - 2 through t | Same |
| `mood_wma_7` | t - 6 through t | Same |
| `burnout_wma_3` | t - 2 through t | Same; contains today's burnout |
| `burnout_wma_7` | t - 6 through t | Same; contains today's burnout |
| `sleep_wma_3` | t - 2 through t | Normalize over available rating rows; no padding |
| `sleep_wma_7` | t - 6 through t | Same |
| `time_spent_wma_3` | t - 2 through t | Same |
| `time_spent_wma_7` | t - 6 through t | Same |
| `days_until_next_exam` | Earliest noncancelled exam on/after t | -1 if none; 0 means an exam today |
| `tasks_in3` | t through t + 3 inclusive, non-exams | 0 when none |
| `tasks_in7` | t through t + 7 inclusive, non-exams | 0 when none |
| `exams_in3` | t through t + 3 inclusive, exams | 0 when none |
| `exams_in7` | t through t + 7 inclusive, exams | 0 when none |
| `priority_sum7` | t through t + 7 inclusive, tasks and exams | 0 when none; existing invalid-priority coercion unchanged |
| `avgppt7` | Same upcoming window | **0 when empty**, missing if no valid priorities in a nonempty window |
| `max_priority7` | Same upcoming window | **0 when empty**, missing if no valid priorities in a nonempty window |
| `course_count` | Distinct valid course IDs in whole semester task file | 0 if no valid IDs; not a rolling-history statistic |
| `course_count7` | Distinct valid course IDs in upcoming seven-day window | 0 when none |
| `course_priority_load7` | `course_count7 * avgppt7` | **0 when empty**; propagate unknown average priority |

Weighted-average weight is `days - days_ago`. The first day with a usable rating is valid for both three- and seven-day averages: with only today's value v, `(days * v) / days = v`. Keep that row. Later averages use whatever dates exist within the window and their actual calendar-distance weights. They never use tomorrow's ratings. No additional rows need filling merely because three or seven earlier observations are unavailable.

If a rating window really has no usable data, do not synthesize a wellness zero. The existing cleaner forward-fills from earlier rating rows and uses selected first-row defaults (stress 0, burnout 0, energy 8, sleep 10, time_spent 0, break_day False). It has no initial mood fallback; an initially missing mood can still produce missing inputs, which export validation now rejects. All five supplied semester files have complete first rows, so this case did not cause the current failures. Changing wellness defaults is a separate decision.

## Exact rows to fill

Set all three empty-workload fields to zero on these dates, wherever they recur in Heap/Stack batches:

- Fall 2024: 2024-09-03, 2024-09-04, 2024-09-05, 2024-11-30, 2024-12-01, 2024-12-02, 2024-12-03, 2024-12-19.
- Winter 2025: 2025-04-25.
- Winter 2026: 2026-04-06, 2026-04-07, 2026-04-08, 2026-04-09, 2026-04-24.

No values are carried from past or future task windows. No first-semester rows are dropped. Cancelled tasks never contribute to upcoming counts/load. `break_day` is skipped by feature generation; `date` is split metadata and `burnout` is the current target, so none of these is an additional model input.

## Existing limitations retained

Inter-semester rows use the existing fixed synthetic defaults, including burnout 0; those assumptions are not measurements of wellness. Same-day target contamination through burnout averages, forward-filled burnout labels, unknown source-rating provenance, whole-semester course counts and historical schedule availability remain unresolved. This fill correction does not establish forecasting validity or alter future target definitions, split dates, model settings or baseline scores.
