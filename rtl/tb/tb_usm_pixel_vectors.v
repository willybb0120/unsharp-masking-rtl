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
