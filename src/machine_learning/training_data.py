"""Select historical predictors and complete development labels for one horizon."""

import json

from src.check_workspace import MACHINES
from src.data_engineering.build_database import file_digest
from src.feature_engineering.build_features import FEATURE_PATH
from src.feature_engineering.build_targets import AUDIT_PATH as TARGET_AUDIT_PATH, TARGET_PATH
from src.feature_engineering.target_windows import SPLIT_ENDS, TARGET_THRESHOLD_MS
from src.time_windows import MINUTE_MS, sgt_midnight_ms


NUMERIC_FEATURES = (
    "state_elapsed_seconds",
    "unscheduled_downtime_seconds_15m",
    "performance_loss_seconds_15m",
    "unscheduled_downtime_seconds_60m",
    "performance_loss_seconds_60m",
    "downtime_start_count_60m",
    "alarm_activation_count_60m",
    "output_cartons_per_hour_60m",
    "counter_measured_seconds_60m",
    "latest_reported_speed",
    "latest_speed_age_seconds",
)
FEATURES = ("current_state", *NUMERIC_FEATURES)


def check_inputs(root):
    """Ensure the feature and outcome files belong to the audited Stage 05 build."""
    audit = json.loads((root / TARGET_AUDIT_PATH).read_text(encoding="utf-8"))
    fingerprints = {str(path): file_digest(root / path) for path in (FEATURE_PATH, TARGET_PATH)}
    expected = {
        str(FEATURE_PATH): audit.get("input_sha256", {}).get(str(FEATURE_PATH)),
        str(TARGET_PATH): audit.get("artifacts", {}).get(str(TARGET_PATH), {}).get("sha256"),
    }
    if audit.get("integrity") != "Pass" or fingerprints != expected:
        raise ValueError("The Stage 04 features and Stage 05 targets must match the Stage 05 audit")
    if (audit.get("threshold_ms") != TARGET_THRESHOLD_MS
            or audit.get("split_ends_sgt_exclusive") != {name: end.isoformat() for name, end in SPLIT_ENDS}):
        raise ValueError("Stage 05 labels must use the approved threshold and chronological splits")
    return audit, fingerprints


def read_model_rows(connection, root, horizon, splits, labeled_only):
    """Project the approved historical inputs for the requested chronological split."""
    history = ", ".join(f"f.{name}" for name in NUMERIC_FEATURES)
    frame = connection.execute(f"""
        SELECT f.equipment_id, f.origin_ms, f.origin_sgt, f.trigger_type, f.current_state,
               {history}, f.operational_seconds_{horizon}m AS past_disruption_seconds,
               t.split, t.window_end_ms, t.target, t.outcome_status
        FROM read_parquet(?) AS f
        JOIN read_parquet(?) AS t USING (equipment_id, origin_ms)
        WHERE t.horizon_minutes = ?
          AND t.split IN (SELECT UNNEST(?::VARCHAR[]))
          AND (NOT ? OR (t.outcome_status = 'labeled' AND t.target IS NOT NULL))
        ORDER BY f.origin_ms, f.equipment_id
    """, [str(root / FEATURE_PATH), str(root / TARGET_PATH), horizon, list(splits), labeled_only]).fetchdf()
    if frame.duplicated(["equipment_id", "origin_ms"]).any():
        raise ValueError("The model join returned duplicate forecast origins")
    return frame


def load_development(connection, root, horizon, audit):
    """Assign the labeled inputs to the verified training and September sets."""
    frame = read_model_rows(connection, root, horizon, ("train", "validation"), labeled_only=True)

    counts = {
        row["split"]: (row["labeled"], row["positive"])
        for row in audit["counts_by_split_and_horizon"]
        if row["horizon_minutes"] == horizon and row["split"] in ("train", "validation")
    }
    split_ends = dict(SPLIT_ENDS)
    validation_start = sgt_midnight_ms(split_ends["train"])
    train = frame.loc[frame["split"] == "train"].copy()
    validation = frame.loc[frame["split"] == "validation"].copy()
    for name, subset in (("train", train), ("validation", validation)):
        if (len(subset), int(subset["target"].sum())) != counts.get(name) or subset.empty:
            raise ValueError(f"{horizon}-minute {name} label counts differ from the Stage 05 audit")
        if (set(subset["equipment_id"]) != set(MACHINES)
                or set(subset["target"].unique()) != {0, 1}
                or (subset["window_end_ms"] != subset["origin_ms"] + horizon * MINUTE_MS).any()
                or (subset["window_end_ms"] > sgt_midnight_ms(split_ends[name])).any()):
            raise ValueError(f"{horizon}-minute {name} inputs have invalid machines, labels or time bounds")
    if (validation["origin_ms"] < validation_start).any() or (train["origin_ms"] >= validation_start).any():
        raise ValueError("Development origins must be in their assigned periods")
    return train, validation
