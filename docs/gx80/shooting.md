# Before an important shoot on the GX80

[Español](shooting.es.md) · [Lab guide](../../GX80-LAB.md) · [RAM monitor](ram.md)

**This branch is still under test.** For a shoot you cannot repeat, use a setup you have already verified on your own camera. Reserve the lab build for a rehearsal with disposable shots. If JPEG colour matters, keep RAW files too and review a reference frame after every power cycle.

## Evidence and gaps

The `FL_EXP` flag in the [menu definitions](../../developer/src/pages.c) covers more controls than the warnings in the [NOVA README](../../README.md). Those flags remain in place. The tests exercise NOVA state and requests to firmware. Both simulators have mock peripherals and lack the GX80 image processor.

| Feature | Reproducible checks | Still needs the camera |
| --- | --- | --- |
| Film and LUT favourites and history | Star, apply, compare A/B, cancel with half-press and restart. The two libraries survive and cancelled previews stay out of history. | Colour of the first JPEG after the change. |
| Compact shelf and film tuning | Cancelling a preview with a busy card restores film, variant, strength, white balance, grain, texture and the previous table checksum. | Actual colour, shutter latency and burst behaviour. |
| Still grain | The stored setting and requests to both processing stages are tracked separately. Tests cover startup, changes, removal and two simulated refusals. | Repeatability across bursts, lenses and scenes, including focus and processing delays. |
| Video and live texture | Its value is checked independently of still grain type. | Live output, recorded video and heat. |
| Optional redundant saves | A held shutter, active recording or a busy card defers writes. A simulated partial write stops automatic retries after three failures. Manual retry observes the shutter guard and the validated copy reloads. | Actual card timing and reliability. Avoid physical interruptions. |
| Lens recipes | Two simulated lenses at 25 mm keep distinct identities. A confirmed LUT and the automatic film beneath it survive a restart. | Seven open-panel checks. [Background D13](lens.md#background-results-on-a-gx80) ended with 101 and 15 valid samples and zero rejections. Automatic colour changes remain disabled. |
| [Still photography controls](../../GX80-LAB.md#still-photography-controls) | One GX80 reproduced colour pause and restore with Portra, per-film strength recall at 60% and 80%, the first JPEG after restart, half-press cancellation and the Fn2 shortcut. With the Fn1 safeguard, a tap opened Post Focus after restoring colour and again after a restart. | Leave Hold Fn1 off on earlier builds. Pending checks include pausing with a second LUT and trying other film parameters and shortcuts. |
| [Compact indicator and viewfinder](../../GX80-LAB.md#still-photography-controls) | Film, LUT and battery were legible on both displays. The operator checked cleanup through playback, zoom, DISP changes and switching the indicator off. | [Experimental finder scaling](finder.md) centred the home screen on one GX80 1.3. Check framing in your aspect ratio first. With scaling enabled, the reduced style hides guides. |
| [High quality playback](../../GX80-LAB.md#still-photography-controls) | One GX80 passed orientation, 4× zoom and thumbnail checks. A small delay when switching photos went away after disabling the option. | Leave it off for fast review. Sharpness at 1× and load times still need measurement. |
| [Photo recipe for XMP](../../GX80-LAB.md#still-photography-controls) | After the fix, the displayed number matched playback for a single RAW+JPEG shot. The note survived reboot and cancellation of the next shot. | Always cross-check the number before confirming. Other file modes and folder changes still need camera checks. |
| Webcam and monitor | Allocation, colour phases, errors and cancellation. The [USB measurements](ram.md) on `b5c3f6c` include one short comparison, a disconnect and two separate sequence gaps. On df9cc3b, one gap, confirmed stop and normal shooting afterwards. Forced [recovery](restoration.md) has ARM coverage only. | Isolate the link failure and complete a sustained stream. HUD, Open Gate, higher 4K bitrates and video combinations remain separate experiments. |

### Lumix monochrome curves

**Software evidence only.** [Upstream #14](https://github.com/frxncyyy/nova/issues/14) reports missing styles on a GX85. [MajorTon23's follow-up](https://github.com/frxncyyy/nova/issues/14#issuecomment-7666610497) describes a blue cast with saturation alone and suggests a luma-only LUT. This change targets the two NOVA shelf entries **Monochrome** and **L.Monochrome**. It leaves Panasonic's Photo Style selection, L.Monochrome D, other LUT films, Cinelike, HLG and Like709 unchanged.

The original two entries applied curves and the Standard colour family. The ARM image at `dba66b2` had no monochrome table for either entry. Blending the release pack's neutral table with the identity at 80% left non-neutral chroma in 720 of 729 nodes. The same blend at 100% left zero. These are table measurements, not counts of pixels in a photograph.

With **Look colour** on and positive **Strength**, `f930887` blends each tone curve as before and builds a neutral table in the existing composition buffer. All 729 nodes keep their input luma and use Cb = Cr = 32 on the six-bit grid. This matches the bytes of record 9 in the local NOVA 1.0.0 pack without a card read. At 0% or with Look colour off, the neutral table is removed. A camera-style Live LUT acts last and can intentionally add colour. A V-Log base still takes precedence.

The [ARM test](../../developer/host/test_mono_payload.py) checks the table and packed output at 1, 10, 50, 80, 90 and 100%, including the last node, plus disabling, changing styles and applying a tint. The [menu tests](../../developer/host/test_shooting.py) cover A/B, cancellation and restart. From `developer/`, after [building](build-13.md) both profiles, run the following. Appending a local NOVA 1.0.0 ZIP path also checks the reference table.

```sh
python3 host/test_mono_payload.py out/gx80-fw13/first
python3 host/test_mono_payload.py out/gx80-fw13/ram-a
```

**Field check pending.** Use a fixed scene with strong colours and a grey or white object. In P, use a colour Photo Style, single RAW+JPEG, no USB, no Live LUT, grain off and video texture off. Take a colour reference. Enable Look colour and check Monochrome at 80% and 100%, then L.Monochrome at 80% and 100%. Wait for each write. Check live view, viewfinder and enlarged JPEG separately for residual colour or tint. At 0% confirm that colour returns. Restore your original settings. Stop on any warning. This test does not require the camera's native style name to change.

### Hardware rehearsal with the b5c3f6c diagnostic build

On one GX80 running firmware 1.3, the operator confirmed capture and magnified playback of a reference shot and a short series in RAW+JPEG with effects off. They also starred and loaded a film and cancelled another film preview with a half-press. The two JPEGs taken before and after cancellation matched visually in camera playback. With a film and LUT active, the operator confirmed A/B switching and the same effect on one shot before and three after cancellation. These checks were visual and in camera.

### Hardware rehearsal with the df9cc3b diagnostic build

The same operator repeated the saved colour test below with Portra 400 at 60% and Bleach bypass at 80%. The JPEG taken immediately after reboot, before opening NOVA, matched the reference visually. Both percentages, stars and recent histories were correct after cancelling the two previews. Screen, EVF, controls and capture also worked after the [timed USB trial](ram.md). This covers one camera and one combination. Desktop RAW integrity and development, measured shutter latency and the standard build still need separate checks.

For individual shots with Portra at 60%, Live LUT and video texture off, the operator reported normal focusing, visible grain on Lumix Low and a longer wait after shutter release. These were visual observations without a stopwatch.

The operator also reported that a short burst appeared to work. This is a visual check. The individual JPEGs, capture times and frame count have not been independently checked.

### Why a grain change could show “29:59 limit restored”

On df9cc3b the operator saw the message repeatedly while adjusting grain. The [upstream callback](https://github.com/frxncyyy/nova/blob/a9cc1b0e83dbb9e46ed2e8461c1ce703b6fa3fb1/developer/src/pages.c) always displayed the most recent shared status. Applying the recording limit at startup could leave this text there. A successful grain change wrote no message, so the callback replayed the old one. A stale warning about a failed grain setting could also reappear after a successful retry.

[8554119](https://github.com/lpla/nova/commit/8554119e813dd8fd2f625f4ca28ed5cd9daf5ef5) displays a message only when the current change raises a warning. A failed grain stage still reports that grain was left off. A failed Lumix stage still warns that Rough is being used. The recording limit and image processing paths are unchanged. There is no need to change a video setting to check this fix.

Three additional linked tests observe the messages sent by the menu, including their duration. They reproduce the startup message, exercise both recording limit settings and verify error and retry behavior. All three failed on both earlier 1.3 images and passed on both corrected images. The tests use simulated firmware functions and check the recording limit flag and write count separately. On a camera, leave the video settings alone, switch grain type and level, then return to Off. A normal adjustment should only change the selected row.

### On-camera check of diagnostic build 8554119

On a GX80 with firmware 1.3 the operator started in P without USB and opened Fine tuning. With grain off, the operator switched from Lumix to Rough and back to Lumix, then changed the level from Off to Low and back to Off. The values changed without messages and the next photo looked fine. Video settings were left alone. Both compatibility warnings were checked only in emulation.

To follow up on the [upstream grain report](https://github.com/frxncyyy/nova/issues/77), the operator took three single shots of the same scene using the same film with Live LUT and video texture disabled. The operator compared Off, Rough Standard and Lumix Standard. Only Lumix produced a noticeable extra wait after shutter release. The operator noticed no difference while focusing. This was one shot per setting without a stopwatch. Duration, sharpness and burst consistency still need measuring.

### Three grain caveats

1. **A saved level can be inactive.** At startup [NOVA](../../developer/src/feat.c) leaves grain inactive until you manually load a film or activate grain. If you see **Inactive (SET)**, press SET on Grain (photos) and confirm the level with SET. On older versions, change from Off to the desired level. Inspect an enlarged JPEG. Live view cannot show this effect.
2. A refusal at the first stage turns grain off. If only the Lumix stage fails, **Rough** grain can remain. Both warnings are tested with simulated failures. Disable the effect and review a frame on any compatibility warning. These refusals were not observed on a physical GX80 during these tests.
3. **A queue can change the grain within a series.** [The worker](../../developer/src/g9grain.c) decides on the first band of each processing pass. Once it detects a backlog, it keeps Rough until there has been at least 1,500 ms of idle time since the last processed band. The menu help oversimplifies this interval by tying it to the time between shutter releases. Check each JPEG when consistent grain matters.

In the emulator, the same series ran at Lumix Low, Standard and High. Two shots 200 ms apart without a queue both used Lumix. With requests queued, both bands of the third shot kept Rough. The fourth shot, 1,499 ms after the last band, also kept Rough. The fifth returned to Lumix after a further 1,500 ms of idle time. These times are synthetic.

The diagnostic profile shows the last 16 processing passes in **Tools → [Grain timing](grain-timing.md)**. A GX80 in RAW+JPEG showed two Lumix Low rows. Check how many passes one isolated exposure generates before attributing a change to any particular burst frame. It cannot recover results from bursts taken before the update.

Five of the [eight ARM checks](../../developer/host/test_grain_payload.py) use 32 × 4 synthetic bands. They verify luma and chroma writes, the worker priority requests, the decision across two bands of one picture, queued requests, 1,499 vs 1,500 ms idle and pass-through cases. A sentinel stands in for the camera's native effect. These tests cannot measure focus speed, write time or actual image appearance. From `developer/`, using the two output names in the [1.3 recovery guide](restoration.md), run the following checks.

```sh
python3 host/test_grain_payload.py out/gx80-fw13/restore-normal
python3 host/test_grain_payload.py out/gx80-fw13/restore-ram
```

## Reproduce the checks

Set up the [native and ARM tools](../../GX80-LAB.md#arm-simulator), then run from the repository root in a fresh terminal. Each case uses private temporary files. Leave the camera disconnected.

```sh
cd developer
make CC=clang all out/arm-lab.bin out/ram-sim
python3 host/test_shooting.py
NOVA_TEST_ARM=1 python3 host/test_shooting.py
LAB_BIN=out/ram-sim python3 host/test_shooting.py
```

The [ten cases](../../developer/host/test_shooting.py) also run in `make test`, `make unicorn` and `make sanitize`. `H` sends one menu event. `:half`, `:full` and `:up` model held contacts and release. `r1` and `r0` set the recording state. Tests never actuate a shutter or produce photographs. A generated catalogue supports logic tests without redistributing NOVA tables.

### Match the simulated checks to a real shoot

- **Saved colour.** On a fixed scene, star and apply Portra 400 at 60% strength and Bleach bypass at 80% opacity. Note the order of both histories and take a reference photo. Preview False colour with DISP, view A and cancel with a half-press. Release it. Preview Classic Chrome and cancel the same way. Close NOVA, wait for writes to finish and power down normally. On the next boot take the first photo before opening NOVA. Compare the JPEGs and check both stars, both lists and both percentages. A preview must neither add an item nor reorder an old one. The simulator checks the composed colour table. Only the camera can verify the JPEG.
- **Grain.** With video texture off, the simulator holds the shutter through a busy-card interval with grain off, Lumix or Rough. The requested stages remain stable and it issues no further configuration writes. On reboot the saved value returns but neither stage is active. On hardware, check focus delay and the second JPEG of each short burst in particular. A held simulated contact cannot measure autofocus or reproduce a sensor burst.
- **Lens identity.** The simulated zoom at 25 mm, removal, an unassigned lens and the prime in C all leave the zoom's film in place. Switching to A applies the prime's recipe. On GX80 1.3, D13 only observes. Check that the streak returns to 4/4 after shooting.

## Rehearsal on a development camera

Log build, profile, lens and focal length, exposure, white balance, card, battery and warnings. Use fixed lighting and a static subject. Disconnect USB and HDMI, disable webcam and Wi-Fi, use a backed-up card with space and choose RAW+JPEG. Keep the same settings across comparisons. Run one block at a time.

1. **Reference.** With NOVA effects off, shoot three singles and a short burst. Wait for writes to finish. Check file counts, playback and magnification.
2. **Library.** Star one film and one LUT. Try the film alone, the LUT alone, then both. For each, confirm with SET and take a frame. Preview another option, compare A/B and cancel with half-press. Release, wait for live view and repeat the frame. Compare the two JPEGs. Check that history includes confirmed choices only.
3. **Restart and persistence.** Close the menu, let writes finish and shut down normally. Wait for the indicator to turn off. Power up and repeat the reference sequence with the intended selection. Check favourites, history and colour. Repeat with compact labels if the camera switches to that layout.
4. **Grain in isolation.** With texture off, try grain off, low and off again. Compare the same enlarged JPEG crop. Repeat across a power cycle. If consistent, try a short burst with the intended combination.
5. **Desktop review.** Count and open every RAW+JPEG pair, including both ends of each burst. Compare the first JPEG after every change against the expected result. If consistent, repeat after a fresh start with each lens you intend to use. Test video and webcam separately.

**Stop the rehearsal** if a file is missing, colour changes unexpectedly, controls or live view freeze, the camera gets unusually hot or any card or save warning appears. Wait for writes to finish before removing the card. Preserve the files, note the last sequence and restore the verified everyday setup. A clean run supports only the combinations you tried.
