`default_nettype none

/**
 * QSPI memory controller
 *
 * Exposes a QSPI-driven flash and PSRAM via a Wishbone bus.
 *
 * The first 16MB goes to the flash which is expected to be put in to continous fast quad read.
 * The next 8MB goes to the first PSRAM which is expected to be set in QPI mode.
 *
 * We are expected to run at 65 MHz, which has a cycle time of 15.38 ns, but the mux have a roundtrip at
 * around 20 ns, which shifts input data a whole cycle. so the controller defaults to a cycle delay
 *
 * Since it is inexact and might vary from mux position etc., it setting a delay adjustment on spi_sio_in[1:0]
 * while rst is asserted.
 *
 * 2'b11 = -1 = Remove delay
 * 2'b00 =  0 = Keep delay
 * 2'b01 =  1 = Add an additional delay
 */
module memory_device
    #(
        parameter [0:0] ENABLE_DELAY=0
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

    localparam [2:0] CTI_INCREMENT = 3'b010;
    localparam [1:0] BTE_LINEAR = 2'b00;

    localparam [3:0] STATE_IDLE     = 4'd0;
    localparam [3:0] STATE_CMD      = 4'd1;
    localparam [3:0] STATE_ADDR0    = 4'd2;
    localparam [3:0] STATE_ADDR1    = 4'd3;
    localparam [3:0] STATE_ADDR2    = 4'd4;
    localparam [3:0] STATE_MODE     = 4'd5;
    localparam [3:0] STATE_WAIT0    = 4'd6;
    localparam [3:0] STATE_WAIT1    = 4'd7;
    localparam [3:0] STATE_DATA0    = 4'd8;         // 1000
    localparam [3:0] STATE_DATA1    = 4'd9;         // 1001
    localparam [3:0] STATE_DATA2    = 4'd10;        // 1010
    localparam [3:0] STATE_DATA3    = 4'd11;        // 1011
    localparam [3:0] STATE_DELAY    = 4'd15;        // 1111

    bit [3:0] next_state;
    bit [3:0] state;
    bit [1:0] cnt;
    bit [1:0] delay;
    
    bit ss_n;
    bit [3:0] dout;
    bit oe;

    bit ack;
    bit [31:0] rdt;

    wire add_delay = ~delay[1];
    wire sample_pos_edge = delay[0];
    wire [7:0] next_output_byte;
    wire is_flash = ~wb_adr[24];
    wire is_last = &{cnt};
    wire is_mid = cnt[0] & ~cnt[1];
    wire is_burst = wb_effective_cti == CTI_INCREMENT && wb_effective_bte == BTE_LINEAR;
    wire is_delay_state = state == STATE_DELAY;
    wire is_data_state = state[3] & ~state[2];
    wire should_read = cnt[0] == sample_pos_edge;
    wire [1:0] byte_idx = state[1:0];
    wire nibble_idx = cnt[1];

    wire [23:0] wb_effective_adr;
    wire [3:0] wb_effective_sel;
    wire [2:0] wb_effective_cti;
    wire [1:0] wb_effective_bte;
    wire [31:0] wb_effective_dat;
    
    wire is_1byte = wb_we & (wb_effective_sel[1] == 1'b0);
    wire is_2byte = wb_we & (wb_effective_sel[2] == 1'b0);

    assign wb_ack = ack & wb_cyc & wb_stb;
    assign wb_err = 1'b0;
    assign wb_rty = 1'b0;
    assign wb_rdt = rdt;

    assign spi_sck = cnt[0];
    assign spi_flash_ss_n = ss_n | ~is_flash;
    assign spi_psram_ss_n = ss_n | is_flash;
    assign spi_sio_oe = {oe, oe, oe, oe};
    assign spi_sio_out = dout;

    // Delay config

    generate
        if(ENABLE_DELAY) begin: gen_delay
            always_ff @ (posedge clk) begin
                // We configure the delay at reset
                if (rst) begin
                    delay <= spi_sio_in[1:0];
               end
            end
        end else begin: gen_no_delay
            always_comb begin
                delay = 2'b11;
            end
        end
    endgenerate

    // Counter

    always_ff @ (posedge clk) begin
        if (rst | ~wb_stb | ~wb_cyc | state == STATE_IDLE) begin
            cnt <= 2'd0;
        end else begin
            cnt[0] <= ~cnt[0];
            cnt[1] <= (cnt[1] ^ cnt[0]) & ~is_delay_state;
        end
    end

    // State machine

    always_comb begin
        next_state = state;

        case (state)
            STATE_IDLE:     next_state = (wb_cyc & wb_stb & ~ack) ? (is_flash ? STATE_ADDR0 : STATE_CMD) : STATE_IDLE;
            STATE_CMD:      if (is_last) next_state = STATE_ADDR0;
            STATE_ADDR0:    if (is_last) next_state = STATE_ADDR1;
            STATE_ADDR1:    if (is_last) next_state = STATE_ADDR2;
            STATE_ADDR2:    if (is_last) next_state = is_flash ? STATE_MODE : wb_we ? STATE_DATA0 : STATE_WAIT0;
            STATE_MODE:     if (is_last) next_state = STATE_WAIT0;
            STATE_WAIT0:    if (is_last) next_state = STATE_WAIT1;
            STATE_WAIT1:    if (is_last) next_state = add_delay ? STATE_DELAY : STATE_DATA0;
            STATE_DELAY:    if (is_mid)  next_state = STATE_DATA0;
            STATE_DATA0:    if (is_last) next_state = ~wb_we | wb_effective_sel[1] ? STATE_DATA1 : STATE_IDLE;
            STATE_DATA1:    if (is_last) next_state = ~wb_we | wb_effective_sel[2] ? STATE_DATA2 : STATE_IDLE;
            STATE_DATA2:    if (is_last) next_state = STATE_DATA3;
            STATE_DATA3:    if (is_last) next_state = is_burst ? STATE_DATA0 : STATE_IDLE;
            default:        next_state = STATE_IDLE;
        endcase
    end

    always_ff @ (posedge clk) begin
        if (rst) begin
            state <= STATE_IDLE;
        end else begin
            state <= next_state;
        end
    end

    // Output byte

    assign next_output_byte =
        next_state == STATE_CMD ? (wb_we ? 8'h38 : 8'h0B) :
        next_state == STATE_ADDR0 ? wb_effective_adr[23:16] :
        next_state == STATE_ADDR1 ? wb_effective_adr[15:8] :
        next_state == STATE_ADDR2 ? wb_effective_adr[7:0] :
        next_state == STATE_DATA0 ? wb_effective_dat[7:0] :
        next_state == STATE_DATA1 ? wb_effective_dat[15:8] :
        next_state == STATE_DATA2 ? wb_effective_dat[23:16] :
        next_state == STATE_DATA3 ? wb_effective_dat[31:24] :
        8'h20; // STATE_MODE

    always_ff @ (posedge clk) begin
        dout <= (cnt[0] ^ cnt[1]) ? next_output_byte[3:0] : next_output_byte[7:4];
    end

    // Output enable

    always_ff @ (posedge clk) begin
        if (rst) begin
            oe <= 1'b0;
        end begin
            if (next_state == STATE_CMD || next_state == STATE_ADDR0) begin
                oe <= 1'b1;
            end else if (next_state == STATE_WAIT0) begin
                oe <= 1'b0;
            end
        end
    end

    // SS#
    always_ff @ (posedge clk) begin
        ss_n <= (next_state == STATE_IDLE) | rst | ~wb_cyc | ~wb_stb;
    end

    // ACK

    always_ff @ (posedge clk) begin
        if (rst | ~wb_cyc | ~wb_stb) begin
            ack <= 1'b0;
        end else if (ack & is_burst) begin
            ack <= 1'b0;
        end else if (~wb_we & (cnt[1] == 1'b1) & (cnt[0] == sample_pos_edge) & (state == STATE_DATA3)) begin
            ack <= 1'b1;
        end else if (wb_we & (cnt == 2'd2) &(((state == STATE_DATA0) & is_1byte) | ((state == STATE_DATA1) & is_2byte) | state == STATE_DATA3)) begin
            ack <= 1'b1;
        end 
    end

    // Read

    always_ff @ (posedge clk) begin
        if (is_data_state & should_read) begin
            case ({byte_idx, nibble_idx})
                3'b00_0: rdt[7:4] <= spi_sio_in;
                3'b00_1: rdt[3:0] <= spi_sio_in;
                3'b01_0: rdt[15:12] <= spi_sio_in;
                3'b01_1: rdt[11:8] <= spi_sio_in;
                3'b10_0: rdt[23:20] <= spi_sio_in;
                3'b10_1: rdt[19:16] <= spi_sio_in;
                3'b11_0: rdt[31:28] <= spi_sio_in;
                3'b11_1: rdt[27:24] <= spi_sio_in;
            endcase
        end
    end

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

    wire _unused = &{wb_effective_sel[3], wb_effective_sel[0]};
endmodule
