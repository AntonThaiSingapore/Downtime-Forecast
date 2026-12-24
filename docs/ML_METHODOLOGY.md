# Machine learning methodology

| Period in SGT | Decision |
| --- | --- |
| Through 31 Aug 2021 | Fit benchmarks and candidates on the observed training origins with complete in-partition labels |
| September 2021 | Select a model for each horizon using average precision and inspect target-duration sensitivity |
| 1–15 October 2021 | Fit sigmoid probability calibration on each selected model |
| 16–31 October 2021 | Compare a shared probability cutoff with separate machine cutoffs and freeze the alert policy |
| November–December 2021 | Evaluate the frozen models and alert policies on the independent test period |

The candidates include simple prior and current-disruption benchmarks, logistic regression, random forest, and XGBoost. Shared, pooled-with-machine-ID, and per-machine fits let the comparison test whether common patterns across machines improve the scores. The selected one-hour model is a pooled random forest with machine ID. The selected two-hour model is XGBoost fitted separately for each machine. [Training code](../src/machine_learning/train_models.py#L85) · [September comparison](../outputs/evaluation/stage_06_validation_metrics.csv)

Each row joins its horizon label to historical inputs on machine ID and origin. Transformations are fitted with training rows. The label calculation does not feed future coverage, future machine state, or eventual open-event duration to the feature builder. Fit the calibrator on early October with eligible windows ending within its slice. Use late October to examine origin-level F1 alongside alert-run workload and episode warnings. Freeze model, preprocessing, calibrator and cutoff before evaluating November–December. [Training join](../src/machine_learning/training_data.py#L45) · [Freeze and test functions](../src/machine_learning/validate_models.py#L165)

The probability is compared with its frozen cutoff using `probability >= cutoff`. Keep this probability threshold separate from the ten-minute outcome definition. The one-hour policy uses per-machine cutoffs and the two-hour policy uses a shared **0.427246** cutoff. Both policies use the 600-second outcome threshold. [Cutoff comparison](../outputs/evaluation/stage_07_policy_comparison.csv) · [Validation lesson](../learning/10_MODEL_VALIDATION.md)

SHAP contributions explain the calibrated score relative to a training-derived reference. The per-machine Isolation Forest uses scheduled training origins; its cutoff is checked on September data. The anomaly score describes unusual inputs and has its own scale. [Explainability code](../src/explainability/build_explanations.py#L81) · [Anomaly lesson](../learning/12_ANOMALY_DETECTION.md)
