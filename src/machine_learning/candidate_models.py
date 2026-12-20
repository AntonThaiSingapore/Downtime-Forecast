"""Training-only baselines and fixed classifier candidates for Stage 06."""

from time import perf_counter
import warnings

import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from threadpoolctl import threadpool_limits
from xgboost import XGBClassifier

from src.check_workspace import MACHINES
from src.feature_engineering.target_windows import TARGET_THRESHOLD_MS
from src.machine_learning.training_data import FEATURES, NUMERIC_FEATURES


SEED = 42
MODEL_SETTINGS = {
    "logistic_regression": {"C": 1.0, "max_iter": 400, "solver": "lbfgs"},
    "random_forest": {
        "n_estimators": 80, "max_depth": 12, "min_samples_leaf": 50,
        "max_samples": 0.6, "max_features": "sqrt",
    },
    "xgboost": {
        "n_estimators": 160, "learning_rate": 0.05, "max_depth": 5,
        "min_child_weight": 16, "subsample": 0.85, "colsample_bytree": 0.9,
        "reg_lambda": 2.0, "tree_method": "hist", "device": "cpu", "eval_metric": "logloss",
    },
}


def persistence_groups(seconds):
    """Put each previous-window duration into its benchmark group."""
    return np.select(
        (np.isnan(seconds), seconds >= TARGET_THRESHOLD_MS / 1000),
        ("unavailable", "at_least_10_minutes"),
        default="below_10_minutes",
    )


def fit_baselines(train):
    """Estimate a fleet-wide rate and rates conditional on recent disruption."""
    groups = persistence_groups(train["past_disruption_seconds"].to_numpy())
    target = train["target"].to_numpy()
    prevalence = float(target.mean())
    rates = {}
    for condition in ("below_10_minutes", "at_least_10_minutes", "unavailable"):
        labels = target[groups == condition]
        count = len(labels)
        positive = int(labels.sum())
        rates[condition] = {
            "training_origins": count, "positive": positive,
            "probability": positive / count if count else prevalence,
        }
    return {"prevalence": prevalence, "persistence": rates}


def make_preprocessor(include_machine, scale_numeric=False):
    """Prepare the same point-in-time inputs for the fitted estimators."""
    numeric_steps = [("impute", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True))]
    if scale_numeric:
        numeric_steps.append(("scale", StandardScaler()))
    categories = ["current_state", "equipment_id"] if include_machine else ["current_state"]
    return ColumnTransformer([
        ("numeric", Pipeline(numeric_steps), list(NUMERIC_FEATURES)),
        ("category", OneHotEncoder(handle_unknown="ignore", sparse_output=False), categories),
    ])


def make_pipeline(algorithm, include_machine, threads):
    """Fit medians, encodings, scaling and the classifier together."""
    parameters = {**MODEL_SETTINGS[algorithm], "random_state": SEED}
    if algorithm == "logistic_regression":
        classifier = LogisticRegression(**parameters)
    elif algorithm == "random_forest":
        classifier = RandomForestClassifier(**parameters, n_jobs=threads)
    else:
        classifier = XGBClassifier(**parameters, n_jobs=threads)
    preprocessor = make_preprocessor(include_machine, scale_numeric=algorithm == "logistic_regression")
    return Pipeline([("preprocess", preprocessor), ("classifier", classifier)])


def fit_pipeline(train, algorithm, include_machine, threads):
    """Return a trained pipeline and its measured runtime and convergence messages."""
    if set(train["target"].unique()) != {0, 1}:
        raise ValueError("A classifier training group needs examples of both outcomes")
    model = make_pipeline(algorithm, include_machine, threads)
    features = [*FEATURES, "equipment_id"] if include_machine else list(FEATURES)
    start = perf_counter()
    with threadpool_limits(limits=threads, user_api="blas"), warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ConvergenceWarning)
        model.fit(train[features], train["target"])
    return model, {
        "rows": len(train),
        "fit_seconds": round(perf_counter() - start, 3),
        "convergence_warnings": [str(item.message) for item in caught if issubclass(item.category, ConvergenceWarning)],
    }


def train_bundle(train, horizon, algorithms, threads):
    """Fit pooled, machine-aware pooled and separate machine models."""
    baselines = fit_baselines(train)
    models, fits = {}, []
    for algorithm in algorithms:
        fitted = models[algorithm] = {"per_machine": {}}
        for scope in ("pooled", "pooled_with_machine"):
            print(f"{horizon} min | {algorithm} | {scope}", flush=True)
            fitted[scope], stats = fit_pipeline(train, algorithm, scope == "pooled_with_machine", threads)
            fits.append({"algorithm": algorithm, "scope": scope, **stats})
        for machine in MACHINES:
            data = train.loc[train["equipment_id"] == machine]
            print(f"{horizon} min | {algorithm} | {machine}", flush=True)
            fitted["per_machine"][machine], stats = fit_pipeline(data, algorithm, False, threads)
            fits.append({"algorithm": algorithm, "scope": "per_machine", "equipment_id": machine, **stats})
    return {
        "horizon_minutes": horizon,
        "features": list(FEATURES),
        "baselines": baselines,
        "models": models,
    }, fits


def score_classifier(bundle, frame, algorithm, scope):
    """Apply a single fitted candidate to the historical inputs in row order."""
    fits = bundle["models"][algorithm]
    features = bundle["features"]
    if scope == "pooled":
        return fits[scope].predict_proba(frame[features])[:, 1]
    if scope == "pooled_with_machine":
        return fits[scope].predict_proba(frame[[*features, "equipment_id"]])[:, 1]
    output = np.full(len(frame), np.nan)
    for machine, pipeline in fits["per_machine"].items():
        rows = frame["equipment_id"] == machine
        if rows.any():
            output[rows.to_numpy()] = pipeline.predict_proba(frame.loc[rows, features])[:, 1]
    return output


def score_bundle(bundle, frame):
    """Yield candidate probabilities aligned with the original forecast rows."""
    baselines = bundle["baselines"]
    yield "prevalence", "pooled", np.full(len(frame), baselines["prevalence"])
    groups = persistence_groups(frame["past_disruption_seconds"].to_numpy())
    persistence = np.full(len(frame), baselines["prevalence"])
    for group, row in baselines["persistence"].items():
        persistence[groups == group] = row["probability"]
    yield "persistence", "pooled", persistence

    for algorithm in bundle["models"]:
        for scope in ("pooled", "pooled_with_machine", "per_machine"):
            yield algorithm, scope, score_classifier(bundle, frame, algorithm, scope)
