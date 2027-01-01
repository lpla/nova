"""Check the label compiled into the About page. No camera or firmware images."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

DEV = Path(__file__).resolve().parents[1]
LINK = "-Wl,-dead_strip" if sys.platform == "darwin" else "-Wl,--gc-sections"

with tempfile.TemporaryDirectory() as tmp:
    source = Path(tmp) / "about.c"
    binary = Path(tmp) / "about"
    source.write_text('#include <stdio.h>\n#include "pages.c"\nint main(void) { puts(inf_fw(0)); return 0; }\n')
    for flag, expected in (("-DCUBE_HOST", "Simulator"), ("-DNOVA_FW=12", "1.2 + loader v6"),
                           ("-DNOVA_FW=13", "GX80 1.3")):
        subprocess.run([os.environ.get("CC", "cc"), "-std=gnu11", "-O1", "-ffunction-sections",
                        "-fdata-sections", flag, "-Isrc", LINK, str(source), "-o", str(binary)],
                       cwd=DEV, check=True)
        actual = subprocess.check_output([str(binary)], text=True).strip()
        if actual != expected:
            raise SystemExit(f"{flag} gave {actual!r}, expected {expected!r}")
        print(flag, actual)
