import numpy as np
from usm.patterns import gradient
from usm.sweep_import_shim import run_sweep   # 見 plan Step 3 說明


def test_sweep_returns_rows_with_keys():
    img = gradient(32)
    rows = run_sweep(img, k=1.0,
                     k_frac_bits_list=[2, 4, 8],
                     blur_frac_bits_list=[0],
                     rounding_list=[True])
    assert len(rows) == 3
    for r in rows:
        assert set(r.keys()) == {"k_frac_bits", "blur_frac_bits",
                                 "rounding", "psnr", "max_err"}


def test_more_k_frac_bits_not_worse():
    img = gradient(32)
    rows = run_sweep(img, k=1.3,
                     k_frac_bits_list=[2, 8],
                     blur_frac_bits_list=[0],
                     rounding_list=[True])
    by_bits = {r["k_frac_bits"]: r["max_err"] for r in rows}
    assert by_bits[8] <= by_bits[2]     # 位數越多，最大誤差不會變差
