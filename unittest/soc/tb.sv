`default_nettype none

module tb
    (
        input wire clk,
        input wire rst,

        output wire vga_hsync,
        output wire vga_vsync,
        output wire [1:0] vga_red,
        output wire [1:0] vga_green,
        output wire [1:0] vga_blue,

        output wire spi_sck,
        output wire [3:0] spi_sio_out,
        output wire [3:0] spi_sio_oe,
        input wire [3:0] spi_sio_in,
        output wire spi_flash_ss_n,
        output wire spi_psram_ss_n,

        input wire [7:0] input_pmod,
        output wire audio_out
    );

    bit [3:0] sio_in;

    always_ff @ (posedge clk) begin
        sio_in <= spi_sio_in;
    end

    soc #(.ENABLE_SPI_DELAY_CONFIG(0), .SPI_DELAY(2'b00)) soc(
        .clk(clk),
        .rst(rst),

        .vga_red(vga_red),
        .vga_green(vga_green),
        .vga_blue(vga_blue),
        .vga_vsync(vga_vsync),
        .vga_hsync(vga_hsync),

        .spi_sck(spi_sck),
        .spi_sio_in(sio_in),
        .spi_sio_out(spi_sio_out),
        .spi_sio_oe(spi_sio_oe),
        .spi_flash_ss_n(spi_flash_ss_n),
        .spi_psram_ss_n(spi_psram_ss_n),

        .input_pmod(input_pmod),
        .audio_out(audio_out)
    );
endmodule
