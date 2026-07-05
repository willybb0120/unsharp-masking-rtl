# Plan 2 階段報告：RTL 運算核心

- **日期**：2026-07-05
- **階段**：Plan 2（RTL 運算核心，純組合邏輯）
- **狀態**：完成，全部 iverilog 測試通過（含 500 向量 bit-exact）
- **對應計畫**：`docs/superpowers/plans/2026-07-05-usm-rtl-datapath-core.md`

---

## 1. 目標

- 實作 unsharp masking 的**純運算核心 RTL**（Gaussian 模糊 + 銳化 + 飽和）
- 以 iverilog 對 Plan 1 的 Python 定點模型**逐位元驗證**
- 鎖住算術地基，供 Plan 3 串流整合使用

---

## 2. 過程與關鍵決策

- 將 RTL 拆為 Plan 2（運算核心）+ Plan 3（串流整合），先做確定性算術，隔離高風險的邊界控制
- 核心採**純組合邏輯**：專注驗證「函式正確性」，管線化留給 Plan 3
- 定點行為完全對齊 `usm.fixed_model`（Q4.4、blur_frac_bits=0、rounding=True）
- 用 Python 產生 500 組隨機向量（重用 Plan 1 驗證過的模型），作為 RTL 的黃金答案 → 保證 RTL 與軟體一致
- 以 TDD 執行：每模組先寫測試台看它 fail、再實作到 pass、commit

### 過程中避開的兩個 Verilog 陷阱

| 陷阱 | 處置 |
|------|------|
| 移位截斷：`p4<<2` 在 Verilog 是 8-bit 結果會溢位 | 改用 `2*p1`/`4*p4`，讓運算在 32-bit 上下文完成 |
| 負數四捨五入：定點 `(x+8)>>4` 對負值須算術右移 | 用 `$signed(...)` + `>>>`，並以 mask 為負的向量驗證 |

---

## 3. 方法

### 模組（純組合）

| 模組 | 功能 |
|------|------|
| `gaussian_blur` | 9 像素加權和 ÷16 四捨五入 → blur |
| `unsharp_core` | `clip(center + round(k·(center−blur)/16), 0, 255)` |
| `usm_pixel` | 串接上兩者，中心取 p4 |

### 驗證

- **手算向量**：每模組數個關鍵情境（常數、亮窗、飽和上下限、負 mask）
- **隨機向量**：Python 產 500 組 `(3x3 窗, k)`，經 `usm.fixed_model` 算出 exp，iverilog 讀 hex 比對
- **一致性保證**：3x3 窗的中心像素不受邊界複製影響，故 `unsharp_fixed(window)[1,1]` 等於純核心函式

---

## 4. 結果

| 測試台 | 結果 |
|--------|------|
| `tb_gaussian_blur` | TEST PASSED |
| `tb_unsharp_core` | TEST PASSED |
| `tb_usm_pixel` | TEST PASSED |
| `tb_usm_pixel_vectors` | **TEST PASSED (500 vectors)** |

- Python 端 `test_gen_core_vectors` 亦通過（向量產生器與模型自洽）
- **結論：RTL 運算核心與 Plan 1 黃金定點模型 100% 逐位元一致**

---

## 5. 產出檔案

```
rtl/gaussian_blur.v          3x3 Gaussian 模糊（組合）
rtl/unsharp_core.v           銳化 + 飽和（組合，signed 算術）
rtl/usm_pixel.v              核心串接
rtl/Makefile                 iverilog 編譯/執行
rtl/tb/tb_*.v                4 個測試台
sw/gen_core_vectors.py       產生 500 組驗證向量
sw/tests/test_gen_core_vectors.py
```

- 產生物（`rtl/build/`、`rtl/tb/vectors/`）已 gitignore，可由 `python gen_core_vectors.py` 重生

---

## 6. 限制與待確認

- **核心為純組合**：時序收斂所需的管線暫存器將於 Plan 3 加入
- **尚未含串流/邊界**：line buffer、window、邊界複製、整張影像驗證屬 Plan 3
- **後端工具鏈未定**：合成/P&R 工具（影響最終可綜合性微調）仍待確認
- 向量涵蓋 500 組隨機 + 手算邊界；若要更高信心可提高 N 或加窮舉小範圍
