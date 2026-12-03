import cocotb
import utils

from cocotb.triggers import ClockCycles


@cocotb.test()
async def test_store(dut):
    flash = []
    flash.append(utils.lui(utils.T0, 0x01000))
    flash.append(utils.sb(utils.T0, utils.ZERO, 0))  # adr=00, sel=0001
    flash.append(utils.sb(utils.T0, utils.ZERO, 5))  # adr=04, sel=0010
    flash.append(utils.sb(utils.T0, utils.ZERO, 10)) # adr=08, sel=0100
    flash.append(utils.sb(utils.T0, utils.ZERO, 15)) # adr=0C, sel=1000
    flash.append(utils.sh(utils.T0, utils.ZERO, 16)) # adr=10, sel=0011
    flash.append(utils.sh(utils.T0, utils.ZERO, 22)) # adr=14, sel=1100
    flash.append(utils.sw(utils.T0, utils.ZERO, 24)) # adr=18, sel=1111
    flash.append(utils.jal(utils.ZERO, 0))

    ram = []
    for i in range(7):
        ram.append(0xFFFFFFFF)

    cocotb.start_soon(utils.wishbone_bus(dut, flash, ram))

    await utils.init(dut)

    await ClockCycles(dut.clk, 2000)

    assert ram[0] == 0xFFFFFF00
    assert ram[1] == 0xFFFF00FF
    assert ram[2] == 0xFF00FFFF
    assert ram[3] == 0x00FFFFFF
    assert ram[4] == 0xFFFF0000
    assert ram[5] == 0x0000FFFF
    assert ram[6] == 0x00000000


@cocotb.test()
async def test_registers(dut):
    flash = []
    flash.append(utils.lui(utils.X1, 0xAAAAB))
    flash.append(utils.addi(utils.X1, utils.X1, 0xAAA))
    flash.append(utils.lui(utils.X2, 0x55555))
    flash.append(utils.addi(utils.X2, utils.X2, 0x555))
    flash.append(utils.lui(utils.X5, 0xF0000))
    flash.append(utils.lui(utils.X6, 0x0F000))
    flash.append(utils.lui(utils.X7, 0x00F00))
    flash.append(utils.lui(utils.X8, 0x000F0))
    flash.append(utils.lui(utils.X9, 0x0000F))
    flash.append(utils.lui(utils.X10, 0x000001))
    flash.append(utils.addi(utils.X10, utils.X10, 0xF00))
    flash.append(utils.addi(utils.X11, utils.ZERO, 0x0F0))
    flash.append(utils.addi(utils.X12, utils.ZERO, 0x00F))
    flash.append(utils.sw(utils.GP, utils.X1, -1024))
    flash.append(utils.sw(utils.GP, utils.X2, -1020))
    flash.append(utils.sw(utils.GP, utils.X5, -1016))
    flash.append(utils.sw(utils.GP, utils.X6, -1012))
    flash.append(utils.sw(utils.GP, utils.X7, -1008))
    flash.append(utils.sw(utils.GP, utils.X8, -1004))
    flash.append(utils.sw(utils.GP, utils.X9, -1000))
    flash.append(utils.sw(utils.GP, utils.X10, -996))
    flash.append(utils.sw(utils.GP, utils.X11, -992))
    flash.append(utils.sw(utils.GP, utils.X12, -988))

    ram = []
    for i in range(10):
        ram.append(0)

        cocotb.start_soon(utils.wishbone_bus(dut, flash, ram))

    await utils.init(dut)

    await ClockCycles(dut.clk, 10000)

    assert ram[0] == 0xAAAAAAAA
    assert ram[1] == 0x55555555
    assert ram[2] == 0xF0000000
    assert ram[3] == 0x0F000000
    assert ram[4] == 0x00F00000
    assert ram[5] == 0x000F0000
    assert ram[6] == 0x0000F000
    assert ram[7] == 0x00000F00
    assert ram[8] == 0x000000F0
    assert ram[9] == 0x0000000F


