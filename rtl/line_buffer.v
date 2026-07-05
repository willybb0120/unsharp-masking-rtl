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
