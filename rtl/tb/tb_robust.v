`timescale 1ns/1ps
// 穩健度測試：連續 2 幀 + 週期性 stall（in_valid 拉低），驗證輸出仍 bit-exact。
// 握手在時脈邊緣採樣（正確時機），輸入用連續指派（無競態）。小圖 6x5。
module tb_robust;
  localparam W=6, H=5, N=W*H, FRAMES=2, TOTAL=FRAMES*N;
  reg clk=0, rst_n=0, stall_en=1;
  reg [7:0] k;
  reg [7:0] stream [0:N-1];
  reg [7:0] gold   [0:N-1];
  reg [31:0] fed;
  reg vld;
  integer op, errors, c2;

  wire [7:0] in_pixel = stream[fed % N];
  wire       in_valid = vld && (fed < TOTAL);
  wire       in_ready, out_valid;
  wire [7:0] out_pixel;

  usm_top #(.W(W), .H(H)) dut(.clk(clk), .rst_n(rst_n), .in_valid(in_valid),
    .in_pixel(in_pixel), .k(k), .in_ready(in_ready),
    .out_valid(out_valid), .out_pixel(out_pixel));

  always #5 clk = ~clk;
  initial begin #500000; $display("TIMEOUT op=%0d/%0d", op, TOTAL); $finish; end

  // valid 驅動（stall 樣式：每 4 週期拉低 1 次）
  always @(posedge clk) begin
    if (!rst_n) begin vld<=1; c2<=0; end
    else begin c2<=c2+1; vld <= stall_en ? (c2 % 4 != 0) : 1'b1; end
  end
  // 消耗計數（邊緣採樣握手）
  always @(posedge clk) begin
    if (!rst_n) fed<=0;
    else if (in_ready && in_valid && fed<TOTAL) fed<=fed+1;
  end
  // 收集輸出並比對
  always @(posedge clk) begin
    if (rst_n && out_valid) begin
      if (out_pixel !== gold[op % N]) begin
        if (errors<10) $display("FAIL op=%0d (frame=%0d idx=%0d) got=%0d exp=%0d",
                                op, op/N, op%N, out_pixel, gold[op%N]);
        errors <= errors+1;
      end
      op <= op+1;
    end
  end

  initial begin
    errors=0; op=0; k=8'd24; stall_en=1;
    $readmemh("tb/vectors/top_stream.hex", stream);
    $readmemh("tb/vectors/top_gold.hex",   gold);
    @(posedge clk); @(posedge clk); rst_n=1;
    wait(op==TOTAL);
    #1;
    if (errors==0) $display("TEST PASSED (%0d frames x %0d pixels, with stalls)", FRAMES, N);
    else           $display("TEST FAILED (%0d)", errors);
    $finish;
  end
endmodule
