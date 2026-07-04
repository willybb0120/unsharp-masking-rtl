import numpy as np

GAUSSIAN_3X3 = np.array([[1, 2, 1],
                         [2, 4, 2],
                         [1, 2, 1]], dtype=np.int64)


def pad_edge(img: np.ndarray) -> np.ndarray:
    return np.pad(img.astype(np.int64), pad_width=1, mode='edge')


def weighted_sum(img: np.ndarray) -> np.ndarray:
    p = pad_edge(img)
    h, w = img.shape
    acc = np.zeros((h, w), dtype=np.int64)
    for di in range(3):
        for dj in range(3):
            acc += GAUSSIAN_3X3[di, dj] * p[di:di + h, dj:dj + w]
    return acc
