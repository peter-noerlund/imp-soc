import cocotb
import math
import random

from cocotb.clock import Clock
from cocotb.triggers import ClockCycles
from utils import memory_device, wishbone_read8, wishbone_read16, wishbone_read32, wishbone_write8, wishbone_write16, wishbone_write32


async def test_single_read(dut, address: int, expected_value: int):
    # 32-bit read
    value = await wishbone_read32(dut, address)
    assert value == expected_value

    # 16-bit read
    value = await wishbone_read16(dut, address)
    assert value == expected_value & 0xFFFF

    value = await wishbone_read16(dut, address + 2)
    assert value == (expected_value >> 16) & 0xFFFF

    # 8-bit read
    value = await wishbone_read8(dut, address)
    assert value == expected_value & 0xFF

    value = await wishbone_read8(dut, address + 1)
    assert value == (expected_value >> 8) & 0xFF

    value = await wishbone_read8(dut, address + 2)
    assert value == (expected_value >> 16) & 0xFF

    value = await wishbone_read8(dut, address + 3)
    assert value == (expected_value >> 24) & 0xFF


async def test_read(dut, memory: bytearray, base_address: int):
    memory_size = len(memory)
    address_bits = int(math.log2(memory_size)) - 2

    await test_single_read(dut, base_address, int.from_bytes(memory[0:4], byteorder="little"))

    # Verify each address bit    
    for i in range(address_bits):
        address = 4 << i
        expected_value = int.from_bytes(memory[address : address + 4], byteorder="little")
        await test_single_read(dut, base_address + address, expected_value)

    await test_single_read(dut, base_address + memory_size - 4, int.from_bytes(memory[memory_size - 4 : memory_size], byteorder="little"))

    # Verify each data bit
    for i in range(32):
        while True:
            j = random.randrange(0, memory_size // 4)

            address = j * 4
            expected_value = int.from_bytes(memory[address : address + 4], byteorder="little")

            if expected_value & (1 << i) == 0:
                continue

            await test_single_read(dut, base_address + address, expected_value)
            break


async def test_write(dut, memory: bytearray, base_address: int):
    memory_size = len(memory)

    history = {}
    for i in range(32):
        while True:
            address = base_address + random.randrange(0, memory_size // 4) * 4
            key = address & ~3
            if key not in history:
                break

        value = 1 << i
        await wishbone_write32(dut, address, value)
        history[key] = (address, value, 32)

    for i in range(2):
        mask = 0x3 if i == 0 else 0xC
        for j in range(16):
            while True:
                address = base_address + random.randrange(0, memory_size // 4) * 4 + i * 2
                key = address & ~3
                if key not in history:
                    break
            
            value = 1 << j
            await wishbone_write16(dut, address, value)
            history[key] = (address, value, 16)

    for i in range(4):
        for j in range(256):
            while True:
                address = base_address + random.randrange(0, memory_size // 4) * 4 + i
                key = address & ~3
                if key not in history:
                    break
            
            value = j
            await wishbone_write8(dut, address, value)
            history[key] = (address, value, 8)

    for key, info in history.items():
        address = info[0]
        expected_value = info[1]
        size = info[2]
        if size == 8:
            value = await wishbone_read8(dut, address)
        elif size == 16:
            value = await wishbone_read16(dut, address)
        elif size == 32:
            value = await wishbone_read32(dut, address)
        else:
            raise Exception(f"Unexpected size: {size}")
        assert value == expected_value, f"address=0x{address:x}, value=0x{value:x}, expected_value=0x{expected_value:x}, size={size}"


async def run_random_test(dut, cfg: int, delay: int):
    clock = Clock(dut.clk, 15.384, unit="ns")
    cocotb.start_soon(clock.start())

    flash = bytearray(16 * 1024 * 1024)
    for i in range(16 * 1024 * 1024):
        flash[i] = random.randrange(256)
    cocotb.start_soon(memory_device(dut, dut.spi_flash_ss_n, flash, flash=True))

    psram = bytearray(8 * 1024 * 1024)
    for i in range(8 * 1024 * 1024):
        psram[i] = random.randrange(256)
    cocotb.start_soon(memory_device(dut, dut.spi_psram_ss_n, psram))

    dut.delay.value = delay
    dut.rst.value = 1
    dut.wb_cyc.value = 0
    dut.wb_stb.value = 0
    dut.spi_sio_in.value = cfg;

    await ClockCycles(dut.clk, 10)
    dut.rst.value = 0
    await ClockCycles(dut.clk, 10)

    dut.spi_sio_in.value = 0

    await wishbone_read32(dut, 0x17FFFFC)

    await test_read(dut, flash, 0)
    await test_read(dut, psram, 0x1000000)

    await test_write(dut, psram, 0x1000000)

    
CTI_CLASSIC = 0
CTI_INCREMENT = 2
CTI_END_OF_BURST = 7

BTE_LINEAR = 0


async def wishbone_burst(dut, address: int, count: int, delay: int) -> list:
    """ Tests that burst fetch works correct """
    data = []

    dut.wb_cyc.value = 0
    dut.wb_stb.value = 0

    # Make sure at two have at least two cycles between transactions
    await ClockCycles(dut.clk, 1);

    dut.wb_cyc.value = 1
    dut.wb_stb.value = 1
    dut.wb_adr.value = address
    dut.wb_we.value = 0
    dut.wb_sel.value = 0xF
    dut.wb_cti.value = CTI_INCREMENT
    dut.wb_bte.value = BTE_LINEAR

    cycle = 0

    # Command part
    for i in range(5):
        await ClockCycles(dut.clk, 1)
        cycle += 1
        assert dut.wb_ack.value == 0, f"wb_ack is not asserted at cycle {cycle} (during command)"
        assert dut.wb_rty.value == 0, f"wb_rty is not asserted at cycle {cycle} (during command)"
        assert dut.wb_err.value == 0, f"wb_err is not asserted at cycle {cycle} (during command)"

    # Address part
    for i in range(12):
        await ClockCycles(dut.clk, 1)
        cycle += 1
        assert dut.wb_ack.value == 0, f"wb_ack is not asserted at cycle {cycle} (during address)"
        assert dut.wb_rty.value == 0, f"wb_rty is not asserted at cycle {cycle} (during address)"
        assert dut.wb_err.value == 0, f"wb_err is not asserted at cycle {cycle} (during address)"

    # Wait part
    for i in range(8 + delay):
        await ClockCycles(dut.clk, 1)
        cycle += 1
        assert dut.wb_ack.value == 0, f"wb_ack is not asserted at cycle {cycle} (during delay)"
        assert dut.wb_rty.value == 0, f"wb_rty is not asserted at cycle {cycle} (during delay)"
        assert dut.wb_err.value == 0, f"wb_err is not asserted at cycle {cycle} (during delay)"

    for i in range(count):
        for j in range(15):
            await ClockCycles(dut.clk, 1)
            cycle += 1
            assert dut.wb_ack.value == 0, f"wb_ack is not asserted at cycle {cycle}"
            assert dut.wb_rty.value == 0, f"wb_rty is not asserted at cycle {cycle}"
            assert dut.wb_err.value == 0, f"wb_err is not asserted at cycle {cycle}"
    
        await ClockCycles(dut.clk, 1)
        cycle += 1

        assert dut.wb_ack.value == 1, f"wb_ack is asserted at cycle {cycle}"
        assert dut.wb_rty.value == 0, f"wb_rty is not asserted at cycle {cycle}"
        assert dut.wb_err.value == 0, f"wb_err is not asserted at cycle {cycle}"

        data.append(int(dut.wb_rdt.value))

        dut.wb_adr.value = int(dut.wb_adr.value) + 4
        if i + 2 == count:
            dut.wb_cti.value = CTI_END_OF_BURST

    dut.wb_cyc.value = 0
    dut.wb_stb.value = 0

    await ClockCycles(dut.clk, 1)
    cycle += 1
        
    assert dut.wb_ack.value == 0, f"wb_ack is asserted at cycle {cycle}"
    assert dut.wb_rty.value == 0, f"wb_rty is not asserted at cycle {cycle}"
    assert dut.wb_err.value == 0, f"wb_err is not asserted at cycle {cycle}"

    return data


async def wishbone_classic(dut, address: int, delay: int) -> int:
    """ Tests that classic fetch works with SERV CPU """
    dut.wb_cyc.value = 0
    dut.wb_stb.value = 0

    # Make sure at two have at least two cycles between transactions
    await ClockCycles(dut.clk, 1);

    dut.wb_cyc.value = 1
    dut.wb_stb.value = 1
    dut.wb_adr.value = address
    dut.wb_we.value = 0
    dut.wb_sel.value = 0xF
    dut.wb_cti.value = CTI_CLASSIC
    dut.wb_bte.value = 0

    cycle = 0
    for i in range(40 + delay):
        await ClockCycles(dut.clk, 1)
        cycle += 1
        assert dut.wb_ack.value == 0, f"wb_ack is not asserted at cycle {cycle}"
        assert dut.wb_rty.value == 0, f"wb_rty is not asserted at cycle {cycle}"
        assert dut.wb_err.value == 0, f"wb_err is not asserted at cycle {cycle}"

    await ClockCycles(dut.clk, 1)
    cycle += 1

    assert dut.wb_ack.value == 1, f"wb_ack is asserted at cycle {cycle}"
    assert dut.wb_rty.value == 0, f"wb_rty is not asserted at cycle {cycle}"
    assert dut.wb_err.value == 0, f"wb_err is not asserted at cycle {cycle}"

    data = int(dut.wb_rdt.value)

    for i in range(8):
        await ClockCycles(dut.clk, 1)
        
        assert dut.wb_ack.value == 1, f"wb_ack is still asserted {i} cycles after ack"
        assert dut.wb_rty.value == 0, f"wb_ack is still not asserted {i} cycles after ack"
        assert dut.wb_err.value == 0, f"wb_ack is still not asserted {i} cycles after ack"

    dut.wb_cyc.value = 0
    dut.wb_stb.value = 0

    await ClockCycles(dut.clk, 1)
        
    assert dut.wb_ack.value == 0, f"wb_ack is not asserted when wb_stb is deasserted"
    assert dut.wb_rty.value == 0, f"wb_ack is not asserted when wb_stb is deasserted"
    assert dut.wb_err.value == 0, f"wb_ack is not asserted when wb_stb is deasserted"

    return data
   


async def run_wishbone_timing_test(dut, cfg: int, delay: int):
    clock = Clock(dut.clk, 15.384, unit="ns")
    cocotb.start_soon(clock.start())

    flash = bytearray(16 * 1024 * 1024)
    for i in range(16 * 1024 * 1024):
        flash[i] = random.randrange(256)
    cocotb.start_soon(memory_device(dut, dut.spi_flash_ss_n, flash, flash=True))

    psram = bytearray(8 * 1024 * 1024)
    for i in range(8 * 1024 * 1024):
        psram[i] = random.randrange(256)
    cocotb.start_soon(memory_device(dut, dut.spi_psram_ss_n, psram))

    dut.delay.value = delay
    dut.rst.value = 1
    dut.wb_cyc.value = 0
    dut.wb_stb.value = 0
    dut.spi_sio_in.value = cfg;

    await ClockCycles(dut.clk, 10)
    dut.rst.value = 0
    await ClockCycles(dut.clk, 10)

    dut.spi_sio_in.value = 0

    data = await wishbone_classic(dut, 0x1000000, delay)
    val = int.from_bytes(psram[0:4], byteorder="little")
    assert data == val

    for i in range(2, 16):
        data = await wishbone_burst(dut, 0x1000000, i, delay)

        assert len(data) == i

        expected_data = []
        for j in range(len(data)):
            val = int.from_bytes(psram[j * 4 : j * 4 + 4], byteorder="little")
            assert data[j] == val


async def run_simple_test(dut, cfg: int, delay: int):
    clock = Clock(dut.clk, 15.384, unit="ns")
    cocotb.start_soon(clock.start())

    flash = bytearray(16 * 1024 * 1024)
    cocotb.start_soon(memory_device(dut, dut.spi_flash_ss_n, flash, flash=True))

    psram = bytearray(8 * 1024 * 1024)
    cocotb.start_soon(memory_device(dut, dut.spi_psram_ss_n, psram))

    dut.delay.value = delay
    dut.rst.value = 1
    dut.wb_cyc.value = 0
    dut.wb_stb.value = 0
    dut.spi_sio_in.value = cfg

    await ClockCycles(dut.clk, 10)
    dut.rst.value = 0
    dut.spi_sio_in.value = cfg ^ 0x4
    await ClockCycles(dut.clk, 10)


    await wishbone_write32(dut, 0x1000000, 0)
    await wishbone_write32(dut, 0x1000004, 0xDEADBEEF)

    await wishbone_write32(dut, 0x1000008, 0xFFFFFFFF)
    await wishbone_write16(dut, 0x1000008, 0x0000)
    
    await wishbone_write32(dut, 0x100000C, 0xFFFFFFFF)
    await wishbone_write16(dut, 0x100000E, 0x0000)
    
    await wishbone_write32(dut, 0x1000010, 0xFFFFFFFF)
    await wishbone_write8(dut,  0x1000010, 0x00)

    await wishbone_write32(dut, 0x1000014, 0xFFFFFFFF)
    await wishbone_write8(dut,  0x1000015, 0x00)

    await wishbone_write32(dut, 0x1000018, 0xFFFFFFFF)
    await wishbone_write8(dut,  0x100001A, 0x00)

    await wishbone_write32(dut, 0x100001C, 0xFFFFFFFF)
    await wishbone_write8(dut,  0x100001F, 0x00)

    await wishbone_write32(dut, 0x1000020, 0x80000001)

    await wishbone_write32(dut, 0x1000024, 0)
    await wishbone_write16(dut, 0x1000024, 0x8001)

    await wishbone_write32(dut, 0x1000028, 0)
    await wishbone_write16(dut, 0x100002A, 0x8001)

    await wishbone_write32(dut, 0x100002C, 0)
    await wishbone_write8(dut,  0x100002C, 0x81)

    await wishbone_write32(dut, 0x1000030, 0)
    await wishbone_write8(dut,  0x1000031, 0x81)

    await wishbone_write32(dut, 0x1000034, 0)
    await wishbone_write8(dut,  0x1000036, 0x81)

    await wishbone_write32(dut, 0x1000038, 0)
    await wishbone_write8(dut,  0x100003B, 0x81)

    val = await wishbone_read32(dut, 0x1000000)
    assert val == 0

    val = await wishbone_read32(dut, 0x1000004)
    assert val == 0xDEADBEEF

    val = await wishbone_read32(dut, 0x1000008)
    assert val == 0xFFFF0000

    val = await wishbone_read32(dut, 0x100000C)
    assert val == 0x0000FFFF

    val = await wishbone_read32(dut, 0x1000010)
    assert val == 0xFFFFFF00

    val = await wishbone_read32(dut, 0x1000014)
    assert val == 0xFFFF00FF

    val = await wishbone_read32(dut, 0x1000018)
    assert val == 0xFF00FFFF

    val = await wishbone_read32(dut, 0x100001C)
    assert val == 0x00FFFFFF

    val = await wishbone_read32(dut, 0x1000020)
    assert val == 0x80000001

    val = await wishbone_read32(dut, 0x1000024)
    assert val == 0x00008001

    val = await wishbone_read32(dut, 0x1000028)
    assert val == 0x80010000

    val = await wishbone_read32(dut, 0x100002C)
    assert val == 0x00000081

    val = await wishbone_read32(dut, 0x1000030)
    assert val == 0x00008100

    val = await wishbone_read32(dut, 0x1000034)
    assert val == 0x00810000

    val = await wishbone_read32(dut, 0x1000038)
    assert val == 0x81000000


CFG_DELAY0 = 0xB  # 1011 (skip wait state, sample low)
CFG_DELAY1 = 0x8  # 1000 (sample high)
CFG_DELAY2 = 0xD  # 1101 (sample low)


@cocotb.test()
async def test_simple(dut):
    await run_simple_test(dut, 0, 1)


@cocotb.test()
async def test_simple_delay0(dut):
    await run_simple_test(dut, CFG_DELAY0, 0)


@cocotb.test()
async def test_simple_delay1(dut):
    await run_simple_test(dut, CFG_DELAY1, 1)


@cocotb.test()
async def test_simple_delay2(dut):
    await run_simple_test(dut, CFG_DELAY2, 2)


@cocotb.test()
async def test_wishbone_timing(dut):
    await run_wishbone_timing_test(dut, 0, 1)


@cocotb.test()
async def test_wishbone_timing_delay0(dut):
    await run_wishbone_timing_test(dut, CFG_DELAY0, 0)


@cocotb.test()
async def test_wishbone_timing_delay1(dut):
    await run_wishbone_timing_test(dut, CFG_DELAY1, 1)


@cocotb.test()
async def test_wishbone_timing_delay2(dut):
    await run_wishbone_timing_test(dut, CFG_DELAY2, 2)


@cocotb.test()
async def test_random(dut):
    await run_random_test(dut, 0, 1)


@cocotb.test()
async def test_random_delay0(dut):
    await run_random_test(dut, CFG_DELAY0, 0)


@cocotb.test()
async def test_random_delay1(dut):
    await run_random_test(dut, CFG_DELAY1, 1)


@cocotb.test()
async def test_random_delay2(dut):
    await run_random_test(dut, CFG_DELAY2, 2)
