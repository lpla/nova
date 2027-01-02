# GX80 pool 3 monitor and paired colour test

[Guía de uso en español](ram.es.md) · [Firmware 1.3 build](build-13.md) · [Reader](../../developer/host/ram_monitor.py) · [Sample format](../../developer/src/ramdiag.h) · [Test cases](../../developer/host/test_ram.py)

The diagnostic profile is opt-in. The normal image has no monitor page, polling or RAM extension. The profile keeps the webcam and colour compiler settings and optimises two G9 modules and the UI helpers in `ui.c` for size. Treat it as a different image when comparing timings. No USB device is needed for any build or simulator command below.

The same build exposes [Grain timing](grain-timing.md) as a separate review page under Tools. Reading that history never arms the colour test.

[Tools → Lens D13](lens.md) shows model, focal range and mode codes. Press **→** to see the [last reading with the menu closed](lens.md#checking-background-detection) and **←** to return to the live panel. It needs no USB connection and never applies filters.

## Linked camera component

Work from `developer/` with the [1.3 toolchain](build-13.md#both-platforms) active. Fetch the pinned inputs once if needed. Both builds use committed sources and require fresh directory names.

```sh
python3 -m pip install -r requirements-arm.txt -r requirements-fw13.txt
python3 -I tools/port13/gx80_lab.py fetch
python3 -I tools/port13/gx80_lab.py build ram-a --ram
python3 -I tools/port13/gx80_lab.py build ram-b --ram
for file in payload.arm payload.sym V13_REWRITE.tsv report.json; do
  cmp "out/gx80-fw13/ram-a/$file" "out/gx80-fw13/ram-b/$file" || exit 1
done
python3 host/test_ram_payload.py out/gx80-fw13/ram-a
```

The build verifies both link layouts, checks that the diagnostic symbol is present only in this profile, and reserves at least 26,100 bytes for the local Spanish block in both layouts. The symbol map stays on the computer. These outputs are for validation. No installer, card image, firmware dump, user's settings or test recordings are included.

[The linked test](../../developer/host/test_ram_payload.py) verifies the payload hash and executes its monitor, menu and preview functions in Unicorn. The host supplies the clock, pool results, battery and camera state, a synthetic webcam header and a stub for applying colour to hardware. The test deliberately omits camera boot, storage, firmware and physical encoder operations. It injects a temporary fall in the largest block and checks that the minimum survives recovery. It also checks return and stack balance.

## Simulator checks

The home card fits one full label in the existing 24,000 bytes. Only the first frame of a multi-film shelf asks for four more labels. The shelf keeps its full or compact layout through navigation, with at most one attempt per menu session. Closing the menu returns a successful lease. A warm restart forgets the old pointer because the firmware has recreated the pool. Reopening straight into the shelf can request labels immediately. Opening the monitor or Live LUT directly from home should leave both request and refusal counters unchanged.

```sh
make -j2 CC=clang ram-test ram-unicorn
make CC=clang ram-sanitize
```

These builds use the real monitor, preview logic, GXCM layout, menu textures and [pool policy](../../developer/src/lease.inc). [The lab backend](../../developer/host/ram_lab.inc) supplies deterministic pool sizes, failure paths and webcam counters. The same Python reader collects both simulated and hardware observations. A test with 280,000 free bytes and a largest block of 227,071 bytes forces compact labels. Raising the latter by one byte allows the 96,000-byte lease with a 128 KiB reserve. Only the diagnostic backend accepts arbitrary test request sizes. The normal camera caller uses one constant size checked at compile time.

### GX80 allocation replay

The [RAM tests](../../developer/host/test_ram.py) include a separate trace from a single GX80 1.3 running the earlier `043ca53` diagnostic build. With the webcam off and no colour selection, opening and closing the menu three times produced 363 consecutive samples. The initial free total and largest block were 294,232 and 294,224 bytes. With the first lease these went to 198,224 and 198,216. The free total recovered on close, while the largest block stayed at 198,216 through the next two openings. The next requests were refused by the reserve check.

`Bench.gx80_pool()` selects those measurements for the fixed 96,000-byte request. The simulated restart restores the initial pair. Setting manual pool sizes returns to the original synthetic model. Tests replay the former eager request and repeat the same home visits with the new policy. The latter preserves the initial pair until the shelf actually requests its extra labels. Opening the shelf can still split the pool. The trace models neither other allocations nor Panasonic's internal merging policy. Both builds of the simulator run these cases. See the `b5c3f6c` hardware repeat below.

The `test_gx80_repeated_home_shelf_and_colour_cycles` case keeps one simulator session alive through 100 home visits, then 100 shelf visits with all eight colour phases each. Both simulators reported one grant, one release, 99 compact fallbacks and restored colour after each cycle. Video counters are synthetic. This test exercises no USB link.

### Monitor repainting

Only the diagnostic page stops requesting a continuous animation once settled. A changed reading, validity, lease outcome, colour or phase requests a fresh frame. Keys, transitions, the display watchdog, the periodic one-second refresh and other tools keep their existing paths. The 250 ms sample gate is independent of drawing. In a stable synthetic window of 630 iterations at 16 ms the scheduler requests 10 frames instead of 630. This measures draw requests. Camera frame rate is measured separately.

### Measurements on one GX80 running firmware 1.3

On one GX80 running `043ca53`, the Mac received 896 JPEGs in 30.02 s with the menu closed (29.84 fps) and 147 in 6.80 s with the monitor open and colour comparison running (21.61 fps). Neither sequence had gaps between the first and last received JPEG. The receiving client checked dimensions and markers and discarded image bytes. In the continuous run, two initial frames were 1440 × 1080 and the other 894 were 1920 × 1080. This separate local transfer experiment used a different client from the counters-only reader in this repository.

**Repeat with the [b5c3f6c](https://github.com/lpla/nova/commit/b5c3f6c049779b68f974811da3be36a8724798d0) diagnostic profile.** The table covers one device across two boots. A later direct connection is described below it. A standard build still needs a separate hardware run.

| Test | Result |
| --- | --- |
| Three home-only menu visits | 179 consecutive samples. Free total stayed at 294,232 bytes and largest block at 294,224. Zero requests, grants, refusals or releases. |
| Two shelf visits after another boot | 147 consecutive samples. The first visit borrowed 96,000 bytes. After closing, total free returned to 294,232 and the largest block stayed at 198,216. The 128 KiB reserve prevented a second allocation. Labels were visible in both layouts. |
| Menu closed, 180 s streaming target | **Interrupted.** 635 consecutive JPEGs, three initial 1440 × 1080 frames and 632 at 1920 × 1080. Last JPEG at 21.318 s. All 85 received memory samples showed the initial largest block. The client reported a USB error and could not confirm stop. Manual power-off worked normally. |
| Short compact-label comparison after restart | 181 JPEGs in 6.7535 s of reader time (26.71 fps from first to last JPEG) with no gaps in the received sequence. Six samples in each of the eight phases. Five consecutive final live-view samples with webcam, film, LUT and lease all off. |

The first attempt averaged 29.76 fps between the first and last JPEG. The first recorded error was a USB receive transaction on endpoint `0x82` after 160,768 bytes. macOS reported a lost connection and detected the camera again 421 ms later. Seven zero-byte timeouts on `0x01` and three link resets followed. The Mac could not confirm stop. The last samples showed no decline in pool memory or encoder errors.

A separate direct connection with one battery bar delivered 816 JPEGs in 27.35 s. The reader stopped at a sequence jump from 815 to 818 in 127 ms. This time the camera confirmed idle. The largest free block remained 294,224 bytes in 108 samples. Neither trial completed the planned three minutes. Both predate the [display and webcam changes](restoration.md). The cause of the original link loss remains unknown. **Sustained webcam use remains unverified.**

**Third attempt on the same b5c3f6c diagnostic build.** With three battery bars, no effects and a direct connection, the timed client received 980 JPEGs in 32.7229 s. The first was 1440 × 1080 and 979 were 1920 × 1080. The sequence went 975, 976, 978, 979, 980, 981. The reader ended the trial after the three follow-up frames. There was no reported USB exception or overwritten slot. The camera confirmed stop and five subsequent samples showed idle. All 134 samples had 294,232 bytes free in pool 3 and a largest block of 294,224 bytes, with no encoder stalls or rejected leases. This is a continuity failure with a confirmed stop. [Reproduce the sequence gap](restoration.md) without a camera.

Within the settled portions of the monitor phases the rates were 28.07 fps at baseline, 28.75 with Vivid, 28.28 with Vivid and LUT and 28.39 on the original. The interval starts at the first phase sample and excludes the final sample to avoid the transition. A different USB connection and a fresh boot also separate the runs. The contribution of the repaint change cannot be isolated. Video throughput cannot establish colour accuracy or [still capture reliability](shooting.md).

If firmware rejects a return, both builds keep that lease outstanding and block a second allocation until the pools are recreated. The [standard policy test](../../developer/host/test_lease.c) injects the failure. The diagnostic build already had this guard and counts the error.

### First run with the display and webcam fixes

One GX80 on 1.3 ran the [df9cc3b diagnostic build](https://github.com/lpla/nova/commit/df9cc3b83d1bcf7768646fbd013085275e43e1c5). The operator checked startup, dismissing NOVA by touch and half-press, EVF, RAW+JPEG capture and enlarged playback. After another boot the same timed client ran with three battery bars, no effects and a direct USB connection.

It received **555 JPEGs at 1920 × 1080 in 18.5156 s**. The first sequence seen was 2. The only internal gap was 552 to 554. Frames 555–557 arrived, then the client stopped as planned. No USB exceptions or overwritten slots were reported. The camera acknowledged idle and five more samples confirmed it. The operator checked live view, EVF, menu, capture and playback again after unplugging, without a power cycle.

All 81 samples reported 294,232 bytes free in pool 3, 294,224 contiguous, zero lease requests, no reported encoder stalls and no reported drops. Both timed runs missed two counter updates during startup, separate from the later frame gaps. The RAM samples cover one pool. They cannot rule out other memory or timing constraints. Host load and JPEG sizes varied between runs. Neither elapsed time ranks the two builds. [The timing tests](restoration.md) reproduce both gaps without a camera. There is no indication that either recovery stage ran. Neither trial completed the intended 180 s.

## Host operation

For a prepared development camera only. Confirm DMC-GX80 firmware 1.3 and the instrumented build before proceeding. Use a separate test card, live view, a charged battery, no HDMI, no recording and a USB data cable. Close other USB clients. The engine requires libusb and the [existing NOVA Webcam interface](../webcam.md). The reader is idle with no options. No network service or driver is started.

To inspect the options without touching USB, run the following.

```sh
python3 host/ram_monitor.py
```

For a **real, passive 15-second observation**, run `python3 host/ram_monitor.py --observe`. It never requests stream start or stop. To observe menu allocation, start in live view, open NOVA once and close it during the observation.

For **one real paired run**, leave both film and Live LUT off, both strengths positive, and the webcam idle. Hold MENU/SET to enter NOVA. Select **Tools → RAM monitor**. Press SET on the page to arm for five minutes. While the waiting prompt is visible run `python3 host/ram_monitor.py --cycle` once. The test requests a temporary 1080p MJPEG session. This switches video output. Avoid unattended startup on untested equipment.

The host first requires four fresh armed samples, then uses the existing webcam engine to start MJPEG with the HUD, background frame reader and fallback disabled. It sends the existing webcam keep-alive while streaming. The camera requires encoder progress and a fresh keep-alive before starting the locally armed colour test. The arm is local and is not a USB authentication mechanism. Use a trusted Mac and only this client. There is no new camera command or general-purpose input injection.

| Samples | Expected behaviour |
| --- | --- |
| `armed` | Monitor open with neither film nor LUT. Record the current lease. |
| `usb_base`, `usb_film`, `usb_film_lut`, `usb_original` | About 1.5 seconds per colour state, using the Vivid tone-record style and first built-in LUT. A uses the original side of the DISP comparison. |
| `stop` | Restore colour, request webcam stop, check a fresh header reports state 0. |
| `base`, `film`, `film_lut`, `original` | Same local sequence after the stream stops. It can finish locally after a clean stop even if the host exits. |
| `done` | Close the menu, let normal cleanup return the lease and check five subsequent observations. |

Fn2 or a shutter half-press cancels on the camera. The device also cancels on recording, losing shooting mode, low or unknown battery, a failed pool query, a webcam error or a missed watchdog deadline. The active sequence has a 30-second camera limit after the first valid streaming handshake. The host checks a 45-second collection deadline between operations. Opening USB, synchronous driver operations and cleanup can add time. Stop is best-effort on errors. If confirmation is absent or the camera stops responding, inspect the camera before repeating. The existing webcam watchdog is independent of the collector. No automatic repeat is scheduled.

## What the JSON means

Standard output contains only counters, states, timings and test status. The original engine may write diagnostic messages to standard error. The reader never iterates over frame payloads. Normal NOVA startup and settings files may still be written by NOVA itself on the test card. The diagnostic build suppresses the webcam stall file.

- `error` must be null. A cycle also needs `stop_confirmed` true and successful process exit. Passive observation leaves that field null. Missing phases, fewer than two valid observations per phase, a stopped producer, an unexpected restart, stale counters or a failed lease return invalidate the comparison.
- `phases` groups contiguous visits by phase, webcam state, film, LUT and flags. Compare the four matching pairs. The minimum per group comes from the observations that reached the Mac. `phase_min` in each sample includes intervening valid device polls in the same phase.
- `free_bytes` and `largest` report the firmware pool's free total and largest contiguous block. An unavailable reading is null. A valid zero counts towards the minima. The sum and the largest block can diverge. Neither includes all camera memory. The sampler uses no dynamic allocation.
- `requested`, `leased`, `granted`, `refused`, `released`, `release_errors` and `lease_reason` distinguish memory pressure from a second request, recording, query failure or allocation failure. On a failed return the diagnostic retains the outstanding byte count. A compact menu indicates reduced label storage while open.
- `produced`, `dropped`, `too_big`, `last_err` and `stalls` come from the camera. They cannot establish host frame rate, end-to-end video stability or R1 and encoder allocator headroom. Sampled counters can change asynchronously. Repeating the same workload with full image transfer would be a separate experiment.

## Wire format

The [optional extension](../../developer/src/usbcam.h) fits in the existing 512-byte GXCM v1 header. Capability bit 6 advertises 32 little-endian 32-bit words at offset `0x164`. Legacy fields retain their offsets. The NOVA task invalidates the last sequence word, publishes the first word and payload, then publishes the matching last word with memory barriers. A zero or unequal sequence, missing capability, unknown version or stale sample cannot start a cycle. The first and last markers protect the RAM snapshot, not the surrounding asynchronous encoder fields.

| Words | Fields in order |
| --- | --- |
| 0–7 | sequence, version (1), warm-start epoch, milliseconds, flags, phase, cancellation reason, valid poll count |
| 8–15 | free bytes, largest block, minimum free, minimum largest, query errors, last request, outstanding lease bytes, grants |
| 16–23 | refusals, successful returns, last request result, failed returns, film index, LUT index, webcam state, produced |
| 24–31 | dropped, oversized, signed last error, stalls, phase minimum largest, phase valid polls, signed battery bars, matching sequence |

Flag bits 0 through 7 mean valid pool sample, NOVA menu open, compact labels, recording, preview active, original side, plain shooting and monitor page. The pool is polled no faster than every 250 ms, outside the JPEG callback. Shorter peaks may be missed. The [reader](../../developer/host/ram_monitor.py) lists the ordered phase and reason values. Hardware results remain pending.

### Grain history extension

Capability bit 7 adds seven little-endian words at `0x1e4`, using the remaining 28 bytes of the same header. In order they are the latest completed ID, the replayed ID, metadata, elapsed span in ms, summed work in ms, summed Lumix extra time in ms and another copy of the RAM sequence. Require all three sequence markers to match and be nonzero. Older readers ignore these words.

Bits 0–2 of metadata indicate Lumix (1), Rough due to backlog (2), Rough while waiting for idle (3) or a native request (4). Bits 8–9 encode Low (1), Standard (2) or High (3). Bit 10 latches discarded measurements until restart. Bit 11 marks an unfinished measurement. The high 16 bits count bands. With no completed measurements both IDs are zero.

Capability bit 8 adds image area without increasing the header or ring size. The low five bits of an area tag occupy bits 3–7 and the high four occupy bits 12–15. A zero tag indicates unknown area, including every record from the earlier build. Otherwise subtract one and divide by ten to get megapixels rounded to one decimal place. The source is the full width times height at the first valid band. Never derive file identity or exposure count from size alone. Each ID identifies one complete processing pass. See [the reference procedure](grain-timing.md) for controlled grouping.

The [worker](../../developer/src/g9grain.c) takes one additional tick reading per call. It reports the first-band decision and submits timings to a [fixed ring](../../developer/src/graindiag.inc) without waiting for the menu, allocating memory or accessing USB or the card. The NOVA task takes a consistent copy or skips a poll. Each publication carries one retained record, newest to oldest, restarting with a new pass. This allows post-burst collection even when several passes finish within one poll interval. The [passive reader](../../developer/host/grain_monitor.py) requires a stable session, advancing publications and all retained IDs. It refuses to merge two windows, an active colour test or an unfinished pass.
