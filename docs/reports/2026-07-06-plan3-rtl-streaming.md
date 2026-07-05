# Plan 3 階段報告：RTL 串流整合

- **日期**：2026-07-06
- **階段**：Plan 3（串流整合：line buffer + window + 邊界複製 + top）
- **狀態**：完成，整張 cameraman（262144 像素）逐位元通過
- **對應計畫**：`docs/superpowers/plans/2026-07-05-usm-rtl-streaming.md`

---

## 1. 目標

- 把 Plan 2 的運算核心包成**串流硬體**：輸入影像流 → 銳化影像流
- 實作 line buffer + 3x3 window 產生 + **邊界複製**（串流下最難處）
- 對整張真實影像逐位元驗證，證明完整可綜合 RTL 正確

---

## 2. 過程與關鍵決策

- **統一步進法**：座標 `(sr,sc) ∈ [0..H]×[0..W]`，`sr<H && sc<W` 吃輸入、其餘為 flush，用複製補鄰居——右邊界與下邊界用**同一套機制**，減少特例
- **ready/valid 握手**：flush 週期 `in_ready` 拉低插泡泡，乾淨處理邊界額外週期
- **索引式 line_buffer**（讀舊寫新）：介面同 SRAM，之後可直接抽換
- **風險隔離**：window_gen 用 6×5 小圖**逐窗口**對 Python 比對，把邊界索引 bug 關在這一步

---

## 3. 過程中抓到的關鍵 bug（誠實記錄）

**症狀**：window_gen 首次測試 192 個窗口全錯，line buffer 讀出值整體偏移一格。

**除錯過程**（系統性，不猜）：
1. 加內部訊號探針 → 發現 `qa(1,c) = mem[c+1]`（讀出偏移）
2. dump line buffer 記憶體 → 發現 `mem[0]` 存成第二個像素 88 而非第一個 193
3. 判定為**測試台驅動競態**：tb 在 `@(posedge)` 後用 blocking 立即改 `in_pixel`，與 DUT 同一邊緣的 nonblocking 取樣搶跑，iverilog 排程讓 tb 先跑，DUT 抓到下一個像素值

**結論**：**window_gen RTL 本來就正確**，bug 在測試台。修法：把輸入驅動移到 `#1` 之後，讓輸入在下個邊緣前穩定。三個串流測試台一併修正。

> 教訓：測試台不可在取樣邊緣同時用 blocking 改被取樣的輸入。這是 RTL 驗證的常見陷阱，值得寫進論文的驗證方法章節。

---

## 4. 結果

| 測試台 | 結果 |
|--------|------|
| `tb_line_buffer` | TEST PASSED |
| `tb_window_gen` | TEST PASSED (30 windows) |
| `tb_usm_top` | TEST PASSED (30 pixels) |
| `tb_frame` | **TEST PASSED (262144 pixels)** |
| Plan 2 全部 + Python 30 測試 | 全綠 |

**結論：完整串流 RTL 對整張 cameraman 逐位元符合 Python 黃金模型。**

---

## 5. 產出檔案

```
rtl/line_buffer.v        索引式行緩衝（可換 SRAM）
rtl/window_gen.v         串流 3x3 window + 邊界複製 + flush
rtl/usm_top.v            串流頂層（window_gen + usm_pixel + 輸出暫存）
rtl/tb/tb_line_buffer.v  tb_window_gen.v  tb_usm_top.v  tb_frame.v
sw/gen_window_vectors.py 小圖逐窗口黃金
sw/gen_frame_vectors.py  整圖黃金（cameraman）
```

---

## 6. 限制與待確認

- **未管線化 datapath**：目前運算核心為組合邏輯，時序收斂需插管線暫存器（後端階段）
- **line_buffer 為暫存器版**：面積大，之後抽換 SRAM macro（方案C 對比數據）
- **假設連續輸入**：ready/valid 握手已支援泡泡，但未測試輸入中途長時間停頓
- **後端工具鏈未定**：合成/P&R 工具仍待確認，影響時序約束與面積數據
