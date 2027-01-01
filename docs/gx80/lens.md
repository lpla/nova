# Lens D13 on GX80 firmware 1.3

[Lab guide](../../GX80-LAB.md) · [Español](lens.es.md) · [Diagnostic profile](ram.md) · [Reader](../../developer/src/lensdiag.inc)

**Physical identification remains unverified.** Can a zoom set to 25 mm be distinguished from a 25 mm prime? The optional `--ram` build brings all three tools together. Users of the standalone D13 prototype will find the page under **Tools → Lens D13**. The ordinary build omits this page.

![ARM simulator with a fictional zoom in P and the Spanish menu](lens.png)

The screenshot uses simulated data. Check the actual model and focal range against the markings on the lens.

## Field procedure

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
- **Paused** indicates an unmet condition such as leaving live view, recording, card activity, shutter input, webcam or drive code 13. The card signal is provisional. **No lens**, **Invalid block**, **Changed**, **Invalid name** and **Invalid range** clear the previous identity. Exit to live view. Never remove the lens to force an on-screen change.
- D13 only samples while its own panel is open. It leaves film, LUT, focus, exposure and saved settings alone. It writes no files and adds no lens data to USB. [Lens recipes](../../GX80-LAB.md#film-by-lens) remain a simulation on this target. Automatic use on 1.3 still needs repeated readings and a separate check of shooting conditions outside the menu.

## Reproducing the tests

From `developer/`, prepare the [1.3 toolchain and first build](build-13.md) and [`ram-a`](ram.md#linked-camera-component) at the same revision. About identifies the build target. It does not detect the running firmware.

```sh
make -j2 CC=clang ram-test ram-unicorn
python3 host/test_lens_payload.py out/gx80-fw13/first
python3 host/test_lens_payload.py out/gx80-fw13/ram-a
```

The [monitor](../../developer/src/ramdiag.inc) samples at most once per 250 ms. Four identical valid readings take at least 750 ms. Gaps over 1.5 s or reopening the panel restart the count. The reader checks block boundaries, 1–31 printable ASCII bytes including at least one non-space, a terminator and ordered endpoints from 1 to 2000 mm. It reads both endpoints from the same block and rechecks attachment, reference and state. These filters cannot establish physical accuracy.

Native and ARM menu tests cover exit, controls, memory and redraws. The [linked test](../../developer/host/test_lens_payload.py) runs the generated 1.3 component in Unicorn with synthetic read-only camera pages. It checks the ordinary profile and exercises changes during sampling, incomplete data, pauses, resets and clock wrap in the diagnostic build. No Panasonic firmware is booted.
