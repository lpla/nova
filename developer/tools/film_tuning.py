"""Transfer film tuning between *copies* of ordinary NOVA.CFG files."""
import argparse
from pathlib import Path
import re

HEADER = b"# NOVA settings v2 / Recipes 2 / Library 1\n"
PRESET = b"film_tune="
PACK = b"NOVA Film Tuning 1\n"
BOUNDS = ((1, 268435456), (1, 268435456), (0, 100), (0, 4), (0, 1),
          (-12, 12), (-12, 12), (-50, 50))


def checksum(data):
    value = 37
    for ch in data:
        value = (value * 33 + ch) & 0x0fffffff
    return str(value).encode("ascii")


def records(lines):
    result = {}
    for line in lines:
        fields = line.removeprefix(PRESET).split(b",")
        if (len(fields) != 10 or fields[0] != b"v1" or not line.startswith(PRESET) or
                fields[-1] != checksum(b",".join(fields[:-1]) + b",")):
            raise ValueError("Invalid film tuning record")
        for field, (lo, hi) in zip(fields[1:-1], BOUNDS):
            if not re.fullmatch(rb"-?[0-9]{1,9}", field) or not lo <= int(field) <= hi:
                raise ValueError("Invalid tuning value")
        key = int(fields[1])
        if key in result or len(result) >= 16:
            raise ValueError("Duplicate film or too many presets")
        result[key] = line
    return result


def parse_config(data):
    if (len(data) >= 6143 or not data.startswith(HEADER) or not data.endswith(b"\nend\n")
            or b"\0" in data or b"\r" in data or data.count(b"\nlibrary=") != 1
            or data.count(b"\nrecipe_check=") != 1):
        raise ValueError("Use a complete, ordinary lab CFG copy")
    lines = data.split(b"\n")
    return records(line for line in lines if line.startswith(PRESET))


def export_pack(data):
    presets = parse_config(data)
    if not presets:
        raise ValueError("No film presets")
    body = PACK + b"\n".join(presets.values()) + b"\n"
    return body + b"check=" + checksum(body) + b"\n"


def merge(data, pack):
    presets = parse_config(data)
    body, sep, footer = pack.rpartition(b"\ncheck=")
    if (not sep or not body.startswith(PACK) or footer != checksum(body + b"\n") + b"\n"):
        raise ValueError("Incomplete preset file")
    for key, line in records(body[len(PACK):].split(b"\n")).items():
        if key in presets and presets[key] != line:
            raise ValueError("Different preset already present for this film")
        presets[key] = line
    lines = [line for line in data.split(b"\n") if not line.startswith(PRESET)]
    index = next(i for i, line in enumerate(lines) if line.startswith(b"library="))
    lines[index:index] = presets.values()
    result = b"\n".join(lines)
    parse_config(result)
    if len(result) >= 6144 - 600:
        raise ValueError("Insufficient settings space")
    return result


def read_small(path):
    with path.open("rb") as f:
        data = f.read(6144)
    if len(data) >= 6144:
        raise ValueError("File too large")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--merge", type=Path, help="Merge this preset file instead of exporting")
    args = parser.parse_args()
    try:
        src = read_small(args.config)
        out = merge(src, read_small(args.merge)) if args.merge else export_pack(src)
        with args.output.open("xb") as f:
            f.write(out)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
