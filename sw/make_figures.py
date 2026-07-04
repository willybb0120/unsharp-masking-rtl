"""產生 Plan 1 精度分析的論文級圖表（PNG）。

可重現：`cd sw && python make_figures.py`，輸出到 docs/reports/figures/。
資料為最嚴苛條件：random noise 256x256 + 不可整除 k，固定 blur_frac_bits=0。
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

# 註冊中文 sans 字型（涵蓋中英文），避免中文顯示為豆腐框
_CJK = "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf"
if os.path.exists(_CJK):
    fm.fontManager.addfont(_CJK)

from usm.float_model import unsharp_float
from usm.fixed_model import unsharp_fixed
from usm.metrics import psnr, max_abs_error, error_histogram

# ---- 輸出路徑（相對 repo root）----
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "docs", "reports", "figures")
os.makedirs(OUT, exist_ok=True)

# ---- dataviz 設計 tokens（light 論文底）----
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK2 = "#52514e"
MUTED = "#898781"
GRID = "#e1e0d9"
# 類別色 slot 1-4（已驗證色盲安全）+ 不同 marker 形狀作次要編碼
SERIES = [("#2a78d6", "o"), ("#1baf7a", "s"), ("#eda100", "^"), ("#008300", "D")]

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
    # 字型鏈：DejaVu 出數字/英文，Droid Sans Fallback 補中文（逐字回退）
    "font.family": ["DejaVu Sans", "Droid Sans Fallback"], "font.size": 11,
    "axes.edgecolor": "#c3c2b7", "axes.labelcolor": INK2,
    "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.axisbelow": True, "legend.frameon": False,
})

KF = [1, 2, 3, 4, 5, 6, 8]
K_VALUES = [0.7, 1.3, 1.6, 2.3]

rng = np.random.default_rng(0)
noise = rng.integers(0, 256, size=(256, 256), dtype=np.uint8)

# ---- 計算掃描資料 ----
maxerr = {k: [] for k in K_VALUES}
psnr_v = {k: [] for k in K_VALUES}
for k in K_VALUES:
    ref = unsharp_float(noise, k)
    for kf in KF:
        out = unsharp_fixed(noise, k, k_frac_bits=kf, blur_frac_bits=0, rounding=True)
        maxerr[k].append(max_abs_error(ref, out))
        psnr_v[k].append(psnr(ref, out))


def _style_axes(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(length=0)


def _line_chart(data, ylabel, title, fname, knee_kf=4, ylog=False):
    fig, ax = plt.subplots(figsize=(7, 4.4), dpi=150)
    for (k, (color, marker)) in zip(K_VALUES, SERIES):
        ax.plot(KF, data[k], color=color, marker=marker, markersize=7,
                linewidth=2, label=f"k = {k}", markeredgecolor=SURFACE,
                markeredgewidth=1.2, zorder=3)
    if ylog:
        ax.set_yscale("log")
    # 膝點參考線 + 標註（y 用軸比例座標，不干擾資料自動縮放）
    ax.axvline(knee_kf, color=MUTED, lw=1, ls=(0, (4, 3)), zorder=1)
    ax.text(knee_kf, 0.97, "  Q4.4 選定", color=INK2, fontsize=9,
            va="top", ha="left", transform=ax.get_xaxis_transform())
    ax.set_xlabel("k 小數位數 (k_frac_bits)")
    ax.set_ylabel(ylabel)
    ax.set_title(title, color=INK, fontsize=13, fontweight="bold", loc="left", pad=12)
    ax.set_xticks(KF)
    _style_axes(ax)
    ax.legend(loc="best", fontsize=10, labelcolor=INK2)
    fig.tight_layout()
    p = os.path.join(OUT, fname)
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    return p


# ---- Fig 1: 最大誤差 vs k_frac_bits（決策驅動）----
p1 = _line_chart(
    maxerr, "最大絕對誤差 (LSB)",
    "最大誤差隨 k 小數位數收斂（越低越好）",
    "fig1_maxerr_vs_kbits.png")

# ---- Fig 2: PSNR vs k_frac_bits ----
p2 = _line_chart(
    psnr_v, "PSNR (dB)",
    "PSNR 隨 k 小數位數提升（越高越好）",
    "fig2_psnr_vs_kbits.png")

# ---- Fig 3: 選定配置 Q4.4 的誤差分布 ----
ref = unsharp_float(noise, 1.3)
out = unsharp_fixed(noise, 1.3, k_frac_bits=4, blur_frac_bits=0, rounding=True)
hist = error_histogram(ref, out)
total = sum(hist.values())
errs = sorted(hist.keys())
pct = [100.0 * hist[e] / total for e in errs]

fig, ax = plt.subplots(figsize=(7, 4.4), dpi=150)
bars = ax.bar([str(e) for e in errs], pct, color="#2a78d6", width=0.6,
              edgecolor=SURFACE, linewidth=1.2, zorder=3)
for b, v in zip(bars, pct):
    ax.text(b.get_x() + b.get_width() / 2, v + 1, f"{v:.1f}%",
            ha="center", va="bottom", fontsize=9, color=INK2)
ax.set_xlabel("絕對誤差 (LSB)")
ax.set_ylabel("像素佔比 (%)")
ax.set_title("選定配置 Q4.4 的誤差分布（k=1.3, worst-case noise）",
             color=INK, fontsize=13, fontweight="bold", loc="left", pad=12)
ax.set_ylim(0, max(pct) * 1.15)
_style_axes(ax)
fig.tight_layout()
p3 = os.path.join(OUT, "fig3_error_hist.png")
fig.savefig(p3, bbox_inches="tight")
plt.close(fig)

# ===================================================================
#  真實影像（cameraman）前後對比與分析
# ===================================================================
from usm.image_io import load_gray

CAM = os.path.join(HERE, "images", "cameraman.png")
cam = load_gray(CAM)          # 512x512 8-bit 灰階
K_DEMO = 1.5
CFG = dict(k_frac_bits=4, blur_frac_bits=0, rounding=True)

cam_sharp = unsharp_fixed(cam, K_DEMO, **CFG)   # 定點模型 = 硬體輸出


def _imshow(ax, img, title, cmap="gray", vmin=0, vmax=255):
    ax.imshow(img, cmap=cmap, vmin=vmin, vmax=vmax, interpolation="nearest")
    ax.set_title(title, fontsize=11, color=INK, pad=6)
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_edgecolor("#c3c2b7")


# ---- Fig 4: 前後對比（全圖 + 局部放大）----
crop = (slice(180, 340), slice(180, 340))   # 相機與人物細節區
fig, axs = plt.subplots(2, 2, figsize=(8, 8.4), dpi=150)
_imshow(axs[0, 0], cam, "原圖 (input)")
_imshow(axs[0, 1], cam_sharp, f"銳化後 (k={K_DEMO}, Q4.4)")
_imshow(axs[1, 0], cam[crop], "原圖 — 局部放大")
_imshow(axs[1, 1], cam_sharp[crop], "銳化後 — 局部放大")
fig.suptitle("Unsharp Masking 前後對比（cameraman）", fontsize=14,
             fontweight="bold", color=INK, x=0.02, ha="left")
fig.tight_layout(rect=[0, 0, 1, 0.97])
p4 = os.path.join(OUT, "fig4_before_after.png")
fig.savefig(p4, bbox_inches="tight"); plt.close(fig)

# ---- Fig 5: 銳化強度 k 的效果 ----
fig, axs = plt.subplots(1, 4, figsize=(13, 3.6), dpi=150)
_imshow(axs[0], cam, "原圖")
for ax, kv in zip(axs[1:], (0.5, 1.0, 2.0)):
    _imshow(ax, unsharp_fixed(cam, kv, **CFG), f"k = {kv}")
fig.suptitle("銳化強度 k 的效果（Q4.4）", fontsize=14, fontweight="bold",
             color=INK, x=0.02, ha="left")
fig.tight_layout(rect=[0, 0, 1, 0.94])
p5 = os.path.join(OUT, "fig5_k_effect.png")
fig.savefig(p5, bbox_inches="tight"); plt.close(fig)

# ---- Fig 6: 高頻遮罩 + 定點vs浮點誤差圖 ----
from usm.core import weighted_sum as _ws
ref_cam = unsharp_float(cam, K_DEMO)
mask = cam.astype(np.float64) - _ws(cam) / 16.0     # 高頻成分 center − blur
err = np.abs(ref_cam.astype(int) - cam_sharp.astype(int))

fig, axs = plt.subplots(1, 2, figsize=(10, 5), dpi=150)
m = np.abs(mask).max()
im0 = axs[0].imshow(mask, cmap="coolwarm", vmin=-m, vmax=m, interpolation="nearest")
axs[0].set_title("高頻遮罩 center − blur（藍負／紅正）", fontsize=11, color=INK, pad=6)
axs[0].set_xticks([]); axs[0].set_yticks([])
fig.colorbar(im0, ax=axs[0], fraction=0.046, pad=0.04)

im1 = axs[1].imshow(err, cmap="Blues", vmin=0, vmax=2, interpolation="nearest")
axs[1].set_title(f"定點 vs 浮點 誤差 (LSB)  最大={err.max()}", fontsize=11, color=INK, pad=6)
axs[1].set_xticks([]); axs[1].set_yticks([])
fig.colorbar(im1, ax=axs[1], fraction=0.046, pad=0.04)
fig.suptitle("演算法分析：高頻遮罩與量化誤差", fontsize=14, fontweight="bold",
             color=INK, x=0.02, ha="left")
fig.tight_layout(rect=[0, 0, 1, 0.95])
p6 = os.path.join(OUT, "fig6_mask_error.png")
fig.savefig(p6, bbox_inches="tight"); plt.close(fig)

# ---- 真實影像精度數據（給報告引用）----
cam_psnr = psnr(ref_cam, cam_sharp)
cam_maxerr = max_abs_error(ref_cam, cam_sharp)
cam_hist = error_histogram(ref_cam, cam_sharp)
exact_pct = 100.0 * cam_hist.get(0, 0) / cam.size
print(f"[cameraman k={K_DEMO} Q4.4] 定點vs浮點  PSNR={cam_psnr:.2f} dB  "
      f"maxErr={cam_maxerr} LSB  零誤差={exact_pct:.1f}%")

print("written:")
for p in (p1, p2, p3, p4, p5, p6):
    print(" ", os.path.relpath(p, os.path.join(HERE, "..")))
