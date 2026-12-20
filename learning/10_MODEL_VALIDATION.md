# Stage 07 · Model validation

## 1. What are we building?

Choose one forecasting model and alert rule per horizon. Then simulate how those choices would have performed on November–December 2021, including the December 1–10 replay. By the end of this lesson, you should be able to reconstruct an alert from a probability, verify the test scores in SQL, and explain the difference between a warning and a new disruption.

## 2. Why do we need it?

Engineers need to know how often a warning correctly anticipates at least ten minutes of operational downtime and how much investigation work the alerts could create. A single prolonged disruption can generate many forecasts as the machine changes state or as the clock reaches another quarter-hour. We count forecasts, consecutive alert runs, and new disruption episodes to answer those three operational questions.

## 3. What concepts should I understand?

### Chronological validation

| Singapore time | What we use it for |
|---|---|
| Through August 31 | Fit candidate pipelines and their preprocessing. Use June, July and August as expanding-window checks on the finalist recipes. |
| September 1–30 | Rank candidate models by fleet average precision, with lower Brier score as the tie break. Inspect the best model from each of the pooled and separate arrangements. |
| October 1–15 | Learn how each finalist's raw probabilities map to the observed event frequencies. |
| October 16–31 | Compare a shared alert cutoff with individually fitted machine cutoffs. |
| November 1–December 31 | Evaluate the saved choices on later data. The public replay period of December 1–10 sits inside this test. |

