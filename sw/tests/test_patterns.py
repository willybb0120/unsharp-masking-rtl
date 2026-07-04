import numpy as np
from usm.patterns import constant, impulse, gradient, step_edge


def test_constant():
    img = constant(16, value=200)
    assert img.shape == (16, 16) and img.dtype == np.uint8
    assert np.all(img == 200)


def test_impulse():
    img = impulse(16)
    assert img[8, 8] == 255
    assert img.sum() == 255      # 只有一點亮


def test_gradient_monotonic():
    img = gradient(16)
    assert img[0, 0] == 0 and img[0, -1] == 255
    assert np.all(np.diff(img[0].astype(int)) >= 0)


def test_step_edge():
    img = step_edge(16)
    assert np.all(img[:, :8] == 0)
    assert np.all(img[:, 8:] == 255)
