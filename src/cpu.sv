`default_nettype none

module cpu
    #(
        parameter [0:0] ENABLE_4BIT=1,
        parameter [0:0] ENABLE_COMPRESSED=0,
        parameter [0:0] ENABLE_MUL16=0,
        parameter [0:0] DEBUG=1
    )
    (
        input wire clk,
        input wire rst,

        //! @virtualbus WB @dir output Memory bus
        output wire wb_cyc,         //! Wishbone signal CYC_O
        output wire wb_stb,         //! Wishbone signal STB_O
        output wire [31:0] wb_adr,  //! Wishbone signal ADR_O
        output wire wb_we,          //! Wishbone signal WE_O
        output wire [3:0] wb_sel,   //! Wishbone signal SEL_O
        output wire [31:0] wb_dat,  //! Wishbone signal DAT_O
        output wire [2:0] wb_cti,   //! Wishbone signal CTI_O
        output wire [1:0] wb_bte,   //! Wishbone signal BTE_O
        input wire wb_ack,          //! Wishbone signal ACK_I
        input wire wb_err,          //! Wishbone signal ERR_I
        input wire wb_rty,          //! Wishbone signal RTY_I
        input wire [31:0] wb_rdt,   //! Wishbone signal DAT_I
        //! @end

        input wire irq
    );

    localparam int W = ENABLE_4BIT ? 4 : 1;
    localparam int B = W - 1;

    // Register File interface
    wire rf_rreq;
    wire rf_wreq;
    wire rf_ready;
    wire [5:0] rf_wreg0;
    wire [5:0] rf_wreg1;
    wire [5:0] rf_rreg0;
    wire [5:0] rf_rreg1;
    wire rf_wen0;
    wire rf_wen1;
    wire [B:0] rf_wdata0;
    wire [B:0] rf_wdata1;
    wire [B:0] rf_rdata0;
    wire [B:0] rf_rdata1;

    // Instruction bus
    wire ibus_cyc;
    wire [31:0] ibus_adr;
    wire [31:0] ibus_rdt;
    wire ibus_ack;
    
    // Data bus
    wire dbus_cyc;
    wire [31:0] dbus_adr;
    wire dbus_we;
    wire [3:0] dbus_sel;
    wire [31:0] dbus_dat;
    wire dbus_ack; 
    wire [31:0] dbus_rdt;

    // Extension interface
    wire [2:0] ext_funct3;
    wire ext_ready;
    wire [31:0] ext_rd;
    wire [31:0] ext_rs1;
    wire [31:0] ext_rs2;
    wire mdu_valid;

    assign wb_cti = 3'b000;
    assign wb_bte = 2'b00;
    assign wb_cyc = wb_stb;
    
    serv_top #(.WITH_CSR(1), .W(W), .RESET_PC(32'h00000000), .COMPRESSED(ENABLE_COMPRESSED), .MDU(ENABLE_MUL16), .DEBUG(DEBUG)) serv(
        .clk(clk),
        .i_rst(rst),
        .i_timer_irq(irq),

        // Register File
        .o_rf_rreq(rf_rreq),
        .o_rf_wreq(rf_wreq),
        .i_rf_ready(rf_ready),
        .o_wreg0(rf_wreg0),
        .o_wen0(rf_wen0),
        .o_wdata0(rf_wdata0),
        .o_wreg1(rf_wreg1),
        .o_wen1(rf_wen1),
        .o_wdata1(rf_wdata1),
        .o_rreg0(rf_rreg0),
        .o_rreg1(rf_rreg1),
        .i_rdata0(rf_rdata0),
        .i_rdata1(rf_rdata1),

        // Instruction bus
        .o_ibus_adr(ibus_adr),
        .o_ibus_cyc(ibus_cyc),
        .i_ibus_rdt(ibus_rdt),
        .i_ibus_ack(ibus_ack),

        // Data bus
        .o_dbus_adr(dbus_adr),
        .o_dbus_dat(dbus_dat),
        .o_dbus_sel(dbus_sel),
        .o_dbus_we(dbus_we),
        .o_dbus_cyc(dbus_cyc),
        .i_dbus_rdt(dbus_rdt),
        .i_dbus_ack(dbus_ack),

        // Extension interface
        .o_ext_funct3(ext_funct3),
        .i_ext_ready(ext_ready),
        .i_ext_rd(ext_rd),
        .o_ext_rs1(ext_rs1),
        .o_ext_rs2(ext_rs2),

        // MDU
        .o_mdu_valid(mdu_valid)
    );
   
    register_file #(.W(W), .DEBUG(DEBUG)) rf(
        .clk(clk),
        .rst(rst),

        .rf_rreq(rf_rreq),
        .rf_wreq(rf_wreq),
        .rf_ready(rf_ready),
        .rf_wen0(rf_wen0),
        .rf_wreg0(rf_wreg0),
        .rf_wdata0(rf_wdata0),
        .rf_wen1(rf_wen1),
        .rf_wreg1(rf_wreg1),
        .rf_wdata1(rf_wdata1),
        .rf_rreg0(rf_rreg0),
        .rf_rdata0(rf_rdata0),
        .rf_rreg1(rf_rreg1),
        .rf_rdata1(rf_rdata1)
    );

    servile_arbiter arbiter(
        .i_wb_cpu_dbus_adr(dbus_adr),
        .i_wb_cpu_dbus_dat(dbus_dat),
        .i_wb_cpu_dbus_sel(dbus_sel),
        .i_wb_cpu_dbus_we(dbus_we),
        .i_wb_cpu_dbus_stb(dbus_cyc),
        .o_wb_cpu_dbus_rdt(dbus_rdt),
        .o_wb_cpu_dbus_ack(dbus_ack),

        .i_wb_cpu_ibus_adr(ibus_adr),
        .i_wb_cpu_ibus_stb(ibus_cyc),
        .o_wb_cpu_ibus_rdt(ibus_rdt),
        .o_wb_cpu_ibus_ack(ibus_ack),

        .o_wb_mem_adr(wb_adr),
        .o_wb_mem_dat(wb_dat),
        .o_wb_mem_sel(wb_sel),
        .o_wb_mem_we(wb_we),
        .o_wb_mem_stb(wb_stb),
        .i_wb_mem_rdt(wb_rdt),
        .i_wb_mem_ack(wb_ack | wb_rty | wb_err)
    );

    generate
        if (ENABLE_MUL16) begin: gen_mul16
            mul16 mul16(
                .clk(clk),
                .rst(rst),
                .ext_valid(mdu_valid),
                .ext_funct3(ext_funct3),
                .ext_rs1(ext_rs1),
                .ext_rs2(ext_rs2),
                .ext_ready(ext_ready),
                .ext_rd(ext_rd)
            );
        end else begin: gen_no_mul16
            assign ext_ready = 1'b0;
            assign ext_rd = 32'h00000000;
            wire _unused = &{ext_funct3, ext_rs1, ext_rs2, mdu_valid};
        end
    endgenerate

endmodule
