"""Principal components of standardised State indicators (v4 analysis plan, limited roles)."""
from __future__ import annotations

import numpy as np


def fit(matrix: np.ndarray, names: list[str]) -> dict:
    X = np.asarray(matrix, float)
    sd = X.std(axis=0, ddof=1)
    bad = [n for n, s in zip(names, sd) if not s > 0]
    if bad:
        raise ValueError(f"zero-variance column(s): {bad}")
    Z = (X - X.mean(axis=0)) / sd
    u, s, vt = np.linalg.svd(Z, full_matrices=False)
    # sign convention: the largest loading of each component is positive
    for i in range(vt.shape[0]):
        if vt[i, np.argmax(np.abs(vt[i]))] < 0:
            vt[i], u[:, i] = -vt[i], -u[:, i]
    var = s ** 2
    return {"names": list(names), "loadings": vt, "explained": var / var.sum(), "scores": u * s}
