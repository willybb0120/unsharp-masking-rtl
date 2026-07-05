# USM RTL 串流整合 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 Plan 2 的運算核心包成串流硬體：line buffer + 3x3 window 產生（含邊界複製）+ top，對整張黃金影像逐位元驗證。

**Architecture:** 索引式 `line_buffer`（讀舊寫新，可換 SRAM）兩條串接取得上兩列；`window_gen` 用統一步進座標 `(sr,sc) ∈ [0..H]×[0..W]`，`sr<H && sc<W` 吃輸入、其餘為 flush，以複製補邊界鄰居，ready/valid 握手插泡泡；`usm_top` = window_gen + usm_pixel + 輸出暫存。

**Tech Stack:** Verilog-2012、Icarus Verilog、Python（產生 window 與整圖黃金向量，重用 Plan 1 模型）。

## Global Constraints

- 可綜合 RTL，**不使用廠商 primitive**（line_buffer 用暫存器陣列，之後可換 SRAM）
- 定點行為對齊 `usm.fixed_model`（Q4.4, blur_frac_bits=0, rounding=True），沿用 Plan 2 的 `usm_pixel`/`gaussian_blur`/`unsharp_core`
- 邊界處理 = **邊緣複製**，須與 Python `np.pad(mode='edge')` 逐位元一致
- 固定尺寸，`W`、`H` 為 module parameter（測試用小圖，整圖用 512×512）
- 輸入為連續 raster；ready/valid 握手：`in_ready` 低時代表 flush 週期
- 座標定義：輸出 `(oi,oj)=(sr-1,sc-1)`；window row-major `w0..w8`，中心 `w4`
- iverilog `-g2012`；測試台計數 errors，全對印 `TEST PASSED`

---

### Task 1: line_buffer（索引式，讀舊寫新）

**Files:**
- Create: `rtl/line_buffer.v`
- Create: `rtl/tb/tb_line_buffer.v`
- Modify: `rtl/Makefile`（加 `tb_line_buffer`、`tb_window_gen`、`tb_usm_top`、`tb_frame` 目標）

**Interfaces:**
- Produces: `module line_buffer #(parameter W=512) (input clk, input we, input [AW-1:0] addr, input [7:0] din, output [7:0] dout)`
  - `AW = $clog2(W)`；`dout = mem[addr]`（組合讀，讀到舊值）；`we` 時 `mem[addr] <= din`（同址讀舊寫新）

- [ ] **Step 1: 寫失敗測試台 + 補 Makefile 目標**

`rtl/Makefile` 末尾加入（**tab 縮排**）：

```makefile
tb_line_buffer:
	$(IV) -o $(B)/lb tb/tb_line_buffer.v line_buffer.v && vvp $(B)/lb

tb_window_gen:
	$(IV) -o $(B)/wg tb/tb_window_gen.v window_gen.v line_buffer.v && vvp $(B)/wg

tb_usm_top:
	$(IV) -o $(B)/top tb/tb_usm_top.v usm_top.v window_gen.v line_buffer.v usm_pixel.v gaussian_blur.v unsharp_core.v && vvp $(B)/top

tb_frame:
	$(IV) -o $(B)/frame tb/tb_frame.v usm_top.v window_gen.v line_buffer.v usm_pixel.v gaussian_blur.v unsharp_core.v && vvp $(B)/frame
```

`rtl/tb/tb_line_buffer.v`：

