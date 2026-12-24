# Pandas and NumPy used in this project

The feature and target builders work with whole arrays of timestamps and durations. NumPy computes the future-window rule for all origins without putting one Python loop around each interval. Pandas keeps named columns for model input, grouping, and eligibility checks. DuckDB reads the local Parquet and feeds those tables. [Target array calculation](../src/feature_engineering/target_windows.py#L30) · [Training data loader](../src/machine_learning/training_data.py#L45)

Use the real two-hour worked example and a deliberate coverage thought experiment in the analytical environment.

```bash
.venv/bin/python - <<'PY'
import numpy as np
import pandas as pd

windows = pd.DataFrame({
    "covered_ms": [7_200_000, 7_199_999],
    "downtime_ms": [572_100, 572_100],
    "loss_ms": [1_495_561, 1_495_561],
})
complete = windows["covered_ms"].to_numpy() == 7_200_000
disruption = windows["downtime_ms"].to_numpy() + windows["loss_ms"].to_numpy()
windows["target"] = pd.array(np.where(complete, disruption >= 600_000, np.nan), dtype="Int64")
print(windows["target"].tolist())
PY
```

The output is **`[1, <NA>]`**. `to_numpy` produces the column's array. The mask has one Boolean per row. `np.where` selects the threshold comparison where the window is complete and a missing value elsewhere. Pandas' nullable integer dtype keeps the distinction visible.

**Practice.** Keep full coverage on the first row and change its combined duration to 599,999 ms, then 600,000 ms.

**Suggested answers.** Its target becomes 0 and 1 respectively. The row with incomplete observation stays unknown.

**Technical Q&A.** Why convert the missing target into a separate status before fitting? An unavailable outcome carries no positive or negative label. It can be audited by horizon and split before selecting eligible training rows. [Label-exclusion evidence](../docs/TARGET_DEFINITION.md)
