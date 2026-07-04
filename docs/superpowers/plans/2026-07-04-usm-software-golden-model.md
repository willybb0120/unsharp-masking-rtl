# USM 軟體黃金模型 + 精度掃描 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 建立 unsharp masking 的浮點參考模型與可參數化定點模型，執行精度掃描以數據鎖定 RTL 最終位寬，並產出給 RTL testbench 比對的黃金測試向量。

**Architecture:** 純 Python + numpy。共用一個 `weighted_sum`（3x3 Gaussian + 邊緣複製）供浮點與定點模型使用。定點模型以 `(k_frac_bits, blur_frac_bits, rounding)` 參數化，精度掃描掃這些參數對 PSNR/最大誤差的影響，畫出曲線。

**Tech Stack:** Python 3、numpy、Pillow（影像讀寫）、matplotlib（掃描曲線）、pytest。

## Global Constraints

- 演算法：`sharp = clip(center + k·(center − blur), 0, 255)`，blur = 3x3 Gaussian ÷16
- Gaussian 權重：`[[1,2,1],[2,4,2],[1,2,1]]`，總和 16（整數、精確）
- 邊界處理：邊緣複製（numpy `pad` mode='edge'）
- 輸入/輸出：8-bit 灰階，uint8，範圍 [0,255]
- 除法一律「加半再右移」做四捨五入（`rounding=True`），可切換截斷做對照
- 定點模型必須是純整數運算，之後 RTL 逐位元照抄
- 所有 module 放 `sw/usm/`，測試放 `sw/tests/`，掃描腳本放 `sw/sweep/`

---

### Task 1: 核心 weighted_sum（Gaussian + 邊緣複製）

**Files:**
- Create: `sw/requirements.txt`
- Create: `sw/pytest.ini`
- Create: `sw/usm/__init__.py`（空檔）
- Create: `sw/usm/core.py`
- Test: `sw/tests/test_core.py`

**Interfaces:**
- Produces:
  - `GAUSSIAN_3X3: np.ndarray`（3x3 int，值 `[[1,2,1],[2,4,2],[1,2,1]]`）
  - `pad_edge(img: np.ndarray) -> np.ndarray`（上下左右各補 1 圈，mode='edge'）
  - `weighted_sum(img: np.ndarray) -> np.ndarray`（回傳與 img 同形狀的 int64 陣列，每點為 3x3 Gaussian 加權和，用邊緣複製處理邊界）

- [ ] **Step 0: 建立環境與依賴**

建立依賴清單與 pytest 設定（`pythonpath = .` 讓 `sw/` 為 import 根目錄），再安裝：

```
# sw/requirements.txt
numpy
pillow
matplotlib
pytest
```

```ini
# sw/pytest.ini
[pytest]
pythonpath = .
```

Run: `cd sw && python -m pip install -r requirements.txt`
Expected: numpy、pillow、matplotlib、pytest 安裝完成

- [ ] **Step 1: 寫失敗測試**

```python
# sw/tests/test_core.py
import numpy as np
from usm.core import GAUSSIAN_3X3, pad_edge, weighted_sum


def test_gaussian_weights_sum_to_16():
    assert GAUSSIAN_3X3.sum() == 16


def test_pad_edge_replicates_border():
    img = np.array([[1, 2], [3, 4]], dtype=np.uint8)
    p = pad_edge(img)
    assert p.shape == (4, 4)
    assert p[0, 0] == 1          # 角落複製
    assert p[0, 1] == 1 and p[0, 2] == 2  # 上緣複製第一列
    assert p[3, 3] == 4


def test_weighted_sum_constant_image():
    img = np.full((5, 5), 100, dtype=np.uint8)
    ws = weighted_sum(img)
    assert ws.shape == (5, 5)
    assert np.all(ws == 100 * 16)   # 常數圖：每點 = 值 × 權重總和


def test_weighted_sum_impulse_neighbor():
    img = np.zeros((5, 5), dtype=np.uint8)
    img[2, 2] = 255                 # 中心脈衝
    ws = weighted_sum(img)
    assert ws[2, 2] == 4 * 255      # 中心權重 4
    assert ws[2, 3] == 2 * 255      # 右鄰：脈衝落在其左，權重 2
    assert ws[3, 3] == 1 * 255      # 對角：權重 1
```