```verilog
`timescale 1ns/1ps
module tb_line_buffer;
  localparam W = 4;
  reg clk=0, we=0; reg [1:0] addr; reg [7:0] din; wire [7:0] dout;
  integer errors=0;
  line_buffer #(.W(W)) dut(.clk(clk), .we(we), .addr(addr), .din(din), .dout(dout));
  always #5 clk = ~clk;

  task wr(input [1:0] a, input [7:0] d);
    begin addr=a; din=d; we=1; @(posedge clk); #1 we=0; end
  endtask
  task rd_check(input [1:0] a, input [7:0] expv);
    begin addr=a; we=0; #1;
      if (dout!==expv) begin $display("FAIL addr=%0d dout=%0d exp=%0d",a,dout,expv); errors=errors+1; end
    end
  endtask

  initial begin
    // 寫入四格
    wr(0,8'hAA); wr(1,8'hBB); wr(2,8'hCC); wr(3,8'hDD);
    rd_check(0,8'hAA); rd_check(2,8'hCC);
    // 同址讀舊寫新：讀到舊值 AA，寫入 11
    addr=0; din=8'h11; we=1; #1;
    if (dout!==8'hAA) begin $display("FAIL read-before-write"); errors=errors+1; end
    @(posedge clk); #1 we=0;
    rd_check(0,8'h11);
    if (errors==0) $display("TEST PASSED"); else $display("TEST FAILED (%0d)",errors);
    $finish;
  end
endmodule
```

- [ ] **Step 2: 執行確認失敗**

Run: `cd rtl && make tb_line_buffer`
Expected: FAIL — `line_buffer.v: No such file or directory`

- [ ] **Step 3: 寫最小實作**

`rtl/line_buffer.v`：

```verilog
// 深度 W 的行緩衝：組合讀（舊值）+ 同步寫。同址讀舊寫新。
// 暫存器陣列實作；介面與 SRAM(read-first) 相同，之後可抽換。
module line_buffer #(parameter W = 512) (
    input  wire                     clk,
    input  wire                     we,
    input  wire [$clog2(W)-1:0]     addr,
    input  wire [7:0]               din,
    output wire [7:0]               dout
);
    reg [7:0] mem [0:W-1];
    assign dout = mem[addr];
    always @(posedge clk)
        if (we) mem[addr] <= din;
endmodule
```

- [ ] **Step 4: 執行確認通過**

Run: `cd rtl && make tb_line_buffer`
Expected: 印出 `TEST PASSED`

- [ ] **Step 5: Commit**

```bash
git add rtl/line_buffer.v rtl/tb/tb_line_buffer.v rtl/Makefile
git commit -m "feat(rtl): indexed line_buffer (read-old write-new)"
```

---

### Task 2: Python window 黃金產生器

**Files:**
- Create: `sw/gen_window_vectors.py`
- Create: `sw/tests/test_gen_window_vectors.py`

**Interfaces:**
- Consumes: `usm.core.pad_edge`
- Produces:
  - `windows_of(img) -> list[list[int]]`：對每個輸出座標 (i,j) 依 raster 序回傳邊緣複製後的 9 像素（row-major）
  - `write_stream_and_windows(img, stream_path, win_path) -> None`：把輸入影像 raster 寫成 hex（每行 1 像素）、把期望 windows 寫成 hex（每行 9 像素）

- [ ] **Step 1: 寫失敗測試**

`sw/tests/test_gen_window_vectors.py`：

```python
import numpy as np
from gen_window_vectors import windows_of


def test_center_window_interior():
    img = np.arange(25, dtype=np.uint8).reshape(5, 5)
    w = windows_of(img)
    assert len(w) == 25
    # (2,2) 內部窗 = 周圍 3x3
    idx = 2 * 5 + 2
    assert w[idx] == [6, 7, 8, 11, 12, 13, 16, 17, 18]


def test_corner_replicates():
    img = np.arange(25, dtype=np.uint8).reshape(5, 5)
    w = windows_of(img)
    # (0,0) 角落：上、左皆複製 → [0,0,1, 0,0,1, 5,5,6]
    assert w[0] == [0, 0, 1, 0, 0, 1, 5, 5, 6]
    # (4,4) 角落：下、右皆複製
    assert w[24] == [18, 19, 19, 23, 24, 24, 23, 24, 24]
```

- [ ] **Step 2: 執行確認失敗**

Run: `cd sw && python -m pytest tests/test_gen_window_vectors.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'gen_window_vectors'`

- [ ] **Step 3: 寫實作**

`sw/gen_window_vectors.py`：

```python
import os
import numpy as np
from usm.core import pad_edge


def windows_of(img: np.ndarray) -> list:
    p = pad_edge(img)                 # 邊緣複製，尺寸 (H+2, W+2)
    h, w = img.shape
    out = []
    for i in range(h):
        for j in range(w):
            blk = p[i:i + 3, j:j + 3].reshape(-1)
            out.append([int(v) for v in blk])
    return out


def write_stream_and_windows(img: np.ndarray, stream_path: str,
                             win_path: str) -> None:
    os.makedirs(os.path.dirname(stream_path), exist_ok=True)
    with open(stream_path, "w") as f:
        f.write("".join(f"{int(v):02x}\n" for v in img.ravel()))
    with open(win_path, "w") as f:
        for win in windows_of(img):
            f.write(" ".join(f"{v:02x}" for v in win) + "\n")
```

- [ ] **Step 4: 執行確認通過**

Run: `cd sw && python -m pytest tests/test_gen_window_vectors.py -v`
Expected: PASS（2 passed）

- [ ] **Step 5: Commit**

```bash
git add sw/gen_window_vectors.py sw/tests/test_gen_window_vectors.py
git commit -m "feat(sw): golden 3x3 window generator (edge replication)"
```

---

### Task 3: window_gen（串流 window 產生，含邊界複製）— 高風險

**Files:**
- Create: `rtl/window_gen.v`
- Create: `rtl/tb/tb_window_gen.v`

**Interfaces:**
- Consumes: `line_buffer`
- Produces: `module window_gen #(parameter W=512, H=512) (input clk, rst_n, in_valid, input [7:0] in_pixel, output in_ready, output reg out_valid, output reg [7:0] w0..w8)`
  - 統一步進 `(sr,sc)`；`in_ready = (sr<H)&&(sc<W)`；輸出座標 `(sr-1,sc-1)`
  - 邊界複製：`sr==1` 上緣、`sr==H` 下緣、`sc==1` 左緣、`sc==W` 右緣

- [ ] **Step 1: 寫失敗測試台**

`rtl/tb/tb_window_gen.v`（W=6, H=5，讀 stream 餵入、收集 window 比對）：

```verilog
`timescale 1ns/1ps
module tb_window_gen;
  localparam W=6, H=5, N=W*H;
  reg clk=0, rst_n=0, in_valid=0;
  reg  [7:0] in_pixel;
  wire in_ready, out_valid;
  wire [7:0] w0,w1,w2,w3,w4,w5,w6,w7,w8;
  reg  [7:0] stream [0:N-1];
  reg  [7:0] gold   [0:9*N-1];
  integer ip, op, errors, i;

  window_gen #(.W(W), .H(H)) dut(
    .clk(clk), .rst_n(rst_n), .in_valid(in_valid), .in_pixel(in_pixel),
    .in_ready(in_ready), .out_valid(out_valid),
    .w0(w0),.w1(w1),.w2(w2),.w3(w3),.w4(w4),.w5(w5),.w6(w6),.w7(w7),.w8(w8));

  always #5 clk = ~clk;
  initial begin #200000; $display("TIMEOUT op=%0d/%0d", op, N); $finish; end

  task chk(input [7:0] got, input integer gi);
    begin
      if (got !== gold[gi]) begin
        if (errors<10) $display("FAIL op=%0d slot=%0d got=%0d exp=%0d",
                                op, gi-9*op, got, gold[gi]);
        errors = errors + 1;
      end
    end
  endtask

  initial begin
    errors=0; ip=0; op=0;
    $readmemh("tb/vectors/wg_stream.hex", stream);
    $readmemh("tb/vectors/wg_windows.hex", gold);
    // reset
    @(posedge clk); @(posedge clk); rst_n=1; in_valid=1; in_pixel=stream[0];
    // 一直餵，直到收滿 N 個 window
    while (op < N) begin
      @(posedge clk);
      #1;                        // 先讓輸出穩定再取樣（避免驅動競態）
      if (out_valid) begin
        chk(w0,9*op+0); chk(w1,9*op+1); chk(w2,9*op+2);
        chk(w3,9*op+3); chk(w4,9*op+4); chk(w5,9*op+5);
        chk(w6,9*op+6); chk(w7,9*op+7); chk(w8,9*op+8);
        op = op + 1;
      end
      if (in_ready && in_valid) begin   // 邊緣後才改輸入，下個邊緣前穩定
        ip = ip + 1;
        if (ip < N) in_pixel = stream[ip]; else in_valid = 0;
      end
    end
    if (errors==0) $display("TEST PASSED (%0d windows)", N);
    else           $display("TEST FAILED (%0d)", errors);
    $finish;
  end
