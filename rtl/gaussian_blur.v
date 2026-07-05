// 3x3 Gaussian 模糊，權重 [1 2 1;2 4 2;1 2 1]，÷16 四捨五入。純組合。
// 用 2*/4* 讓運算在 32-bit 上下文完成，避免移位截斷。
module gaussian_blur (
    input  wire [7:0] p0, input wire [7:0] p1, input wire [7:0] p2,
    input  wire [7:0] p3, input wire [7:0] p4, input wire [7:0] p5,
    input  wire [7:0] p6, input wire [7:0] p7, input wire [7:0] p8,
    output wire [7:0] blur
);
    wire [11:0] wsum = p0 + 2*p1 + p2
                     + 2*p3 + 4*p4 + 2*p5
                     + p6 + 2*p7 + p8;
    assign blur = (wsum + 8) >> 4;   // 除以16、四捨五入
endmodule
