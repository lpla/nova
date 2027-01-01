#!/usr/bin/env python3
"""Read only GX80 RAM counters. USB requires an explicit option and an instrumented build."""
import argparse
import importlib.util
import json
from pathlib import Path
import struct
import sys
import time

# src/ramdiag.h. Never retain the rest of the camera header in a report.
FIELDS = """seq version epoch tick flags phase reason samples
free_bytes largest min_free min_largest query_errors requested leased granted
refused released lease_reason release_errors film lut camera produced
dropped too_big last_err stalls phase_min phase_samples battery end""".split()
PHASES = ("idle", "armed", "usb_base", "usb_film", "usb_film_lut", "usb_original",
          "stop", "base", "film", "film_lut", "original", "done", "cancelled")
WHY = ("none", "local input", "timeout", "camera mode", "webcam", "colour", "pool", "power")
LEASE = ("granted", "busy", "recording", "query", "reserve", "allocation")
VALID, MENU, COMPACT, RECORDING, PREVIEW, ORIGINAL, LIVE, PAGE = (1 << i for i in range(8))
MASK = (1 << 32) - 1
CAP_RAM = 64


class MonitorError(RuntimeError):
    pass


def decode(raw):
    """Require the GXCM envelope, advertised extension and a fresh, complete sample."""
    if len(raw) != 512 or struct.unpack_from("<4sII", raw) != (b"GXCM", 1, 512):
        raise MonitorError("Invalid webcam header")
    if not struct.unpack_from("<I", raw, 0x7C)[0] & CAP_RAM:
        raise MonitorError("This NOVA build has no RAM monitor")
    data = dict(zip(FIELDS, struct.unpack_from("<32I", raw, 0x164)))
    if not data["seq"] or data["seq"] != data.pop("end"):
        return None
    if (data["version"] != 1 or data["phase"] >= len(PHASES) or data["reason"] >= len(WHY)
            or data["lease_reason"] >= len(LEASE) or data["camera"] > 3 or data["flags"] > 255):
        raise MonitorError("Unsupported RAM sample")
    now = struct.unpack_from("<I", raw, 0x114)[0]
    # The webcam heartbeat runs just before the pool poll. It may trail
    # the measurement by a few ms if they straddle a scheduler tick.
    age = (now - data["tick"]) & MASK
    if 1500 < age < MASK - 250:
        return None
    for key in ("battery", "last_err"):
        if data[key] >= 1 << 31:
            data[key] -= 1 << 32
    if not data["flags"] & VALID:
        data["free_bytes"] = data["largest"] = None
    elif data["largest"] > data["free_bytes"]:
        raise MonitorError("Inconsistent pool measurement")
    return data


def summaries(rows):
    """Keep distinct visits separate. A cold or warm restart ends a run."""
    results = []
    for row in rows:
        key = (PHASES[row["phase"]], row["camera"], row["film"], row["lut"], row["flags"])
        if not results or results[-1]["key"] != key:
            results.append({"key": key, "samples": 0, "valid": 0, "min_free": None,
                            "min_largest": None, "start": row["tick"], "first_produced": row["produced"]})
        group = results[-1]
        group["samples"] += 1
        group["duration_ms"] = (row["tick"] - group["start"]) & MASK
        group["produced_delta"] = (row["produced"] - group["first_produced"]) & MASK
        group["leased"] = row["leased"]
        group["last_lease"] = LEASE[row["lease_reason"]] if row["requested"] else None
        if row["flags"] & VALID:
            group["valid"] += 1
            for key, field in (("min_free", "free_bytes"), ("min_largest", "largest")):
                if group[key] is None or group[key] > row[field]:
                    group[key] = row[field]
    for group in results:
        group["phase"], group["camera"], group["film"], group["lut"], group["flags"] = group.pop("key")
        del group["first_produced"]
    return results


def camera_module():
    path = Path(__file__).resolve().parents[2] / "webcam/engine/gx80cam.py"
    spec = importlib.util.spec_from_file_location("gx80cam", path)
    cam = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cam)
    return cam


class Camera:
    """One owner, one USB client. Use the existing webcam engine for start, watchdog and stop."""
    def __init__(self):
        cam = camera_module()
        args = cam.build_parser().parse_args(["--source", "usb", "--sink", "null", "--hud", "off",
                                              "--res", "1920x1080", "--no-fallback", "--stop-on-exit"])
        # Attach without starting or restarting anything. Do not iterate over frames.
        args.reader_thread = False
        self.source = cam.UsbSource(args)
        self.stop_confirmed = None

    def sample(self):
        ring = self.source.ring
        return decode(ring.tr.read(ring.addr, 512))

    def start(self):
        source = self.source
        current = self.sample()
        if current is None or current["phase"] != 1 or current["camera"] or current["reason"]:
            raise MonitorError("Arm no longer confirmed")
        h = source.ring.hdr()
        if not h.ok() or not h.caps & CAP_RAM or h.state != 0:
            raise MonitorError("Camera is not idle. Refusing to take over")
        source.args.start = "mjpeg"
        self.stop_confirmed = False
        try:
            source._start_chain(source.args, h)
        except BaseException:
            # The command can reach the camera before its reply reaches us.
            self.stop()
            raise

    def heartbeat(self):
        self.source._tick()

    def stop(self):
        self.stop_confirmed = False
        self.source._stop_wait()
        final = self.source.ring.hdr()
        if not final.ok() or final.state != 0:
            raise MonitorError("Webcam stop not confirmed")
        self.stop_confirmed = True

    def close(self):
        self.source.close()


