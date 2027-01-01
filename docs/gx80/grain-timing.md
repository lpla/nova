# Per-shot grain timing on the GX80 1.3

[Español](grain-timing.es.md) · [Shooting checks](shooting.md) · [RAM monitor](ram.md) · [Lab guide](../../GX80-LAB.md)

**Available in the optional `--ram` build only.** Open **Tools → Grain timing** to review the last 16 completed shots observed by the Lumix grain worker, newest first. No cable is needed. The normal build does not collect these measurements.

![ARM simulation of the grain history in Spanish](grain-timing.png)

*The ARM simulator uses synthetic times and results to exercise the screen. The numbers in the screenshot are not camera measurements.*

## First check without USB

1. Start in P without holding DISP. Use single drive, a fixed scene, the same film and the same framing. Keep Live LUT and video texture off. Portra 400 at 60% matches the earlier checks.
2. Open **NOVA → Fine tuning**, select **Lumix** and explicitly change **Grain (photos)** from Off to Low. A saved level alone does not guarantee active grain after startup. Close the menu.
3. Take a single shot. Wait for writes to finish, then open **NOVA → Tools → Grain timing**. Look for one new **Lumix** row. Note the shot number and three times. If it is missing, the camera stops responding, a count is wrong or a warning appears, stop the test. Do not press SET on the RAM monitor.
4. If the check passes, half-press the shutter to close the menu, release it and wait five seconds after writing finishes. Take a short burst of about three photos. After writing finishes, note the new rows in numerical order and compare the count with playback. One RAW+JPEG pair is a single exposure.
5. Return to single drive. After another five seconds idle, take one more photo. Check for **Lumix** again. If there was no substitution, record that outcome without extending the burst. Use left and right to browse older and newer results. Fn2 goes back.
6. If the first series went well, repeat at Standard. Note the first and last numbers of each series. Leave grain Off when done. Review or read the results before switching the camera off.

**There is no arming step.** The log fills while Lumix is active. Manually selecting Rough or disabling grain removes the observed hook, so neither provides a reference timing. Previous rows remain until overwritten or NOVA restarts. Session numbers are independent of JPEG filenames and the shutter counter.

## Reading a row

| Result | Decision at the start of this shot |
| --- | --- |
| Lumix | NOVA applied Lumix grain to luma. |
| Rough / queue | NOVA kept the Rough result because requests were ahead of processing. |
| Rough / hold | The worker caught up but the required idle interval had not elapsed. |
| Native | The request did not carry NOVA's forced-effect flag. This is separate from the automatic Rough fallback. |

A Lumix row followed by **Rough / queue** identifies the first visible substitution. **Rough / hold** can persist for subsequent shots. Recovery requires 1,500 ms between the end of the last band and the decision for the next shot. This is an internal interval. Shutter cadence alone cannot predict the result.

| Column in ms | Included time |
| --- | --- |
| Span | Entry to the first band before native blending through the end of the last band, including gaps. |
| Work | Sum of all band intervals inside the worker. Includes native blending and any time suspended within each interval. |
| Extra | Portion of Work after native blending through the end of each Lumix band. Includes grain, chroma copy and cache operations. Zero for native results. |

Do not add the columns. **Span − Work** approximates the gaps between bands. **Extra** is already part of Work. The firmware clock has millisecond resolution. Zero is a valid observation. Focus, full encoding and card write latency, and readiness for another exposure are outside the measurement.

**Incomplete log** means the worker refused a request, the geometry or level changed mid-shot, or it could not establish a complete image. Suspect measurements are discarded. The warning remains until restart. Avoid assigning rows to individual files when the counts disagree. **Last 16** indicates that earlier records have been overwritten.

## Software checks

From `developer/`, with the [1.3 build environment](build-13.md) active and fresh output names. Skip `fetch` if the six verified inputs are already present.

```sh
python3 -m pip install -r requirements-arm.txt -r requirements-fw13.txt
make -j2 CC=clang ram-test ram-unicorn
python3 -I tools/port13/gx80_lab.py fetch
python3 -I tools/port13/gx80_lab.py build grain-ram --ram
python3 host/test_grain_payload.py out/gx80-fw13/grain-ram
python3 host/test_grain_timing.py out/gx80-fw13/grain-ram
python3 host/test_ram_payload.py out/gx80-fw13/grain-ram
python3 host/test_restore_payload.py out/gx80-fw13/grain-ram
```

The [ARM test](../../developer/host/test_grain_timing.py) runs the linked component with simulated firmware calls. One two-band example advances the clock by 7 ms for native blending and 11 ms for the extra stage per band, with a 13 ms gap. Expected results are 49 ms span, 36 ms work and 22 ms extra even across clock wrap. It also checks all three levels, recovery at 1,500 ms, playback, invalid layouts, 40 consecutive shots and restart. The [menu tests](../../developer/host/test_ram.py) separately exercise review, torn reads and close. Actual durations and correspondence with physical shots need a GX80.

The [checks for 488dfc1](https://github.com/lpla/nova/actions/runs/53189893725) passed on Linux with LLVM 18. The first attempt failed because the compiler emitted a call to `__aeabi_memclr8` when clearing an empty record. The [fix](https://github.com/lpla/nova/commit/488dfc124ad72de6534d63696df2827cccaea54f) uses the platform's `p_memset` and preserves the memory limits without adding runtime libraries.

## Optional Mac readout

Keep the camera powered on. Wait for writes to finish and close the menus. Plug the data cable directly into the Mac. Leave the webcam off. With the [USB reader dependency](ram.md#host-operation) installed, use the exact output folder of the installed build. Different toolchains can place the header at different addresses.

```sh
python3 host/grain_monitor.py --usb out/gx80-fw13/grain-ram
```

The [reader](../../developer/host/grain_monitor.py) requests only the 512-byte header. It does not scan for addresses, start video, read images, write to the card or reset the USB port. Its JSON shows `bands`, `span_ms`, `work_ms` and `extra_ms` in capture order. `overwritten` counts displaced records and `incomplete` flags discarded measurements. A changing series, a restart or failure to collect a complete window stops the read. Stop shooting and check the display before retrying. On-camera review works independently of the Mac.
