# Stage 08 · Explainable AI

## 1. What are we building?

Explain both frozen forecasts for every December 1–10 replay origin. Each explanation shows a reference probability, a signed contribution for each model input, and the calibrated probability the engineer sees. The global chart summarizes contributions across all replay forecasts. A separate October analysis measures how shuffling each feature affects model performance.

## 2. Why do we need it?

An engineer investigating a warning needs to see which recent measurements influenced the forecast. This helps them choose what to check in the event and production records. Feature importance shows what the model used. Evidence from the equipment and operating logs is needed to establish a physical cause.

## 3. What concepts should I understand?

### SHAP and the reference probability

SHAP uses Shapley values to share the difference between a model prediction and a reference prediction among the original inputs. Suppose the reference forecast is 40%. Replacing the stop duration first raises it to 52%, and replacing the alarm count next gives 55%. In the opposite order, the alarm count raises it to 45% and the stop duration then raises it to 55%. The stop contribution averages $(12+10)/2=11$ percentage points. The alarm contribution averages $(3+5)/2=4$ points. The two contributions sum to the change from 40% to 55%.

For a forecast row $x$ and training reference row $r$, create a hybrid row $z(x,r,S)$ using $x$ for inputs in the set $S$ and $r$ for the other inputs. The model score $f$ includes Stage 07 probability calibration. The reference is the average score of the selected training rows. To estimate a feature's Shapley value, add the inputs one at a time in a random order and calculate the change when that feature enters. Average those changes across orders and training reference rows.

$$
v(S)=\frac{1}{R}\sum_{r=1}^{R} f(z(x,r,S)),
\qquad
f(x)=v(\varnothing)+\sum_j\phi_j .
$$

