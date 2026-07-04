import os
from usm import patterns
from usm.fixed_model import unsharp_fixed
from usm.image_io import to_hex

PATTERNS = {
    "constant": lambda s: patterns.constant(s, value=128),
    "impulse": patterns.impulse,
    "gradient": patterns.gradient,
    "step_edge": patterns.step_edge,
}


def gen_golden(out_dir: str, size: int, k: float, config: dict) -> None:
    os.makedirs(out_dir, exist_ok=True)
    for name, fn in PATTERNS.items():
        img = fn(size)
        out = unsharp_fixed(img, k, **config)
        with open(os.path.join(out_dir, f"{name}_in.hex"), "w") as f:
            f.write(to_hex(img))
        with open(os.path.join(out_dir, f"{name}_out.hex"), "w") as f:
            f.write(to_hex(out))


if __name__ == "__main__":
    gen_golden("golden", size=512, k=1.0,
               config={"k_frac_bits": 4, "blur_frac_bits": 0, "rounding": True})
    print("golden vectors written to ./golden")
