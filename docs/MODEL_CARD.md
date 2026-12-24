# Model card

| Item | Specification |
| --- | --- |
| Owner and scope | Anton Thai, historical food and beverage packaging showcase covering machines `s_1` to `s_5` |
| Intended use | Prioritize which machine to investigate and show the underlying evidence |
| Inputs | 12 historical features, plus machine ID for the one-hour pooled fit |
| Outputs | A calibrated probability, a probability cutoff, and a binary alert for each horizon |
| Outcome | At least 600 seconds of combined unscheduled downtime and performance loss in a fully observed future window |
| Evaluation | Frozen November–December 2021 test results, with 1–10 December reserved as the public replay subset |
| Explainability | Per-forecast SHAP contributions and a separate machine anomaly indicator |
| Delivery | Local training and scoring with time-indexed, precomputed replay served on Vercel |

The published demo is for learning and historical analysis. An operator should review the event order, confirmed alarms, and recent repeated transitions before deciding to inspect equipment. The available evidence supports logged machine behavior and probabilities. It cannot identify a faulty component, establish cause, estimate remaining useful life, or establish whether an intervention prevented downtime.

Five machines at one site limit transferability. Closely spaced forecast origins share history and future coverage. Review both origin-level and episode-level metrics. Confirmed historical idle fills and discarded uncertain counter differences affect what the model can learn. Deployment to new equipment would require an external test, operator review of alert workload, and approved equipment-specific response guidance. [Validation evidence](MODEL_VALIDATION_REPORT.md) · [Data quality record](DATA_QUALITY_REPORT.md)
