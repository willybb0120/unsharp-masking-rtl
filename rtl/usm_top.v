// 串流頂層：window_gen → usm_pixel（組合）→ 暫存輸出。
module usm_top #(parameter W = 512, H = 512) (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       in_valid,
    input  wire [7:0] in_pixel,
    input  wire [7:0] k,           // Q4.4
    output wire       in_ready,
    output reg        out_valid,
    output reg  [7:0] out_pixel
);
    wire wv;
    wire [7:0] w0,w1,w2,w3,w4,w5,w6,w7,w8;
    window_gen #(.W(W), .H(H)) u_wg(
      .clk(clk), .rst_n(rst_n), .in_valid(in_valid), .in_pixel(in_pixel),
      .in_ready(in_ready), .out_valid(wv),
      .w0(w0),.w1(w1),.w2(w2),.w3(w3),.w4(w4),.w5(w5),.w6(w6),.w7(w7),.w8(w8));

    wire [7:0] px;
    usm_pixel u_px(.p0(w0),.p1(w1),.p2(w2),.p3(w3),.p4(w4),
                   .p5(w5),.p6(w6),.p7(w7),.p8(w8),.k(k),.result(px));

    always @(posedge clk or negedge rst_n) begin
      if (!rst_n) begin out_valid <= 0; out_pixel <= 0; end
      else begin out_valid <= wv; out_pixel <= px; end
    end
endmodule