endmodule
```

產生小圖向量（在 sw 執行）：

```python
# 一次性指令，可在 python REPL 或臨時腳本執行
import numpy as np, sys
sys.path.insert(0, ".")
from gen_window_vectors import write_stream_and_windows
rng = np.random.default_rng(2)
img = rng.integers(0,256,size=(5,6),dtype=np.uint8)   # H=5, W=6
write_stream_and_windows(img, "../rtl/tb/vectors/wg_stream.hex",
                              "../rtl/tb/vectors/wg_windows.hex")
```

- [ ] **Step 2: 產生向量並執行確認失敗**

Run:
```
cd sw && python -c "import numpy as np,sys; sys.path.insert(0,'.'); from gen_window_vectors import write_stream_and_windows; img=np.random.default_rng(2).integers(0,256,size=(5,6),dtype=np.uint8); write_stream_and_windows(img,'../rtl/tb/vectors/wg_stream.hex','../rtl/tb/vectors/wg_windows.hex')"
cd ../rtl && make tb_window_gen
```
Expected: FAIL — `window_gen.v: No such file or directory`

- [ ] **Step 3: 寫實作**

`rtl/window_gen.v`：

```verilog
// 串流 3x3 window 產生器，邊緣複製。統一步進 (sr,sc)∈[0..H]×[0..W]。
// sr<H && sc<W 吃輸入；其餘為 flush，用複製補鄰居。ready/valid 握手。
module window_gen #(parameter W = 512, H = 512) (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       in_valid,
    input  wire [7:0] in_pixel,
    output wire       in_ready,
    output reg        out_valid,
    output reg  [7:0] w0, output reg [7:0] w1, output reg [7:0] w2,
    output reg  [7:0] w3, output reg [7:0] w4, output reg [7:0] w5,
    output reg  [7:0] w6, output reg [7:0] w7, output reg [7:0] w8
);
    localparam AW = $clog2(W);
    // 步進座標：sr 0..H, sc 0..W
    reg [$clog2(H+1)-1:0] sr;
    reg [$clog2(W+1)-1:0] sc;

    wire real_input = (sr < H) && (sc < W);
    assign in_ready = real_input;
    wire adv = real_input ? in_valid : 1'b1;   // flush 週期自走

    // 兩條 line buffer 串接：qa=上一列, qb=上兩列
    wire [7:0] qa, qb;
    wire [AW-1:0] rc = (sc < W) ? sc[AW-1:0] : {AW{1'b0}};
    wire we = real_input & adv;
    line_buffer #(.W(W)) lba(.clk(clk), .we(we), .addr(rc), .din(in_pixel), .dout(qa));
    line_buffer #(.W(W)) lbb(.clk(clk), .we(we), .addr(rc), .din(qa),      .dout(qb));

    // 垂直三元組（sc<W 時有效）
    wire [7:0] vt_mid = qa;
    wire [7:0] vt_top = (sr == 1) ? qa : qb;          // 上緣複製
    wire [7:0] vt_bot = (sr == H) ? qa : in_pixel;    // 下緣複製（flush）

    // 水平位移暫存：s1=col sc-1, s2=col sc-2
    reg [7:0] s1t,s2t, s1m,s2m, s1b,s2b;
    // 新進欄（sc==W 時右緣複製 = s1）
    wire [7:0] nct = (sc == W) ? s1t : vt_top;
    wire [7:0] ncm = (sc == W) ? s1m : vt_mid;
    wire [7:0] ncb = (sc == W) ? s1b : vt_bot;
    // 左欄（sc==1 時左緣複製 = s1）
    wire [7:0] clt = (sc == 1) ? s1t : s2t;
    wire [7:0] clm = (sc == 1) ? s1m : s2m;
    wire [7:0] clb = (sc == 1) ? s1b : s2b;

    wire out_now = (sr >= 1) && (sc >= 1);

    always @(posedge clk or negedge rst_n) begin
      if (!rst_n) begin
        sr <= 0; sc <= 0; out_valid <= 0;
        s1t<=0;s2t<=0;s1m<=0;s2m<=0;s1b<=0;s2b<=0;
      end else if (adv) begin
        // 位移
        s2t<=s1t; s1t<=nct;
        s2m<=s1m; s1m<=ncm;
        s2b<=s1b; s1b<=ncb;
        // 輸出（中心欄=s1，左=cl，右=nc）
        out_valid <= out_now;
        w0<=clt;  w1<=s1t;  w2<=nct;
        w3<=clm;  w4<=s1m;  w5<=ncm;
        w6<=clb;  w7<=s1b;  w8<=ncb;
        // 步進
        if (sc == W) begin
          sc <= 0;
          sr <= (sr == H) ? 0 : sr + 1;
        end else begin
          sc <= sc + 1;
        end
      end else begin
        out_valid <= 0;   // stall 週期不輸出
      end
    end
endmodule
```

- [ ] **Step 4: 執行確認通過**

Run: `cd rtl && make tb_window_gen`
Expected: 印出 `TEST PASSED (30 windows)`

> 若失敗：這是全專案最易錯處。用印出的 `op/slot/got/exp` 對照，重點查邊界列（op 對應 oi=op/6, oj=op%6）與 flush（最後一列 oi=4、每列最後 oj=5）。修 `window_gen.v` 至通過，勿改測試。

- [ ] **Step 5: Commit**

```bash
git add rtl/window_gen.v rtl/tb/tb_window_gen.v
git commit -m "feat(rtl): streaming 3x3 window_gen with edge replication"
```

---

### Task 4: usm_top（串接核心）+ 小圖全流程

**Files:**
- Create: `rtl/usm_top.v`
- Create: `rtl/tb/tb_usm_top.v`

**Interfaces:**
- Consumes: `window_gen`、`usm_pixel`
- Produces: `module usm_top #(parameter W=512, H=512) (input clk, rst_n, in_valid, input [7:0] in_pixel, input [7:0] k, output in_ready, output reg out_valid, output reg [7:0] out_pixel)`
  - window_gen 產窗 → usm_pixel 組合算 → 暫存一級輸出

- [ ] **Step 1: 寫失敗測試台**

`rtl/tb/tb_usm_top.v`（W=6,H=5，餵小圖，比對 `unsharp_fixed` 整圖輸出）：

```verilog
`timescale 1ns/1ps
module tb_usm_top;
  localparam W=6, H=5, N=W*H;
  reg clk=0, rst_n=0, in_valid=0; reg [7:0] in_pixel, k;
  wire in_ready, out_valid; wire [7:0] out_pixel;
  reg [7:0] stream [0:N-1];
  reg [7:0] gold   [0:N-1];
  integer ip, op, errors;

  usm_top #(.W(W), .H(H)) dut(.clk(clk), .rst_n(rst_n), .in_valid(in_valid),
    .in_pixel(in_pixel), .k(k), .in_ready(in_ready),
    .out_valid(out_valid), .out_pixel(out_pixel));
  always #5 clk = ~clk;
  initial begin #200000; $display("TIMEOUT op=%0d/%0d", op, N); $finish; end

  initial begin
    errors=0; ip=0; op=0; k=8'd24;   // Q4.4 = 1.5
    $readmemh("tb/vectors/top_stream.hex", stream);
    $readmemh("tb/vectors/top_gold.hex",   gold);
    @(posedge clk); @(posedge clk); rst_n=1; in_valid=1; in_pixel=stream[0];
    while (op < N) begin
      @(posedge clk);
      #1;
      if (out_valid) begin
        if (out_pixel !== gold[op]) begin
          if (errors<10) $display("FAIL op=%0d got=%0d exp=%0d", op, out_pixel, gold[op]);
          errors=errors+1;
        end
        op=op+1;
      end
      if (in_ready && in_valid) begin
        ip=ip+1; if (ip<N) in_pixel=stream[ip]; else in_valid=0;
      end
    end
    if (errors==0) $display("TEST PASSED (%0d pixels)", N);
    else           $display("TEST FAILED (%0d)", errors);
    $finish;
  end
endmodule
```

小圖向量（k=1.5）在 sw 產生：

```python
import numpy as np, sys, os
sys.path.insert(0, ".")
from usm.fixed_model import unsharp_fixed
from usm.image_io import to_hex
img = np.random.default_rng(2).integers(0,256,size=(5,6),dtype=np.uint8)
out = unsharp_fixed(img, 24/16.0, k_frac_bits=4, blur_frac_bits=0, rounding=True)
os.makedirs("../rtl/tb/vectors", exist_ok=True)
open("../rtl/tb/vectors/top_stream.hex","w").write(to_hex(img))
open("../rtl/tb/vectors/top_gold.hex","w").write(to_hex(out))
```

- [ ] **Step 2: 產生向量並執行確認失敗**

Run:
```
cd sw && python -c "import numpy as np,sys,os; sys.path.insert(0,'.'); from usm.fixed_model import unsharp_fixed; from usm.image_io import to_hex; img=np.random.default_rng(2).integers(0,256,size=(5,6),dtype=np.uint8); out=unsharp_fixed(img,24/16.0,k_frac_bits=4,blur_frac_bits=0,rounding=True); os.makedirs('../rtl/tb/vectors',exist_ok=True); open('../rtl/tb/vectors/top_stream.hex','w').write(to_hex(img)); open('../rtl/tb/vectors/top_gold.hex','w').write(to_hex(out))"
cd ../rtl && make tb_usm_top
```
Expected: FAIL — `usm_top.v: No such file or directory`

- [ ] **Step 3: 寫實作**

`rtl/usm_top.v`：

```verilog
// 串流頂層：window_gen → usm_pixel（組合）→ 暫存輸出。
module usm_top #(parameter W = 512, H = 512) (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       in_valid,
    input  wire [7:0] in_pixel,
    input  wire [7:0] k,           // Q4.4
    output wire       in_ready,
    output reg        out_valid,
    output reg  [7:0] out_pixel
);
    wire wv;
    wire [7:0] w0,w1,w2,w3,w4,w5,w6,w7,w8;
    window_gen #(.W(W), .H(H)) u_wg(
      .clk(clk), .rst_n(rst_n), .in_valid(in_valid), .in_pixel(in_pixel),
      .in_ready(in_ready), .out_valid(wv),
      .w0(w0),.w1(w1),.w2(w2),.w3(w3),.w4(w4),.w5(w5),.w6(w6),.w7(w7),.w8(w8));

    wire [7:0] px;
    usm_pixel u_px(.p0(w0),.p1(w1),.p2(w2),.p3(w3),.p4(w4),
                   .p5(w5),.p6(w6),.p7(w7),.p8(w8),.k(k),.result(px));

    always @(posedge clk or negedge rst_n) begin
      if (!rst_n) begin out_valid <= 0; out_pixel <= 0; end
      else begin out_valid <= wv; out_pixel <= px; end
    end
