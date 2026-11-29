import cocotb
import math
import random

from cocotb.clock import Clock
from cocotb.triggers import ClockCycles


async def run_mul16(dut, a: int, b: int, funct3: int, hang_cycles: int = 0) -> int:
    dut.ext_funct3.value = funct3
    dut.ext_valid.value = 1
    dut.ext_rs1.value = a
    dut.ext_rs2.value = b

    for i in range(48):
        await ClockCycles(dut.clk, 1)

        if dut.ext_ready.value == 1:
            break

    assert dut.ext_ready.value == 1, "ext_ready is asserted within 48 cycles"

    for i in range(hang_cycles):
        await ClockCycles(dut.clk, 1)
        assert dut.ext_ready.value == 1, f"ext_ready remain asserted after {i} stall cycles"

    rd = int(dut.ext_rd.value)

    dut.ext_valid.value = 0

    await ClockCycles(dut.clk, 1)

    return rd


async def verify_mul16u(dut, a: int, b: int, hang_cycles: int = 0):
    res = await run_mul16(dut, a, b, 0, hang_cycles)
    expected_res = a * b

    assert res == expected_res, f"{a}u x {b}u = {expected_res} (0x{expected_res:04X}), got {res} (0x{res:04X})"


async def verify_mul16su(dut, a: int, b: int, hang_cycles: int = 0):
    res = await run_mul16(dut, a, b, 1, hang_cycles)
    expected_res = a * b

    if res & 0x80000000:
        signed_res = 0 - (res ^ 0xFFFFFFFF) - 1
    else:
        signed_res = res

    assert signed_res == expected_res, f"{a} x {b}u = {expected_res}, got {signed_res} (0x{res:04X})"


async def run_mul16u_tests(dut, hang_cycles: int):
    clock = Clock(dut.clk, 15.384, unit="ns")
    cocotb.start_soon(clock.start())

    dut.rst.value = 1

    await ClockCycles(dut.clk, 10)
    dut.rst.value = 0
    dut.ext_funct3.value = 0
    dut.ext_valid.value = 0
    await ClockCycles(dut.clk, 10)

    await verify_mul16u(dut, 0, 0)
    for i in range(16):
        await verify_mul16u(dut, 0, 1 << i, hang_cycles)

    await verify_mul16u(dut, 1, 1)
    for i in range(16):
        for j in range(32):
            await verify_mul16u(dut, 1 << i, j, hang_cycles)

    await verify_mul16u(dut, 32767, 65535)
    await verify_mul16u(dut, 65535, 65535)

    for i in range(32):
        for j in range(32):
            a = random.randrange(65535)
            b = random.randrange(65535)
            await verify_mul16u(dut, a, b, hang_cycles)


async def run_mul16su_tests(dut, hang_cycles: int):
    clock = Clock(dut.clk, 15.384, unit="ns")
    cocotb.start_soon(clock.start())

    dut.rst.value = 1

    await ClockCycles(dut.clk, 10)
    dut.rst.value = 0
    dut.ext_funct3.value = 0
    dut.ext_valid.value = 0
    await ClockCycles(dut.clk, 10)

    await verify_mul16su(dut, 0, 0)
    for i in range(15):
        await verify_mul16su(dut, 0, 1 << i, hang_cycles)

    await verify_mul16su(dut, 1, 1)
    for i in range(15):
        for j in range(32):
            await verify_mul16su(dut, 1 << i, j, hang_cycles)

    await verify_mul16su(dut, -1, 1)
    for i in range(15):
        for j in range(32):
            await verify_mul16su(dut, -1 << i, j, hang_cycles)

    await verify_mul16su(dut, 32767, 65535)
    await verify_mul16su(dut, -1, 65535)
    await verify_mul16su(dut, -32768, 65535)

    for i in range(32):
        for j in range(32):
            a = random.randrange(-32768, 32767)
            b = random.randrange(65535)
            await verify_mul16su(dut, a, b, hang_cycles)


@cocotb.test()
async def test_mul16u_hang0(dut):
    await run_mul16u_tests(dut, 0)


@cocotb.test()
async def test_mul16u_hang1(dut):
    await run_mul16u_tests(dut, 1)


@cocotb.test()
async def test_mul16u_hang2(dut):
    await run_mul16u_tests(dut, 2)


@cocotb.test()
async def test_mul16u_hang3(dut):
    await run_mul16u_tests(dut, 3)


@cocotb.test()
async def test_mul16su_hang0(dut):
    await run_mul16su_tests(dut, 0)


@cocotb.test()
async def test_mul16su_hang1(dut):
    await run_mul16su_tests(dut, 1)


@cocotb.test()
async def test_mul16su_hang2(dut):
    await run_mul16su_tests(dut, 2)


@cocotb.test()
async def test_mul16su_hang3(dut):
    await run_mul16su_tests(dut, 3)


