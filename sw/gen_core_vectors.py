import os
import numpy as np
from usm.fixed_model import unsharp_fixed


def gen_core_vectors(path: str, n: int = 500, seed: int = 0) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rng = np.random.default_rng(seed)
    lines = []
    for _ in range(n):
        w = rng.integers(0, 256, size=(3, 3), dtype=np.uint8)
        k = int(rng.integers(0, 256))       # Q4.4 原始值 0..255
        exp = unsharp_fixed(w, k / 16.0, k_frac_bits=4,
                            blur_frac_bits=0, rounding=True)[1, 1]
        vals = list(w.ravel()) + [k, int(exp)]
        lines.append(" ".join(f"{v:02x}" for v in vals))
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "..", "rtl", "tb", "vectors", "core_vectors.hex")
    gen_core_vectors(out, n=500, seed=0)
    print("wrote", os.path.relpath(out, os.path.join(here, "..")))
