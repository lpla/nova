# Lens D13 on GX80 firmware 1.3

[Lab guide](../../GX80-LAB.md) · [Español](lens.es.md) · [Diagnostic profile](ram.md) · [Reader](../../developer/src/lensdiag.inc)

**One GX80 running 1.3, two lenses, seven open-panel checks and two closed-menu sessions.** The optional `--ram` build includes **Tools → Lens D13**. The reader also observes the lens with the menu closed. It never applies a recipe or filter. The ordinary build omits both readers.

| Live panel | → Last reading with the menu closed |
| --- | --- |
| ![Lens D13 in the emulator](lens.png) | ![D13 Background with 33 valid samples, 16 pauses and zero simulated errors](lens-background.png) |

Both Spanish screens come from Unicorn. They replay the model and range reported by the camera with simulated shutter input. The counts are illustrative. The film in the top bar was already selected.

## Checking background detection

1. Use a charged battery, the extended 12–32 mm zoom, P and single drive. Power on without pressing DISP. Leave grain off, with USB, Wi-Fi and HDMI disconnected. Wait ten seconds in live view without opening NOVA or touching the shutter.
2. Hold MENU/SET and release when NOVA opens. Go to **Tools → Lens D13** and press **→**. On **D13 / Background** look for `Stable 4/4`, 30 bytes, 12–32 mm and 11/11/1/8. Note OK, Paused and Rejected. Wait five seconds. The display should stay fixed. Press **←** to restart the live panel count.
3. Close with ×, wait five seconds, half-press for one second and release. Wait at least six more seconds without touching the camera. Repeat step 2. Expect 4/4, more valid samples and pauses, and no new rejections. Closing with × avoids introducing a second half-press.
4. If that works, take one RAW+JPEG photo. Wait for writes to finish and another six seconds. Recheck the counts, viewfinder, magnified playback and unchanged colour. Power off and wait for the access light to go out before changing lenses. Repeat with the 25 mm prime in A. Expect 15 bytes, 25–25 mm and 16/16/1/8. Counters start from zero at each boot.

Stop on a warning, loss of control, unexpected colour change or failure to recover 4/4. Record the screen, step and counts. Avoid forced card failures or removing the lens with power on.

| Background indicator | Meaning since boot |
| --- | --- |
| OK | Total valid samples. The 4/4 at the top counts only the current streak. |
| Paused | Attempts skipped because of camera state. Pauses can occur at startup. |
| Rejected | Discarded samples, for example a missing lens, change during sampling, unknown reference or incomplete data. |
| No samples | No attempt has been recorded with the menu closed yet. |

These are sample counts. A pause or rejection clears the previous identity. Opening the menu freezes the last result, including a pause. Navigation keys including MENU preserve it. It stays in RAM only. Counter changes after a shot help check recovery but cannot separate card write time from the shutter guard.

## Background results on a GX80

