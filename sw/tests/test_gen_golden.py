import os
import numpy as np
from gen_golden import gen_golden
from usm.image_io import from_hex


def test_gen_golden_writes_hex_pairs(tmp_path):
    out = str(tmp_path)
    cfg = {"k_frac_bits": 4, "blur_frac_bits": 0, "rounding": True}
    gen_golden(out, size=16, k=1.0, config=cfg)
    assert os.path.exists(os.path.join(out, "gradient_in.hex"))
    assert os.path.exists(os.path.join(out, "gradient_out.hex"))
    text = open(os.path.join(out, "gradient_in.hex")).read()
    img = from_hex(text, 16, 16)
    assert img.shape == (16, 16)
