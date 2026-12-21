# Stage 08 · Anomaly detection

## 1. What are we building?

Fit one Isolation Forest per packaging machine to see how unusual each new combination of historical readings looks. The output for a machine and forecast time contains a score, a cutoff, and a flag. Both forecast horizons can reference that same score because it describes the observations at issue time.

## 2. Why do we need it?

A machine can show an unusual pattern even when the forecast estimates a low probability of ten minutes of downtime. For example, the time in the current state, recent alarm counts, and measured output rate might appear together in a combination that rarely occurred on that machine. Show that evidence as a separate reason to inspect the underlying timeline.

## 3. What concept should I understand?

Isolation Forest is an **unsupervised** model. It learns from the input rows without future outcome labels. An isolation tree repeatedly chooses a feature and a split point within the observed range on that branch. Each split puts some observations on one side and some on the other. Unusual rows tend to reach small groups in fewer splits. Averaging path lengths across many trees reduces the effect of one random split.

Consider six output measurements close to 4,800 cartons per hour and one at 1,500. A randomly chosen split between 1,500 and the main group can isolate the low reading with one decision. A measurement in the middle of the main group generally needs more splits. Our model uses multiple features, so an unusual mix of otherwise ordinary measurements can also score highly.

Let $h(x)$ be the path length for point $x$ and let $c(n)$ be the expected path length used to normalize trees fitted with $n$ observations. The score is based on

$$
s(x)=2^{-E[h(x)]/c(n)} .
$$

