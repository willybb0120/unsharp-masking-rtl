# USM RTL 運算核心 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 實作 unsharp masking 的純運算核心 RTL（3x3 Gaussian 模糊 + 銳化 + 飽和），並以 iverilog 對 Python 定點模型逐位元驗證。

**Architecture:** 三個純組合邏輯模組：`gaussian_blur`（9 像素→模糊）、`unsharp_core`（center/blur/k→clip 結果）、`usm_pixel`（串接兩者，輸入 3x3 窗 + k → 輸出像素）。定點行為完全對齊 Plan 1 的 `usm.fixed_model`。串流、line buffer、邊界控制、管線化屬 Plan 3。

**Tech Stack:** Verilog-2012、Icarus Verilog（iverilog 12 / vvp）、Python（產生驗證向量，重用 `usm.fixed_model`）。

## Global Constraints

- 可綜合 RTL，**不使用任何廠商 primitive**（無 block RAM IP、DSP、廠商 macro）
- Gaussian 權重 `[1 2 1; 2 4 2; 1 2 1]`，÷16 四捨五入：`(weighted_sum + 8) >> 4`
- k 為 **Q4.4 unsigned**（8-bit，值 = k/16）
- 四捨五入一律「加半再算術右移」：`(x + 8) >>> 4`
- 結果 `clip(center + scaled, 0, 255)`
- 定點行為須與 `usm.fixed_model`（`k_frac_bits=4, blur_frac_bits=0, rounding=True`）**逐位元一致**
- 模組皆為**純組合邏輯**（管線化留待 Plan 3）
- iverilog 以 `-g2012` 編譯；測試台以計數 errors，全對印 `TEST PASSED`
- 像素索引 row-major：`p0 p1 p2 / p3 p4 p5 / p6 p7 p8`，中心 = `p4`

---

### Task 1: 專案骨架 + gaussian_blur

**Files:**
- Create: `rtl/gaussian_blur.v`
- Create: `rtl/tb/tb_gaussian_blur.v`
- Create: `rtl/Makefile`
- Modify: `.gitignore`（加入 `rtl/build/` 與 `rtl/tb/vectors/`）

**Interfaces:**
- Produces: `module gaussian_blur(input [7:0] p0..p8, output [7:0] blur)`
  - `blur = ((p0 + 2*p1 + p2 + 2*p3 + 4*p4 + 2*p5 + p6 + 2*p7 + p8) + 8) >> 4`

- [ ] **Step 1: 寫失敗測試台與 Makefile**

`rtl/Makefile`（**縮排必須用 tab**）：

```makefile
IV = iverilog -g2012
B  = build

$(shell mkdir -p $(B))

tb_gaussian_blur:
	$(IV) -o $(B)/gb tb/tb_gaussian_blur.v gaussian_blur.v && vvp $(B)/gb

tb_unsharp_core:
	$(IV) -o $(B)/uc tb/tb_unsharp_core.v unsharp_core.v && vvp $(B)/uc

tb_usm_pixel:
	$(IV) -o $(B)/up tb/tb_usm_pixel.v usm_pixel.v gaussian_blur.v unsharp_core.v && vvp $(B)/up

tb_vectors:
	$(IV) -o $(B)/vec tb/tb_usm_pixel_vectors.v usm_pixel.v gaussian_blur.v unsharp_core.v && vvp $(B)/vec
```

`rtl/tb/tb_gaussian_blur.v`：