- [ ] **Step 2: 執行測試確認失敗**

Run: `cd sw && python -m pytest tests/test_core.py -v`
Expected: FAIL（`ModuleNotFoundError: No module named 'usm'` 或 import 失敗）

- [ ] **Step 3: 寫最小實作**

```python
# sw/usm/__init__.py
# (空檔)
```

```python
# sw/usm/core.py
import numpy as np

GAUSSIAN_3X3 = np.array([[1, 2, 1],
                         [2, 4, 2],
                         [1, 2, 1]], dtype=np.int64)


def pad_edge(img: np.ndarray) -> np.ndarray:
    return np.pad(img.astype(np.int64), pad_width=1, mode='edge')


def weighted_sum(img: np.ndarray) -> np.ndarray:
    p = pad_edge(img)
    h, w = img.shape
    acc = np.zeros((h, w), dtype=np.int64)
    for di in range(3):
        for dj in range(3):
            acc += GAUSSIAN_3X3[di, dj] * p[di:di + h, dj:dj + w]
    return acc
```

- [ ] **Step 4: 執行測試確認通過**

Run: `cd sw && python -m pytest tests/test_core.py -v`
Expected: PASS（4 passed）

- [ ] **Step 5: Commit**

```bash
git add sw/usm/__init__.py sw/usm/core.py sw/tests/test_core.py
git commit -m "feat(sw): gaussian weighted_sum with edge replication"
```

---

### Task 2: 浮點參考模型

**Files:**
- Create: `sw/usm/float_model.py`
- Test: `sw/tests/test_float_model.py`

**Interfaces:**
- Consumes: `weighted_sum` from `usm.core`
- Produces: `unsharp_float(img: np.ndarray, k: float) -> np.ndarray`
  - blur = weighted_sum / 16.0（浮點）
  - out = center + k·(center − blur)，最後 `clip(round(out), 0, 255)` 轉 uint8
  - 回傳 uint8，代表「理想 8-bit 答案」

- [ ] **Step 1: 寫失敗測試**

```python
# sw/tests/test_float_model.py
import numpy as np
from usm.float_model import unsharp_float


def test_constant_image_unchanged():
    img = np.full((8, 8), 128, dtype=np.uint8)
    out = unsharp_float(img, k=1.5)
    assert np.array_equal(out, img)      # mask=0 → 不變


def test_center_pixel_known_value():
    img = np.array([[100, 100, 100],
                    [100, 200, 100],
                    [100, 100, 100]], dtype=np.uint8)
    out = unsharp_float(img, k=0.5)
    # ws(center)=2000, blur=125.0, mask=75, out=200+0.5*75=237.5 → round 238
    assert out[1, 1] == 238


def test_output_is_uint8_and_clipped():
    img = np.array([[0, 0, 0],
                    [0, 255, 0],
                    [0, 0, 0]], dtype=np.uint8)
    out = unsharp_float(img, k=5.0)
    assert out.dtype == np.uint8
    assert out.max() <= 255 and out.min() >= 0
```

- [ ] **Step 2: 執行測試確認失敗**

Run: `cd sw && python -m pytest tests/test_float_model.py -v`
Expected: FAIL（`ModuleNotFoundError: No module named 'usm.float_model'`）

- [ ] **Step 3: 寫最小實作**

```python
# sw/usm/float_model.py
import numpy as np
from usm.core import weighted_sum


def unsharp_float(img: np.ndarray, k: float) -> np.ndarray:
    center = img.astype(np.float64)
    blur = weighted_sum(img) / 16.0
    out = center + k * (center - blur)
    return np.clip(np.round(out), 0, 255).astype(np.uint8)
```

- [ ] **Step 4: 執行測試確認通過**

Run: `cd sw && python -m pytest tests/test_float_model.py -v`
Expected: PASS（3 passed）

- [ ] **Step 5: Commit**

```bash
git add sw/usm/float_model.py sw/tests/test_float_model.py
git commit -m "feat(sw): floating-point unsharp masking reference model"
```

---

### Task 3: 可參數化定點模型（RTL 黃金比對答案）

