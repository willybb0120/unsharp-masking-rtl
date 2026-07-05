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