The operator reported these cumulative counters from the [background diagnostic](https://github.com/lpla/nova/commit/9fffd51) without USB. Totals restart at each boot. The two-frame burst was unplanned and is separate from the single exposure.

| Lens and mode | Point in session | OK | Paused | Rejected |
| --- | --- | ---: | ---: | ---: |
| 12–32 in P | First live view | 10 | 0 | 0 |
| 12–32 in P | After a half-press | 24 | 37 | 0 |
| 12–32 in P | After two burst frames | 53 | 80 | 0 |
| 12–32 in P | After review and a single shot | 101 | 184 | 0 |
| 25 prime in A | New boot | 6 | 0 | 0 |
| 25 prime in A | After the single shot | 15 | 44 | 0 |

The operator reported successful zoom playback, viewfinder use and a single shot. On the prime they confirmed 4/4, `LUMIX G 25/F1.7`, 15 bytes, 25–25 mm and 16/16/1/8 at startup. The final report contained counters only. Nine more valid samples and zero rejections leave the final streak, colour and prime review unconfirmed. Pauses cover several conditions and cannot measure dropped frames or focus latency. These sessions predate the [new still photography controls](../../GX80-LAB.md#still-photography-controls).

## Why the panel showed “Invalid block 0/4”

On `f930887`, the camera reported a lens attached but the panel rejected the reference before reading the name. It showed `Invalid block 0/4`, `No identification` and codes 11/11/1/8. The counter tracks consecutive valid readings. This message concerns lens data and does not indicate an SD card problem.

An independent live-view check with the menu closed returned `0x00059000`. A second check confirmed that reference before and after reading `[LUMIX G VARIO 12-32/F3.5-5.6  ]` (30 bytes, two trailing spaces) and endpoints 12 and 32 mm. These match the mounted zoom. This does not establish four consecutive panel readings or the zoom ring position.

The original ARM test placed a model at `0x021A1000` within an assumed 29–64 MiB window. The actual location fell outside it. The [1.3 diagnostic build](../../developer/build.sh) now requires the exact reference verified on that body. Any other location produces **Unknown reference** and clears the identity without reading the block. Record that status and stop the series if it occurs, including after a restart or lens change.

## Field readings after the fix

The operator reported the following readings on the camera display with `230bef1` and USB disconnected. Ring positions are approximate. That revision only sampled with the panel open. Automatic recipes remain disabled.

| Steps | Lens and test | Result |
| --- | --- | --- |
| 1 | Zoom, P, first boot | **4/4**, LUMIX G VARIO 12-32/F3.5-5.6, 30 bytes, 12–32 mm |
| 2 and 3 | Zoom at about 25 mm, P, before and after restart | **4/4** both times, same lens and codes 11/11/1/8 |
| 4 | 25 mm prime, P | **4/4**, LUMIX G 25/F1.7, 15 bytes, 25–25 mm and 11/11/1/8 |
| 5 and 6 | 25 mm prime, A, before and after restart | **4/4** both times, same lens and 16/16/1/8 |
| 7 | Back to the zoom, P | **4/4**, 30 bytes, 12–32 mm and 11/11/1/8 |

Only the dial and mode codes changed from P to A. This open-panel series covers one body and two lenses. The separate table above covers closed-menu operation.

The [ARM recipe test](../../developer/host/test_recipes.py) uses [both observed names and ranges](../../developer/host/lens_samples.py) on a virtual card. With grain off, the simulator recalled Classic Chrome for the zoom and Portra 400 for the prime across restarts. Removing the two trailing spaces or changing the zoom range left the lens unassigned. Film selection was tested only in simulation.

## Repeating the live panel series

Start with the diagnostic build installed, sufficient battery, single drive, USB and HDMI disconnected, Wi-Fi off and no recording. Leave grain off. No pictures or changes to film are needed. Wait for writes to finish. **Before changing lenses, turn the camera off and wait for the indicator to go out.** Keep a lens mounted when powering up for this test.

1. With the zoom mounted and extended for use, select P and turn the camera on without touching DISP. Wait for live view. Hold MENU/SET to open NOVA, release it and select **Tools → Lens D13**.
2. Wait for **Stable 4/4** and give it another two seconds. Record the bracketed name including spaces, byte count, range and four codes. A picture of the panel taken with another device also works. If it is still paused or fluctuating after five seconds, or there is a warning, record the status and stop.
3. Return with Fn2 or Back and close with ×. For each row, change only the indicated item with the menu closed and reopen the page. Note approximate positions if the lens has no 18 or 25 mm mark. If the zoom does not cover either length, choose a position within its range and record it.

| Reading | Lens | Dial | Change from previous row |
| --- | --- | --- | --- |
| 1 | Zoom at about 18 mm | P | Initial boot |
| 2 | Zoom at about 25 mm | P | Zoom ring only |
| 3 | Zoom at about 25 mm | P | Restart. Return to the same focal length if needed |
| 4 | 25 mm prime | P | Change lens with power off |
| 5 | 25 mm prime | A | Dial only |
| 6 | 25 mm prime | A | Restart |
| 7 | Zoom at about 18 mm | P | Return to the zoom with power off |

One sample record would be `1 · [SIM ZOOM] · 8 bytes · 12–32 mm · Dial 11 · Mode 11 · Camera 1 · Drive 0 · 4/4`. For an optional second series, if you already use custom mode, compare A → C → A with the same lens. Record any custom slot shown by Panasonic separately. Leave stored custom settings untouched.

## Interpretation

- The endpoints describe the model. Record the current zoom position manually. Look for an identical name and range in 1, 2, 3 and 7, and a distinct repeatable pair in 4, 5 and 6. Two copies of the same model can share the same identity.
- **Dial** comes from the last event and may lag behind **Mode**, the effective mode. The [state header](../../developer/src/gx80_state.h) suggests 11/11 for P and 16/16 for A. **Camera** and **Drive** are raw state codes. Stable mismatched codes only establish a repeatable mismatch. They do not identify C1, C2 or C3.
- **Paused** indicates an unmet condition such as leaving live view, recording, card activity, shutter input, webcam or drive code 13. The card signal is provisional. **No lens**, **Unknown reference**, **Changed**, **Invalid name** and **Invalid range** clear the previous identity. Exit to live view. Never remove the lens to force an on-screen change.
- D13 leaves film, LUT, focus, exposure and saved settings alone. It writes no files and adds no lens data to USB. [Lens recipes](../../GX80-LAB.md#film-by-lens) remain a simulation on this target.
- **Background** requires live view, matching dial and mode in P or A, an available card and no recording, webcam or active RAM exercise. It waits four seconds after the last observed shutter input, including a press between samples. A navigation key or S9 handover to a native screen preserves the last reading.

## Reproducing the tests

From `developer/`, prepare the [1.3 toolchain and first build](build-13.md) and [`ram-a`](ram.md#linked-camera-component) at the same revision. About identifies the build target. It does not detect the running firmware.

```sh
make -j2 CC=clang ram-test ram-unicorn
make -j2 CC=clang out/arm-lab.bin out/fixture.bin
NOVA_TEST_ARM=1 python3 host/test_recipes.py
python3 host/test_lens_payload.py out/gx80-fw13/first
python3 host/test_lens_payload.py out/gx80-fw13/ram-a
```

The [monitor](../../developer/src/ramdiag.inc) samples at most once per 250 ms. Four identical valid readings take at least 750 ms. Gaps over 1.5 s or reopening the live panel restart its count. The background streak breaks on opening the menu or after a gap over 450 ms. The reader checks the reference before calculating field addresses. It requires 1–31 printable ASCII bytes including at least one non-space, a terminator and ordered endpoints from 1 to 2000 mm. It reads both endpoints from the same block and rechecks attachment, reference and state. These filters cannot establish physical accuracy.

Native and ARM menu tests cover exit, controls, memory and redraws. The [linked test](../../developer/host/test_lens_payload.py) runs the generated 1.3 component in Unicorn with synthetic read-only camera pages. It replays the observed zoom including the padding and drive code 8. It checks which bytes are read, rejection of neighbouring addresses and the old synthetic location, recovery, changes during sampling, incomplete data, pauses and clock wrap. No Panasonic firmware is booted.

With the menu closed the test simulates both lenses, P to A, half and full presses between samples, a busy card, another camera mode and an active webcam. It checks that both views are independent and fails if D13 tries to call the recipe selector, apply colour, inject keys or open files. Focus and shutter latency still need physical tests.