An expanding window adds more past data at each fold. For July, fit using labeled outcomes that finish by July 1 at 00:00 SGT and score July origins whose outcomes finish by August 1 at 00:00 SGT. A two-hour forecast issued at 23:00 on June 30 needs July observations through 01:00. It is excluded from that fit. This keeps each complete outcome inside its assigned block. The fold scores are a stability check on the fixed recipes. The September scores determine the finalist ranking. [Fold logic](../src/machine_learning/candidate_validation.py#L38)

### Probability quality and alert decisions

The **business threshold** is 600 seconds of accumulated unscheduled downtime plus performance loss inside the next hour or two hours. It decides the historical outcome $y$. The **alert cutoff** is the probability at which the model issues a warning. It decides the alert at forecast time. An alert can be issued for an origin whose future outcome is ultimately unknown.

Average precision (AP) answers how well the score puts positive outcomes near the top. Walk down the ranked scores and record precision whenever recall increases. AP weights each precision by the increase in recall. With ranked outcomes 1, 0, 1, 0, the two positive ranks contribute $1$ and $2/3$, each weighted by $1/2$. AP is 0.833. A constant score has AP equal to the positive share. The test positive shares are 54.41% for one hour and 70.64% for two hours. Use the appropriate share when judging AP for a horizon. ROC-AUC measures the chance that a randomly drawn positive scores above a randomly drawn negative, with ties given half credit.

Brier score measures probability error. A forecast sequence of 0.8 and 0.7 with outcomes 1 and 0 gives $[(0.8-1)^2+(0.7-0)^2]/2=0.265$. Lower is better. A reliability chart groups forecasts into probability bands and compares the mean forecast probability to the actual positive share in each band. Above the diagonal, events occurred more often than the scores suggested. The band counts show how much data each point represents. [Reliability chart](../outputs/charts/stage_07/calibration.png), [bin counts](../outputs/evaluation/stage_07_calibration_bins.csv)

At a chosen cutoff, each known outcome enters one cell of the **confusion matrix**.

| | Outcome positive | Outcome negative |
|---|---:|---:|
| Alert | True positive (TP) | False positive (FP) |
| Clear | False negative (FN) | True negative (TN) |

Suppose 20 forecasts produce 6 TP, 2 FP, 3 FN and 9 TN. Accuracy is $(6+9)/20=75\%$. Precision answers how often an alert was correct, $6/(6+2)=75\%$. Recall answers how many positives were alerted, $6/(6+3)=66.7\%$. F1 combines them as $2TP/(2TP+FP+FN)=12/17=0.706$. A factory can use different operational costs for a missed stop and an investigation. This stage uses F1 as the comparison rule and reports the alert workload so you can see the consequences of that choice.

## 4. Simple worked example

At **10:15 SGT on December 1, 2021**, `s_1` was in production at a scheduled forecast. The one-hour forest produced a raw score of 42.16%. The October calibration maps it to 39.24%. The frozen `s_1` cutoff is 29.43%, so the alert is active. The two-hour XGBoost model produced 72.04%, which maps to 71.37%. That exceeds the shared cutoff of 42.72%, so the second alert is active too. [Replay example query](../SQL/stage_07_examples.sql#L43)

The same future intervals contributed 572.100 seconds of unscheduled downtime and 1,495.561 seconds of performance loss within each window for this origin. Their sum is 2,067.661 seconds, above 600. The evaluator can call both forecasts true positives after observing the futures. At 10:15 the forecasts use the current state and historical inputs in the Stage 04 row. [Target calculation](08_TARGET_ENGINEERING.md)

## 5. What code is in this stage?

| File and function | What it does |
|---|---|
| [training_data.py · read_model_rows](../src/machine_learning/training_data.py#L45) | Joins the feature and outcome files for one horizon and split. Keeps unknown outcomes for scoring when requested. |
| [candidate_validation.py · september_finalists](../src/machine_learning/candidate_validation.py#L16) | Reads the September score table and keeps the best pooled and separate classifier. |
| [candidate_validation.py · expanding_folds](../src/machine_learning/candidate_validation.py#L46) | Fits each finalist recipe on three expanding training windows. |
| [alert_policy.py · october_blocks](../src/machine_learning/alert_policy.py#L16) | Slices October and counts early origins whose outcome would cross the calibration boundary. |
| [alert_policy.py · fit_sigmoid](../src/machine_learning/alert_policy.py#L28) | Learns two calibration coefficients from raw scores and known early October outcomes. |
| [alert_policy.py · best_cutoff](../src/machine_learning/alert_policy.py#L45) | Finds the probability cutoff that maximizes F1 in a labeled cohort. |
| [validate_models.py · freeze](../src/machine_learning/validate_models.py#L165) | Saves the October choices and fingerprints of their model inputs and evidence. |
| [validate_models.py · evaluate_test](../src/machine_learning/validate_models.py#L214) | Loads the verified freeze, scores November–December and writes probabilities and metrics. |
| [alert_evaluation.py · alert_metrics](../src/machine_learning/alert_evaluation.py#L14) | Counts alerts and known outcomes and computes the metrics at the frozen cutoff. |
| [alert_evaluation.py · alert_runs and episode_warnings](../src/machine_learning/alert_evaluation.py#L73) | Groups consecutive alert rows and evaluates warnings ahead of new sustained episodes. |
| [stage_07_episodes.sql](../SQL/stage_07_episodes.sql) | Finds touching downtime and performance-loss intervals with a confirmed start. |

## 6. How does the code work?

### Scoring from saved models

The model bundles already contain their trained preprocessing and classifiers. `score_classifier` uses the 12 approved historical fields. For the one-hour model it also passes machine ID as a category. For the two-hour model it routes each row to its machine's saved pipeline. Outcome fields are available to the evaluator for scoring. [Classifier routing](../src/machine_learning/candidate_models.py#L128), [input list](../src/machine_learning/training_data.py#L13)

### Probability calibration

Take a raw probability $p$ and clamp it to $[0.000001,0.999999]$ so the logarithm stays finite. Fit a one-input logistic regression to the resulting log-odds on early October rows. The saved intercept $a$ and slope $b$ give the new probability $q$.

$$
z=\log\left(\frac{p}{1-p}\right),\qquad q=\frac{1}{1+\exp[-(a+bz)]}.
$$

For the selected one-hour model, $a=-0.081336$ and $b=1.125919$. From the replay example, $p=0.421617$ gives $z\approx-0.316$ and $q\approx0.392388$. The two-hour coefficients are $a=-0.106826$ and $b=1.077849$. Both slopes are positive, so the mapping preserves the score order apart from any ties introduced at the clamp limits. Calibration changes the numerical risk estimate and the evaluation checks whether that change helps. [Saved coefficients](../models/stage_07/stage_07_frozen_policy.json)

### Cutoff search

In late October, sort labeled scores high to low and sweep down the distinct scores. If the first $k$ rows alert and there are $P$ positives overall, then $FP=k-TP$ and $FN=P-TP$. This reduces F1 to $2TP/(k+P)$. The code checks the end of each set of tied scores because the warning rule is `probability >= cutoff`. If several cutoffs achieve the same F1, the sweep takes the higher cutoff, which issues fewer alerts. Compare one optimized fleet cutoff against five cutoffs optimized on their own machines. Decide between the two arrangements by overall late-October F1 for the September winner. An F1 tie favors the shared rule. [Cutoff search](../src/machine_learning/alert_policy.py#L45)

### Alert workload

For a machine and horizon, consecutive alerted forecasts at most 15 minutes apart form a run. A clear forecast ends the run. If the 10:00 and 10:06 forecasts alert, 10:15 clears, and 10:21 alerts, there are three alert rows and two runs. A run is positive when it has any positive result, false when every outcome in the run is known negative, and unknown otherwise. Run counts depend on the grouping rule and help estimate repeat warnings. [Alert run logic](../src/machine_learning/alert_evaluation.py#L73)

### Warning lead time

Find a new episode that begins when a recorded production, idle or scheduled-downtime interval ends and continues through at least ten uninterrupted minutes of downtime or performance loss. For a start $s$ and horizon length $H$ in seconds, look for a fully labeled forecast issued at $t$ in one of those three issue states with $s+600-H\le t<s$. This opens the warning window 50 minutes before a new episode for the one-hour horizon or 110 minutes before it for the two-hour horizon. If an eligible forecast alerts at 11:22 and the disruption starts at 12:00, the warning lead is 38 minutes. The first qualifying alert supplies the lead time for each episode, and the median uses the warned episodes. The 600-second operational target can also be reached by several short stops. The episode check answers the narrower question of advance warning for a sustained new disruption. [Warning logic](../src/machine_learning/alert_evaluation.py#L92), [episode SQL](../SQL/stage_07_episodes.sql)

## 7. How can I run it myself?

From the VS Code Ubuntu WSL terminal, run these commands with the audited Stage 04–06 outputs present.

```bash
cd "/home/anton/Downtime Forecast"
.venv/bin/python -m src.machine_learning.validate_models freeze
.venv/bin/python -m src.machine_learning.validate_models test
.venv/bin/python -m unittest discover -s tests -v
```

Expect `Stage 07 freeze integrity: Pass`, `Stage 07 test integrity: Pass`, and 49 passing tests. The freeze command reuses the saved policy after checking the fingerprints. The test command references that policy and refreshes the local evaluation artifacts.

To reproduce the two phases from scratch in a practice directory, use a fresh output root. The freeze prints twelve finalist-and-month comparisons.

```bash
stage07_practice_dir=$(mktemp -d /tmp/downtime-stage07-practice.XXXXXX)
.venv/bin/python -m src.machine_learning.validate_models freeze --output-root "$stage07_practice_dir"
.venv/bin/python -m src.machine_learning.validate_models test --output-root "$stage07_practice_dir"
STAGE07_PRACTICE_DIR="$stage07_practice_dir" .venv/bin/python - <<'PY'
import os
from pathlib import Path
import pandas as pd

path = Path("outputs/evaluation/stage_07_test_metrics.csv")
practice = Path(os.environ["STAGE07_PRACTICE_DIR"])
pd.testing.assert_frame_equal(pd.read_csv(path), pd.read_csv(practice / path), rtol=0, atol=1e-12)
print("Practice metrics match.")
PY
```

The practice run took about 80 seconds to freeze and six seconds to test on four threads. It reproduced all 167,504 alerts or clears. Parallel forest scoring produced probability differences below $10^{-15}$, so the table comparison uses a small numerical tolerance. A missing frozen policy means the freeze has to finish first. A fingerprint difference means a required input or development output changed. Check the previous stage's audits and use a fresh output directory when intentionally rebuilding from updated inputs. For a parameter experiment, compare choices on the development periods.

## 8. Where are the output files?

| File | How to use it |
|---|---|
| [Frozen policy](../models/stage_07/stage_07_frozen_policy.json) | Read the selected model and policy under the first finalist of each horizon, the saved coefficients and cutoffs, and the source fingerprints. |
| [Expanding folds](../outputs/evaluation/stage_07_expanding_folds.csv) | Compare the two finalist recipes in June, July and August. |
| [October comparison](../outputs/evaluation/stage_07_policy_comparison.csv) | Filter to fleet or one machine to compare F1, cutoffs, point alerts, runs, and lead times. |
| [Independent test predictions](../outputs/predictions/stage_07_test_predictions.parquet) | Join on machine, timestamp and horizon. Filter `is_replay` for the 10-day demonstration. |
| [Test metrics](../outputs/evaluation/stage_07_test_metrics.csv) | Read classification, ranking, probability, and coverage metrics for the test and replay by machine, trigger and state. |
| [Workload and lead time](../outputs/evaluation/stage_07_test_workload.csv) | Compare repeat alerts, false alert runs and advance warnings for the fleet and each machine. |
| [Calibration bins](../outputs/evaluation/stage_07_calibration_bins.csv) and [chart](../outputs/charts/stage_07/calibration.png) | Inspect agreement between scores and outcomes. |
| [Validation audit](../outputs/data_quality/stage_07_validation_audit.json) | Check when the policy was frozen and when the independent test began, along with file fingerprints. |

### What October decided

The folds had 36,008–42,504 labeled one-hour origins and 35,980–42,440 labeled two-hour origins each. One-hour forest AP was nearly tied between the two arrangements throughout June–August. The separate two-hour XGBoost models had higher AP and lower Brier error in all three folds. Early October calibration used 18,638 one-hour labels and 18,541 two-hour labels after removing 99 and 196 labels that crossed October 16. The cutoff comparison used 21,739 one-hour and 21,711 two-hour labels. [Fold results](../outputs/evaluation/stage_07_expanding_folds.csv), [October evidence](../outputs/evaluation/stage_07_policy_comparison.csv)

Stage 05 assesses full future coverage in normalized milliseconds with zero additional tolerance. Training excluded 41 of 572,248 one-hour labels (0.007%) and 69 two-hour labels (0.012%). September excluded 49 of 38,045 one-hour labels (0.129%) and 115 two-hour labels (0.302%). All of these development exclusions were from windows crossing a partition boundary. [Target counts](../outputs/evaluation/stage_05_label_counts.csv)

| Horizon and classifier | September AP | October fleet F1, shared | October fleet F1, machine-specific | Frozen rule |
|---|---:|---:|---:|---|
| 1h pooled random forest with machine ID | 0.7766 | 0.7773 | 0.7789 | Machine-specific |
| 1h separate random forests | 0.7745 | 0.7783 | 0.7811 | September alternative |
| 2h separate XGBoost | 0.9001 | 0.8837 | 0.8819 | Shared |
| 2h pooled XGBoost with machine ID | 0.8978 | 0.8825 | 0.8817 | September alternative |

The October one-hour gain from the machine-specific rule on the selected forest was small. It changed alert rows from 15,293 to 16,018 and false runs from 365 to 425. The separate forests had a higher October F1, and September AP was the rule used to decide which classifier to take forward. For two hours, shared cutoffs produced 17,178 alert rows and 168 false runs. Machine-specific cutoffs produced 18,042 alert rows and 108 false runs. Nearby alerts can merge into a longer run, so row counts and run counts can move in opposite directions. [Both-policy comparison](../outputs/evaluation/stage_07_policy_comparison.csv)

The saved one-hour cutoffs are **29.43%** for `s_1`, **44.61%** for `s_2`, **37.38%** for `s_3`, **39.47%** for `s_4`, and **28.03%** for `s_5`. The two-hour cutoff is **42.72%** across all five machines. The evaluator uses full precision from the frozen file. [Frozen policy](../models/stage_07/stage_07_frozen_policy.json)

### What the independent test showed

| Fleet metric, November–December | One hour | Two hours |
|---|---:|---:|
| Forecasts issued | 83,752 | 83,752 |
| Known outcomes | 83,696 | 83,605 |
| True positive / false positive | 43,037 / 19,805 | 55,865 / 10,875 |
| False negative / true negative | 2,498 / 18,356 | 3,197 / 13,668 |
| Accuracy | 73.35% | 83.17% |
| Precision | 68.48% | 83.71% |
| Recall | 94.51% | 94.59% |
| F1 | 0.7942 | 0.8881 |
| ROC-AUC | 0.8193 | 0.8599 |
| Average precision | 0.8186 | 0.9211 |
| Brier, raw | 0.168810 | 0.122921 |
| Brier, calibrated | 0.168834 | 0.123222 |

Calibration slightly increased Brier error in both horizons on November–December. The calibrated scores and cutoffs remain the ones fitted on October. For the replay subset with 13,587 known outcomes per horizon, F1 was 0.8007 and 0.8867. These results come from two different forecast targets. A longer window has more time to accumulate ten minutes and has a higher positive share. [Test and replay metrics](../outputs/evaluation/stage_07_test_metrics.csv)

Every eligible origin received a probability. Outcome availability was **99.933%** and **99.824%** respectively. The test skipped 51 one-hour and 135 two-hour labels whose windows crossed January 1, plus 5 and 12 incomplete future windows on `s_2`. All exclusions were on December 31. Of those unknown outcomes, 40 and 117 received alerts. Even assigning all unknown outcomes first as negative and then as positive would bound the one-hour test positive share between 54.37% and 54.44%, and the two-hour share between 70.52% and 70.70%. That check quantifies the maximum change in the overall share. The exclusions are concentrated at the test boundary and the end of `s_2`'s observations. [Target counts](../outputs/evaluation/stage_05_label_counts.csv), [predictions with outcome status](../outputs/predictions/stage_07_test_predictions.parquet)

One-hour F1 was 0.8399 when a machine was already in downtime or performance loss and 0.7497 in the other issue states. The corresponding two-hour values were 0.9308 and 0.8512. `s_3` had the lowest F1 at both horizons (0.6620 and 0.7592). Event-triggered forecasts had higher observed F1 than scheduled forecasts at both horizons. They cover different moments and positive shares. An origin triggered by both rules appears in both trigger slices and once in the fleet. [Cohort metrics](../outputs/evaluation/stage_07_test_metrics.csv)

| Workload and advance warning | 1h test | 2h test | 1h replay | 2h replay |
|---|---:|---:|---:|---:|
| Forecast rows with alerts | 62,882 | 66,857 | 10,238 | 10,851 |
| Consecutive alert runs | 2,731 | 1,582 | 462 | 295 |
| All-negative alert runs | 1,430 | 556 | 212 | 86 |
| New sustained episodes warned / with a forecast opportunity | 1,059 / 1,162 | 1,115 / 1,162 | 181 / 201 | 190 / 201 |
| Median lead among those warned | 44.3 min | 103.5 min | 44.7 min | 103.2 min |

Overlapping windows and event bursts cause correlated rows. These descriptive forecast metrics weight each issued forecast once and therefore give more weight to busy event periods. The separate episode counts give each eligible sustained start one opportunity. Long advance warnings here come from the earliest alert whose forecast could have included at least ten minutes of the episode. An alert can reflect other disruptions within its window as well. [Workload table](../outputs/evaluation/stage_07_test_workload.csv)

## 9. How can I verify the results?

Run all five practice queries in the DuckDB Python client. You can also paste them into DbGate with the project directory as its working directory.

```bash
.venv/bin/python - <<'PY'
from pathlib import Path
import duckdb

with duckdb.connect() as db:
    sql = Path("SQL/stage_07_examples.sql").read_text()
    for statement in db.extract_statements(sql):
        print(db.execute(statement).fetchdf().to_string(index=False))
PY
```

Expect eight fleet rows for October, two confusion rows for the test, two AP values, two forecasts for the worked example and two rows of workload counts. Query 2 should return 19,805 false positives for one hour. Query 5 should return 1,430 all-negative one-hour alert runs. The first counts individual forecast outcomes. The second groups alerts for the same machine and horizon and classifies the whole run. [Practice queries](../SQL/stage_07_examples.sql)

Keep SQL timestamps in Singapore time when reading `origin_sgt`. Use the three-column key `equipment_id, origin_ms, horizon_minutes` for joining outcomes. The two horizons can have different availability for the same origin. Leave `NULL` outcomes out of accuracy and Brier calculations. [Database schema](../docs/DATABASE_SCHEMA.md)

## 10. What should I have learned?

You can now trace a raw score through the calibration equation and the alert rule, explain which data each decision used, reproduce the confusion matrix and AP in SQL, and explain how the replay and lead-time results relate to the held-out test.

## 11. Practical exercises

1. Use query 2 to calculate the two-hour fleet precision and recall by hand.
2. In Python, change the calibrated probability and machine in this example. Predict the output before running it.
3. Use query 1 to find the extra October alert rows and extra false runs from the chosen one-hour machine-specific rule relative to its shared rule.
4. Suppose a sustained episode begins at 14:00. There are alerts at 13:00, 13:12 and 13:26, with known outcomes and production at issue time. Which alert gives the one-hour episode lead time? Which gives the two-hour lead time?

```python
import json
from pathlib import Path

import pandas as pd
from src.machine_learning.alert_policy import apply_cutoffs

frozen = json.loads(Path("models/stage_07/stage_07_frozen_policy.json").read_text())
winner = frozen["horizons"][0]["finalists"][0]
cutoffs = winner["thresholds"][winner["preferred_policy"]]
forecasts = pd.DataFrame({"equipment_id": ["s_1", "s_2"], "probability": [0.35, 0.35]})
print(apply_cutoffs(forecasts, cutoffs).to_string(index=False))
```

### Suggested answers

1. Precision is $55{,}865/(55{,}865+10{,}875)=83.71\%$. Recall is $55{,}865/(55{,}865+3{,}197)=94.59\%$.
2. `s_1` alerts at 35% because its cutoff is 29.43%. `s_2` stays clear because its cutoff is 44.61%. Change both probabilities to 0.45 to see both alert.
3. The chosen rule produced $16{,}018-15{,}293=725$ extra alert rows and $425-365=60$ extra false runs, with an F1 gain of about 0.0016.
4. The one-hour warning window starts at 13:10, so 13:12 gives 48 minutes. The two-hour warning window starts at 12:10, so 13:00 gives 60 minutes.

## 12. Technical interview preparation

**Why use multiple chronological periods?** The classifier and preprocessing learn from older data. September compares candidates, early October calibrates scores, late October sets cutoffs, and the test estimates performance on later data with those choices frozen. I removed training and calibration labels that used time after their respective boundaries.

**How can a shared classifier use different machine cutoffs?** The classifier returns a probability for each machine and forecast time. The alert rule then reads the machine's cutoff and checks whether the score meets it. The one-hour implementation pools the learning problem and sets five separate decision points on October evidence.

**Which result would you show a production manager?** I would present alert precision and recall with the false run and lead-time counts. At two hours the independent test had 83.71% precision, 556 all-negative alert runs, and advance warnings for 1,115 of 1,162 eligible sustained new episodes. I would explain the operating period, horizon and grouping rule behind each number.

**Did calibration improve the test?** Brier error slightly increased at both horizons after the October sigmoid. I kept the original October mapping and reported both results so the November–December comparison remained independent.

## 13. What is the next step?

Stage 08 explains individual frozen forecasts, compares global feature importance, and scores unusual historical patterns. Use the exercises above to check that you can reconstruct a forecast decision, then trace it through the explanation. [Explainable AI](11_EXPLAINABLE_AI.md), [Anomaly detection](12_ANOMALY_DETECTION.md)
