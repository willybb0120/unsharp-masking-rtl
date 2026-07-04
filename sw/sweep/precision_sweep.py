import csv
import numpy as np
from usm.float_model import unsharp_float
from usm.fixed_model import unsharp_fixed
from usm.metrics import psnr, max_abs_error


def run_sweep(img, k, k_frac_bits_list, blur_frac_bits_list, rounding_list):
    ref = unsharp_float(img, k)
    rows = []
    for kf in k_frac_bits_list:
        for b in blur_frac_bits_list:
            for rnd in rounding_list:
                out = unsharp_fixed(img, k, k_frac_bits=kf,
                                    blur_frac_bits=b, rounding=rnd)
                rows.append({
                    "k_frac_bits": kf,
                    "blur_frac_bits": b,
                    "rounding": rnd,
                    "psnr": psnr(ref, out),
                    "max_err": max_abs_error(ref, out),
                })
    return rows


def save_csv(rows, path: str) -> None:
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def plot_psnr_vs_kbits(rows, path: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    xs = [r["k_frac_bits"] for r in rows]
    ys = [r["psnr"] for r in rows]
    plt.figure()
    plt.plot(xs, ys, marker="o")
    plt.xlabel("k fractional bits")
    plt.ylabel("PSNR (dB)")
    plt.title("Precision sweep: PSNR vs k fractional bits")
    plt.grid(True)
    plt.savefig(path)
    plt.close()
