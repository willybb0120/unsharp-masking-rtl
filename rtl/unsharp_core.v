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
