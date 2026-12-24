# Feature engineering

A forecast origin is one machine and one time. The runner produces an origin at each observed 15-minute tick and when contiguous records change machine state or alarm status. When both triggers share the same machine and timestamp, one row carries the `both` trigger. The current machine state must be observed at that timestamp. [Origin creation](../src/feature_engineering/state_features.py#L18)

| Information available at the origin | Model inputs |
| --- | --- |
| State and time since entering it | Current state and elapsed seconds |
| Recent disruption | Unscheduled downtime and performance-loss seconds in 15- and 60-minute lookbacks |
| Recent activity | Downtime starts and confirmed alarm activations in the last hour |
| Closed counter readings | Cartons per measured hour and measured seconds in the last hour |
| Last closed speed record | Reported speed and its age in seconds |

The model uses these 12 inputs. The one-hour pooled model also receives machine ID. The feature builder exports a wider table for analysis. Full state, alarm, counter, and speed definitions are available in the [feature dictionary](FEATURE_DICTIONARY.md) and [feature lesson](../learning/07_FEATURE_ENGINEERING.md).

Duration features use `[origin − lookback, origin)`. Each source row contributes the intersection length. Point counts use `(origin − lookback, origin]`, so an alarm starting at the exact prediction timestamp counts immediately. Newly opened intervals contribute zero elapsed time at their start. Counter and reported-speed readings become usable at interval closure. A missing valid measurement remains missing, while known measured seconds record the available exposure. [State features](../src/feature_engineering/state_features.py#L64) · [Measurement features](../src/feature_engineering/measurement_features.py#L47)

At the `s_1` event origin of **10:15:58.418 SGT**, the previous hour contained **28.030 seconds** of performance loss. One downtime start and one alarm activation were already known. The cleaned counter pairs accounted for **4,081 cartons** over **2,540.010 measured seconds**. The rate is $4081 \times 3600 / 2540.010 = 5784.07$ cartons per measured hour. The later counter values from the just-opened stop become visible at its recorded close. [Reproduce the example](../learning/17_CODE_WALKTHROUGH.md#2-reproduce-the-origin-features)
