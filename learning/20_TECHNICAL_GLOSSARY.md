# Technical glossary

Use each term with the worked `s_1` record. For example, the **origin** of the 79.47% forecast is 10:15:58.418 SGT and the **answer time** when viewing it is 10:16:01.000 SGT. [Worked trace](17_CODE_WALKTHROUGH.md)

| Term | Meaning in this project |
| --- | --- |
| Interval | A row covers a state from its start up to its end. A boundary timestamp belongs to the interval beginning there. |
| Forecast origin | The machine-time key at which a saved forecast was issued. |
| Label | The future outcome for one horizon. A label of 1 means at least 600,000 ms of combined disruption. |
| Lookback and horizon | The lookback is the past range used for features. The horizon is the future range used for outcomes. |
| Observed coverage | The amount of time with a valid state in the window. Complete future coverage is required for a label. |
| Point-in-time availability | The evidence that existed by a timestamp. Counter close-time fields become usable at closure. |
| Temporal leakage | Using knowledge unavailable at the forecast origin or using later partitions for fitting decisions. |
| Counter exposure | The elapsed time for valid carton count pairs. Cartons divided by exposure hours gives the rate. |
| Calibration | A fitted mapping from raw model scores to probabilities, learned on early October data. |
| Alert cutoff | A probability boundary that decides when the dashboard flags elevated risk. |
| Percent and percentage points | The difference from 71.37% to 79.47% is 8.10 percentage points. |
| Precision | The fraction of labeled alert rows with a positive outcome. |
| Recall | The fraction of positive outcomes that received an alert. |
| Average precision | A summary of how well the score ranks positive examples across thresholds. |
| Alert run and episode | A run groups consecutive alert rows for one machine. An episode is a sustained disruption in the machine timeline. |
| SHAP contribution | The signed difference attributed to an input relative to a model reference, expressed here on the probability scale. |
| Anomaly score | An Isolation Forest measure of how unusual recent inputs look for that machine. |
| Deterministic answer | A repeatable answer assembled from selected read-only tools and their evidence at the submitted time. |
| RAG | Retrieval-augmented generation uses retrieved references to support an answer. Verified equipment documents would be needed for a document-based alarm explanation. |
| Replay frame | The visible states, saved scores, and evidence the server can return for one replay timestamp. |

**Practice.** Use the forecast retrieval card and the investigation event list to point to the origin, cutoff, answer time, and closure time. The answer is in the [worked trace](17_CODE_WALKTHROUGH.md#1-start-with-the-event).

**Technical Q&A.** Why can a machine have high forecast risk and a low anomaly score at the same time? The forecast uses patterns associated with a later labeled disruption. The anomaly score measures whether the current inputs are unusual. A recurring pattern can predict disruption while still being familiar to that machine. [Model and anomaly distinctions](../docs/MODEL_CARD.md)
