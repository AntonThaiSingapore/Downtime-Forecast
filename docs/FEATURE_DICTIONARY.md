# Stage 04 feature dictionary

The [feature table](../data/features/stage_04_features.parquet) has one row per machine and forecast time. It contains four origin columns and 142 feature columns at the default settings. The [audit](../outputs/data_quality/stage_04_feature_audit.json) lists the generated names and DuckDB types. A suffix such as `_15m` gives the lookback in minutes. The seven basic lookbacks are 15, 30, 60, 120, 180, 360, and 1,440 minutes. The detailed window \(D\) defaults to 60 minutes.

## Origin columns

| Column | Meaning and source |
|---|---|
| `equipment_id` | Machine identifier from `machine_states`. It is part of the join key and can be evaluated as a model input in a shared fleet model. |
| `origin_ms` | Forecast time in Unix milliseconds. Together with `equipment_id`, it uniquely identifies the row. |
| `origin_sgt` | The same time in Singapore time. For example, 16:45 UTC on January 1 becomes 00:45 SGT on January 2. |
| `trigger_type` | `scheduled`, `event`, or `both`. The 15-minute grid and the machine's state or recorded alarm changes supply the candidate times. Use this field to compare forecast cohorts. |

A row is eligible when the machine has a known state at time \(t\). The origin can be close to the end of the available timeline. Stage 05 will determine outcome availability for each future horizon. In this historical replay, the authoritative interval's state and alarm are available at its start, and a measurement from a completed interval is available at its end. [Origin code](../src/feature_engineering/state_features.py#L18), [measurement queries](../src/feature_engineering/build_features.py#L27)

## Current state and recency

