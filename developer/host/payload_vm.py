"""Isolated test VM for a linked NOVA 1.3 image. No camera ROM or boot code."""
import hashlib
import json
import struct

from unicorn import Uc, UC_HOOK_CODE, UC_ARCH_ARM, UC_MODE_THUMB, UC_PROT_EXEC, UC_PROT_READ, UC_PROT_WRITE
from unicorn import arm_const as arm

BASE = 0x800000
HEADER, STACK, RETURN = 0x30000000, 0x30020000, 0x30021000
RW = UC_PROT_READ | UC_PROT_WRITE
RX = UC_PROT_READ | UC_PROT_EXEC


class ArmImage:
    def __init__(self, path, *, local=(), require_ram=False):
        report = json.loads((path / "report.json").read_text())
        data = (path / "payload.arm").read_bytes()
        if (report["firmware"] != "1.3" or (require_ram and not report["ram_diagnostics"])
                or hashlib.sha256(data).hexdigest() != report["sha256"]):
            raise ValueError("Unexpected 1.3 profile or image hash")
        self.ram = report["ram_diagnostics"]
        s = self.symbols = {}
        for line in (path / "payload.sym").read_text().splitlines():
            fields = line.split()
            if len(fields) == 3 and (fields[1].isupper() or fields[2] in local):
                if fields[2] in local and fields[2] in s:
                    raise ValueError("Ambiguous symbol " + fields[2])
                s[fields[2]] = int(fields[0], 16)
        m = self.vm = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        m.ctl_set_cpu_model(arm.UC_CPU_ARM_CORTEX_A7)
        page = s["__data_start"] & ~4095
        m.mem_map(s["__far_start"] & ~4095, BASE - (s["__far_start"] & ~4095), RW)
        m.mem_map(BASE, page - BASE, RX)
        m.mem_map(page, 0x910000 - page, RW)
        m.mem_write(BASE, data)
        initial = data[s["__data_load"]-BASE:]
        if len(initial) != s["__data_end"] - s["__data_start"]:
            raise ValueError("Unexpected data layout")
        m.mem_write(s["__data_start"], initial)
        m.mem_map(STACK-65536, 65536, RW)
        m.mem_map(RETURN, 4096, RX)

    def word(self, address, value):
        self.vm.mem_write(address, struct.pack("<I", value))

    def call(self, name, *args, count=500000, timeout=2_000_000):
        m = self.vm
        for i, value in enumerate(args):
            m.reg_write(arm.UC_ARM_REG_R0 + i, value)
        m.reg_write(arm.UC_ARM_REG_SP, STACK)
        m.reg_write(arm.UC_ARM_REG_LR, RETURN | 1)
        try:
            m.emu_start(self.symbols[name] | 1, RETURN, timeout=timeout, count=count)
        except Exception as exc:
            raise RuntimeError(f"Unmodelled operation in {name}") from exc
        if m.reg_read(arm.UC_ARM_REG_PC) != RETURN or m.reg_read(arm.UC_ARM_REG_SP) != STACK:
            raise RuntimeError("Return or stack check failed in " + name)
        return m.reg_read(arm.UC_ARM_REG_R0)


class StubImage(ArmImage):
    """Provide explicit stand-ins for firmware calls and peripheral pages."""

    def __init__(self, path, **options):
        super().__init__(path, **options)
        self.pages = {}

    def page(self, addr, protection=RW):
        base = addr & ~4095
        if base not in self.pages:
            self.vm.mem_map(base, 4096, protection)
            self.pages[base] = protection
        elif self.pages[base] != protection:
            raise ValueError("Conflicting mock page permissions")

    def read(self, addr):
        return struct.unpack("<I", self.vm.mem_read(addr, 4))[0]

    def stub(self, fn, handler):
        if isinstance(fn, str):
            addr = self.symbols[fn]
        else:
            addr = fn
            self.page(addr, RX)

        def invoke(vm, pc, size, _):
            result = handler(*(vm.reg_read(arm.UC_ARM_REG_R0 + i) for i in range(3)))
            vm.reg_write(arm.UC_ARM_REG_R0, result or 0)
            vm.reg_write(arm.UC_ARM_REG_PC, vm.reg_read(arm.UC_ARM_REG_LR))

        self.vm.hook_add(UC_HOOK_CODE, invoke, begin=addr, end=addr)
