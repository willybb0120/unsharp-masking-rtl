import numpy as np
from usm.core import weighted_sum


def unsharp_float(img: np.ndarray, k: float) -> np.ndarray:
    center = img.astype(np.float64)
    blur = weighted_sum(img) / 16.0
    out = center + k * (center - blur)
    return np.clip(np.round(out), 0, 255).astype(np.uint8)