If $c(n)=10$ in a toy example, a mean path of 4 gives $2^{-0.4}=0.758$. A mean path of 10 gives $2^{-1}=0.500$. When a leaf contains more than one training point, the implementation also estimates the remaining path length. Scikit-learn returns the negative convention through `score_samples`. The project flips the sign so a larger reported value means the observations were easier to isolate. [Score implementation](../src/anomaly_detection/isolation_forest.py#L18)

## 4. Simple worked examples

| Replay moment, Singapore time | One-hour downtime risk and cutoff | Anomaly score and cutoff | What an engineer sees |
|---|---|---|---|
| `s_1` at 10:15 on December 1 | 39.24% against 29.43% | 0.404 against 0.546 | The forecast alerts. The anomaly flag stays clear. |
| `s_2` at 21:23:29.379 on December 3 | 26.93% against 44.61% | 0.620 against 0.577 | The forecast stays clear. The anomaly flag is active. |

At the second timestamp, the current recorded state was scheduled downtime. The preceding hour contained **3,273.225 seconds of unscheduled downtime**, one recorded alarm activation, and a latest reported speed of 6,500 cartons/hour. Those values give the engineer concrete evidence to trace in the log. The score reflects the combined pattern relative to `s_2`'s history. [Unusual replay example query](../SQL/stage_08_examples.sql#L60), [Anomaly timeline for the first example](../outputs/charts/stage_08/anomaly_timeline.png)

The forecast percentage refers to a future operational downtime outcome. The Isolation Forest score refers to how unusual the inputs look. An anomaly score of 0.620 is read against the machine's anomaly cutoff as shown above.

## 5. What code is in this stage?

| File and function | What it does |
|---|---|
| [build_explanations.py · read_anomaly_rows](../src/explainability/build_explanations.py#L151) | Reads the selected historical features for a date range and filters to scheduled triggers when requested. |
| [candidate_models.py · make_preprocessor](../src/machine_learning/candidate_models.py#L63) | Prepares the same feature types, medians and categories for the fitted model. |
| [isolation_forest.py · fit_anomaly_models](../src/anomaly_detection/isolation_forest.py#L26) | Fits each machine's model and reads the September score quantile. |
| [isolation_forest.py · score_anomalies](../src/anomaly_detection/isolation_forest.py#L46) | Assigns a score and strict above-cutoff flag to each row. |
| [isolation_forest.py · anomaly_summary](../src/anomaly_detection/isolation_forest.py#L59) | Reports observed flag rates by period, machine and trigger. |
| [build_explanations.py · build_anomalies](../src/explainability/build_explanations.py#L164) | Saves and reloads the model bundle before reading the independent test origins. |

## 6. How does the code work?

Fit one forest per machine on scheduled quarter-hour origins through August 31. That also includes origins with both a scheduled and event trigger. This training sample represents machine time at a regular cadence. It gives each machine a reference history based on its own behavior without giving event bursts extra weight. Each forest contains 100 trees with 256 training observations per tree, a fixed random seed, and the 12 historical fields used by the forecasting models. Machine ID routes each row to its forest. Numeric medians and categorical encodings learn from the training rows.

Score September scheduled origins, sort those scores, and use the 95th percentile as the default cutoff for each machine. The `higher` quantile method picks the observed value at index $\lceil(n-1)q\rceil$ in the zero-indexed sorted array. A flag requires `score > cutoff`. At a tied cutoff, equal scores stay clear. For 2,880 September reference points and $q=0.95$, index 2,736 leaves 143 scores above it when the scores near the cutoff are distinct. The 95th percentile is a chosen reference setting. Ground truth about physical anomalies would be required to estimate detection precision or recall.

Save the five forests and their cutoffs before scoring November–December scheduled and event origins. A higher event flag rate is possible because an event-triggered origin often comes from a change in state or alarm. The September reference, November–December test, and December 1–10 replay remain distinct in the summary. Both trigger categories include an origin triggered by both rules. The overall cohort counts each origin once. [Stage 08 audit](../outputs/data_quality/stage_08_explanation_audit.json)

## 7. How can I run it myself?

The same build command produces the forecast explanations and anomaly scores. Run it from the WSL project folder with the audited earlier artifacts present.

```bash
cd "/home/anton/Downtime Forecast"
.venv/bin/python -m src.explainability.build_explanations
```

To compare a 90th-percentile cutoff, use a separate output root. These exercise settings also shorten the SHAP practice run.

```bash
stage08_practice_dir=$(mktemp -d /tmp/downtime-stage08.XXXXXX)
.venv/bin/python -m src.explainability.build_explanations \
  --output-root "$stage08_practice_dir" --reference-size 4 --path-pairs 1 --anomaly-quantile 0.90
```

The practice run took about 18 seconds on four threads. It produced the same 83,752 anomaly scores and more flags. Load models from the project output path and compare `anomaly_score`, `anomaly_cutoff` and `is_anomaly` separately. A missing file or fingerprint difference means the current inputs need to be checked against the earlier stage audits.

## 8. Where are the outputs?

| File | What to inspect |
|---|---|
| [Isolation Forest bundle](../models/stage_08/stage_08_isolation_forests.joblib) | Five fitted pipelines and their September cutoffs. |
| [Anomaly scores](../outputs/anomaly/stage_08_anomaly_scores.parquet) | One row per independent test origin, with a flag for the replay subset. |
| [Anomaly summary](../outputs/evaluation/stage_08_anomaly_summary.csv) | Counts and rates by period, machine and trigger, with score medians. |
| [Anomaly timeline](../outputs/charts/stage_08/anomaly_timeline.png) | A replay day on `s_1` with its cutoff and the 10:15 worked example. |
| [Stage 08 audit](../outputs/data_quality/stage_08_explanation_audit.json) | Counts, source fingerprints, quantile and save-before-score timing. |

| Machine | Scheduled training origins | Score cutoff | Replay scores flagged |
|---|---:|---:|---:|
| `s_1` | 58,386 | 0.54561 | 213 / 2,929 (7.27%) |
| `s_2` | 42,470 | 0.57736 | 513 / 2,525 (20.32%) |
| `s_3` | 31,510 | 0.57517 | 617 / 2,246 (27.47%) |
| `s_4` | 58,431 | 0.58314 | 229 / 3,340 (6.86%) |
| `s_5` | 57,370 | 0.58641 | 338 / 2,547 (13.27%) |

The default flagged **715 of 14,400** scheduled September reference origins, **13,567 of 83,752** test origins, and **1,910 of 13,587** replay origins. Scheduled forecasts alone flagged **6.65%** of the test and **6.35%** of replay. The rates show how often each model surfaced a pattern under the evaluation schedule. The higher rate for `s_3` during replay identifies periods to inspect relative to that machine's history. [Measured anomaly summary](../outputs/evaluation/stage_08_anomaly_summary.csv)

## 9. How can I verify the results?

Run query 5 to recount the replay flags in SQL. It should show **zero flag mismatches** and 1,910 total flags across the five machines. Query 4 should start with the December 3 `s_2` case. [Stage 08 practice SQL](../SQL/stage_08_examples.sql#L60)

To reproduce the `s_1` cutoff in Python, pull its saved estimator, read only the September schedule, and calculate the quantile independently from the sorted scores.

```bash
.venv/bin/python - <<'PY'
from datetime import date
from pathlib import Path
from math import ceil

import duckdb
import joblib

from src.explainability.build_explanations import read_anomaly_rows

bundle = joblib.load("models/stage_08/stage_08_isolation_forests.joblib")
model = bundle["models"]["s_1"]
with duckdb.connect() as connection:
    september = read_anomaly_rows(connection, Path("."), date(2021, 9, 1), date(2021, 10, 1), scheduled=True)
inputs = september.loc[september["equipment_id"] == "s_1", bundle["features"]]
scores = sorted(-model["estimator"].score_samples(inputs))
index = ceil((len(scores) - 1) * bundle["quantile"])
print(len(scores), index, scores[index], model["cutoff"])
PY
```

Expect 2,880 rows, index 2,736, and a recalculated value of **0.5456091069921751**, matching the saved cutoff. The test score can be checked the same way against a row from the Parquet file.

## 10. What should I have learned?

You can explain why an unusual point often has a shorter path in an isolation tree, explain why the cutoff is machine-specific, and independently reproduce the flag with the saved model and historical inputs. You can read both the anomaly score and the supervised risk for a forecast time.

## 11. Practical exercises

1. Use query 4 to find `s_2` on December 3. Calculate how far its anomaly score is above its cutoff and how far the one-hour risk is below the alert cutoff.
2. Run the 90th-percentile practice build. Compare the number of flagged test and replay origins with the registered 95th-percentile run.
3. Read the scheduled and event rows in the replay summary. Explain why combining the trigger types changes the overall flag rate.

### Suggested answers

1. The anomaly score exceeds the cutoff by about **0.043** score units. The forecast is about **17.68 percentage points** below its alert cutoff.
2. The 90th-percentile practice build gave **25,237** test flags and **3,731** replay flags. The default gave **13,567** and **1,910**. All anomaly scores agreed across the two runs. The cutoff changed which of those scores qualified.
3. Scheduled replay origins flagged at about **6.35%**. Event-origin flags were about **18.27%**. The overall rate of **14.06%** reflects the different counts and characteristics of those forecast origins.

## 12. Technical interview preparation

**Why train a separate forest per machine?** Machines spend their time in different operating regimes. The separate models compare each row to the same machine's history. The machine-specific September cutoffs provide a consistent way to describe unusual patterns relative to that history.

**How would you interpret a high anomaly score during scheduled downtime?** I would check the combination of state duration, recent disruption and measurement evidence. A planned state transition can be unusual in context. The recorded state, the anomaly flag, and the future downtime probability answer separate operational questions.

**How did you protect the test period?** The estimator fits scheduled origins through August and the cutoff uses September. The model and cutoffs are saved before reading the November–December test origins. The detector input query has only historical features.

## 13. What is the next step?

The desktop dashboard shows downtime risk and unusual-pattern scores with their own labels and links to the machine evidence. [Dashboard lesson](13_APPLICATION_ARCHITECTURE.md)
