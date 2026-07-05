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
