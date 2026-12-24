# Technical Q&A

## A one-minute introduction

> I built a short-horizon disruption forecast for five packaging machines. The user is a production or maintenance engineer deciding which machine to investigate. I rebuilt machine states from interval logs and calculated the history available at each prediction time. A positive outcome means at least ten minutes of unscheduled downtime plus performance loss in the next hour or two. I compared models chronologically and fixed the alert rules before testing. The deployed dashboard replays December logs and lets an engineer open the event records behind each Copilot finding.

Add one observed result in the interview. The two-hour policy reached **83.71% precision** and **94.59% recall** on **83,605** labeled independent test origins. It also produced **556 false alert runs**. Explain how that workload affects a maintenance team. [Measured results](../docs/MODEL_VALIDATION_REPORT.md)

## Questions to practise

| Question | Suggested answer |
| --- | --- |
| Why use the original intervals? | I need exact stop boundaries for rolling windows and event-triggered forecasts. A record that starts before a window can still contribute within it. The hourly file is useful for comparison. |
| What changes when an alarm occurs? | A qualifying alarm or state change creates an origin for that machine. At the `s_1` event, the state changes to downtime and the hour's alarm count increases. The current interval is just starting, so its elapsed duration is zero at issue time. |
| How did you check for future information? | I used historical durations up to the forecast origin and counter readings available at interval closure. Outcome windows stayed inside their split. DuckDB independently recomputed the features and both targets for the replay origins. A Copilot test altered future events and verified that the earlier answer stayed identical. |
| Why report both prediction horizons? | A two-hour window gives more time to investigate, and a one-hour window asks about a nearer operational risk. Each horizon has its own target and frozen alert policy. The measured positive shares and alert workloads differ. |
| What is the difference between the two thresholds? | The label asks whether disruption reached 600 seconds. The two-hour alert cutoff asks whether the calibrated probability reached approximately 42.72%. This cutoff was chosen using October. |
| Why use a machine-specific cutoff for one horizon? | I compared one shared cutoff with separate machine cutoffs on the same late-October block. For one hour, separate cutoffs yielded higher episode recall with more false runs. For two hours, the selected shared cutoff had higher fleet F1 and the comparison exposed the workload trade-off. I would show the table when discussing the decision. |
| How do you interpret the change from 71.37% to 79.47%? | The latest event-triggered forecast is 8.10 percentage points higher for the same horizon. The time-in-state attribution changed by 4.09 percentage points. I verify that the open interval began at 10:15:58.418 and check the logged alarm. The attribution describes model behavior. |
| What did the Copilot actually do? | It chose read-only analytical tools, used the selected machine, forecast horizon, and answer time, and assembled evidence links. The public demo uses deterministic selection. Verified equipment manuals could support a separate document retrieval step for alarm meanings or procedures. |
| What would you check before a site trial? | Test on another held-out period or line, review alert runs with engineers, measure actionable warnings and repeated alerts, and agree on the handoff to a human before any intervention. |

## Practise showing evidence

1. Open the live demo and show the first evidence card for the 79.47% score.
2. Point to the same trace in the saved forecasts and to CSV line 122,415 in the investigation view.
3. Explain which fields appear after closure, how the positive outcome is calculated, and how you would check it independently.
4. End with a specific limitation you can discuss. For example, repeated forecast origins share windows, so an engineer needs episode and alert-run metrics as well as row-level recall.

Use your own words for the answers. When asked about training, point to the actual time splits and the cutoff comparison before quoting the final numbers. [Live demo script](../docs/PORTFOLIO_CASE_STUDY.md#a-three-minute-live-demo) · [Code walkthrough](17_CODE_WALKTHROUGH.md)
