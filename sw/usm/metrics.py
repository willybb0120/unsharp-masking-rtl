import numpy as np


def psnr(a: np.ndarray, b: np.ndarray) -> float:
    diff = a.astype(np.float64) - b.astype(np.float64)
    mse = np.mean(diff ** 2)
    if mse == 0:
        return float('inf')
    return 20.0 * np.log10(255.0 / np.sqrt(mse))


def max_abs_error(a: np.ndarray, b: np.ndarray) -> int:
    return int(np.max(np.abs(a.astype(np.int64) - b.astype(np.int64))))


def error_histogram(a: np.ndarray, b: np.ndarray) -> dict:
    err = np.abs(a.astype(np.int64) - b.astype(np.int64)).ravel()
    values, counts = np.unique(err, return_counts=True)
    return {int(v): int(c) for v, c in zip(values, counts)}
