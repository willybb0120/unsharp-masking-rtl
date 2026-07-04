# Plan 1 階段報告：軟體黃金模型 + 精度掃描

- **日期**：2026-07-04
- **階段**：Plan 1（純軟體，Python）
- **狀態**：完成，已合併 `main`，26 測試全綠
- **對應文件**：spec `docs/superpowers/specs/2026-07-04-unsharp-masking-design.md`、plan `docs/superpowers/plans/2026-07-04-usm-software-golden-model.md`

---

## 1. 目標

- 建立 unsharp masking 的**軟體黃金模型**，作為之後 RTL 的正確答案
- 用**定點精度分析**以數據決定 RTL 位寬（而非拍腦袋）
- 產出給 RTL testbench 逐位元比對的黃金測試向量

---

## 2. 過程與關鍵決策

- 先跑 brainstorming 釐清需求（學長未給規格，由業界標準假設定出待確認清單）
- 決定**兩層軟體模型**：浮點（理想答案）+ 定點 bit-accurate（RTL 逐位元依據）
- 判斷 ANN 的「掃位寬找收斂」方法論**部分適用**：本專案 datapath 淺、多為精確整數運算、無逐層累積，故只分析 3 個真正有自由度的點（k 小數位、blur 是否留小數、round/trunc），避免過度設計
- 拆成兩份 plan：Plan 1（軟體，先鎖位寬）→ Plan 2（RTL）。理由：RTL 位寬應由 Plan 1 掃描結果決定，不可提早寫死
- 以 TDD 執行 8 個任務，每任務「先寫失敗測試 → 實作 → 通過 → commit」

---

## 3. 方法

### 定點格式（RTL 將逐位元照抄）

| 訊號 | 格式 | 運算 |
|------|------|------|
| pixel | 8-bit unsigned | 輸入/輸出 |
| weighted_sum | 12-bit unsigned | 9 像素 Gaussian 加權和（權重和 16） |
| blur | 8-bit unsigned | `(weighted_sum + 8) >> 4`（四捨五入） |
| mask | 9-bit signed | `center − blur` |
| k | Q4.4（可調參數） | 暫存器值 / 16 |
| scaled | signed | `(k·mask + 8) >> 4` |
| result | 8-bit unsigned | `clip(center + scaled, 0, 255)` |

定點模型參數化為 `(k_frac_bits, blur_frac_bits, rounding)`，供精度掃描。

### 驗證方法（三層）

1. 浮點模型 = 理想答案
2. 定點模型 = RTL 黃金答案（純整數）
3. （Plan 2）RTL 對定點模型須 100% bit-exact

---

## 4. 結果

### 測試

- **26 個單元測試全數通過**（core / float / fixed / metrics / patterns / io / sweep / gen_golden）
- 關鍵 bit-level 測試：手算驗證中心像素 round=238 / trunc=237，證明四捨五入行為正確

### 精度掃描（最嚴苛條件：random noise 256×256 + 不可整除 k）

固定 blur_frac_bits=0、rounding=True，掃 k_frac_bits：

| k_frac_bits | 最大誤差 (LSB) | PSNR | 判讀 |
|---|---|---|---|
| 1 | 8~21 | 31~43 dB | 太粗 |
| 2~3 | 4~8 | 44~52 dB | 勉強 |
| **4 (Q4.4)** | **2~3** | **52~55 dB** | **膝點** |
| 6 | 1~2 | 55~57 dB | 略優 |
| 8 | 1~2 | 55~57 dB | 幾乎無增益 |

#### 圖表（可重現：`cd sw && python make_figures.py`）

**圖 1：最大誤差隨 k 小數位數收斂**——kf=4 為明顯膝點，之後平坦。

![最大誤差 vs k_frac_bits](figures/fig1_maxerr_vs_kbits.png)

**圖 2：PSNR 隨 k 小數位數提升**——同樣在 kf=4 後飽和。

![PSNR vs k_frac_bits](figures/fig2_psnr_vs_kbits.png)

**圖 3：選定配置 Q4.4 的誤差分布**——最壞雜訊下仍有 78.8% 像素零誤差、21% 差 1 LSB、僅 0.3% 差 2 LSB。

![誤差分布](figures/fig3_error_hist.png)

> 圖表設計：色盲安全類別色 + 不同 marker 形狀作次要編碼（識別不靠顏色）、去強調格線、膝點標註。

### 位寬決策（數據支持）

- **k_frac_bits = 4（Q4.4）**：最壞情況誤差 ≤3 LSB，真實影像會遠優於此
- **blur_frac_bits = 0**：保留小數只換 sub-LSB 改善，不值得
- **rounding = True**：比截斷好 1~4 dB
- 附帶發現：kf=8 仍有 1~2 LSB residual，來源為 blur 截斷而非 k，證明瓶頸不在 k

### 真實影像驗證（cameraman 512×512，標準測試圖）

以定點模型（Q4.4）對真實影像做 unsharp masking，並與浮點理想答案比對：

| 指標 | 數值（k=1.5, Q4.4） |
|------|------|
| PSNR（定點 vs 浮點） | **52.71 dB** |
| 最大誤差 | **1 LSB** |
| 零誤差像素佔比 | 65.2% |

真實影像誤差（最大 1 LSB）明顯優於 random noise 最壞情況（2~3 LSB），佐證 Q4.4 對實際應用綽綽有餘。

**圖 4：前後對比（全圖 + 局部放大）**——大衣邊緣、建築、草地紋理、腳架明顯更銳利。

![前後對比](figures/fig4_before_after.png)

**圖 5：銳化強度 k 的效果**——k 越大銳化越強，展示暫存器可調 k 的意義。

![k 效果](figures/fig5_k_effect.png)

**圖 6：演算法分析**——左：高頻遮罩 `center − blur`（邊緣被凸顯，即加回去的成分）；右：定點 vs 浮點誤差圖（最大 1 LSB，稀疏分布於紋理區）。

![遮罩與誤差](figures/fig6_mask_error.png)

---

## 5. 產出檔案

```
sw/usm/core.py            Gaussian 加權和 + 邊緣複製
sw/usm/float_model.py     浮點參考模型
sw/usm/fixed_model.py     可參數化定點模型
sw/usm/metrics.py         PSNR / 最大誤差 / 誤差直方圖
sw/usm/patterns.py        合成測試圖樣
sw/usm/image_io.py        影像讀寫 + RTL hex 匯出
sw/sweep/precision_sweep.py  精度掃描 + CSV + PSNR 曲線
sw/gen_golden.py          黃金測試向量產生
sw/make_figures.py        產生本報告的論文級 PNG 圖表
sw/images/cameraman.png   標準測試圖（來源見 images/SOURCE.md）
sw/tests/                 26 個單元測試
docs/reports/figures/     fig1~6 精度分析與前後對比圖表
```

- Commits：`5a9f84b`（core）… `3440a40`（golden），merge `8dab9f5`
- 黃金向量（`sw/golden/`）為可再生產物，未進版控（`.gitignore`）

---

## 6. 限制與待確認

- **已補真實影像驗證**（cameraman，最大誤差 1 LSB）；noise 案例保留作為保守的最壞情況上界。若最終目標影像不同，換圖重跑 `make_figures.py` 即可
- **規格待與學長確認**：影像格式（假設 8-bit 灰階）、實際尺寸、PDK 是否有 SRAM macro
- **後端工具鏈未定**：Synopsys / Cadence / 學校提供，影響 Plan 2 RTL 寫法
- 目前無 GitHub remote，僅本地版控
