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
