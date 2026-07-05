# Unsharp Masking RTL（前端交付）

3x3 Gaussian unsharp masking 影像銳化硬體。8-bit 灰階、1 pixel/clock 串流、可調銳化強度 k。前端 RTL 已對 Python 定點模型逐位元驗證。

## 模組階層

```
usm_top                 串流頂層（輸入影像流 → 銳化影像流）
├── window_gen          串流 3x3 window 產生 + 邊界複製 + flush
│   └── line_buffer ×2  索引式行緩衝（讀舊寫新，可換 SRAM macro）
└── usm_pixel           單像素運算核心（純組合）
    ├── gaussian_blur   9 像素加權和 ÷16（四捨五入）
    └── unsharp_core    clip(center + k·(center−blur))
```

## 頂層介面 `usm_top #(W, H)`

| 訊號 | 方向 | 說明 |
|------|------|------|
| `clk`, `rst_n` | in | 時脈、非同步低有效重置 |
| `in_valid`, `in_pixel[7:0]` | in | 輸入像素 + valid |
| `in_ready` | out | 可收下一像素（低=flush 週期，backpressure） |
| `k[7:0]` | in | 銳化強度，Q4.4（值 = k/16），需在整幀間保持穩定 |
| `out_valid`, `out_pixel[7:0]` | out | 輸出像素 + valid |

**協定**：ready/valid 握手。像素於 `in_ready && in_valid` 的時脈邊緣被收下。輸入須為 raster 順序、共 `W×H` 個像素。`in_valid` 可中途拉低（stall），電路會正確暫停。

## 定點格式（與 Python 模型逐位元一致）

| 訊號 | 格式 | 運算 |
|------|------|------|
| pixel | 8-bit unsigned | 輸入/輸出 |
| weighted_sum | 12-bit | 9 像素 Gaussian 加權和（權重 [1 2 1;2 4 2;1 2 1]） |
| blur | 8-bit | `(weighted_sum + 8) >> 4` |
| mask | 9-bit signed | `center − blur` |
| k | Q4.4 unsigned | 值 = k/16，典型 0.5~2.0 |
| result | 8-bit unsigned | `clip(center + ((k·mask + 8) >>> 4), 0, 255)` |

- 邊界：邊緣複製（edge replication）
- 四捨五入：一律「加半再算術右移」

## 怎麼跑測試

需 Icarus Verilog（`iverilog` / `vvp`）。在 `rtl/` 下：

```bash
make tb_gaussian_blur   # 模糊核心
make tb_unsharp_core    # 銳化核心
make tb_usm_pixel       # 單像素串接
make tb_vectors         # 500 隨機向量 vs Python 定點模型
make tb_line_buffer     # 行緩衝
make tb_window_gen      # 串流 window + 邊界複製（小圖逐窗口）
make tb_usm_top         # 串流頂層（小圖整圖）
make tb_frame           # 整張 cameraman 512×512（262144 像素）
make tb_robust          # 連續 2 幀 + stall
```

每個印 `TEST PASSED` 即通過。整圖測試需先在 `sw/` 執行 `python gen_frame_vectors.py` 產生向量。

## 黃金參考模型

- `../sw/`：Python 浮點模型 + 定點 bit-accurate 模型（RTL 的正確答案來源）
- 測試向量由 `sw/gen_*.py` 產生；RTL 輸出須與定點模型 100% 相同

## 驗證狀態

- 全部測試台通過；整張 cameraman 逐位元符合 Python 模型
- 連續多幀 + 輸入 stall 已驗證
- `iverilog -g2012 -Wall` 對可綜合設計零警告

## 給後端的備註（不屬前端範圍）

- 目前 datapath 為組合邏輯，時序收斂需插管線暫存器
- `line_buffer` 介面即 SRAM(read-first) 語意，可直接抽換 SRAM macro（暫存器版僅供功能驗證）
- 尚未加時序約束（SDC）
