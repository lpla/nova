"""Summarise an isolated reference, optional counted burst and recovery shot.

Offline only. The operator identifies the reference passes and counts the
burst in playback. A matching pattern supports an inference, never a file ID.
"""
import argparse
import json
from pathlib import Path


def summarize(history, first, last, burst):
    """Require consecutive passes from one unchanged single/burst/single run."""
    if history["incomplete"] is not False:
        raise ValueError("Incomplete history")
    width = last - first + 1
    groups = burst + 2 if burst else 1
    if first < 1 or width < 1 or burst < 0 or width * groups > 16:
        raise ValueError("Reference and series must fit in the 16-pass history")
    rows = history["shots"]  # compatibility key, one row per processing pass
    ids = [row["id"] for row in rows]
    if (history["overwritten"] >= first or first not in ids or len(ids) > 16 or
            ids != list(range(history["overwritten"] + 1, history["overwritten"] + 1 + len(ids)))):
        raise ValueError("Missing or overwritten pass")
    rows = rows[ids.index(first):]
    if len(rows) != width * groups:
        raise ValueError("Pass count differs from the reference, burst and recovery counts")

    level = rows[0]["level"]
    for row in rows:
        path = row["result"]
        if (row["level"] != level or level not in ("low", "standard", "high") or
                path not in ("lumix", "rough_queue", "rough_hold") or
                not 1 <= row["bands"] <= 16384 or
                not 0 <= row["extra_ms"] <= row["work_ms"] <= row["span_ms"] or
                (path != "lumix" and row["extra_ms"])):
            raise ValueError("Inconsistent timing, native pass or changed grain setting")
    if any(row["result"] != "lumix" for row in rows[:width]):
        raise ValueError("The reference must contain only Lumix passes")

    def pattern(group):
        return [(r.get("mp"), r["bands"]) for r in group]

    reference = pattern(rows[:width])
    if burst and (any(mp is None or not 0 < mp <= 51 for mp, _ in reference) or
                  len(set(reference)) != width):
        raise ValueError("Burst attribution requires distinguishable measured pass sizes and band counts")

    report = dict(level=level, basis="operator_count_and_reference_pattern" if burst else "operator_single",
                  first_rough=None, captures=[])
    for i in range(groups):
        group = rows[i * width:(i + 1) * width]
        if pattern(group) != reference:
            raise ValueError("Pass sizes, band counts or order changed")
        phase = "reference" if i == 0 else "recovery" if i > burst else "burst"
        # Work and extra are additive within a capture. The unmeasured
        # gaps between passes prevent reporting a combined elapsed span.
        report["captures"].append(dict(phase=phase, burst_index=i if phase == "burst" else None,
                                       work_ms=sum(r["work_ms"] for r in group),
                                       extra_ms=sum(r["extra_ms"] for r in group), passes=group))
        for row in group:
            if phase == "burst" and row["result"] != "lumix" and report["first_rough"] is None:
                report["first_rough"] = dict(burst_index=i, pass_id=row["id"], result=row["result"])
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("history", type=Path, help="saved JSON from grain_monitor.py")
    parser.add_argument("--reference", type=int, nargs=2, required=True, metavar=("FIRST", "LAST"),
                        help="first and last pass IDs of one confirmed single exposure")
    parser.add_argument("--burst", type=int, default=0, metavar="N",
                        help="N burst exposures followed by one recovery exposure. Omit for a single only")
    args = parser.parse_args()
    try:
        log = json.loads(args.history.read_text())
        print(json.dumps(summarize(log, *args.reference, args.burst), indent=2))
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(1, f"Grain report: {error}\n")
