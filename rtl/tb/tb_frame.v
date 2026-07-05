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