A positive $\phi_j$ raises the probability relative to the reference. A negative one lowers it. The table stores the changes on the 0–1 probability scale. Multiply by 100 for **percentage points**. For example, $0.03$ adds three points to 40%, giving 43%. Using the full calibrated model for every hybrid means its contributions already explain the displayed score. [SHAP implementation](../src/explainability/attributions.py#L46)

### Global importance and permutation importance

Mean absolute SHAP measures the average **size** of a feature's contribution across observations. A large increase on one row and a large decrease on another both contribute to this average. Mean signed SHAP records the average direction and can be small when increases and decreases offset.

Permutation importance asks how much performance changes when one input's values are shuffled. Suppose average precision is 0.80 on the original data and 0.75 after shuffling recent alarm counts. The loss of 0.05 indicates that the original values helped rank positive outcomes on that sample. The project also calculates the increase in Brier error. A negative change means shuffling improved that metric in the observed block. Other features can carry related information, and shuffling can produce combinations that rarely occur together in the plant. [Permutation implementation](../src/explainability/importance.py#L19)

## 4. Simple worked example

At **10:15 SGT on December 1, 2021**, `s_1` was in production. It had spent zero seconds in unscheduled downtime and 28.030 seconds in performance loss during the preceding hour. There were zero recorded alarm activations in that hour. These are historical inputs as recorded at the origin. [Example data and signed contributions](../SQL/stage_08_examples.sql#L19)

| At the forecast origin | One hour | Two hours |
|---|---:|---:|
| Mean forecast on the model's reference rows | 41.80% | 86.18% |
| Change from all inputs | −2.57 percentage points | −14.81 percentage points |
| Calibrated forecast | 39.24% | 71.37% |
| Frozen alert cutoff | 29.43% | 42.72% |

Current state contributed **+3.40 points** to the one-hour score in this context. The absence of downtime in the last hour contributed **−2.26 points**, and the absence of downtime starts contributed **−1.93 points**. The time window for each input matters. The two-hour model attributed **−7.54 points** to the absence of downtime over the preceding hour. Both forecasts issued alerts because they exceeded their cutoffs. The reference describes a small set of training rows, and each horizon has its own fit and reference. [Forecast waterfall](../outputs/charts/stage_08/shap_waterfall.png)

Read the chart from the reference line at the start of the first bar. Each bar begins where the previous one ends. Values to the right add risk and values to the left subtract it. The solid line is the calibrated forecast. The last bar combines the remaining inputs, so the chart accounts for all of them.

## 5. What code is in this stage?

| File and function | What it does |
|---|---|
| [build_explanations.py · stage_inputs](../src/explainability/build_explanations.py#L48) | Checks the saved Stage 06 bundles, Stage 07 policy and prediction fingerprints. |
| [build_explanations.py · read_replay](../src/explainability/build_explanations.py#L65) | Joins the replay forecast to its historical input values by machine and origin. |
| [attributions.py · choose_reference](../src/explainability/attributions.py#L6) | Picks 16 training rows spread across the history of each fitted model. |
| [attributions.py · transformed_groups](../src/explainability/attributions.py#L15) | Groups encoded columns and missing indicators under their original inputs. |
| [attributions.py · path_contributions](../src/explainability/attributions.py#L29) | Replaces one input group at a time and measures the change in score. |
| [build_explanations.py · explain_pipeline](../src/explainability/build_explanations.py#L81) | Scores the hybrids using the fitted classifier and saved calibration. Verifies the endpoint against Stage 07. |
| [importance.py · permutation_importance](../src/explainability/importance.py#L19) | Calculates changes in average precision and Brier error over five shuffles. |
| [importance.py · global_shap](../src/explainability/importance.py#L48) | Summarizes mean absolute and signed SHAP for the fleet and individual machines. |
| [plots.py · plot_waterfall](../src/explainability/plots.py#L53) | Renders the observed contributions as a waterfall. |

## 6. How does the code work?

The replay join provides the saved probabilities and their exact historical inputs. The one-hour classifier uses a common fleet reference and includes machine ID. The two-hour classifier has a separate fit and reference for each machine. Reference rows come from the labeled training origin keys through August. Feature replacement copies the missing-value indicator along with the imputed measurement. It also copies a full set of state or machine-ID category columns together. The original input therefore receives one contribution.

For each of 16 reference rows the explainer draws two random orders and uses their reverses. That gives 64 paths per forecast. Reversing each order gives an input a chance to enter both early and late on a paired set of paths. At the beginning of a path, all values are from the reference. At the last step, all values are from the actual forecast row. The differences along the path sum exactly, while the individual contributions are sampling estimates. The stored forecasts and local reconstructions agree within numerical rounding.

We checked the worked example by enumerating all subsets of original inputs using the same reference rows. The largest approximation difference was about **0.26 percentage points** for one hour and **0.56 points** for two hours, and the strongest input matched for both horizons. This calculation verifies one origin. The reference choice and number of paths can affect contributions across the replay. [Stage 08 test report](../docs/TEST_REPORT.md)

Permutation importance uses the October 16–31 labeled origins, 21,739 for one hour and 21,711 for two hours. It shuffles each original field within each machine, apart from machine ID, which the one-hour test shuffles across the fleet. The machine shuffling measures dependence on correctly routing identity information, including its correlations with other readings. A missing measurement remains a possible shuffled value. Each trial reapplies the frozen model's preprocessing and calibration. [October permutation results](../outputs/evaluation/stage_08_permutation_importance.csv)

## 7. How can I run it myself?

Run the build with the audited Stage 04–07 artifacts present in the project.

```bash
cd "/home/anton/Downtime Forecast"
.venv/bin/python -m src.explainability.build_explanations
.venv/bin/python -m unittest discover -s tests -v
```

Expect `Stage 08 integrity: Pass`, **27,174 replay explanations**, **83,752 test anomaly scores**, and **58 passing tests**. The full run took about 39 seconds on four threads in this workspace.

Use a separate output directory to experiment with a smaller reference sample and fewer feature paths.

```bash
stage08_practice_dir=$(mktemp -d /tmp/downtime-stage08.XXXXXX)
.venv/bin/python -m src.explainability.build_explanations \
  --output-root "$stage08_practice_dir" --reference-size 4 --path-pairs 1
```

This setting uses eight paths per forecast. Expect the same forecast probabilities and replay keys. The reference probability and the individual contributions can change. If the build reports a fingerprint difference, inspect the Stage 07 audit and verify which upstream artifact changed. For a numerical endpoint error, compare the dtype used by the classifier and the calibration. Stage 07 applies calibration in float64 even when XGBoost produces float32. [Endpoint check](../src/explainability/build_explanations.py#L81)

## 8. Where are the outputs?

| File | How to use it |
|---|---|
| [Replay SHAP](../outputs/shap/stage_08_replay_shap.parquet) | Filter by machine, original timestamp and horizon. Read the historical inputs with their corresponding contributions. |
| [SHAP reference rows](../outputs/shap/stage_08_shap_reference.csv) | Inspect the 96 source keys and average the saved scores within each horizon and model. |
| [Global SHAP](../outputs/shap/stage_08_global_shap.csv) | Compare mean absolute and signed contributions by machine or fleet. |
| [Permutation importance](../outputs/evaluation/stage_08_permutation_importance.csv) | Read the average loss, repeat variability, and validation sample size. |
| [Global chart](../outputs/charts/stage_08/global_shap.png) and [waterfall](../outputs/charts/stage_08/shap_waterfall.png) | Compare typical magnitudes across replay and follow one forecast. |
| [Explanation audit](../outputs/data_quality/stage_08_explanation_audit.json) | Verify references, dates, settings, and output fingerprints. |

Current machine state had the largest global mean absolute contribution for both horizons, **7.52** and **8.30 percentage points**. Machine ID came second for the one-hour model and produced its largest average precision drop when shuffled in October, **0.0615**. For two hours, shuffling current state made the largest AP difference, **0.0243**. The two measures answer different questions. The SHAP summary averages contributions across replay origins. The shuffle compares ranking performance on October outcomes. Shuffling the one-hour downtime-start count actually improved October AP by about 0.0042. That finding is specific to this model, sample, and shuffle procedure. [Global table](../outputs/shap/stage_08_global_shap.csv), [permutation table](../outputs/evaluation/stage_08_permutation_importance.csv)

## 9. How can I verify the results?

Run the practice SQL from WSL using the project interpreter.

```bash
.venv/bin/python - <<'PY'
from pathlib import Path
import duckdb

with duckdb.connect() as db:
    sql = Path("SQL/stage_08_examples.sql").read_text()
    for statement in db.extract_statements(sql):
        print(db.execute(statement).fetchdf().to_string(index=False))
PY
```

The first query gives two rows with reconstructed risks of about **0.392388** and **0.713709**. The second gives 25 input contributions across the two horizons, and the third gives the five largest fleet SHAP features per horizon alongside their permutation importance. The last two queries cover anomaly scores. [Verification queries](../SQL/stage_08_examples.sql)

## 10. What should I have learned?

You can read a reference probability, interpret positive and negative contributions in points, reconstruct the alert's risk, and explain how global SHAP and permutation importance measure different aspects of model behavior.

## 11. Practical exercises

1. Use query 1 to calculate the net contribution for the one-hour forecast. Compare the result to its alert cutoff using the saved replay row.
2. Use query 2 to find the largest feature reducing the two-hour forecast. Find that feature's observed value in the same row.
3. Run the isolated practice build with four reference rows. Compare the saved `probability` and `reference_probability` for the worked example with the registered run.
4. Find the one-hour feature with the largest replay mean absolute contribution. Compare it to the feature with the biggest AP drop from shuffling in October.

### Suggested answers

1. $100(0.392388-0.418040)=-2.5652$ percentage points using the values from query 1 rounded to six decimals. The one-hour forecast is above the 29.43% cutoff.
2. The previous 60 minutes of unscheduled downtime contributed about −7.54 points. The observed value was zero seconds.
3. The frozen forecast is still 39.24%. A new set of reference rows can change the reference and the individual contributions, and the new terms still add to the same forecast.
4. Current state leads the replay SHAP summary. Machine ID gives the largest AP drop when shuffled. Those results describe dependence measured in two ways across two time periods.

## 12. Technical interview preparation

**Why explain the final calibrated probability?** It is the value the engineer compares with the alert cutoff. I apply the saved calibration to each hybrid row so the contribution sum directly reconstructs that score.

**What happens when two inputs are related?** Shapley contributions average their effects across orders and can share credit between related fields. Shuffling either field can also create unusual combinations. I use both numbers to describe the model and check the actual source events before proposing a diagnosis.

**How do you verify a local explanation?** I sum the reference and all signed contributions in SQL and compare that with the frozen forecast. I also compared the sampled contributions for one actual origin against the full subset calculation.

## 13. What is the next step?

Use the anomaly lesson to see how a pattern can be unusual even when the downtime model issues no alert. The dashboard stage can use both outputs after confirmation. [Anomaly detection lesson](12_ANOMALY_DETECTION.md)
