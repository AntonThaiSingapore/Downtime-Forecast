# Frozen model validation

November–December 2021 independent fleet test. Both models scored **83,752 eligible machine-time origins**. Origin-level classification metrics use labeled windows only. December 1–10 is part of this test period. [Evaluation CSV](../outputs/evaluation/stage_07_test_metrics.csv)

| Horizon | Labeled | True positives | False positives | False negatives | True negatives | Precision | Recall | F1 | Average precision | Brier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 60 minutes | 83,696 | 43,037 | 19,805 | 2,498 | 18,356 | 68.48% | 94.51% | 79.42% | 0.819 | 0.169 |
| 120 minutes | 83,605 | 55,865 | 10,875 | 3,197 | 13,668 | 83.71% | 94.59% | 88.81% | 0.921 | 0.123 |

Precision is $TP/(TP+FP)$, recall is $TP/(TP+FN)$, and F1 is their harmonic mean. Average precision measures ordering across thresholds. Brier is the mean squared difference between probability and binary outcome. Each calculation uses the labels for that specific horizon. Positive outcomes account for 54.41% of the labeled one-hour origins and 70.64% of the labeled two-hour origins.

## Conditions at forecast time

| Cohort | 60-minute recall | 120-minute recall |
| --- | ---: | ---: |
| Already in unscheduled downtime or performance loss | 99.52% | 99.93% |
| Other observed state | 89.60% | 90.04% |
| Scheduled forecasts | 81.49% | 81.31% |
| Event-only forecasts | 97.98% | 98.71% |

The issue-state split separates forecasts issued during an existing disruption from those issued in other states. Alert runs and pre-episode warnings help assess the investigation burden and early-warning use case. [Cohort results](../outputs/evaluation/stage_07_test_metrics.csv)

| Horizon | Alert rows | Alert runs | False runs | Sustained episodes warned | Episode recall | Median lead time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 60 minutes | 62,882 | 2,731 | 1,430 | 1,059 / 1,162 | 91.14% | 44.3 min |
| 120 minutes | 66,857 | 1,582 | 556 | 1,115 / 1,162 | 95.96% | 103.5 min |

An alert run groups consecutive alert rows on the same machine. Lead time covers warned episodes. An origin with an unobserved outcome can still trigger an alert, but its classification outcome is unknown. The exclusions, cutoffs, and workload can be inspected directly. [Workload and lead time CSV](../outputs/evaluation/stage_07_test_workload.csv) · [Target exclusions](TARGET_DEFINITION.md) · [Cutoff comparison](../outputs/evaluation/stage_07_policy_comparison.csv)

The independent integration audit rebuilt both replay labels and recalculated the selected historical inputs for 13,587 replay origins. It reloaded both models and checked **27,174** saved forecasts. The validation data and saved test forecasts make it possible to reproduce precision without retraining. [Integration audit](../outputs/data_quality/stage_12_integration_audit.json) · [Independent practice](../learning/19_PRACTICAL_EXERCISES.md)