endmodule
```

- [ ] **Step 4: 執行確認通過**

Run: `cd rtl && make tb_usm_top`
Expected: 印出 `TEST PASSED (30 pixels)`

- [ ] **Step 5: Commit**

```bash
git add rtl/usm_top.v rtl/tb/tb_usm_top.v
git commit -m "feat(rtl): usm_top streaming (window_gen + usm_pixel)"
```

---

### Task 5: 整張影像 bit-exact 驗證（cameraman 512×512）

**Files:**
- Create: `sw/gen_frame_vectors.py`
- Create: `rtl/tb/tb_frame.v`
- Create: `sw/tests/test_gen_frame_vectors.py`

**Interfaces:**
- Consumes: `usm.image_io.load_gray`、`usm.fixed_model.unsharp_fixed`、`usm.image_io.to_hex`
- Produces: `gen_frame_vectors(k_q44: int, stream_path: str, gold_path: str) -> tuple[int,int]`
  - 讀 `sw/images/cameraman.png`，輸出 raster stream hex 與 `unsharp_fixed` 整圖黃金 hex；回傳 `(H, W)`

- [ ] **Step 1: 寫失敗測試**

`sw/tests/test_gen_frame_vectors.py`：

```python
import os
from gen_frame_vectors import gen_frame_vectors


