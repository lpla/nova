"""Run from developer/ with python3 test/video/test_encoder_restart.py.

Requires Unicorn 2, clang with an ARM target, ld.lld, llvm-nm and llvm-objcopy.
The two inputs are the checkout's usbcam.c and a synthetic encoder. No ROM,
camera connection, SDK or firmware-specific data is needed.
"""
from pathlib import Path
import subprocess as sp
import tempfile
import re
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB
from unicorn import arm_const as arm

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / "src"
SCENARIOS = ("hold for 300 ms", "one start on deadline", "slow acknowledgement", "unexpected stop")


def check():
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        cwd = Path(tmp)
        sp.run(["clang", "--target=armv7a-none-eabi", "-mcpu=cortex-a7", "-mthumb",
                "-mfloat-abi=soft", "-ffreestanding", "-fno-builtin", "-nostdlib", "-ffunction-sections",
                "-fdata-sections", "-O2", "-fuse-ld=lld", "-Wl,--gc-sections,-Ttext=0x10000,-e,exercise",
                "-I", SRC, HERE / "encoder_restart.c", "-o", "model.elf"], cwd=cwd, check=True)
        nm = sp.check_output(["llvm-nm", "model.elf"], cwd=cwd, text=True)
        addr = int(re.search(r"^(\w+) T exercise$", nm, re.M)[1], 16)
        sp.run(["llvm-objcopy", "-O", "binary", "-j", ".text", "-j", ".rodata", "-j", ".data",
                "model.elf", "model.bin"], cwd=cwd, check=True)
        for i, scenario in enumerate(SCENARIOS):
            u = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
            u.ctl_set_cpu_model(arm.UC_CPU_ARM_CORTEX_A7)
            u.mem_map(0x10000, 0x100000)
            u.mem_write(0x10000, (cwd/"model.bin").read_bytes())
            u.reg_write(arm.UC_ARM_REG_SP, 0xe0000)
            u.reg_write(arm.UC_ARM_REG_LR, 0xf0001)
            u.reg_write(arm.UC_ARM_REG_R0, i)
            u.emu_start(addr | 1, 0xf0000, count=500000)
            assert u.reg_read(arm.UC_ARM_REG_PC) == 0xf0000
            assert u.reg_read(arm.UC_ARM_REG_SP) == 0xe0000
            if u.reg_read(arm.UC_ARM_REG_R0):
                failures.append(scenario)
    if failures:
        raise SystemExit("Failed checks: " + ", ".join(failures))
    print("All four encoder restart checks passed in ARM emulation.")


if __name__ == "__main__":
    check()
