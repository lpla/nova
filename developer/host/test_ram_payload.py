"""Run the linked 1.3 monitor functions on a virtual Cortex-A7.

No camera ROM, devices, boot code, image processor or firmware calls. Only
NOVA's own image and synthetic data are mapped. Fail on any unmodelled I/O.
"""
from pathlib import Path
import struct
import sys

from unicorn import UC_HOOK_CODE, arm_const as arm

from payload_vm import ArmImage, HEADER, RW
from ram_monitor import decode, validate


class Payload(ArmImage):
    def __init__(self, path):
        super().__init__(path, local=("first_gx3", "first_cube"), require_ram=True)
        s, m = self.symbols, self.vm
        m.mem_map(HEADER, 4096, RW)
        self.now = 1000
        self.largest = 150000
        self.colour_calls = 0
        self.word(HEADER, int.from_bytes(b"GXCM", "little"))
        self.word(HEADER+4, 1)
        self.word(HEADER+8, 512)
        self.word(HEADER+0x7C, 64)
        # Match the empty-card catalog without calling the card scanner.
        for field in ("n_luts", "first_gx3", "first_cube"):
            self.word(s[field], 2)
        self.word(s["ui_lut_strength"], 100)
        self.word(s["cfg"] + 4, 100)  # look_strength, see feat.h
        for name, result in (("ucam_ram_header", HEADER), ("p_plain_shooting", 1), ("p_arena_free", 1),
                             ("p_battery_bars", 3), ("p_recording", 0), ("p_ticks", 0),
                             ("p_pool3", 0), ("feat_apply_look", 0)):
            m.hook_add(UC_HOOK_CODE, self.stub, (name, result), begin=s[name], end=s[name])

    def stub(self, m, address, size, entry):
        name, result = entry
        if name == "p_pool3":
            m.mem_write(m.reg_read(arm.UC_ARM_REG_R0), struct.pack("<III", 0, 180000, self.largest))
        if name == "p_ticks":
            result = self.now
        if name == "feat_apply_look":
            self.colour_calls += 1
        m.reg_write(arm.UC_ARM_REG_R0, result)
        m.reg_write(arm.UC_ARM_REG_PC, m.reg_read(arm.UC_ARM_REG_LR))

    def poll(self, stream):
        self.now += 250
        self.word(HEADER+0x114, self.now)
        self.word(HEADER+12, int(stream))
        self.word(HEADER+16, 1)
        self.word(HEADER+0xF8, self.now if stream else 0)
        self.word(HEADER+40, self.now//50 if stream else 0)
        self.call("ram_poll", self.now)
        return decode(bytes(self.vm.mem_read(HEADER, 512)))


def check(path):
    p = Payload(path)
    p.call("ram_reset")
    p.call("pages_init")
    p.call("menu_open_classic")
    p.call("ram_open")
    first = p.poll(False)
    if first["largest"] != p.largest:
        raise RuntimeError("Pool reading lost")
    for _ in range(5):
        p.call("menu_tick", p.now)
        p.poll(False)
    if p.call("menu_animating"):
        raise RuntimeError("Idle monitor kept requesting frames")
    p.largest -= 1
    p.poll(False)
    if not p.call("menu_animating"):
        raise RuntimeError("A changed block size failed to request a frame")
    p.call("menu_tick", p.now)
    p.call("menu_key", 4096, 4096)
    rows = [p.poll(False)]
    for _ in range(65):
        p.largest = 140000 if rows[-1]["phase"] == 4 else 150000
        rows.append(p.poll(rows[-1]["phase"] < 6))
    validate(rows)
    if rows[-1]["min_largest"] != 140000 or p.colour_calls < 6:
        raise RuntimeError("Missed synthetic pressure or colour transition")
    print("Linked 1.3 RAM monitor: eight phases and restoration OK (synthetic pool, USB and colour output)")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
