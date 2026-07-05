import os
import numpy as np
from usm.core import pad_edge


def windows_of(img: np.ndarray) -> list:
    p = pad_edge(img)                 # 邊緣複製，尺寸 (H+2, W+2)
    h, w = img.shape
    out = []
    for i in range(h):
        for j in range(w):
            blk = p[i:i + 3, j:j + 3].reshape(-1)
            out.append([int(v) for v in blk])
    return out


def write_stream_and_windows(img: np.ndarray, stream_path: str,
                             win_path: str) -> None:
    os.makedirs(os.path.dirname(stream_path), exist_ok=True)
    with open(stream_path, "w") as f:
        f.write("".join(f"{int(v):02x}\n" for v in img.ravel()))
    with open(win_path, "w") as f:
        for win in windows_of(img):
            f.write(" ".join(f"{v:02x}" for v in win) + "\n")
