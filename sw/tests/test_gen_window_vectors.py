import numpy as np
from gen_window_vectors import windows_of


def test_center_window_interior():
    img = np.arange(25, dtype=np.uint8).reshape(5, 5)
    w = windows_of(img)
    assert len(w) == 25
    # (2,2) 內部窗 = 周圍 3x3
    idx = 2 * 5 + 2
    assert w[idx] == [6, 7, 8, 11, 12, 13, 16, 17, 18]


def test_corner_replicates():
    img = np.arange(25, dtype=np.uint8).reshape(5, 5)
    w = windows_of(img)
    # (0,0) 角落：上、左皆複製 → [0,0,1, 0,0,1, 5,5,6]
    assert w[0] == [0, 0, 1, 0, 0, 1, 5, 5, 6]
    # (4,4) 角落：下、右皆複製
    assert w[24] == [18, 19, 19, 23, 24, 24, 23, 24, 24]
