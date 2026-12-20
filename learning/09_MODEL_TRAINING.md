# Stage 06 · Model training

## 1. What are we building?

We fitted classifiers that estimate whether a packaging machine will accumulate at least **600 seconds** of unscheduled downtime plus performance loss within the next **60 or 120 minutes**. A classifier learns from examples with known outcomes. The Stage 04 features describe the machine at issue time. The Stage 05 target records whether the outcome later occurred.

## 2. Why do we need it?

A forecast can rank machines for investigation before all their future downtime has accrued. We first need simple benchmarks so we can measure what a fitted model adds. A useful first question is whether the model beats the historical rate or just repeats the recent pattern.

## 3. What concept should I understand?

For one horizon, let \(X\) be the historical input table and \(y\) the binary outcome column. One row is one forecast origin. Training fits the parameters using earlier labeled rows. Inference applies those fitted parameters to a new row and produces a probability score.

### Two benchmarks

**Historical prevalence** is the fraction of all training outcomes that are positive. It returns that same probability for every machine and timestamp at the chosen horizon.

**Persistence** groups training rows by whether the immediately preceding window of the same length contained at least 600 seconds of disruption. It returns the training positive rate of the matching group. There is a separate group for unavailable history. An empty group uses the training fleet rate. The 600 seconds here describe recent behaviour. The target uses duration after issue time. [Benchmark code](../src/machine_learning/candidate_models.py#L37)

### Three fitted model families

| Model | How it learns | Small numerical example |
|---|---|---|
| Logistic regression | Adds each input times a fitted coefficient to an intercept, producing \(z\). The sigmoid \(1/(1+e^{-z})\) turns \(z\) into a probability. The training solver uses gradients to reduce log loss with an L2 penalty on large coefficients. | When \(z=0\), the score is 50%. When \(z\) is about 1.099, it is 75%. |
| Random forest | A decision tree splits examples into groups with more similar outcomes. This forest uses Gini impurity, \(1-p^2-(1-p)^2\) for two classes. Another common impurity measure is entropy, \(-\sum_c p_c\log_2(p_c)\). Bagging fits trees on bootstrapped rows with subsets of features and averages their probabilities. | A group with half positive rows has Gini 0.50. A group with 90% positives has Gini 0.18. If three trees score 0.60, 0.80 and 0.40, the forest score is 0.60. |
| XGBoost | Boosting adds one tree at a time to reduce the remaining error. The classifier uses gradients of the probability loss and searches for split points in feature bins. A learning rate controls each tree's step size. | If the current log-odds are 0 and a tree recommends a change of 2, a learning rate of 0.05 adds 0.10. The sigmoid of 0.10 is about 52.5%. |

**Hyperparameters** are settings chosen before fitting. Our first comparison fixes the settings for each family. Logistic regression uses \(C=1\) and up to 400 solver iterations. The forest uses 80 trees, depth at most 12, at least 50 rows in each leaf, and a 60% bootstrap draw for each tree. XGBoost uses 160 trees, depth at most 5, and learning rate 0.05 on CPU. Depth, regularization, and leaf size limit how closely a model can follow small patterns in training. The September comparison measures how these first settings generalize in time. [Candidate settings](../src/machine_learning/candidate_models.py#L23)

A model can underfit when it misses useful relationships. It can overfit when it learns details that repeat in training but fail to generalize. A simpler model makes stronger assumptions and often changes less across samples. A more flexible model can learn interactions and can also vary more when the training sample changes. Chronological comparison helps us assess that tradeoff.

## 4. Simple worked example

For the one-hour prevalence benchmark, **264,598 of 572,207** training windows were positive. The score is \(264{,}598/572{,}207=0.4624\). The one-hour persistence benchmark gives **24.25%** when the preceding hour had less than 10 minutes of disruption and **71.25%** when the hour reached 10 minutes. The corresponding two-hour scores are **25.66%** and **83.02%**. [Independent baseline SQL](../SQL/stage_06_examples.sql#L3)

At **00:45 SGT on September 1, 2021**, `s_1` was running and had accumulated **811.720 seconds** of disruption in the preceding hour. Its one-hour persistence score is 71.25%. The pooled logistic regression uses the full set of historical inputs and gives log-odds of **−0.148870**, or **46.29%** after applying the sigmoid. The outcome for that row was positive. One outcome is one observation for evaluation. We compare the scores across thousands of such forecasts to judge the method. [September forecast query](../SQL/stage_06_examples.sql#L29)

## 5. What code is in this stage?

| File and section | Role |
|---|---|
| [training_data.py · check_inputs](../src/machine_learning/training_data.py#L29) | Confirms the approved Stage 04 and Stage 05 files and target rules. |
| [training_data.py · load_development](../src/machine_learning/training_data.py#L45) | Joins on machine and origin, projects the historical inputs, verifies time bounds, and selects labeled training and September rows. |
| [candidate_models.py · make_pipeline](../src/machine_learning/candidate_models.py#L63) | Builds the preprocessing and classifier pipeline for one candidate. |
| [candidate_models.py · train_bundle](../src/machine_learning/candidate_models.py#L99) | Fits both benchmarks and the three arrangements for each model family. |
| [candidate_models.py · score_bundle](../src/machine_learning/candidate_models.py#L122) | Scores rows in their original order, including routing each machine to its own pipeline when needed. |
| [validation_metrics.py](../src/machine_learning/validation_metrics.py#L7) | Calculates ranking and probability metrics for the fleet and defined cohorts. |
| [train_models.py · run_training](../src/machine_learning/train_models.py#L85) | Runs both horizons, checks saved models, and publishes the measured outputs. |

## 6. How does the code work?

Each model starts with the same **12 historical inputs**. Current state and its elapsed time describe the machine now. Unscheduled downtime seconds and performance loss seconds over 15 and 60 minutes describe recent burden. Downtime starts and alarm activations over 60 minutes describe recent instability. The measured output rate, counter measurement time, latest reported speed, and its age describe the available production readings. [Exact input columns](../src/machine_learning/training_data.py#L13)

A scikit-learn **pipeline** keeps the fitted data transformations and classifier together. The numeric imputer learns the median from its training rows. A missing-value indicator records which entries needed a fill. One-hot encoding converts each known state or machine ID into a separate indicator column. Logistic regression also learns the training means and scales. When a validation row arrives, the pipeline applies those saved values to it. The outcome, future durations, and forecast timestamp are kept outside the model's historical input columns.

| Arrangement | How it uses machine identity |
|---|---|
| Pooled | One fleet model learns from all five machines with the shared historical inputs. |
| Pooled with machine ID | One fleet model learns from all five machines and also receives the ID as a category. |
| Per machine | Five separate models learn from their own machine's training rows. |

Each family fits \(1+1+5=7\) pipelines per horizon. Three families across both horizons give **42 fitted pipelines**. The five per-machine pipelines are scored as one arrangement. With two benchmarks, this gives 11 comparable scores for each labeled validation origin.

## 7. How can I run it myself?

Open the Ubuntu WSL terminal in VS Code and run from the project folder.

```bash
cd "/home/anton/Downtime Forecast"
.venv/bin/python -m src.machine_learning.train_models
.venv/bin/python -m unittest discover -s tests -v
```

The first command fits the models through August and scores September. The full run took about two minutes here using four threads. Expect `Training integrity: Pass`, `Validation scores: 835,186.`, and **40 passing tests**. The runner prints the horizon, family and machine as fits proceed.

For a shorter practice run of one horizon and one model family, write to a separate directory.

```bash
.venv/bin/python -m src.machine_learning.train_models \
  --horizons 60 --algorithms logistic_regression \
  --output-root /tmp/downtime-stage06-practice
```

This produces 37,996 one-hour validation origins with five scores each, or **189,980 score rows**. Try changing `C` in [MODEL_SETTINGS](../src/machine_learning/candidate_models.py#L23) for a practice experiment. Compare the resulting September scores and record the parameter you used.

If a source fingerprint differs, rebuild the [Stage 05 targets](08_TARGET_ENGINEERING.md) from the current features. The project's `.venv` uses verified links to local Conda packages in this workspace because the package index was unreachable. For a fresh environment with package-index access, install the pinned versions with `.venv/bin/python -m pip install -r requirements.txt`. [Requirements](../requirements.txt)

## 8. Where are the output files?

| File | What it contains |
|---|---|
| [60-minute model bundle](../models/stage_06/stage_06_models_60m.joblib) | Both benchmarks and the 21 fitted one-hour pipelines with their preprocessing. |
| [120-minute model bundle](../models/stage_06/stage_06_models_120m.joblib) | The same structure for the two-hour outcome. |
| [September validation scores](../outputs/predictions/stage_06_validation_predictions.parquet) | 835,186 probabilities and their origin keys, actual labels, issue state and trigger. Query them with DuckDB. |
| [Validation metrics](../outputs/evaluation/stage_06_validation_metrics.csv) | 330 rows covering the fleet and groups by machine, trigger and issue state. |
| [Training audit](../outputs/data_quality/stage_06_training_audit.json) | Source fingerprints, train and validation counts, baseline rates, settings, fit durations and artifact fingerprints. |

### September results

**Average precision** summarizes how well the model places positive outcomes early when forecasts are ranked by risk. Its constant-score benchmark equals the sample's positive share. **Brier score** is the mean of \((p-y)^2\) and is lower when probabilities are closer to the outcomes. The CSV also reports ROC AUC, which measures positive versus negative ranking, and log loss, which penalizes confident mistakes. Use the same horizon and sample for comparisons.

| Candidate | 60 min average precision | 60 min Brier | 120 min average precision | 120 min Brier |
|---|---:|---:|---:|---:|
| Historical prevalence | 0.5016 | 0.2515 | 0.6667 | 0.2261 |
| Persistence | 0.6290 | 0.2180 | 0.7864 | 0.1827 |
| Logistic regression · pooled | 0.7344 | 0.1883 | 0.8752 | 0.1462 |
| Logistic regression · pooled with machine ID | 0.7521 | 0.1820 | 0.8884 | 0.1395 |
| Logistic regression · per machine | 0.7614 | 0.1789 | 0.8930 | 0.1368 |
| Random forest · pooled | 0.7635 | 0.1757 | 0.8913 | 0.1334 |
| Random forest · pooled with machine ID | **0.7766** | 0.1712 | 0.8977 | 0.1295 |
| Random forest · per machine | 0.7745 | **0.1707** | 0.8983 | 0.1288 |
| XGBoost · pooled | 0.7655 | 0.1743 | 0.8931 | 0.1317 |
| XGBoost · pooled with machine ID | 0.7763 | 0.1717 | 0.8978 | 0.1301 |
| XGBoost · per machine | 0.7711 | 0.1712 | **0.9001** | **0.1277** |

The one-hour forest with machine ID leads on average precision by about 0.0003 over XGBoost with machine ID. The one-hour separate forests have the lowest Brier score. The separate two-hour XGBoost models lead on both measures. These are per-origin September results. Nearby origins can refer to the same interruption, so later alert evaluation will group related forecasts. [Validation metrics](../outputs/evaluation/stage_06_validation_metrics.csv)

The cohort rows help explain the fleet score. For example, the one-hour forest with machine ID had average precision **0.7547** on scheduled origins and **0.7775** on event origins. The positive shares there were **29.27%** and **62.88%**, respectively. A combined trigger contributes to both trigger comparisons and once to the fleet total. Use the issue-group rows to compare machines already in disruption with the other states.

## 9. How can I verify the results?

Run the four practice SQL statements from WSL.

```bash
.venv/bin/python - <<'PY'
from pathlib import Path
import duckdb

with duckdb.connect() as db:
    for statement in db.extract_statements(Path("SQL/stage_06_examples.sql").read_text()):
        print(db.execute(statement.query).fetchall())
PY
```

The queries recalculate both benchmarks from training labels, show a September forecast, and verify the Brier scores from the saved probabilities. An independent SQL aggregation sorted tied scores and matched the average precision of all **22 horizon–candidate pairs**. The runner also loaded each saved bundle and reproduced its scores on 15 validation origins per horizon.

To inspect the saved logistic calculation for the September `s_1` example, apply the stored transformations and weights.

```bash
.venv/bin/python - <<'PY'
import duckdb
import joblib
import numpy as np

bundle = joblib.load("models/stage_06/stage_06_models_60m.joblib")
with duckdb.connect() as db:
    row = db.execute("""
        SELECT * FROM read_parquet('data/features/stage_04_features.parquet')
        WHERE equipment_id = 's_1' AND origin_sgt = TIMESTAMP '2021-09-01 00:45:00'
    """).fetchdf()
model = bundle["models"]["logistic_regression"]["pooled"]
x = model.named_steps["preprocess"].transform(row[bundle["features"]])
classifier = model.named_steps["classifier"]
z = float(classifier.intercept_[0] + (x @ classifier.coef_[0])[0])
print(z, 1 / (1 + np.exp(-z)))
PY
```

Expect approximately `-0.14887024 0.46285102`.

## 10. What should I have learned?

You should be able to explain the difference between learning a historical base rate, fitting a weighted equation, averaging independent trees, and adding trees sequentially. You should also be able to trace one probability from an earlier model fit through its historical feature row, then compare it with a known September outcome.

## 11. Practical exercises

1. Calculate the 60- and 120-minute prevalence probabilities from the training counts in SQL example 1.
2. Explain which persistence group the September `s_1` forecast belongs to. Repeat for a previous window with exactly 600 seconds.
3. Run the saved logistic calculation. Apply the sigmoid to the printed log-odds and compare with the published probability.
4. Run the one-hour logistic practice build. Compare the average precision for the pooled models with and without machine ID.
5. Use SQL example 4 to identify the lowest one-hour Brier score. Compare that candidate with the best one-hour average precision.

### Suggested answers

1. The ratios are \(264{,}598/572{,}207=46.24\%\) and \(345{,}652/572{,}179=60.41\%\).
2. The previous hour contained 811.720 seconds, so it falls in the at-least-10-minutes group. Exactly 600 seconds enters the same group.
3. The log-odds are about −0.148870 and the sigmoid is 0.462851. Both agree with the September score in the Parquet.
4. The pooled logistic model has an average precision of 0.7344. Adding machine ID gives 0.7521 on the same September windows.
5. The per-machine random forest gives the lowest one-hour Brier score, 0.1707. The pooled random forest with machine ID gives the highest one-hour average precision, 0.7766. The measures evaluate different properties of the forecasts.

## 12. Technical interview preparation

**Why start with prevalence and persistence?** Prevalence measures what a constant forecast can accomplish. Persistence measures the signal from recent disruption. A more complex model has to show an improvement against both on the same chronological validation rows.

**How did you protect the comparison from leakage?** I joined one horizon at a time and explicitly selected historical columns. Each pipeline learned its imputations, encodings, and parameters from training through August. September supplied a separate comparison sample.

**Why compare with and without the machine ID?** A shared model can learn behaviours common across packaging machines. Adding machine identity lets it learn stable differences between them. Separate models can adapt further, and each gets fewer training examples. I compared those arrangements on the same forecast times.

**What extra evidence is needed for an alert cutoff?** I need calibrated scores and an evaluation of the tradeoff between early warnings and investigation workload, including repeated alerts for the same event. The business outcome remains 600 seconds of future disruption.

## 13. What is the next step?

Stage 07 compares the candidates across the chronological cohorts, calibrates scores and selects an alert policy using October, then freezes the choices before independent testing in November–December. Confirm this stage when you are ready for that comparison.
