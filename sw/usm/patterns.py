import numpy as np


def constant(size: int = 512, value: int = 128) -> np.ndarray:
    return np.full((size, size), value, dtype=np.uint8)


def impulse(size: int = 512) -> np.ndarray:
    img = np.zeros((size, size), dtype=np.uint8)
    img[size // 2, size // 2] = 255
    return img


def gradient(size: int = 512) -> np.ndarray:
    row = np.linspace(0, 255, size).astype(np.uint8)
    return np.tile(row, (size, 1))


def step_edge(size: int = 512) -> np.ndarray:
    img = np.zeros((size, size), dtype=np.uint8)
    img[:, size // 2:] = 255
    return img
