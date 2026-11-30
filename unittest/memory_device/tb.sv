`default_nettype none

module tb
    (
        input wire clk,
        input wire rst,

        //! @virtualbus WB @dir input Wishbone bus
        input wire wb_cyc,              //! Wishbone signal CYC_I
        input wire wb_stb,              //! Wishbone signal STB_I
        input wire [24:0] wb_adr,       //! Wishbone signal ADR_I
        input wire wb_we,               //! Wishbone signal WE_I
        input wire [3:0] wb_sel,        //! Wishbone signal SEL_I
        input wire [31:0] wb_dat,       //! Wishbone signal DAT_I
        input wire [2:0] wb_cti,        //! Wishbone signal CTI_I
        input wire [1:0] wb_bte,        //! Wishbone signal BTE_I
        output wire wb_ack,             //! Wishbone signal ACK_O
        output wire wb_err,             //! Wishbone signal ERR_O
        output wire wb_rty,             //! Wishbone signal RTY_O
        output wire [31:0] wb_rdt,      //! Wishbone signal DAT_O
        //! @end

        //! @virtualbus SPI @dir output SPI bus
        output wire spi_sck,
        output wire [3:0] spi_sio_out,
        input wire [3:0] spi_sio_in,
        output wire [3:0] spi_sio_oe,
        //! @end

        output wire spi_flash_ss_n,
        output wire spi_psram_ss_n,

        input wire delayed
    );

    bit [3:0] sio_in_buf;
    wire [3:0] sio_in;

    always_ff @ (posedge clk) begin
        sio_in_buf <= spi_sio_in;
    end

    assign sio_in = delayed ? sio_in_buf : spi_sio_in;

    memory_device memory_device(
        .clk(clk),
        .rst(rst),
        .wb_cyc(wb_cyc),
        .wb_stb(wb_stb),
        .wb_adr(wb_adr),
        .wb_we(wb_we),
        .wb_sel(wb_sel),
        .wb_dat(wb_dat),
        .wb_cti(wb_cti),
        .wb_bte(wb_bte),
        .wb_ack(wb_ack),
        .wb_err(wb_err),
        .wb_rty(wb_rty),
        .wb_rdt(wb_rdt),
        .spi_sck(spi_sck),
        .spi_sio_out(spi_sio_out),
        .spi_sio_in(sio_in),
        .spi_sio_oe(spi_sio_oe),
        .spi_flash_ss_n(spi_flash_ss_n),
        .spi_psram_ss_n(spi_psram_ss_n)
    );
endmodule