**Files:**
- Create: `sw/usm/fixed_model.py`
- Test: `sw/tests/test_fixed_model.py`

**Interfaces:**
- Consumes: `weighted_sum` from `usm.core`
- Produces:
  - `round_shift(x, s: int, rounding: bool = True)`（x 為 int 或 numpy 整數陣列；s=0 回傳原值；`rounding=True` 時 `(x + (1<<(s-1))) >> s`，否則 `x >> s`；負數用算術右移）
  - `unsharp_fixed(img, k: float, k_frac_bits: int = 4, blur_frac_bits: int = 0, rounding: bool = True) -> np.ndarray`（純整數，回傳 uint8）
- 定點運算定義（RTL 逐位元照抄）：
  - `k_int = round(k * (1 << k_frac_bits))`
  - `ws = weighted_sum(img)`（= blur_true × 16）
  - `blur_b = round_shift(ws, 4 - blur_frac_bits, rounding)`（值 = blur_true × 2^blur_frac_bits；要求 blur_frac_bits ≤ 4）
  - `center_b = img << blur_frac_bits`
  - `mask_b = center_b - blur_b`
  - `prod = k_int * mask_b`
  - `scaled = round_shift(prod, k_frac_bits + blur_frac_bits, rounding)`
  - `result = clip(img + scaled, 0, 255)`

- [ ] **Step 1: 寫失敗測試**

```python
# sw/tests/test_fixed_model.py
import numpy as np
from usm.fixed_model import round_shift, unsharp_fixed


def test_round_shift_positive():
    assert round_shift(10, 2, rounding=True) == 3    # 2.5 → 3
    assert round_shift(10, 2, rounding=False) == 2   # 截斷


def test_round_shift_negative():
    assert round_shift(-10, 2, rounding=True) == -2  # -2.5 → -2（加半後算術右移）


def test_round_shift_zero_shift():
    assert round_shift(7, 0) == 7


def test_constant_image_unchanged():
    img = np.full((8, 8), 128, dtype=np.uint8)
    out = unsharp_fixed(img, k=1.5)
    assert np.array_equal(out, img)


def test_center_pixel_rounding_config():
    img = np.array([[100, 100, 100],
                    [100, 200, 100],
                    [100, 100, 100]], dtype=np.uint8)
    # ws=2000, blur0=125, mask=75, k_int=8, prod=600, scaled=round_shift(600,4)=38
    out = unsharp_fixed(img, k=0.5, k_frac_bits=4, blur_frac_bits=0, rounding=True)
    assert out[1, 1] == 238


def test_center_pixel_truncation_differs():
    img = np.array([[100, 100, 100],
                    [100, 200, 100],
                    [100, 100, 100]], dtype=np.uint8)
    # 截斷：scaled=600>>4=37 → 237
    out = unsharp_fixed(img, k=0.5, k_frac_bits=4, blur_frac_bits=0, rounding=False)
    assert out[1, 1] == 237
```

- [ ] **Step 2: 執行測試確認失敗**

Run: `cd sw && python -m pytest tests/test_fixed_model.py -v`
Expected: FAIL（`ModuleNotFoundError: No module named 'usm.fixed_model'`）

- [ ] **Step 3: 寫最小實作**

```python
# sw/usm/fixed_model.py
import numpy as np
from usm.core import weighted_sum


def round_shift(x, s: int, rounding: bool = True):
    if s == 0:
        return x
    if rounding:
        return (x + (1 << (s - 1))) >> s
    return x >> s


def unsharp_fixed(img: np.ndarray, k: float,
                  k_frac_bits: int = 4,
                  blur_frac_bits: int = 0,
                  rounding: bool = True) -> np.ndarray:
    assert 0 <= blur_frac_bits <= 4, "blur_frac_bits 必須在 0~4"
    center = img.astype(np.int64)
    k_int = int(round(k * (1 << k_frac_bits)))
    ws = weighted_sum(img)
    blur_b = round_shift(ws, 4 - blur_frac_bits, rounding)
    center_b = center << blur_frac_bits
    mask_b = center_b - blur_b
    prod = k_int * mask_b
    scaled = round_shift(prod, k_frac_bits + blur_frac_bits, rounding)
    result = np.clip(center + scaled, 0, 255)
    return result.astype(np.uint8)
```

