import numpy as np
from usm.core import weighted_sum


def round_shift(x, s: int, rounding: bool = True):
    if s == 0:
        return x
    if rounding:
        return (x + (1 << (s - 1))) >> s
    return x >> s


def unsharp_fixed(img: np.ndarray, k: float,
                  k_frac_bits: int = 4,
                  blur_frac_bits: int = 0,
                  rounding: bool = True) -> np.ndarray:
    assert 0 <= blur_frac_bits <= 4, "blur_frac_bits 必須在 0~4"
    center = img.astype(np.int64)
    k_int = int(round(k * (1 << k_frac_bits)))
    ws = weighted_sum(img)
    blur_b = round_shift(ws, 4 - blur_frac_bits, rounding)
    center_b = center << blur_frac_bits
    mask_b = center_b - blur_b
    prod = k_int * mask_b
    scaled = round_shift(prod, k_frac_bits + blur_frac_bits, rounding)
    result = np.clip(center + scaled, 0, 255)
    return result.astype(np.uint8)
