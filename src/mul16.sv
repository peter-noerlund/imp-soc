`default_nettype none

module mul16
    (
        input wire clk,
        input wire rst,

        input wire [2:0] ext_funct3,
        input wire ext_valid,
        input wire [31:0] ext_rs1,
        input wire [31:0] ext_rs2,
        output wire ext_ready,
        output wire [31:0] ext_rd
    );

    bit [3:0] cnt;
    bit [31:0] buffer;
    bit ready;

    wire [15:0] src1;
    wire [15:0] src2;
    wire [16:0] product;
    wire [16:0] multiplicand;
    wire [16:0] sum;
    wire multiplier0;
    wire signed_mul = ext_funct3[0];

    assign src1 = ext_rs1[15:0];
    assign src2 = ext_rs2[15:0];

    assign multiplicand = {signed_mul ? src1[15] : 1'b0, src1};
    assign product = {signed_mul ? buffer[31] : 1'b0, buffer[31:16]};
    assign multiplier0 = buffer[0];

    assign sum = product + multiplicand;

    assign ext_ready = ready & ext_valid;
    assign ext_rd = buffer;

    always_ff @ (posedge clk) begin
        if (rst | ~ext_valid) begin
            cnt <= 4'd0;
        end else if (ext_valid) begin
            cnt <= cnt + 4'd1;
        end
    end

    always_ff @ (posedge clk) begin
        if (rst | ~ext_valid) begin
            ready <= 1'b0;
        end else if (cnt == 4'd15) begin
            ready <= 1'b1;
        end
    end

    always_ff @ (posedge clk) begin
        if (!ready) begin
            if (cnt == 4'd0 && ext_valid) begin
                buffer <= {src2[0] ? multiplicand : 17'd0, src2[15:1]};
            end else begin
                buffer <= {multiplier0 ? sum : product, buffer[15:1]};
            end
        end
    end

    wire _unused = &{ext_funct3, ext_rs1[31:16], ext_rs2[31:16]};
endmodule