- [ ] **Step 4: 執行測試確認通過**

Run: `cd sw && python -m pytest tests/test_fixed_model.py -v`
Expected: PASS（6 passed）

- [ ] **Step 5: Commit**

```bash
git add sw/usm/fixed_model.py sw/tests/test_fixed_model.py
git commit -m "feat(sw): parameterized fixed-point bit-accurate model"
```

---

### Task 4: 誤差量測（PSNR / 最大誤差 / 直方圖）

**Files:**
- Create: `sw/usm/metrics.py`
- Test: `sw/tests/test_metrics.py`

**Interfaces:**
- Produces:
  - `psnr(a: np.ndarray, b: np.ndarray) -> float`（兩張 uint8 影像；完全相同回傳 `float('inf')`）
  - `max_abs_error(a, b) -> int`
  - `error_histogram(a, b) -> dict`（絕對誤差值 → 出現次數）

- [ ] **Step 1: 寫失敗測試**

```python
# sw/tests/test_metrics.py
import numpy as np
from usm.metrics import psnr, max_abs_error, error_histogram


def test_psnr_identical_is_inf():
    a = np.full((4, 4), 100, dtype=np.uint8)
    assert psnr(a, a) == float('inf')


def test_psnr_known_value():
    a = np.zeros((1, 1), dtype=np.uint8)
    b = np.array([[255]], dtype=np.uint8)
    # MSE=255^2 → PSNR=20*log10(255/255)=0
    assert abs(psnr(a, b) - 0.0) < 1e-6


def test_max_abs_error():
    a = np.array([[10, 20, 30]], dtype=np.uint8)
    b = np.array([[12, 20, 25]], dtype=np.uint8)
    assert max_abs_error(a, b) == 5


def test_error_histogram():
    a = np.array([[10, 20, 30]], dtype=np.uint8)
    b = np.array([[12, 20, 25]], dtype=np.uint8)
    h = error_histogram(a, b)
    assert h[0] == 1 and h[2] == 1 and h[5] == 1
```

- [ ] **Step 2: 執行測試確認失敗**

Run: `cd sw && python -m pytest tests/test_metrics.py -v`
Expected: FAIL（`ModuleNotFoundError: No module named 'usm.metrics'`）

- [ ] **Step 3: 寫最小實作**

```python
# sw/usm/metrics.py
import numpy as np


def psnr(a: np.ndarray, b: np.ndarray) -> float:
    diff = a.astype(np.float64) - b.astype(np.float64)
    mse = np.mean(diff ** 2)
    if mse == 0:
        return float('inf')
    return 20.0 * np.log10(255.0 / np.sqrt(mse))


def max_abs_error(a: np.ndarray, b: np.ndarray) -> int:
    return int(np.max(np.abs(a.astype(np.int64) - b.astype(np.int64))))


def error_histogram(a: np.ndarray, b: np.ndarray) -> dict:
    err = np.abs(a.astype(np.int64) - b.astype(np.int64)).ravel()
    values, counts = np.unique(err, return_counts=True)
    return {int(v): int(c) for v, c in zip(values, counts)}
```

- [ ] **Step 4: 執行測試確認通過**

Run: `cd sw && python -m pytest tests/test_metrics.py -v`
Expected: PASS（4 passed）

- [ ] **Step 5: Commit**

```bash
git add sw/usm/metrics.py sw/tests/test_metrics.py
git commit -m "feat(sw): psnr, max error, error histogram metrics"
```

---

### Task 5: 合成測試圖樣

**Files:**
- Create: `sw/usm/patterns.py`
- Test: `sw/tests/test_patterns.py`

**Interfaces:**
- Produces（皆回傳 uint8，預設 size=512）：
  - `constant(size=512, value=128) -> np.ndarray`
  - `impulse(size=512) -> np.ndarray`（全黑，正中央一點 255）
  - `gradient(size=512) -> np.ndarray`（水平 0→255 漸層）
  - `step_edge(size=512) -> np.ndarray`（左半 0、右半 255）

- [ ] **Step 1: 寫失敗測試**

