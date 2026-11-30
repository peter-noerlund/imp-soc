`default_nettype none

/**
 * QSPI memory controller
 *
 * Flash latches out data < 6 ns after negative edge of SCK
 * PSRAM latches out data 2 - 5.5 ns after negative edge of SCK
 * Mux round trip latency on TT 3.5 was ~20 ns, but future version may vary
 */
module memory_device
    #(
        parameter [0:0] ENABLE_DELAY_CONFIG=0,
        parameter [1:0] DEFAULT_DELAY=2'd0
    )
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
        output wire spi_psram_ss_n
    );

    localparam [2:0] CTI_CLASSIC = 3'b000;
    localparam [2:0] CTI_INCREMENT = 3'b010;

    localparam [1:0] BTE_LINEAR = 2'b00;

    // Wishbone signals
    bit [31:0] rdt;
    bit ack;
    wire sample_sck_value;
    wire extra_wait_state;

    wire [23:0] wb_effective_adr;
    wire [3:0] wb_effective_sel;
    wire [2:0] wb_effective_cti;
    wire [1:0] wb_effective_bte;
    wire [31:0] wb_effective_dat;

    // SPI signals
    bit sck;
    bit [3:0] sio_out;
    bit sio_oe_write;
    bit ss_n;
    bit prev_ss_n;

    // Other
    bit [4:0] state;

    wire [7:0] command;
    wire [7:0] read_command;
    wire [7:0] write_command;
    wire is_flash = ~wb_adr[24];
    wire skip_command = is_flash;
    wire skip_wait = ~is_flash & wb_we;
    wire skip_mode = ~is_flash & ~wb_we;
    wire skip_delay = ~extra_wait_state;
    wire is_burst = wb_effective_cti == CTI_INCREMENT && wb_effective_bte == BTE_LINEAR;

    assign wb_ack = ack && !rst && wb_cyc && wb_stb;
    assign wb_rty = 1'b0;
    assign wb_err = 1'b0;
    assign wb_rdt = rdt;

    assign spi_sck = sck;
    assign spi_sio_out = sio_out;
    assign spi_sio_oe = {sio_oe_write, sio_oe_write, sio_oe_write, sio_oe_write};
    assign spi_flash_ss_n = ss_n | ~is_flash;
    assign spi_psram_ss_n = ss_n | is_flash;

    assign read_command = 8'h0B;
    assign write_command = 8'h02;
    assign command = wb_we ? write_command : read_command;

    write_aligner #(.ADDR_WIDTH(24)) aligner(
        .wb_in_adr(wb_adr[23:0]),
        .wb_in_we(wb_we),
        .wb_in_sel(wb_sel),
        .wb_in_dat(wb_dat),
        .wb_in_cti(wb_cti),
        .wb_in_bte(wb_bte),
        .wb_out_adr(wb_effective_adr),
        .wb_out_sel(wb_effective_sel),
        .wb_out_dat(wb_effective_dat),
        .wb_out_cti(wb_effective_cti),
        .wb_out_bte(wb_effective_bte)
    );

    generate
        if (ENABLE_DELAY_CONFIG) begin: gen_delay_config
            bit sample_sck_value_mem;
            bit extra_wait_state_mem;
            wire parity = spi_sio_in[0] ^ spi_sio_in[1];
            wire has_cfg = spi_sio_in[3];
            wire valid_cfg = spi_sio_in[2] == parity;
            always_ff @ (posedge clk) begin
                if (rst) begin
                    if (has_cfg) begin
                        if (valid_cfg) begin
                            sample_sck_value_mem <= ~spi_sio_in[0];
                            extra_wait_state_mem <= ~spi_sio_in[1];
                        end
                    end else begin
                        sample_sck_value_mem <= ~DEFAULT_DELAY[0];
                        extra_wait_state_mem <= ~DEFAULT_DELAY[1];
                    end
                end
            end

            assign sample_sck_value = sample_sck_value_mem;
            assign extra_wait_state = extra_wait_state_mem;
        end else begin: gen_no_delay_config
            assign sample_sck_value = ~DEFAULT_DELAY[0];
            assign extra_wait_state = ~DEFAULT_DELAY[1];
        end
    endgenerate

    always_ff @ (posedge clk) begin
        prev_ss_n <= ss_n;
    end

    always_ff @ (posedge clk) begin
        if (rst || !wb_cyc || !wb_stb) begin
            state <= 5'd0;

            ack <= 1'b0;

            sck <= 1'b0;
            sio_oe_write <= 1'b0;
            ss_n <= 1'b1;
        end else begin
            if (!ss_n) begin
                sck <= ~sck;
            end

            case (state)
                5'd0: if (ss_n && prev_ss_n) begin
                    ss_n <= 1'b0;
                    sio_oe_write <= 1'b1;
                    sio_out <= is_flash ? wb_effective_adr[23:20] : command[7:4];
                end

                // state 1 only exists for a single cycle and sck is never high

                5'd2: if (sck) begin
                    sio_out <= command[3:0];
                end

                5'd3: if (sck) begin
                    sio_out <= wb_effective_adr[23:20];
                end

                5'd4: if (sck) begin
                    sio_out <= wb_effective_adr[19:16];
                end

                5'd5: if (sck) begin
                    sio_out <= wb_effective_adr[15:12];
                end

                5'd6: if (sck) begin
                    sio_out <= wb_effective_adr[11:8];
                end

                5'd7: if (sck) begin
                    sio_out <= wb_effective_adr[7:4];
                end

                5'd8: if (sck) begin
                    sio_out <= wb_effective_adr[3:0];
                end

                5'd9: if (sck) begin
                    sio_out <= 4'h2;
                end

                5'd10: if (sck) begin
                    sio_out <= 4'h0;
                end

                5'd11: if (sck) begin
                    sio_oe_write <= 1'b0;
                end

                5'd16: begin
                    if (sck) begin
                        sio_out <= wb_effective_dat[7:4];
                    end
                    if (sck == sample_sck_value) begin
                        rdt[7:4] <= spi_sio_in;
                    end
                end

                5'd17: begin
                    if (sck) begin
                        sio_out <= wb_effective_dat[3:0];
                    end
                    if (sck == sample_sck_value) begin
                        rdt[3:0] <= spi_sio_in;
                    end
                end

                5'd18: begin
                    if (sck) begin
                        sio_out <= wb_effective_dat[15:12];
                        if (wb_we && wb_effective_sel[1] == 1'b0) begin
                            ack <= 1'b1;
                            ss_n <= 1'b1;
                            sio_oe_write <= 1'b0;
                        end
                    end
                    if (sck == sample_sck_value) begin
                        rdt[15:12] <= spi_sio_in;
                    end
                end

                5'd19: begin
                    if (sck) begin
                        sio_out <= wb_effective_dat[11:8];
                    end
                    if (sck == sample_sck_value) begin
                        rdt[11:8] <= spi_sio_in;
                    end
                end

                5'd20: begin
                    if (sck) begin
                        sio_out <= wb_effective_dat[23:20];
                        if (wb_we && wb_effective_sel[2] == 1'b0) begin
                            ack <= 1'b1;
                            ss_n <= 1'b1;
                            sio_oe_write <= 1'b0;
                        end
                    end
                    if (sck == sample_sck_value) begin
                        rdt[23:20] <= spi_sio_in;
                    end
                end

                5'd21: begin
                    if (sck) begin
                        sio_out <= wb_effective_dat[19:16];
                    end
                    if (sck == sample_sck_value) begin
                        rdt[19:16] <= spi_sio_in;
                    end
                end

                5'd22: begin
                    if (sck) begin
                        sio_out <= wb_effective_dat[31:28];
                    end
                    if (sck == sample_sck_value) begin
                        rdt[31:28] <= spi_sio_in;
                    end
                end

                5'd23: begin
                    if (sck) begin
                        sio_out <= wb_effective_dat[27:24];
                    end 
                    if (sck == sample_sck_value) begin
                        rdt[27:24] <= spi_sio_in;
                        if (!wb_we) begin
                            ack <= 1'b1;
                            if (wb_cti != CTI_INCREMENT || wb_bte != BTE_LINEAR) begin
                                ss_n <= 1'b1;
                            end
                        end
                    end
                end

                5'd24: if (sck && wb_we) begin
                    ack <= 1'b1;
                    ss_n <= 1'b1;
                    sio_oe_write <= 1'b0;
                end

                default: begin
                end
            endcase

            if (!sck) begin
                if (state == 5'd0 && skip_command) begin
                    state <= 5'd3;
                end else if (state == 5'd8 && skip_wait) begin
                    state <= 5'd16;
                end else if (state == 5'd8 && skip_mode) begin
                    state <= 5'd11;
                end else if (state == 5'd11 && skip_delay) begin
                    state <= 5'd13;
                end else if (state == 5'd23 && is_burst) begin
                    state <= 5'd16;
                end else if (state != 5'd25) begin
                    state <= state + 5'd1;
                end
            end

            if (ack && wb_cti != CTI_CLASSIC) begin
                ack <= 1'b0;
            end
        end
    end

    wire _unused = &{wb_effective_sel[3], wb_effective_sel[0]};
endmodule
