// 串流 3x3 window 產生器，邊緣複製。統一步進 (sr,sc)∈[0..H]×[0..W]。
// sr<H && sc<W 吃輸入；其餘為 flush，用複製補鄰居。ready/valid 握手。
module window_gen #(parameter W = 512, H = 512) (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       in_valid,
    input  wire [7:0] in_pixel,
    output wire       in_ready,
    output reg        out_valid,
    output reg  [7:0] w0, output reg [7:0] w1, output reg [7:0] w2,
    output reg  [7:0] w3, output reg [7:0] w4, output reg [7:0] w5,
    output reg  [7:0] w6, output reg [7:0] w7, output reg [7:0] w8
);
    localparam AW = $clog2(W);
    // 步進座標：sr 0..H, sc 0..W
    reg [$clog2(H+1)-1:0] sr;
    reg [$clog2(W+1)-1:0] sc;

    wire real_input = (sr < H) && (sc < W);
    assign in_ready = real_input;
    wire adv = real_input ? in_valid : 1'b1;   // flush 週期自走

    // 兩條 line buffer 串接：qa=上一列, qb=上兩列
    wire [7:0] qa, qb;
    wire [AW-1:0] rc = (sc < W) ? sc[AW-1:0] : {AW{1'b0}};
    wire we = real_input & adv;
    line_buffer #(.W(W)) lba(.clk(clk), .we(we), .addr(rc), .din(in_pixel), .dout(qa));
    line_buffer #(.W(W)) lbb(.clk(clk), .we(we), .addr(rc), .din(qa),      .dout(qb));

    // 垂直三元組（sc<W 時有效）
    wire [7:0] vt_mid = qa;
    wire [7:0] vt_top = (sr == 1) ? qa : qb;          // 上緣複製
    wire [7:0] vt_bot = (sr == H) ? qa : in_pixel;    // 下緣複製（flush）

    // 水平位移暫存：s1=col sc-1, s2=col sc-2
    reg [7:0] s1t,s2t, s1m,s2m, s1b,s2b;
    // 新進欄（sc==W 時右緣複製 = s1）
    wire [7:0] nct = (sc == W) ? s1t : vt_top;
    wire [7:0] ncm = (sc == W) ? s1m : vt_mid;
    wire [7:0] ncb = (sc == W) ? s1b : vt_bot;
    // 左欄（sc==1 時左緣複製 = s1）
    wire [7:0] clt = (sc == 1) ? s1t : s2t;
    wire [7:0] clm = (sc == 1) ? s1m : s2m;
    wire [7:0] clb = (sc == 1) ? s1b : s2b;

    wire out_now = (sr >= 1) && (sc >= 1);

    always @(posedge clk or negedge rst_n) begin
      if (!rst_n) begin
        sr <= 0; sc <= 0; out_valid <= 0;
        s1t<=0;s2t<=0;s1m<=0;s2m<=0;s1b<=0;s2b<=0;
      end else if (adv) begin
        // 位移
        s2t<=s1t; s1t<=nct;
        s2m<=s1m; s1m<=ncm;
        s2b<=s1b; s1b<=ncb;
        // 輸出（中心欄=s1，左=cl，右=nc）
        out_valid <= out_now;
        w0<=clt;  w1<=s1t;  w2<=nct;
        w3<=clm;  w4<=s1m;  w5<=ncm;
        w6<=clb;  w7<=s1b;  w8<=ncb;
        // 步進
        if (sc == W) begin
          sc <= 0;
          sr <= (sr == H) ? 0 : sr + 1;
        end else begin
          sc <= sc + 1;
        end
      end else begin
        out_valid <= 0;   // stall 週期不輸出
      end
    end
endmodule
