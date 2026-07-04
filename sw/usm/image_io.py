import numpy as np
from PIL import Image


def load_gray(path: str) -> np.ndarray:
    return np.array(Image.open(path).convert("L"), dtype=np.uint8)


def save_gray(path: str, img: np.ndarray) -> None:
    Image.fromarray(img.astype(np.uint8), mode="L").save(path)


def to_hex(img: np.ndarray) -> str:
    return "".join(f"{int(p):02x}\n" for p in img.ravel())


def from_hex(text: str, height: int, width: int) -> np.ndarray:
    vals = [int(line, 16) for line in text.strip().split("\n")]
    return np.array(vals, dtype=np.uint8).reshape(height, width)
