import numpy as np
from usm.float_model import unsharp_float


def test_constant_image_unchanged():
    img = np.full((8, 8), 128, dtype=np.uint8)
    out = unsharp_float(img, k=1.5)
    assert np.array_equal(out, img)      # mask=0 → 不變


def test_center_pixel_known_value():
    img = np.array([[100, 100, 100],
                    [100, 200, 100],
                    [100, 100, 100]], dtype=np.uint8)
    out = unsharp_float(img, k=0.5)
    # ws(center)=2000, blur=125.0, mask=75, out=200+0.5*75=237.5 → round 238
    assert out[1, 1] == 238


def test_output_is_uint8_and_clipped():
    img = np.array([[0, 0, 0],
                    [0, 255, 0],
                    [0, 0, 0]], dtype=np.uint8)
    out = unsharp_float(img, k=5.0)
    assert out.dtype == np.uint8
    assert out.max() <= 255 and out.min() >= 0
