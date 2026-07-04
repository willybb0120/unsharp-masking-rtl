import numpy as np
from usm.core import GAUSSIAN_3X3, pad_edge, weighted_sum


def test_gaussian_weights_sum_to_16():
    assert GAUSSIAN_3X3.sum() == 16


def test_pad_edge_replicates_border():
    img = np.array([[1, 2], [3, 4]], dtype=np.uint8)
    p = pad_edge(img)
    assert p.shape == (4, 4)
    assert p[0, 0] == 1          # 角落複製
    assert p[0, 1] == 1 and p[0, 2] == 2  # 上緣複製第一列
    assert p[3, 3] == 4


def test_weighted_sum_constant_image():
    img = np.full((5, 5), 100, dtype=np.uint8)
    ws = weighted_sum(img)
    assert ws.shape == (5, 5)
    assert np.all(ws == 100 * 16)   # 常數圖：每點 = 值 × 權重總和


def test_weighted_sum_impulse_neighbor():
    img = np.zeros((5, 5), dtype=np.uint8)
    img[2, 2] = 255                 # 中心脈衝
    ws = weighted_sum(img)
    assert ws[2, 2] == 4 * 255      # 中心權重 4
    assert ws[2, 3] == 2 * 255      # 右鄰：脈衝落在其左，權重 2
    assert ws[3, 3] == 1 * 255      # 對角：權重 1
