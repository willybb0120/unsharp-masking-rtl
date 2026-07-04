# Unsharp Masking 硬體（ASIC）設計規格

- **日期**：2026-07-04
- **目標**：下線 IC（ASIC tapeout）
- **演算法**：Unsharp Masking `sharp = clip(center + k·(center − blur))`

---

## 1. 專案目標與範圍

- 實作可綜合、對應標準元件庫的 unsharp masking RTL，最終目標為 ASIC tapeout
- 不使用 FPGA 專屬 primitive（block RAM IP、DSP48 等）
- 交付三部分：軟體參考模型、RTL、驗證環境
- 首版聚焦功能正確 + 嚴謹驗證，作為論文基礎

---

## 2. 規格參數

### 已定案

| 項目 | 決定 |
|------|------|
| 影像格式 | 8-bit 灰階（單 channel） |
| 模糊核 | 3x3 Gaussian，權重 `[1 2 1; 2 4 2; 1 2 1] / 16` |
| 強度 k | 可調，暫存器設定 |
| 影像尺寸 | 固定（預設 512×512） |
| 吞吐量 | 1 pixel/clock，全管線化串流 |
| 邊界處理 | 邊緣複製（edge replication） |
| 飽和處理 | 結果 clip 到 [0, 255] |
| 介面 | 簡單 valid 串流（不綁 AXI） |
| line buffer 策略 | 分階段：先暫存器版，功能通過後抽換 SRAM macro |

### 待與學長/指導教授確認

- 影像格式是否確為 8-bit 灰階（目前為合理假設）
- 影像實際尺寸（目前預設 512×512）
- PDK 是否提供 memory compiler / SRAM macro（影響最終 line buffer 實作）
- k 的目標範圍（影響最終定點位寬，見第 6 節精度掃描）

---

## 3. 架構與資料流

1 pixel/clock 串流資料流：

```
pixel_in ─► [Line Buffer] ─► [3x3 Window] ─┬─► [Gaussian Blur] ─► blur
   (8b)      2 條行緩衝        產生 3x3 窗    │      (÷16)
                                             └─► center pixel ─┐
                                                               ▼
             k (暫存器) ─► [k·(center−blur)] ─► [+center] ─► [clip 0~255] ─► pixel_out
```

**設計原則**

- 每個模組介面皆為 `valid + data`，可獨立寫 testbench
- `line_buffer` 介面固定，抽換 SRAM 不影響其他模組
- 各級之間插 pipeline register 幫助時序收斂

---

## 4. 模組切分

| 模組 | 職責 | 依賴 |
|------|------|------|
| `line_buffer` | 存 2 行，配合輸入湊出垂直方向 3 像素（首版暫存器實作） | 無 |
| `window_3x3` | 由 3 行加水平位移暫存出 3x3 = 9 像素 | line_buffer |
| `gaussian_blur` | 9 像素加權和 ÷16（四捨五入），輸出模糊值 | window_3x3 |
| `unsharp_core` | 計算 `clip(center + k·(center − blur))` | gaussian_blur、暫存器 k |
| `border_ctrl` | 邊緣複製 + 行列計數，控制有效輸出 | 座標計數器 |
| `usm_top` | 串接全部 + 暫存器介面（k、影像尺寸） | 以上全部 |

---

## 5. 定點格式（RTL 與 Python 定點模型必須逐位元一致）

| 訊號 | 格式 | 運算 |
|------|------|------|
| pixel | 8-bit unsigned [0,255] | 輸入/輸出 |
| weighted_sum | 12-bit unsigned | 9 像素加權和，max 255×16=4080 |
| blur | 8-bit unsigned | `(weighted_sum + 8) >> 4`（÷16 四捨五入） |
| mask | 9-bit signed [−255,255] | `center − blur` |
| k | 8-bit unsigned Q4.4（初值） | 暫存器值 / 16，範圍 0~15.9375，典型 0.5~2 |
| k·mask | 17-bit signed | mask(9b) × k(8b) |
| scaled | signed | `(k·mask + 8) >> 4`（還原整數，四捨五入） |
| result | 8-bit unsigned | `clip(center + scaled, 0, 255)` |

**規則**

- 除法一律「加半再右移」做四捨五入，不用截斷
- k 的最終位寬由第 6 節精度掃描決定（Q4.4 為起始值，非最終定案）

---

## 6. 定點精度分析（軟體先行）

沿用先前 ANN FPGA 的定點分析方法論，但依本專案特性縮小範圍。

**與 ANN 的差異**

- datapath 淺、動態範圍為已知封閉解，多數為精確整數運算
- 無逐層累積，誤差不會滾雪球
- 因此不掃「整條 datapath 的位寬收斂」，只分析真正有自由度的點，避免過度設計

**真正需要分析的 3 個可調點**

| 可調點 | 分析方式 | 論文產出 |
|--------|----------|----------|
| k 的小數位數（Q4.4 / Q2.6 / Q8.8） | 掃小數位，量 PSNR vs 位寬 | 曲線：證明所選位寬為足夠的最小值 |
| 中間 blur 是否保留小數 | 截成 8b vs 保留小數再相減，兩版比對 | 量化提早截斷的精度損失 |
| 四捨五入 vs 截斷 | 兩版比對 | 證明 round 的必要性 |

**做法**

- Python 定點模型寫成可參數化：k 位寬、blur 小數位、round/truncate 皆為參數
- 執行精度掃描，畫誤差曲線
- 以掃描結果回頭定案 RTL 最終位寬

---

## 7. 驗證計畫（三層）

1. **浮點參考模型**（Python/numpy）→ 定義理想答案
2. **定點 bit-accurate 模型**（Python 純整數，照第 5 節）→ RTL 黃金比對答案
3. **RTL testbench**（iverilog）→ 餵測試影像，輸出須與定點模型 **100% bit-exact**（0 mismatch）

**測試向量**

- 合成圖：脈衝、階梯邊緣、漸層、全白、全黑（驗證飽和與邊界）
- 真實影像：cameraman / Lena 等 512×512 灰階
- 角落與邊界特別測

**論文數據**

- 定點 vs 浮點：PSNR、最大誤差、誤差直方圖
- 精度掃描曲線（第 6 節）
- 暫存器版 vs SRAM 版面積對比（後端合成後）
- 不同 k 值的銳化效果影像

---

## 8. 交付順序（供 implementation plan 展開）

1. 浮點參考模型
2. 可參數化定點模型 + 精度掃描 → 定案位寬
3. RTL 各模組（line_buffer 暫存器版起）
4. RTL testbench + bit-exact 比對
5. （後續）SRAM macro 抽換、後端合成與面積/時序/功耗數據