These columns use `machine_states.start_ms`, `end_ms`, `state`, and `logged_alarm`. Adjacent rows in the same state form one state run. A change in alarm code can start a row while the underlying state continues. The calculation uses the run start and the forecast timestamp. [State code](../src/feature_engineering/state_features.py#L64)

| Feature | Calculation, unit, and missing values | Industrial interpretation and example |
|---|---|---|
| `current_state` | State of the interval containing \(t\), including a state starting exactly at \(t\). Text. | Shows whether a forecast concerns a machine already in disruption. |
| `current_alarm` | Recorded alarm at \(t\), or SQL `NULL` for a blank. Text. | A recurring code can inform investigation. `A_000` means the log records no active alarm. |
| `state_elapsed_seconds` | \((t-\text{run start})/1000\). | Distinguishes a recent stop from one already underway. Downtime starting at 10:10 has lasted 300 seconds at 10:15 even if its alarm changed at 10:14. |
| `ongoing_downtime_seconds` | Elapsed state seconds during unscheduled downtime, or 0 in another state. | The 10:15 example has 300 seconds of ongoing downtime. |
| `ongoing_performance_loss_seconds` | Elapsed state seconds during performance loss, or 0 in another state. | The same example has 0 seconds of ongoing performance loss. |
| `seconds_since_disruption` | 0 during either disruption state. Otherwise \((t-\text{last disruption end at or before }t)/1000\), or `NULL` without prior evidence. | After a return to production at 10:20, the value at 10:23 is 180 seconds. |
| `seconds_since_alarm_activation` | \((t-\text{last confirmed activation})/1000\). A change to another active code is a new activation. `NULL` with no earlier confirmed activation. | At 10:15, an activation at 10:14 gives 60 seconds. A blank alarm on either side of the boundary leaves the change unconfirmed. |

## Rolling state and alarm history

For a state interval \([s,e)\), the contribution in \([t-W,t)\) in milliseconds is

\[
\max(0,\min(e,t)-\max(s,t-W)).
\]

Divide summed milliseconds by 1,000 for seconds or by the window length in milliseconds for a share from 0 to 1. The exported seconds and shares use the following names for **each** of the seven lookbacks. The duration columns use `machine_states`. The event counts use touching state and recorded alarm values on either side of each boundary. Count point events in \((t-W,t]\). A new transition can count at \(t\) while its new state's contribution to historical duration is zero. State duration and transition columns are `NULL` until the whole lookback has a known state. Alarm columns also require some recorded alarm time in the window. [Duration math](../src/time_windows.py#L23), [rolling features](../src/feature_engineering/state_features.py#L64)

| Feature pattern | Calculation and unit | Industrial interpretation and example |
|---|---|---|
| `{state}_seconds_{W}m` and `{state}_share_{W}m` | Sum overlap for each of `production`, `idle`, `scheduled_downtime`, `unscheduled_downtime`, and `performance_loss`. | Separates production, inactive time, planned stops, unplanned stops, and degraded running. For example, 600 production seconds in 900 seconds gives a 0.667 production share. |
| `operational_seconds_{W}m` | Unscheduled downtime seconds plus performance loss seconds. | A recent disruption burden that can test persistence in validation. For `s_1` at 00:45 the one-hour value is \(220.700+6.410=227.110\) seconds. |
| `state_transition_count_{W}m` | Number of known state changes inside the event window. | Shows how often the machine changes condition. Production → downtime → production contributes two changes. |
| `downtime_start_count_{W}m` | Count of transitions into unscheduled downtime. | Shows interruption frequency. Two separate entries into downtime contribute two starts. |
| `alarm_activation_count_{W}m` | Count confirmed changes to an active code, including active-code changes. | Activity frequency provides context for repeated warnings or stops. A recorded all-clear followed by `A_001` contributes one activation. |
| `active_alarm_seconds_{W}m` | Sum clipped seconds with a recorded active code. | Measures evidenced alarm duration. An alarm already active when a one-minute window opens contributes up to 60 seconds. A window with partial alarm readings reports the recorded active time. |

## Detailed stop and alarm patterns

These count events in the same \((t-D,t]\) window. State counts require a full known state window, and alarm measures also require some recorded alarm time. Sources are the same timeline fields as the rolling history. A short stop is counted when it finishes, with both entry and exit confirmed and elapsed time below 600 seconds. [State and stop features](../src/feature_engineering/state_features.py#L64), [alarm recurrence calculation](../src/feature_engineering/state_features.py#L43)

| Feature pattern | Calculation and unit | Industrial interpretation and example |
|---|---|---|
| `short_stop_count_{D}m` | Count completed short unscheduled downtime runs. | Distinguishes frequent brief interruptions. A downtime run from 10:35 to 10:40 counts at 10:40. |
| `production_to_downtime_count_{D}m` | Count direct production → unscheduled downtime changes. | Measures interruptions of normal running. One such transition adds 1. |
| `production_to_performance_loss_count_{D}m` | Count direct production → performance loss changes. | Measures onset of degraded running. One such transition adds 1. |
| `performance_loss_to_downtime_count_{D}m` | Count direct performance loss → unscheduled downtime changes. | Measures how often degraded running gives way to a stop. One such transition adds 1. |
| `recovery_to_production_count_{D}m` | Count changes from either disruption state into production. | Measures returns to running. Downtime → idle → production yields zero direct recoveries. |
| `repeat_downtime_start_count_{D}m` | \(\max(0,\text{downtime starts}-1)\). | Two starts give one repeat. |
| `unique_alarm_codes_{D}m` | Count codes with at least one confirmed activation. | Two activations of `A_001` and one of `A_002` give two unique codes. |
| `repeated_alarm_codes_{D}m` | Count codes with at least two confirmed activations. | The same example gives one repeated code. |
| `repeat_alarm_activations_{D}m` | Confirmed activations minus their unique-code count. | Three activations and two codes give one repeat activation. |
| `alarm_concentration_{D}m` | \(\sum_c (n_c/N)^2\) for \(N>0\), otherwise `NULL`. | The example gives \(5/9\). A value of 1 means all confirmed activations involve one code. |

## Counter quantities and rates

Use `production_counters.previous_start_ms`, `start_ms`, `available_at_ms`, `input_delta`, `output_delta`, and `counter_quality`. The eligible bracket starts at or after \(t-D\) and its valid counter change is available by \(t\). Each bracket contributes its whole quantity and measured time \(b_i\). This avoids spreading a count across an unknown part of an interval. Earlier or later unavailable quantities are absent from the sum. [Counter code](../src/feature_engineering/measurement_features.py#L20)

| Feature pattern | Calculation and unit | Industrial interpretation and example |
|---|---|---|
| `valid_counter_pair_count_{D}m` | Count qualifying pairs, including 0 when none qualify. | Shows the amount of measurement evidence. The real `s_1` example has 3 pairs. |
| `counter_measured_seconds_{D}m` | \(\sum b_i/1000\), including 0 for no pairs. | Time with measured quantities. The example has 2,244.490 seconds. |
| `input_cartons_{D}m`, `output_cartons_{D}m` | Sum valid input or output changes. `NULL` for no pairs. | The example measures 2,258 output cartons. |
| `input_minus_output_cartons_{D}m` | Input sum minus output sum. `NULL` for no pairs. | A 110-carton input and 100-carton output give a difference of 10. The counters can be sampled at different physical process points. |
| `output_cartons_per_hour_{D}m` | \(3{,}600{,}000\sum q_i/\sum b_i\), with output \(q_i\). `NULL` for no pairs. | The real example estimates 3,621.669 cartons per measured hour. |
| `output_rate_std_{D}m` | For bracket rate \(r_i=3{,}600{,}000q_i/b_i\), compute \(\sqrt{\sum b_i(r_i-\bar r)^2/\sum b_i}\), with duration-weighted mean \(\bar r\). `NULL` with fewer than two valid pairs. | Two equally long brackets at 600 and 1,200 cartons/hour have a standard deviation of 300 cartons/hour. |
| `previous_output_cartons_per_hour_{D}m` | The output-rate formula in the preceding detail window, using pairs available at its end \(t-D\). | Provides a lag for comparison. For example, the preceding rate could be 3,000 cartons/hour. |
| `output_rate_change_{D}m` | Current rate minus preceding rate. `NULL` if either is missing. | A rate of 3,600 following 3,000 gives a change of 600 cartons/hour. |

## Reported speed

Use nonnegative `validated_intervals.reported_speed` readings and make each available at its interval's `end_ms`. Speed is the reported setting or reading in cartons per hour. Throughput uses carton counter differences as a separate measurement. Rolling speed summaries use available timestamps in \((t-D,t]\) with equal weight per sample. [Speed code](../src/feature_engineering/measurement_features.py#L87)

| Feature pattern | Calculation and unit | Industrial interpretation and example |
|---|---|---|
| `latest_reported_speed` | Last available speed, or `NULL` without a reading. | Supplies the latest reported condition. The `s_1` example has 4,650. |
| `latest_speed_age_seconds` | \((t-\text{latest availability})/1000\), or `NULL` with no reading. | The 4,650 reading is 1,216.523 seconds old at 00:45. |
| `previous_reported_speed` | Available sample immediately before the latest. `NULL` before two samples. | A lag for speed change. With readings 1,000 and 4,000, the previous reading is 1,000. |
| `reported_speed_change` | Latest minus previous available speed. | In that example the change is 3,000 cartons/hour. |
| `reported_speed_change_per_minute` | Divide speed change by the minutes between the two availabilities. | A 3,000 change over 30 minutes gives 100 cartons/hour per minute. |
| `reported_speed_ewma` | Start with first available speed. At the next sample use \(a s_{\rm prev}+(1-a)v\), where \(a=2^{-\Delta t/30}\) for a gap of \(\Delta t\) minutes. Return the latest smoothed value available at \(t\). | At a 30-minute gap the previous and new speed get equal weight. The example 1,000 → 4,000 gives 2,500. |
| `reported_speed_count_{D}m` | Count available speed samples in the detail window. | Two samples give a count of 2. |
| `reported_speed_mean_{D}m`, `reported_speed_min_{D}m`, `reported_speed_max_{D}m` | Mean, minimum, and maximum over those samples. `NULL` when there are none. | For 1,000 and 4,000 the three values are 2,500, 1,000 and 4,000. |
| `reported_speed_std_{D}m` | Sample standard deviation using \(n-1\). `NULL` with fewer than two readings. | For 1,000 and 4,000 it is about 2,121.32 cartons/hour. |

A compact first model can start with current state, state elapsed time, the recent unscheduled and performance-loss seconds, starts in the last hour, confirmed alarm activations in the last hour, and the last hour's measured output rate. Evaluate longer windows, detailed statistics, and machine identity on chronological validation. Predictive importance is a hypothesis until that comparison is complete. [Stage 04 exercise](../learning/07_FEATURE_ENGINEERING.md)