```python
# sw/tests/test_patterns.py
import numpy as np
from usm.patterns import constant, impulse, gradient, step_edge


def test_constant():
    img = constant(16, value=200)
    assert img.shape == (16, 16) and img.dtype == np.uint8
    assert np.all(img == 200)


def test_impulse():
    img = impulse(16)
    assert img[8, 8] == 255
    assert img.sum() == 255      # 只有一點亮


def test_gradient_monotonic():
    img = gradient(16)
    assert img[0, 0] == 0 and img[0, -1] == 255
    assert np.all(np.diff(img[0].astype(int)) >= 0)


def test_step_edge():
    img = step_edge(16)
    assert np.all(img[:, :8] == 0)
    assert np.all(img[:, 8:] == 255)
```

- [ ] **Step 2: 執行測試確認失敗**

Run: `cd sw && python -m pytest tests/test_patterns.py -v`
Expected: FAIL（`ModuleNotFoundError: No module named 'usm.patterns'`）

- [ ] **Step 3: 寫最小實作**

```python
# sw/usm/patterns.py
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
```

- [ ] **Step 4: 執行測試確認通過**

Run: `cd sw && python -m pytest tests/test_patterns.py -v`
Expected: PASS（4 passed）

- [ ] **Step 5: Commit**

```bash
git add sw/usm/patterns.py sw/tests/test_patterns.py
git commit -m "feat(sw): synthetic test patterns"
```

---

### Task 6: 影像讀寫與 RTL hex 匯出

**Files:**
- Create: `sw/usm/image_io.py`
- Test: `sw/tests/test_image_io.py`

**Interfaces:**
- Produces:
  - `load_gray(path: str) -> np.ndarray`（讀灰階，回傳 uint8）
  - `save_gray(path: str, img: np.ndarray) -> None`
  - `to_hex(img: np.ndarray) -> str`（每像素一行、2 位十六進位、row-major，供 Verilog `$readmemh` 用）
  - `from_hex(text: str, height: int, width: int) -> np.ndarray`
- 依賴 Pillow（`pip install pillow`）

- [ ] **Step 1: 寫失敗測試**

```python
# sw/tests/test_image_io.py
import numpy as np
from usm.image_io import save_gray, load_gray, to_hex, from_hex


def test_hex_roundtrip():
    img = np.array([[0, 15, 255], [16, 128, 240]], dtype=np.uint8)
    text = to_hex(img)
    lines = text.strip().split("\n")
    assert lines[0] == "00" and lines[1] == "0f" and lines[2] == "ff"
    back = from_hex(text, height=2, width=3)
    assert np.array_equal(back, img)


def test_save_load_roundtrip(tmp_path):
    img = np.random.randint(0, 256, size=(8, 8), dtype=np.uint8)
    path = str(tmp_path / "t.png")
    save_gray(path, img)
    back = load_gray(path)
    assert np.array_equal(back, img)
```

- [ ] **Step 2: 執行測試確認失敗**

Run: `cd sw && python -m pytest tests/test_image_io.py -v`
Expected: FAIL（`ModuleNotFoundError: No module named 'usm.image_io'`）

- [ ] **Step 3: 寫最小實作**

```python
# sw/usm/image_io.py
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
```

- [ ] **Step 4: 執行測試確認通過**

Run: `cd sw && python -m pytest tests/test_image_io.py -v`
Expected: PASS（2 passed）

- [ ] **Step 5: Commit**

```bash
git add sw/usm/image_io.py sw/tests/test_image_io.py
git commit -m "feat(sw): grayscale image io and rtl hex export"
```

---

### Task 7: 精度掃描（掃參數、出 CSV 與曲線）

**Files:**
- Create: `sw/sweep/__init__.py`（空檔）
- Create: `sw/sweep/precision_sweep.py`
- Test: `sw/tests/test_precision_sweep.py`

