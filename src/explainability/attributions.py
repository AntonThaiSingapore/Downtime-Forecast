"""Estimate grouped SHAP on the calibrated probability scale."""

import numpy as np


def choose_reference(training, size):
    """Take the middle row of each equally sized block of sorted training origins."""
    if size < 1 or size > len(training):
        raise ValueError("The SHAP reference needs at least one available training row per block")
    ordered = training.sort_values(["origin_ms", "equipment_id"])
    positions = (2 * np.arange(size) + 1) * len(ordered) // (2 * size)
    return ordered.iloc[positions]


def transformed_groups(preprocessor, features):
    """Map each original feature to its encoded values and missing indicator."""
    encoded = list(preprocessor.get_feature_names_out())
    groups = [
        [index for index, name in enumerate(encoded)
         if name in (f"numeric__{feature}", f"numeric__missingindicator_{feature}")
         or name.startswith(f"category__{feature}_")]
        for feature in features
    ]
    if not all(groups) or sorted(index for group in groups for index in group) != list(range(len(encoded))):
        raise ValueError("Each transformed input must belong to exactly one SHAP feature")
    return groups


def path_contributions(values, reference, groups, order, predict, initial, final):
    """Replace the input groups in one order and return the changes along the path."""
    working = np.broadcast_to(reference, values.shape).copy()
    # Each intermediate prediction reuses all feature replacements from the previous step.
    hybrids = np.empty((len(order) - 1, *values.shape), dtype=values.dtype)
    for step, group_index in enumerate(order[:-1]):
        columns = groups[group_index]
        working[:, columns] = values[:, columns]
        hybrids[step] = working
    scores = np.empty((len(order) + 1, len(values)))
    scores[0] = initial
    scores[-1] = final
    if len(hybrids):
        scores[1:-1] = predict(hybrids.reshape(-1, values.shape[1])).reshape(len(hybrids), len(values))
    return np.diff(scores, axis=0).T


def permutation_shap(values, background, groups, predict, *, pairs, seed, batch_size=2048):
    """Average forward and reverse feature paths over a fixed reference sample."""
    if len(background) < 1 or not groups or pairs < 1 or batch_size < 1:
        raise ValueError("SHAP needs reference rows, feature groups, and positive path and batch counts")
    baseline_scores = predict(background)
    explained_scores = predict(values)
    contributions = np.zeros((len(values), len(groups)), dtype=float)
    rng = np.random.default_rng(seed)
    for reference, initial in zip(background, baseline_scores):
        for _ in range(pairs):
            order = rng.permutation(len(groups))
            for path in (order, order[::-1]):
                for start in range(0, len(values), batch_size):
                    batch = slice(start, start + batch_size)
                    contributions[batch, path] += path_contributions(
                        values[batch], reference, groups, path, predict, initial, explained_scores[batch],
                    )
    contributions /= 2 * pairs * len(background)
    base = float(np.mean(baseline_scores))
    if not np.isfinite(contributions).all() or not np.allclose(
        base + contributions.sum(axis=1), explained_scores, rtol=0, atol=1e-10,
    ):
        raise ValueError("SHAP contributions must reconstruct the calibrated probabilities")
    return base, baseline_scores, explained_scores, contributions
