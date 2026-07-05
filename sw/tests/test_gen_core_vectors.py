import numpy as np
from gen_core_vectors import gen_core_vectors
from usm.fixed_model import unsharp_fixed


def test_vectors_match_model(tmp_path):
    path = str(tmp_path / "v.hex")
    gen_core_vectors(path, n=50, seed=1)
    lines = [ln for ln in open(path).read().strip().split("\n")]
    assert len(lines) == 50
    for ln in lines:
        vals = [int(t, 16) for t in ln.split()]
        assert len(vals) == 11
        w = np.array(vals[:9], dtype=np.uint8).reshape(3, 3)
        k, exp = vals[9], vals[10]
        got = unsharp_fixed(w, k / 16.0, k_frac_bits=4,
                            blur_frac_bits=0, rounding=True)[1, 1]
        assert int(got) == exp
