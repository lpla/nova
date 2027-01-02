"""Write a new XMP sidecar for one explicitly confirmed GX80 JPEG copy."""
import argparse
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from film_tuning import checksum, parse_config, read_small

XMP = "adobe:ns:meta/"
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
NOVA = "https://github.com/lpla/nova/ns/photo/1.0/"
DC = "http://purl.org/dc/elements/1.1/"


def decode_name(value):
    if not re.fullmatch(rb"(?:[a-f0-9]{2}){0,31}", value):
        raise ValueError("Malformed label")
    label = bytes.fromhex(value.decode("ascii")).decode("utf-8")
    if any(not c.isprintable() or c in "\ufffe\uffff" for c in label):
        raise ValueError("Control character in label")
    return label


def decode(config):
    parse_config(config)
    notes = [line[11:] for line in config.splitlines() if line.startswith(b"photo_note=")]
    if len(notes) != 1:
        raise ValueError("Need exactly one confirmed photo recipe")
    body, sep, check = notes[0].rpartition(b",")
    fields = body.split(b",")
    if not sep or check != checksum(body + sep) or len(fields) != 10 or fields[0] != b"v1":
        raise ValueError("Incomplete photo recipe")
    name = fields[1].decode("ascii")
    if not re.fullmatch(r"P[1-9][0-9]{6}", name) or name.endswith("0000"):
        raise ValueError("Invalid DCF number")
    values = fields[2:8]
    for value, limit in zip(values, (4, 100, 3, 1, 1, 100)):
        if not re.fullmatch(rb"[0-9]{1,3}", value) or int(value) > limit:
            raise ValueError("Out-of-range setting")
    variant, strength, level, rough, pending, opacity = map(int, values)
    return dict(File=name, Film=decode_name(fields[8]), Variant=str(variant),
                Strength=str(strength), LUT=decode_name(fields[9]), Opacity=str(opacity),
                GrainType="Rough" if rough else "Lumix", GrainRequested=str(level),
                GrainPending="True" if pending else "False")


def packet(note):
    for prefix, uri in (("x", XMP), ("rdf", RDF), ("nova", NOVA), ("dc", DC)):
        ET.register_namespace(prefix, uri)
    root = ET.Element(f"{{{XMP}}}xmpmeta")
    rdf = ET.SubElement(root, f"{{{RDF}}}RDF")
    desc = ET.SubElement(rdf, f"{{{RDF}}}Description", {f"{{{RDF}}}about": ""})
    for key, value in note.items():
        ET.SubElement(desc, f"{{{NOVA}}}{key}").text = value
    tags = ET.SubElement(ET.SubElement(desc, f"{{{DC}}}subject"), f"{{{RDF}}}Bag")
    for key in ("Film", "LUT"):
        if note[key]:
            ET.SubElement(tags, f"{{{RDF}}}li").text = f"NOVA {key} {note[key]}"
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def export(config, jpeg):
    note = decode(read_small(config))
    if jpeg.name.upper() != note["File"] + ".JPG" or jpeg.is_symlink() or not jpeg.is_file():
        raise ValueError("Use a local JPEG copy matching the confirmed number")
    with jpeg.open("rb") as f:
        if f.read(3) != b"\xff\xd8\xff":
            raise ValueError("Missing JPEG signature")
    # Keep potential RAW sidecars separate even on case-insensitive filesystems.
    output = jpeg.with_name(jpeg.name + ".xmp")
    data = packet(note)
    with output.open("xb") as f:
        f.write(data)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("jpeg", type=Path)
    args = parser.parse_args()
    try:
        print(export(args.config, args.jpeg))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
