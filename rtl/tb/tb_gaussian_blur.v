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
