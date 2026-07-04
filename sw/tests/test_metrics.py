import numpy as np
from usm.metrics import psnr, max_abs_error, error_histogram


def test_psnr_identical_is_inf():
    a = np.full((4, 4), 100, dtype=np.uint8)
    assert psnr(a, a) == float('inf')


def test_psnr_known_value():
    a = np.zeros((1, 1), dtype=np.uint8)
    b = np.array([[255]], dtype=np.uint8)
    # MSE=255^2 → PSNR=20*log10(255/255)=0
    assert abs(psnr(a, b) - 0.0) < 1e-6


def test_max_abs_error():
    a = np.array([[10, 20, 30]], dtype=np.uint8)
    b = np.array([[12, 20, 25]], dtype=np.uint8)
    assert max_abs_error(a, b) == 5


def test_error_histogram():
    a = np.array([[10, 20, 30]], dtype=np.uint8)
    b = np.array([[12, 20, 25]], dtype=np.uint8)
    h = error_histogram(a, b)
    assert h[0] == 1 and h[2] == 1 and h[5] == 1