def test_frame_vectors_written(tmp_path):
    s = str(tmp_path / "s.hex"); g = str(tmp_path / "g.hex")
    h, w = gen_frame_vectors(24, s, g)
    assert (h, w) == (512, 512)
    assert len(open(s).read().split()) == 512 * 512
    assert len(open(g).read().split()) == 512 * 512
```

- [ ] **Step 2: 執行確認失敗**

Run: `cd sw && python -m pytest tests/test_gen_frame_vectors.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'gen_frame_vectors'`

- [ ] **Step 3: 寫實作**

`sw/gen_frame_vectors.py`：

```python
import os
from usm.image_io import load_gray, to_hex
from usm.fixed_model import unsharp_fixed


def gen_frame_vectors(k_q44: int, stream_path: str, gold_path: str):
    here = os.path.dirname(os.path.abspath(__file__))
    img = load_gray(os.path.join(here, "images", "cameraman.png"))
    out = unsharp_fixed(img, k_q44 / 16.0, k_frac_bits=4,
                        blur_frac_bits=0, rounding=True)
    for path in (stream_path, gold_path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    open(stream_path, "w").write(to_hex(img))
    open(gold_path, "w").write(to_hex(out))
    return img.shape


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    v = os.path.join(here, "..", "rtl", "tb", "vectors")
    gen_frame_vectors(24, os.path.join(v, "frame_stream.hex"),
                          os.path.join(v, "frame_gold.hex"))
    print("wrote frame_stream.hex / frame_gold.hex (k=1.5)")
```

- [ ] **Step 4: 執行確認通過**

Run: `cd sw && python -m pytest tests/test_gen_frame_vectors.py -v`
Expected: PASS（1 passed）

- [ ] **Step 5: 產生整圖向量並寫 frame 測試台**

Run: `cd sw && python gen_frame_vectors.py`
Expected: 印出 `wrote frame_stream.hex / frame_gold.hex (k=1.5)`

`rtl/tb/tb_frame.v`：

```verilog
`timescale 1ns/1ps
module tb_frame;
  localparam W=512, H=512, N=W*H;
  reg clk=0, rst_n=0, in_valid=0; reg [7:0] in_pixel, k;
  wire in_ready, out_valid; wire [7:0] out_pixel;
  reg [7:0] stream [0:N-1];
  reg [7:0] gold   [0:N-1];
  integer ip, op, errors;

  usm_top #(.W(W), .H(H)) dut(.clk(clk), .rst_n(rst_n), .in_valid(in_valid),
    .in_pixel(in_pixel), .k(k), .in_ready(in_ready),
    .out_valid(out_valid), .out_pixel(out_pixel));
  always #5 clk = ~clk;
  initial begin #8000000; $display("TIMEOUT op=%0d/%0d", op, N); $finish; end

  initial begin
    errors=0; ip=0; op=0; k=8'd24;
    $readmemh("tb/vectors/frame_stream.hex", stream);
    $readmemh("tb/vectors/frame_gold.hex",   gold);
    @(posedge clk); @(posedge clk); rst_n=1; in_valid=1; in_pixel=stream[0];
    while (op < N) begin
      @(posedge clk);
      #1;
      if (out_valid) begin
        if (out_pixel !== gold[op]) begin
          if (errors<10) $display("FAIL op=%0d (row=%0d col=%0d) got=%0d exp=%0d",
                                  op, op/W, op%W, out_pixel, gold[op]);
          errors=errors+1;
        end
        op=op+1;
      end
      if (in_ready && in_valid) begin
        ip=ip+1; if (ip<N) in_pixel=stream[ip]; else in_valid=0;
      end
    end
    if (errors==0) $display("TEST PASSED (%0d pixels)", N);
    else           $display("TEST FAILED (%0d)", errors);
    $finish;
  end
endmodule
```

- [ ] **Step 6: 執行整圖驗證確認通過**

Run: `cd rtl && make tb_frame`
Expected: 印出 `TEST PASSED (262144 pixels)`

- [ ] **Step 7: Commit**

```bash
git add sw/gen_frame_vectors.py sw/tests/test_gen_frame_vectors.py rtl/tb/tb_frame.v
git commit -m "feat(rtl): full-image bit-exact streaming verification (cameraman)"
```

---

## 交付產出（Plan 3 完成後）

- `rtl/line_buffer.v`、`rtl/window_gen.v`、`rtl/usm_top.v`：完整串流硬體
- 對整張 cameraman（262144 像素）**逐位元符合** Python 黃金模型
- 完整可綜合 RTL：輸入串流 → 銳化影像串流

## 下一步（後端，待工具鏈確認）

- 加管線暫存器切 critical path、時序約束（SDC）
- line_buffer 抽換為 SRAM macro；合成取得面積/時序/功耗
- 暫存器版 vs SRAM 版面積對比（論文數據）
