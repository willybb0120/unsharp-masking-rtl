import numpy as np
from usm.fixed_model import round_shift, unsharp_fixed


def test_round_shift_positive():
    assert round_shift(10, 2, rounding=True) == 3    # 2.5 → 3
    assert round_shift(10, 2, rounding=False) == 2   # 截斷


def test_round_shift_negative():
    assert round_shift(-10, 2, rounding=True) == -2  # -2.5 → -2（加半後算術右移）


def test_round_shift_zero_shift():
    assert round_shift(7, 0) == 7


def test_constant_image_unchanged():
    img = np.full((8, 8), 128, dtype=np.uint8)
    out = unsharp_fixed(img, k=1.5)
    assert np.array_equal(out, img)


def test_center_pixel_rounding_config():
    img = np.array([[100, 100, 100],
                    [100, 200, 100],
                    [100, 100, 100]], dtype=np.uint8)
    # ws=2000, blur0=125, mask=75, k_int=8, prod=600, scaled=round_shift(600,4)=38
    out = unsharp_fixed(img, k=0.5, k_frac_bits=4, blur_frac_bits=0, rounding=True)
    assert out[1, 1] == 238


def test_center_pixel_truncation_differs():
    img = np.array([[100, 100, 100],
                    [100, 200, 100],
                    [100, 100, 100]], dtype=np.uint8)
    # 截斷：scaled=600>>4=37 → 237
    out = unsharp_fixed(img, k=0.5, k_frac_bits=4, blur_frac_bits=0, rounding=False)
    assert out[1, 1] == 237