def validate(rows):
    """A completed status cannot fill in a missed phase or a missing measurement."""
    groups = summaries(rows)
    for i in (2, 3, 4, 5, 7, 8, 9, 10):
        phase = PHASES[i]
        matching = [g for g in groups if g["phase"] == phase]
        if len(matching) != 1 or matching[0]["valid"] < 2:
            raise MonitorError("Incomplete coverage of " + phase)
        g = matching[0]
        if (g["camera"] != int(i < 6) or bool(g["film"]) != (i in (3, 4, 8, 9))
                or bool(g["lut"]) != (i in (4, 9)) or bool(g["flags"] & ORIGINAL) != (i in (5, 10))):
            raise MonitorError("Unexpected colour or webcam state in " + phase)
        if i < 6 and not g["produced_delta"]:
            raise MonitorError("No camera output in " + phase)
    first, last = rows[0], rows[-1]
    if (last["camera"] or last["film"] or last["lut"] or last["leased"] or last["release_errors"]
            or last["flags"] & (MENU | PREVIEW | ORIGINAL) or last["phase"] != 11
            or not last["flags"] & VALID or last["released"] - first["released"] != int(bool(first["leased"]))):
        raise MonitorError("Restoration or lease return not confirmed")


def collect(camera, rows, cycle, clock=time.monotonic, sleep=time.sleep):
    """Observe for 15 seconds or perform one locally armed on/off comparison."""
    start = fresh = clock()
    running = False
    state = "baseline"
    try:
        while clock() - start < (45 if cycle else 15):
            if running:
                camera.heartbeat()
            row = camera.sample()
            if clock() - fresh > 2:
                raise MonitorError("RAM counter stalled")
            if row is not None and (not rows or row["seq"] != rows[-1]["seq"]):
                if rows and (row["epoch"] != rows[-1]["epoch"] or
                             not 0 < ((row["tick"] - rows[-1]["tick"]) & MASK) < (1 << 31)):
                    raise MonitorError("Camera restarted or clock moved backwards")
                rows.append(row)
                fresh = clock()
                if cycle:
                    phase = row["phase"]
                    if phase == 12 or row["reason"]:
                        raise MonitorError("Cancelled: " + WHY[row["reason"]])
                    if not row["flags"] & VALID or row["release_errors"] or row["battery"] < 2:
                        raise MonitorError("Invalid measurement, release error or low battery")
                    if state == "baseline":
                        required = VALID | MENU | LIVE | PAGE
                        if (phase != 1 or row["flags"] & required != required or row["camera"]
                                or row["film"] or row["lut"] or row["flags"] & (RECORDING | PREVIEW)):
                            raise MonitorError("Arm the RAM monitor locally with SET first")
                        if len(rows) >= 4:
                            camera.start()
                            running = True
                            state = "stream"
                            fresh = clock()
                    elif state == "stream":
                        if phase == 6:
                            running = False
                            camera.stop()
                            state = "recovery"
                            fresh = clock()
                        elif phase not in range(1, 6):
                            raise MonitorError("Lost webcam phase")
                    elif phase == 11 and not row["flags"] & MENU and not row["leased"]:
                        if sum(r["phase"] == 11 and not r["leased"] for r in rows) >= 5:
                            validate(rows)
                            return
            sleep(0.1)
        if cycle or not rows:
            raise MonitorError("Incomplete session")
    finally:
        if running:
            camera.stop()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--observe", action="store_true", help="USB counters for 15 seconds, no start or stop")
    modes.add_argument("--cycle", action="store_true", help="One real webcam cycle after local SET")
    args = parser.parse_args(argv)
    if not (args.observe or args.cycle):
        parser.print_help()
        return 0
    rows, error, camera = [], None, None
    try:
        camera = Camera()
        try:
            collect(camera, rows, args.cycle)
        finally:
            camera.close()
    except (Exception, KeyboardInterrupt, SystemExit) as exc:
        error = str(exc) or type(exc).__name__
    print(json.dumps({"mode": "cycle" if args.cycle else "observe", "error": error,
                      "stop_confirmed": camera.stop_confirmed if camera is not None else None,
                      "phases": summaries(rows), "observations": rows}, indent=2))
    if error:
        print("Incomplete RAM test. Check the camera before repeating.", file=sys.stderr)
    return int(error is not None)


if __name__ == "__main__":
    sys.exit(main())
