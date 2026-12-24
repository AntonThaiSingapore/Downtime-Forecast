# Downtime Risk and Performance Loss Forecast

Anton Thai · Manufacturing AI Showcase 02. [Open the dashboard](https://downtime-risk-forecast.antonthai.dev) · [Portfolio](https://antonthai.dev)

## The decision

When several packaging machines show signs of disruption, production and maintenance engineers need to decide which machine to investigate first. This showcase estimates, for each of five machines, the probability of accumulating at least ten minutes of unscheduled downtime and performance loss over the next one or two hours. Each score opens the supporting events, alarm history, and model explanation.

## From event log to forecast

1. Load 431,106 working interval rows from the historical packaging-machine CSV into DuckDB. Apply the reviewed idle and counter rules. Use the 23,376 hourly summaries for comparison. [Data quality checks](DATA_QUALITY_REPORT.md)
2. Recompute at 15-minute ticks and at qualifying state or alarm changes. Calculate rolling history, current state and age, recent alarms, carton rate, counter exposure, and reported speed as known at that origin. [Feature engineering](FEATURE_ENGINEERING.md)
3. Attach each future outcome separately. Sum the clipped disruption intervals and require complete observed state time within the corresponding partition. Fit through August, compare in September, choose calibration and cutoffs in October, and evaluate the frozen policies in November–December 2021. [Target definition](TARGET_DEFINITION.md) · [ML methodology](ML_METHODOLOGY.md)
4. Export the saved forecasts, SHAP contributions, anomaly scores, and relevant events for 1–10 December 2021. In the web dashboard, the browser clock selects a frame, and the Copilot answers with cited records and calculated evidence. [Application architecture](APPLICATION_ARCHITECTURE.md) · [Copilot architecture](COPILOT_ARCHITECTURE.md)

## Measured results

Fleet results on the independent November–December test period. Precision, recall, and F1 use forecast origins with an observed outcome. The December replay is a subset of this test period.

| Forecast | Frozen model and alert rule | Labeled origins | Precision | Recall | F1 | Average precision |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Next hour | Pooled random forest with machine ID, machine-specific cutoffs | 83,696 | 68.48% | 94.51% | 79.42% | 0.819 |
| Next two hours | Separate XGBoost models by machine, shared cutoff | 83,605 | 83.71% | 94.59% | 88.81% | 0.921 |

Alert workload matters to the engineer. The two-hour policy raised 66,857 alert rows, which grouped into 1,582 alert runs. Of those runs, 556 were false and three had unknown outcomes. Recall for individual new sustained episodes was 95.96% (1,115 of 1,162 episodes with a forecast opportunity). The one-hour and two-hour policies answer different forecast questions. [Measured results and cohorts](MODEL_VALIDATION_REPORT.md)

## A three-minute live demo

| Time | Show | Explain |
| --- | --- | --- |
| 0:00–0:45 | Open **Downtime Risk**. At 1× select the first listed date, enter **10:16:01** in the time dropdown, and press **Jump**. Pause and select **s_1** and **Next 2 hours**. | The date label comes from the browser. The source time is **1 Dec 2021, 10:16:01 SGT**. The score is **79.47%**, above the **42.72%** cutoff. |
| 0:45–1:30 | In **Machine investigation**, open the newest event. If the clock advanced beyond the example, jump back and pause at the example time. | Working CSV line **122,415** began at **10:15:58.418 SGT**, with code **A_028**. At the answer time the interval is open and **2.582 seconds** have been observed. |
| 1:30–2:15 | Open **Industrial AI Copilot**, choose **s_1** and **Next 2 hours**, then ask **Why did the forecast probability change?** Open **Forecast retrieval**. | The risk rose from **71.37%** to **79.47%**. The change in the elapsed-state attribution accounted for **+4.09 percentage points** of the **+8.10 percentage-point** increase. The links give the forecast origins and the supporting event. |
| 2:15–3:00 | Switch to **Validation** and discuss the independent results and alert runs. | A high recall can still create a substantial review workload. Engineers can verify the logged alarm, the timing, and recent repetitions before deciding whether to inspect the machine. |

![Live Downtime Risk view with machine s_1 selected and two-hour risk at 79.47 percent](../outputs/screenshots/stage_14_fleet_desktop.png)

![Live Industrial AI Copilot showing the s_1 probability change and its cited forecast evidence](../outputs/screenshots/stage_14_copilot_evidence.png)

Both screenshots use the same frozen browser time. The [code walkthrough](../learning/17_CODE_WALKTHROUGH.md) reconstructs the preceding history, the event-time features, and the eventual label with DuckDB.

## Limits and future work

This is historical decision support for five machines at one site. Scores at adjacent origins can share much of their future window. Alert-run and episode results complement row-level metrics. Logs provide an alarm code and a timeline. A component diagnosis, alarm meaning, or maintenance action needs validated equipment information and human review. External validation across new equipment and sites, followed by an engineer-reviewed alert trial, would show how well the policy transfers. [Model card](MODEL_CARD.md)
