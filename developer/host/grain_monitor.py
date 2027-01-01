"""Read the last completed grain measurements from an idle GX80 diagnostic build."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import time

import ram_monitor as ram
from ram_monitor import MonitorError

CAP_GRAIN = 128
CAP_GRAIN_AREA = 256
KEEP = 16
LOST, BUSY = 1 << 10, 1 << 11
PATHS = ("", "lumix", "rough_queue", "rough_hold", "native")
LEVELS = ("", "low", "standard", "high")


def decode(raw):
    """The first RAM sequence and both trailing markers must agree."""
    sample = ram.decode(raw)
    caps, = struct.unpack_from("<I", raw, 0x7C)
    if not caps & CAP_GRAIN:
        raise MonitorError("No grain history on this build")
    latest, index, info, span, work, extra, end = struct.unpack_from("<7I", raw, 0x1E4)
    if sample is None or sample["seq"] != end:
        return None
    if (struct.unpack_from("<I", raw, 12)[0] or sample["camera"]
            or sample["phase"] not in (0, 11, 12) or sample["flags"] & ram.RECORDING):
        raise MonitorError("Close the USB test and stop recording before reading grain timing")
    if info & BUSY:
        raise MonitorError("Unfinished pass. Wait for processing to finish")
    row = None
    if latest:
        path, level, bands = info & 7, (info >> 8) & 3, info >> 16
        area = ((info >> 3) & 31) | (((info >> 12) & 15) << 5)
        if area and not caps & CAP_GRAIN_AREA:
            raise MonitorError("Unexpected area on a legacy grain build")
        if not (max(1, latest - KEEP + 1) <= index <= latest and 0 < path < len(PATHS)
                and level and 0 < bands <= 16384 and extra <= work <= span
                and (path == 1 or not extra)):
            raise MonitorError("Inconsistent grain measurement")
        row = dict(id=index, result=PATHS[path], level=LEVELS[level] if path != 4 else None,
                   bands=bands, mp=(area - 1) / 10 if area else None,
                   span_ms=span, work_ms=work, extra_ms=extra)
    elif index or (info & ~LOST) or span or work or extra:
        raise MonitorError("Unexpected data in empty history")
    return sample["epoch"], sample["seq"], latest, bool(info & LOST), row


def collect(read, clock=time.monotonic, sleep=time.sleep):
    """Require one stable, gap-free window and proof that the producer is live."""
    start = clock()
    session = previous = None
    rows = {}
    while clock() - start < 10:
        sample = decode(read())
        if sample:
            epoch, seq, latest, lost, row = sample
            if session is None:
                session = epoch, latest, lost
            backwards = previous is not None and ((seq - previous) & ram.MASK) >= (1 << 31)
            if session != (epoch, latest, lost) or backwards:
                raise MonitorError("History changed during the read. Try again when idle")
            if row and rows.setdefault(row["id"], row) != row:
                raise MonitorError("Two different measurements for the same pass")
            if previous is not None and seq != previous and len(rows) == min(latest, KEEP):
                # Preserve the JSON key for existing logs. Each entry is one pass.
                return dict(incomplete=lost, overwritten=max(0, latest - KEEP),
                            shots=[rows[i] for i in sorted(rows)])
            previous = seq
        sleep(0.08)
    raise MonitorError("Could not verify the entire retained history in 10 s")


def header_address(build):
    """Use only the header symbol of the matching local build. Never scan device memory."""
    report = json.loads((build / "report.json").read_text())
    digest = hashlib.sha256((build / "payload.arm").read_bytes()).hexdigest()
    lines = (build / "payload.sym").read_text().splitlines()
    symbols = [line.split() for line in lines if len(line.split()) == 3]
    headers = [int(address, 16) for address, _, name in symbols if name == "hdr_mem"]
    if (report.get("firmware") != "1.3" or report.get("ram_diagnostics") is not True
            or report.get("sha256") != digest or not any(name == "grain_diag_open" for _, _, name in symbols)
            or len(headers) != 1 or headers[0] % 512 or not 0x800000 <= headers[0] < 0x90A800):
        raise MonitorError("Expected the matching 1.3 grain diagnostic build")
    return headers[0]


def read_usb(build):
    address = header_address(build)
    cam = ram.camera_module()

    class HeaderReader(cam.E2Transport):
        def recover(self, why):
            raise why  # never reset the port or retry a failed transfer

    usb = cam.LibUsb()
    try:
        usb.open()
        transport = HeaderReader(usb, timeout_ms=1000)
        return collect(lambda: transport.read(address, 512))
    finally:
        usb.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--usb", type=Path, required=True, metavar="BUILD",
                        help="read counters only, using the exact diagnostic output directory")
    args = parser.parse_args()
    try:
        print(json.dumps(read_usb(args.usb), indent=2))
    except (MonitorError, OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"Grain monitor: {error}\n")