@cocotb.test()
async def test_shift_left(dut):
    flash = []
    flash.append(utils.lui(utils.X1, 0x01000))
    flash.append(utils.addi(utils.X5, utils.ZERO, 1))
    for i in range(32):
        flash.append(utils.slli(utils.X6, utils.X5, i))
        flash.append(utils.sw(utils.X1, utils.X6, 0))
        flash.append(utils.addi(utils.X1, utils.X1, 4))
    
    flash.append(utils.addi(utils.X2, utils.ZERO, 1))
    flash.append(utils.sw(utils.X1, utils.X2, 0))
    flash.append(utils.jal(utils.ZERO, 0))

    ram = []
    for i in range(33):
        ram.append(0)

    cocotb.start_soon(utils.wishbone_bus(dut, flash, ram))

    await utils.init(dut)

    await ClockCycles(dut.clk, 20000)

    assert ram[32] == 1, "Test completed within 20000 cycles"

    for i in range(32):
        expected_value = 1 << i
        assert ram[i] == expected_value, f"1 << {j} = {expected_value}"


@cocotb.test()
async def test_shift_right(dut):
    flash = []
    flash.append(utils.lui(utils.X1, 0x01000))

    flash.append(utils.lui(utils.X5, 0xAAAAB))
    flash.append(utils.addi(utils.X5, utils.X5, 0xAAA))
    flash.append(utils.lui(utils.X6, 0x55555))
    flash.append(utils.addi(utils.X6, utils.X6, 0x555))
    for i in range(32):
        flash.append(utils.srli(utils.X7, utils.X5, i))
        flash.append(utils.srli(utils.X8, utils.X6, i))
        flash.append(utils.srai(utils.X9, utils.X5, i))
        flash.append(utils.srai(utils.X10, utils.X6, i))
        flash.append(utils.sw(utils.X1, utils.X7, 0))
        flash.append(utils.sw(utils.X1, utils.X8, 4))
        flash.append(utils.sw(utils.X1, utils.X9, 8))
        flash.append(utils.sw(utils.X1, utils.X10, 12))
        flash.append(utils.addi(utils.X1, utils.X1, 16))

    flash.append(utils.addi(utils.X5, utils.ZERO, 1))
    flash.append(utils.sw(utils.X1, utils.X5, 0))
    flash.append(utils.jal(utils.ZERO, 0))

    ram = []
    for i in range(129):
        ram.append(0)

    cocotb.start_soon(utils.wishbone_bus(dut, flash, ram))

    await utils.init(dut)

    await ClockCycles(dut.clk, 80000)

    assert ram[128] == 1, "Test completed within 80000 cycles"

    for i in range(32):
        expected_value_a = 0xAAAAAAAA >> i
        expected_value_a_signed = (expected_value_a | (0xFFFFFFFF << (32 - i))) & 0xFFFFFFFF
        expected_value_b = 0x55555555 >> i
        expected_value_b_signed = expected_value_b

        value_a = ram[i * 4]
        value_b = ram[i * 4 + 1]
        value_a_signed = ram[i * 4 + 2]
        value_b_signed = ram[i * 4 + 3]

        assert value_a == expected_value_a, f"0xAAAAAAAA >> {i} == 0x{expected_value_a:08X} (got 0x{value_a:08X})"
        assert value_b == expected_value_b, f"0x55555555 >> {i} == 0x{expected_value_b:08X} (got 0x{value_b:08X})"
        assert value_a_signed == expected_value_a_signed, f"(signed)0xAAAAAAAA >> {i} == 0x{expected_value_a_signed:08X} (got 0x{value_a_signed:08X})"
        assert value_b_signed == expected_value_b_signed, f"(signed)0x55555555 >> {i} == 0x{expected_value_b_signed:08X} (got 0x{value_b_signed:08X})"

def to_signed(val: int) -> int:
    if val & 0x80000000:
        return 0 - (val ^ 0xFFFFFFFF) - 1
    else:
        return val