**Interfaces:**
- Consumes: `unsharp_float`、`unsharp_fixed`、`psnr`、`max_abs_error`
- Produces:
  - `run_sweep(img, k, k_frac_bits_list, blur_frac_bits_list, rounding_list) -> list[dict]`
    - 每個 config 一列 dict，key：`k_frac_bits, blur_frac_bits, rounding, psnr, max_err`
    - 比對基準為 `unsharp_float(img, k)`
  - `save_csv(rows: list[dict], path: str) -> None`
  - `plot_psnr_vs_kbits(rows: list[dict], path: str) -> None`（畫 k_frac_bits vs psnr，存 PNG；依賴 matplotlib）

- [ ] **Step 1: 寫失敗測試**

```python
# sw/tests/test_precision_sweep.py
import numpy as np
from usm.patterns import gradient
from usm.sweep_import_shim import run_sweep   # 見 Step 3 說明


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
```

- [ ] **Step 2: 執行測試確認失敗**

Run: `cd sw && python -m pytest tests/test_precision_sweep.py -v`
Expected: FAIL（`ModuleNotFoundError`）

- [ ] **Step 3: 寫最小實作**

說明：測試用 `from usm.sweep_import_shim import run_sweep` 只是為了讓 `sw/` 當 import 根目錄時路徑一致。實作提供該轉接檔即可。

```python
# sw/sweep/__init__.py
# (空檔)
```

```python
# sw/sweep/precision_sweep.py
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
```

```python
# sw/usm/sweep_import_shim.py
from sweep.precision_sweep import run_sweep, save_csv, plot_psnr_vs_kbits  # noqa: F401
```

- [ ] **Step 4: 執行測試確認通過**

Run: `cd sw && python -m pytest tests/test_precision_sweep.py -v`
Expected: PASS（2 passed）

- [ ] **Step 5: Commit**

```bash
git add sw/sweep/__init__.py sw/sweep/precision_sweep.py sw/usm/sweep_import_shim.py sw/tests/test_precision_sweep.py
git commit -m "feat(sw): precision sweep with csv and psnr plot"
```

---

### Task 8: 產生黃金測試向量與掃描報告

**Files:**
- Create: `sw/gen_golden.py`
- Test: `sw/tests/test_gen_golden.py`
- （`sw/pytest.ini`、`sw/requirements.txt` 已於 Task 1 建立）

**Interfaces:**
- Consumes: patterns、`unsharp_fixed`、`image_io.to_hex`、`run_sweep`、`save_csv`
- Produces: `gen_golden(out_dir: str, size: int, k: float, config: dict) -> None`
  - 對每個合成圖樣：存輸入 hex、輸出 hex（用 `unsharp_fixed(**config)`）到 `out_dir`
  - `config` 例：`{"k_frac_bits": 4, "blur_frac_bits": 0, "rounding": True}`

- [ ] **Step 1: 寫失敗測試**

```python
# sw/tests/test_gen_golden.py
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
```

- [ ] **Step 2: 執行測試確認失敗**

Run: `cd sw && python -m pytest tests/test_gen_golden.py -v`
Expected: FAIL（`ModuleNotFoundError: No module named 'gen_golden'`）

- [ ] **Step 3: 寫最小實作**

```python
# sw/gen_golden.py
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
```

- [ ] **Step 4: 執行測試確認通過**

Run: `cd sw && python -m pytest tests/test_gen_golden.py -v`
Expected: PASS（1 passed）

- [ ] **Step 5: 跑全部測試 + 產生黃金向量**

Run: `cd sw && python -m pytest -v && python gen_golden.py`
Expected: 全部 PASS，且 `sw/golden/` 出現 8 個 hex 檔（4 圖樣 × in/out）

- [ ] **Step 6: Commit**

```bash
git add sw/gen_golden.py sw/tests/test_gen_golden.py
git commit -m "feat(sw): golden vector generation and test config"
```

---

## 交付產出（Plan 1 完成後）

- 浮點參考模型、可參數化定點模型、誤差量測、合成圖樣、影像/hex I/O、精度掃描
- `sw/golden/` 黃金測試向量（給 Plan 2 的 RTL testbench 比對）
- 精度掃描 CSV + PSNR 曲線 → **據此鎖定 RTL 最終位寬**，再開 Plan 2

## 執行後的決策點（進 Plan 2 前）

- 用掃描結果決定 `k_frac_bits`、`blur_frac_bits`、`rounding` 最終值
- 拿此結果與學長對焦位寬與影像尺寸
