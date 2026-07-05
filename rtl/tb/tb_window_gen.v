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
      #1;
      if (out_valid) begin
        chk(w0,9*op+0); chk(w1,9*op+1); chk(w2,9*op+2);
        chk(w3,9*op+3); chk(w4,9*op+4); chk(w5,9*op+5);
        chk(w6,9*op+6); chk(w7,9*op+7); chk(w8,9*op+8);
        op = op + 1;
      end
      if (in_ready && in_valid) begin
        ip = ip + 1;
        if (ip < N) in_pixel = stream[ip]; else in_valid = 0;
      end
    end
    if (errors==0) $display("TEST PASSED (%0d windows)", N);
    else           $display("TEST FAILED (%0d)", errors);
    $finish;
  end
endmodule