@cocotb.test()
async def test_mul16(dut):
    flash = []
    flash.append(utils.lui(utils.X1, 0x01000))

    # 0u x 0u
    flash.append(utils.mul16u(utils.X7, utils.ZERO, utils.ZERO))
    flash.append(utils.sw(utils.X1, utils.X7, 0))

    # 1u x 1u
    flash.append(utils.addi(utils.X5, utils.ZERO, 1))
    flash.append(utils.mul16u(utils.X7, utils.X5, utils.X5))
    flash.append(utils.sw(utils.X1, utils.X7, 4))

    # 2u x 42u
    flash.append(utils.addi(utils.X5, utils.ZERO, 2))
    flash.append(utils.addi(utils.X6, utils.ZERO, 42))
    flash.append(utils.mul16u(utils.X7, utils.X5, utils.X6))
    flash.append(utils.sw(utils.X1, utils.X7, 8))

    # 32767u x 65535y
    flash.append(utils.lui(utils.X5, 0x8))
    flash.append(utils.addi(utils.X5, utils.X5, -1))
    flash.append(utils.lui(utils.X6, 0x10))
    flash.append(utils.addi(utils.X6, utils.X6, -1))
    flash.append(utils.mul16u(utils.X7, utils.X5, utils.X6))
    flash.append(utils.sw(utils.X1, utils.X7, 12))
    
    # 65535u x 65535u
    flash.append(utils.mul16u(utils.X7, utils.X6, utils.X6))
    flash.append(utils.sw(utils.X1, utils.X7, 16))

    # 0 x 0u
    flash.append(utils.mul16su(utils.X7, utils.ZERO, utils.ZERO))
    flash.append(utils.sw(utils.X1, utils.X7, 20))

    # 1 x 1u
    flash.append(utils.addi(utils.X5, utils.ZERO, 1))
    flash.append(utils.mul16su(utils.X7, utils.X5, utils.X5))
    flash.append(utils.sw(utils.X1, utils.X7, 24))

    # 2 x 42u
    flash.append(utils.addi(utils.X5, utils.ZERO, 2))
    flash.append(utils.addi(utils.X6, utils.ZERO, 42))
    flash.append(utils.mul16su(utils.X7, utils.X5, utils.X6))
    flash.append(utils.sw(utils.X1, utils.X7, 28))

    # 32767 x 65535u
    flash.append(utils.lui(utils.X5, 0x8))
    flash.append(utils.addi(utils.X5, utils.X5, -1))
    flash.append(utils.lui(utils.X6, 0x10))
    flash.append(utils.addi(utils.X6, utils.X6, -1))
    flash.append(utils.mul16su(utils.X7, utils.X5, utils.X6))
    flash.append(utils.sw(utils.X1, utils.X7, 32))
   
    # -1 x 65535u
    flash.append(utils.mul16su(utils.X7, utils.X6, utils.X6))
    flash.append(utils.sw(utils.X1, utils.X7, 36))

    # -32768 * 65535u
    flash.append(utils.lui(utils.X5, 0xFFFF8))
    flash.append(utils.mul16su(utils.X7, utils.X5, utils.X6))
    flash.append(utils.sw(utils.X1, utils.X7, 40))

    flash.append(utils.jal(utils.ZERO, 0))

    ram = []
    for i in range(11):
        ram.append(0)

    cocotb.start_soon(utils.wishbone_bus(dut, flash, ram))

    await utils.init(dut)

    await ClockCycles(dut.clk, 10000)

    assert ram[0] == 0 * 0
    assert ram[1] == 1 * 1
    assert ram[2] == 2 * 42
    assert ram[3] == 32767 * 65535
    assert ram[4] == 65535 * 65535
    assert to_signed(ram[5]) == 0 * 0
    assert to_signed(ram[6]) == 1 * 1
    assert to_signed(ram[7]) == 2 * 42
    assert to_signed(ram[8]) == 32767 * 65535
    assert to_signed(ram[9]) == -1 * 65535
    assert to_signed(ram[10]) == -32768 * 65535