```verilog
`timescale 1ns/1ps
module tb_gaussian_blur;
  reg  [7:0] p [0:8];
  wire [7:0] blur;
  integer i, errors;

  gaussian_blur dut(.p0(p[0]),.p1(p[1]),.p2(p[2]),.p3(p[3]),.p4(p[4]),
                    .p5(p[5]),.p6(p[6]),.p7(p[7]),.p8(p[8]),.blur(blur));

  task check(input [7:0] expv);
    begin
      #1;
      if (blur !== expv) begin
        $display("FAIL: blur=%0d expected=%0d", blur, expv);
        errors = errors + 1;
      end
    end
  endtask

  initial begin
    errors = 0;
    // 常數 128 → wsum=2048 → (2048+8)>>4 = 128
    for (i=0;i<9;i=i+1) p[i] = 8'd128;
    check(8'd128);
    // 中心亮窗：wsum=2000 → (2000+8)>>4 = 125
    p[0]=100;p[1]=100;p[2]=100;
    p[3]=100;p[4]=200;p[5]=100;
    p[6]=100;p[7]=100;p[8]=100;
    check(8'd125);
    // 全白 255 → wsum=4080 → (4080+8)>>4 = 255
    for (i=0;i<9;i=i+1) p[i] = 8'd255;
    check(8'd255);

    if (errors==0) $display("TEST PASSED");
    else           $display("TEST FAILED (%0d errors)", errors);
    $finish;
  end
endmodule
```

- [ ] **Step 2: 執行確認失敗**

Run: `cd rtl && make tb_gaussian_blur`
Expected: FAIL — iverilog 報 `gaussian_blur.v: No such file or directory`（模組尚未建立）

- [ ] **Step 3: 寫最小實作**

`rtl/gaussian_blur.v`：

```verilog
// 3x3 Gaussian 模糊，權重 [1 2 1;2 4 2;1 2 1]，÷16 四捨五入。純組合。
// 用 2*/4* 讓運算在 32-bit 上下文完成，避免移位截斷。
module gaussian_blur (
    input  wire [7:0] p0, input wire [7:0] p1, input wire [7:0] p2,
    input  wire [7:0] p3, input wire [7:0] p4, input wire [7:0] p5,
    input  wire [7:0] p6, input wire [7:0] p7, input wire [7:0] p8,
    output wire [7:0] blur
);
    wire [11:0] wsum = p0 + 2*p1 + p2
                     + 2*p3 + 4*p4 + 2*p5
                     + p6 + 2*p7 + p8;
    assign blur = (wsum + 8) >> 4;   // 除以16、四捨五入
endmodule
```

- [ ] **Step 4: 執行確認通過**

Run: `cd rtl && make tb_gaussian_blur`
Expected: 印出 `TEST PASSED`

- [ ] **Step 5: Commit**

在 `.gitignore` 末尾加入兩行：

```
rtl/build/
rtl/tb/vectors/
```

```bash
git add rtl/gaussian_blur.v rtl/tb/tb_gaussian_blur.v rtl/Makefile .gitignore
git commit -m "feat(rtl): gaussian_blur combinational module + testbench"
```

---

### Task 2: unsharp_core

**Files:**
- Create: `rtl/unsharp_core.v`
- Create: `rtl/tb/tb_unsharp_core.v`

**Interfaces:**
- Produces: `module unsharp_core(input [7:0] center, input [7:0] blur, input [7:0] k, output [7:0] result)`
  - `mask = center - blur`（signed）
  - `prod = k * mask`；`scaled = (prod + 8) >>> 4`
  - `result = clip(center + scaled, 0, 255)`

- [ ] **Step 1: 寫失敗測試台**

`rtl/tb/tb_unsharp_core.v`：

```verilog
`timescale 1ns/1ps
module tb_unsharp_core;
  reg  [7:0] center, blur, k;
  wire [7:0] result;
  integer errors;

  unsharp_core dut(.center(center), .blur(blur), .k(k), .result(result));

  task check(input [7:0] expv);
    begin
      #1;
      if (result !== expv) begin
        $display("FAIL: center=%0d blur=%0d k=%0d result=%0d expected=%0d",
                 center, blur, k, result, expv);
        errors = errors + 1;
      end
    end
  endtask

  initial begin
    errors = 0;
    // k=8 (Q4.4=0.5): mask=75, prod=600, scaled=(600+8)>>4=38, 200+38=238
    center=200; blur=125; k=8;   check(8'd238);
    // 飽和下限：mask=-32, prod=-512, scaled=(-504)>>>4=-32, 0-32<0 → 0
    center=0;   blur=32;  k=16;  check(8'd0);
    // 飽和上限：mask=155, prod=2480, scaled=155, 255+155>255 → 255
    center=255; blur=100; k=16;  check(8'd255);
    // mask=0 → 不變
    center=128; blur=128; k=64;  check(8'd128);

    if (errors==0) $display("TEST PASSED");
    else           $display("TEST FAILED (%0d errors)", errors);
    $finish;
  end
endmodule
```

- [ ] **Step 2: 執行確認失敗**

Run: `cd rtl && make tb_unsharp_core`
Expected: FAIL — `unsharp_core.v: No such file or directory`

- [ ] **Step 3: 寫最小實作**

`rtl/unsharp_core.v`：

```verilog
// result = clip(center + round(k*(center-blur)/16), 0, 255)
// k: Q4.4 unsigned。四捨五入用「加半再算術右移」。純組合。
module unsharp_core (
    input  wire [7:0] center,
    input  wire [7:0] blur,
    input  wire [7:0] k,       // Q4.4
    output wire [7:0] result
);
    wire signed [9:0]  mask   = $signed({1'b0, center}) - $signed({1'b0, blur});
    wire signed [18:0] prod   = $signed({1'b0, k}) * mask;   // k 零延伸為正
    wire signed [18:0] scaled = (prod + 19'sd8) >>> 4;       // 四捨五入、算術右移
    wire signed [18:0] full   = $signed({11'b0, center}) + scaled;

    assign result = (full < 0)         ? 8'd0   :
                    (full > 19'sd255)  ? 8'd255 :
                    full[7:0];
endmodule
```

- [ ] **Step 4: 執行確認通過**

Run: `cd rtl && make tb_unsharp_core`
Expected: 印出 `TEST PASSED`

- [ ] **Step 5: Commit**

```bash
git add rtl/unsharp_core.v rtl/tb/tb_unsharp_core.v
git commit -m "feat(rtl): unsharp_core combinational module + testbench"
```

---

### Task 3: usm_pixel（串接核心）

**Files:**
- Create: `rtl/usm_pixel.v`
- Create: `rtl/tb/tb_usm_pixel.v`

**Interfaces:**
- Consumes: `gaussian_blur`、`unsharp_core`
- Produces: `module usm_pixel(input [7:0] p0..p8, input [7:0] k, output [7:0] result)`
  - center 取 `p4`；`blur = gaussian_blur(p0..p8)`；`result = unsharp_core(p4, blur, k)`

- [ ] **Step 1: 寫失敗測試台**

`rtl/tb/tb_usm_pixel.v`：

```verilog
`timescale 1ns/1ps
module tb_usm_pixel;
  reg  [7:0] p [0:8];
  reg  [7:0] k;
  wire [7:0] result;
  integer i, errors;

  usm_pixel dut(.p0(p[0]),.p1(p[1]),.p2(p[2]),.p3(p[3]),.p4(p[4]),
                .p5(p[5]),.p6(p[6]),.p7(p[7]),.p8(p[8]),.k(k),.result(result));

  task check(input [7:0] expv);
    begin
      #1;
      if (result !== expv) begin
        $display("FAIL: result=%0d expected=%0d", result, expv);
        errors = errors + 1;
      end
    end
  endtask

  initial begin
    errors = 0;
    // 中心亮窗，k=8(0.5)：blur=125, center=200 → 238
    p[0]=100;p[1]=100;p[2]=100;
    p[3]=100;p[4]=200;p[5]=100;
    p[6]=100;p[7]=100;p[8]=100;
    k=8;  check(8'd238);
    // 常數窗 → mask=0 → 不變
    for (i=0;i<9;i=i+1) p[i]=8'd150;
    k=32; check(8'd150);

    if (errors==0) $display("TEST PASSED");
    else           $display("TEST FAILED (%0d errors)", errors);
    $finish;
  end
endmodule
```

- [ ] **Step 2: 執行確認失敗**

Run: `cd rtl && make tb_usm_pixel`
Expected: FAIL — `usm_pixel.v: No such file or directory`

- [ ] **Step 3: 寫最小實作**

`rtl/usm_pixel.v`：

```verilog
// 3x3 窗 + k → 銳化後像素。中心 = p4。純組合。
module usm_pixel (
    input  wire [7:0] p0, input wire [7:0] p1, input wire [7:0] p2,
    input  wire [7:0] p3, input wire [7:0] p4, input wire [7:0] p5,
    input  wire [7:0] p6, input wire [7:0] p7, input wire [7:0] p8,
    input  wire [7:0] k,
    output wire [7:0] result
);
    wire [7:0] blur;
    gaussian_blur u_blur(.p0(p0),.p1(p1),.p2(p2),.p3(p3),.p4(p4),
                         .p5(p5),.p6(p6),.p7(p7),.p8(p8),.blur(blur));
    unsharp_core  u_core(.center(p4), .blur(blur), .k(k), .result(result));
endmodule
```

- [ ] **Step 4: 執行確認通過**

Run: `cd rtl && make tb_usm_pixel`
Expected: 印出 `TEST PASSED`

- [ ] **Step 5: Commit**

```bash
git add rtl/usm_pixel.v rtl/tb/tb_usm_pixel.v
git commit -m "feat(rtl): usm_pixel top wiring blur + core"
```

---

### Task 4: 對 Python 定點模型逐位元驗證（500 隨機向量）

**Files:**
- Create: `sw/gen_core_vectors.py`
- Create: `rtl/tb/tb_usm_pixel_vectors.v`
- Create: `sw/tests/test_gen_core_vectors.py`

**Interfaces:**
- Consumes: `usm.fixed_model.unsharp_fixed`、`usm_pixel`
- Produces: `gen_core_vectors(path: str, n: int = 500, seed: int = 0) -> None`
  - 每行 11 個 2-hex：`p0..p8 k exp`
  - `exp = unsharp_fixed(window3x3, k/16, k_frac_bits=4, blur_frac_bits=0, rounding=True)[1,1]`
    （3x3 窗的中心像素不受邊界複製影響，故等於純核心函式）

- [ ] **Step 1: 寫向量產生器的失敗測試**

`sw/tests/test_gen_core_vectors.py`：

```python
import numpy as np
from gen_core_vectors import gen_core_vectors
from usm.fixed_model import unsharp_fixed


def test_vectors_match_model(tmp_path):
    path = str(tmp_path / "v.hex")
    gen_core_vectors(path, n=50, seed=1)
    lines = [ln for ln in open(path).read().strip().split("\n")]
    assert len(lines) == 50
    for ln in lines:
        vals = [int(t, 16) for t in ln.split()]
        assert len(vals) == 11
        w = np.array(vals[:9], dtype=np.uint8).reshape(3, 3)
        k, exp = vals[9], vals[10]
        got = unsharp_fixed(w, k / 16.0, k_frac_bits=4,
                            blur_frac_bits=0, rounding=True)[1, 1]
        assert int(got) == exp
```

- [ ] **Step 2: 執行確認失敗**

Run: `cd sw && python -m pytest tests/test_gen_core_vectors.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'gen_core_vectors'`

- [ ] **Step 3: 寫向量產生器**

`sw/gen_core_vectors.py`：

```python
import os
import numpy as np
from usm.fixed_model import unsharp_fixed


def gen_core_vectors(path: str, n: int = 500, seed: int = 0) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rng = np.random.default_rng(seed)
    lines = []
    for _ in range(n):
        w = rng.integers(0, 256, size=(3, 3), dtype=np.uint8)
        k = int(rng.integers(0, 256))       # Q4.4 原始值 0..255
        exp = unsharp_fixed(w, k / 16.0, k_frac_bits=4,
                            blur_frac_bits=0, rounding=True)[1, 1]
        vals = list(w.ravel()) + [k, int(exp)]
        lines.append(" ".join(f"{v:02x}" for v in vals))
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "..", "rtl", "tb", "vectors", "core_vectors.hex")
    gen_core_vectors(out, n=500, seed=0)
    print("wrote", os.path.relpath(out, os.path.join(here, "..")))
```

- [ ] **Step 4: 執行確認通過**

Run: `cd sw && python -m pytest tests/test_gen_core_vectors.py -v`
Expected: PASS（1 passed）

- [ ] **Step 5: 產生向量並寫 RTL 向量測試台**

Run: `cd sw && python gen_core_vectors.py`
Expected: 印出 `wrote rtl/tb/vectors/core_vectors.hex`

`rtl/tb/tb_usm_pixel_vectors.v`：

```verilog
`timescale 1ns/1ps
module tb_usm_pixel_vectors;
  localparam N = 500;
  reg  [7:0] mem [0:11*N-1];
  reg  [7:0] p0,p1,p2,p3,p4,p5,p6,p7,p8,k,expv;
  wire [7:0] result;
  integer i, base, errors;

  usm_pixel dut(.p0(p0),.p1(p1),.p2(p2),.p3(p3),.p4(p4),
                .p5(p5),.p6(p6),.p7(p7),.p8(p8),.k(k),.result(result));

  initial begin
    errors = 0;
    $readmemh("tb/vectors/core_vectors.hex", mem);
    for (i=0;i<N;i=i+1) begin
      base = 11*i;
      p0=mem[base+0]; p1=mem[base+1]; p2=mem[base+2];
      p3=mem[base+3]; p4=mem[base+4]; p5=mem[base+5];
      p6=mem[base+6]; p7=mem[base+7]; p8=mem[base+8];
      k =mem[base+9]; expv=mem[base+10];
      #1;
      if (result !== expv) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("FAIL#%0d: got=%0d exp=%0d (k=%0d center=%0d)",
                   i, result, expv, k, p4);
      end
    end
    if (errors==0) $display("TEST PASSED (%0d vectors)", N);
    else           $display("TEST FAILED (%0d/%0d)", errors, N);
    $finish;
  end
endmodule
```

- [ ] **Step 6: 執行 RTL 向量測試確認通過**

Run: `cd rtl && make tb_vectors`
Expected: 印出 `TEST PASSED (500 vectors)`

- [ ] **Step 7: Commit**

```bash
git add sw/gen_core_vectors.py sw/tests/test_gen_core_vectors.py rtl/tb/tb_usm_pixel_vectors.v
git commit -m "feat(rtl): bit-exact core verification vs python fixed model (500 vectors)"
```

---

## 交付產出（Plan 2 完成後）

- `rtl/gaussian_blur.v`、`rtl/unsharp_core.v`、`rtl/usm_pixel.v`：純組合運算核心
- iverilog 測試台：手算向量 + 500 隨機向量，**對 Python 定點模型 100% bit-exact**
- 證明 RTL 運算與 Plan 1 黃金模型完全一致 → 為 Plan 3 串流整合鎖住算術地基

## 下一步（Plan 3）

- line buffer（暫存器版）、window_3x3、border_ctrl（邊界複製 + 行列計數 + 上下邊 flush）、usm_top、管線化
- 對整張黃金影像（`sw/golden/`）串流驗證 bit-exact
