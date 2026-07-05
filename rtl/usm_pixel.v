// 3x3 窗 + k → 銳化後像素。中心 = p4。純組合。
module usm_pixel (
    input  wire [7:0] p0, input wire [7:0] p1, input wire [7:0] p2,
    input  wire [7:0] p3, input wire [7:0] p4, input wire [7:0] p5,
    input  wire [7:0] p6, input wire [7:0] p7, input wire [7:0] p8,
    input  wire [7:0] k,
    output wire [7:0] result
);
    wire [7:0] blur;
    gaussian_blur u_blur(.p0(p0),.p1(p1),.p2(p2),.p3(p3),.p4(p4),
                         .p5(p5),.p6(p6),.p7(p7),.p8(p8),.blur(blur));
    unsharp_core  u_core(.center(p4), .blur(blur), .k(k), .result(result));
endmodule
