# Grain timing on the GX80 1.3

[Español](grain-timing.es.md) · [Shooting checks](shooting.md) · [RAM monitor](ram.md) · [Lab guide](../../GX80-LAB.md)

**Tools → Grain timing** retains the last 16 complete processing passes observed by the Lumix grain worker in the optional `--ram` build, newest first. Review them without a cable. **Each row describes one processing pass.** Start with an isolated exposure to check how many passes it produces.

![Simulated ARM pass history with image area](grain-timing.png)

*The screenshot shows synthetic sizes and timings. See the separate camera observations below.*

## After a restart

NOVA remembers the selection and leaves still grain inactive on startup. The [revised menu](https://github.com/lpla/nova/commit/671c6ee3810a8f82ea0e08d85839089451a43ba8) shows **Inactive (SET)** under **Fine tuning → Grain (photos)** for a nonzero level awaiting activation. Press SET to open the picker. Check the highlighted setting and press SET again to activate it. Opening the picker and leaving with Fn2 keeps it inactive. An effective level of Off needs no confirmation. The saved format is unchanged.

![Fine tuning after a simulated restart in ARM](grain-inactive.png)

On the first diagnostic image the saved level is shown even when inactive. Confirming the same value does nothing. Change Off to Low to enable it. Loading a film manually can also enable the effect. Check the enlarged JPEG. Live view cannot show still grain.

## First check without USB

1. Start in P without holding DISP. Use single drive and a fixed scene. Keep the same film, framing, format, size and quality. Start in RAW+JPEG with Live LUT and video texture off. Portra 400 at 60% matches earlier checks.
2. Select Lumix in **Fine tuning** and activate **Grain (photos) → Low**. Note the top ID in the history, or zero when empty. Close the menu, release the shutter and wait five seconds.
3. Take **exactly one photo**. Wait for writes to finish. Record all new rows in ascending order, including MP, level, decision and times. One RAW+JPEG pair counts as one exposure. Stop if no pass appears, a warning appears or the camera stops responding. If you see several passes, repeat the isolated shot after five idle seconds. Compare pass counts, sizes and order. If they vary or the passes cannot be distinguished, keep the individual results and stop the trial.
4. Use the latest isolated shot as the reference. Check that the reference, burst and recovery can fit within 16 rows. Wait at least five seconds after writing finishes, then shoot a short burst of about three photos. Count the exposures in playback. Note the new passes. Avoid extending the burst to force a change.
5. Return to single drive. After five idle seconds, take one more photo and check whether Lumix returns. Use left and right to browse and Fn2 to leave. Do not press SET on the RAM monitor. Review the data before powering off. Leave grain Off when done.
6. To isolate the effect of format, compare isolated RAW+JPEG and JPEG-only shots with the same size and framing. Restore the original quality setting afterwards. Take a new reference after changing format, size or level.

## Reading a row

**MP** is the width times the height of the processed image, rounded to the nearest tenth of a megapixel. A dash indicates missing area data. This helps distinguish passes of different sizes. The destination of each image is unknown. IDs restart with NOVA and are independent of the shutter counter and JPEG filenames.

| Result | Decision at the start of this pass |
| --- | --- |
| Lumix | NOVA applied Lumix grain to luma. |
| Rough / queue | The worker kept Rough because more requests were pending than passes started. |
| Rough / hold | The worker caught up but the required idle interval had not elapsed. |
| Native | The request did not carry NOVA's forced-effect flag. Treat it separately. |

The first **Rough / queue** row identifies the first visible backlog substitution. **Rough / hold** can persist for subsequent passes. Recovery requires at least 1,500 ms between the end of the last band and the next pass decision. Shutter cadence alone cannot predict it.

| Column in ms | Included time |
| --- | --- |
| Span | Entry to the first band before native blending through the end of the last band, including gaps. |
| Work | Sum of all band intervals inside the worker. Includes native blending and time suspended within each interval. |
| Extra | Portion of Work after native blending through the end of each Lumix band. Includes grain, chroma copy and cache operations. Zero for native results. |

**Extra is already part of Work.** Span minus Work approximates the gaps between bands. The clock has millisecond resolution. Zero is valid. For a confirmed isolated exposure, sum the Work values across its passes and separately sum the Extra values. Do not sum the spans to estimate shutter latency. Inter-pass gaps, focusing, parts of encoding and writing, and readiness for the next shot are outside the measurement.

The log fills automatically while Lumix is active. Manual Rough and Off produce no rows. **Last 16** indicates that earlier records have been overwritten. **Incomplete log** persists until restart if a request was rejected, the geometry or level changed mid-pass or a measurement was lost. Avoid attributing such rows to individual captures.

## GX80 observations

The first diagnostic [488dfc1](https://github.com/lpla/nova/commit/488dfc124ad72de6534d63696df2827cccaea54f) showed two rows after a RAW+JPEG test. The operator reported a power cycle and apparently inactive grain until changing its settings. Keep the later readout separate. Both USB rows had two bands and the history showed no loss.

| Observation | Pass | Result | Span | Work | Extra |
| --- | --- | --- | ---: | ---: | ---: |
| LCD | 1 | Lumix Low | 2396 | 2320 | 2000 |
| LCD | 2 | Lumix Low | 425 | 410 | 352 |
| USB header | 1 | Lumix Low | 2398 | 2321 | 1999 |
| USB header | 2 | Lumix Low | 435 | 414 | 352 |

The exact exposure count and image sizes could not be established in that first trial.

### Two isolated RAW+JPEG exposures

With [9fc11a2](https://github.com/lpla/nova/commit/9fc11a2b1d1c00075b4e122007e325de60dfe56b) the operator took exactly one photo and saw two Lumix Low rows. The subsequent counter read recovered both complete passes, with two bands each. A second isolated exposure produced rows 3 and 4 with the same sizes, order and effect.

| Pass of the first exposure | MP | Result | Span (ms) | Work (ms) | Extra (ms) |
| ---: | ---: | --- | ---: | ---: | ---: |
| 1 | 15.8 | Lumix Low | 2397 | 2320 | 1999 |
| 2 | 2.8 | Lumix Low | 433 | 415 | 352 |

The first exposure accumulated **2,735 ms of Work**, including **2,351 ms of Extra** (86%). The inter-pass gap and time to the next shot remain unknown. The two sizes cannot identify a destination file or preview. Repeat the reference whenever settings change. Confirming the saved grain level after restart still needs a dedicated hardware check.

### Three-shot burst and subsequent single exposure

The operator confirmed three burst exposures and one separate shot afterwards. The L/M/H drive speed is unknown. A second USB read retained all 12 passes, including both passes of the first exposure, with no gaps or overwrites. Each of the six exposures followed the same 15.8 MP then 2.8 MP pattern with two bands per pass. The report used passes 3 and 4 as the reference and the operator's burst count.

| Exposure | Passes | Result on both passes | Work (ms) | Extra (ms) |
| --- | --- | --- | ---: | ---: |
| Second reference | 3–4 | Lumix Low | 2737 | 2353 |
| Burst 1 | 5–6 | Lumix Low | 2730 | 2351 |
| Burst 2 | 7–8 | Lumix Low | 2736 | 2351 |
| Burst 3 | 9–10 | Lumix Low | 2737 | 2352 |
| Subsequent single | 11–12 | Lumix Low | 2737 | 2352 |

**No Rough substitution occurred in this series.** Recovery from Rough to Lumix remains untested on the camera. The burst accumulated 8,203 ms of Work, including 7,054 ms of Extra. These values do not measure burst duration or buffer drain time.

In an [ARM test](../../developer/host/test_grain_timing.py) with six two-band passes, the worker kept Lumix when all three simulated requests were visible at the first decision after an idle interval. When the worker saw one request at first and two more before the second pass, it switched to Rough on that second pass. The physical log does not include request counts. The test illustrates why burst length alone cannot predict a substitution.

## Optional Mac readout

Keep the camera powered on. Wait for writes to finish and close the menus. Plug the data cable directly into the Mac. Leave the webcam off. From `developer/`, with [libusb](ram.md#host-operation) available, use the exact output folder of the installed build. The example uses the folder from the commands below. Choose a fresh file for each series.

```sh
python3 host/grain_monitor.py --usb out/gx80-fw13/grain-ram > grain-run.json
```

The [reader](../../developer/host/grain_monitor.py) requests only the 512-byte header. It does not scan for addresses, start video, read images, write to the card or reset the port. It refuses changing or incomplete windows. The compatibility key `shots` contains **passes** with `mp`, `bands`, `span_ms`, `work_ms` and `extra_ms`. On the first diagnostic `mp` is null. `overwritten` counts displaced records and `incomplete` flags discarded measurements.

The [offline report](../../developer/host/grain_report.py) takes the first and last pass IDs of a confirmed single reference exposure. In the series above the second reference produced passes 3 and 4, followed by three burst exposures and one recovery exposure.

```sh
python3 host/grain_report.py grain-run.json --reference 3 4 --burst 3
```

Substitute the observed IDs and counts. Use the same ID twice for a one-pass reference. Omit `--burst` if the log ends at the reference. A burst requires the revision with MP. The report requires consistent strength, the same ordered sizes and band counts, and a count consistent with playback. If a check fails, keep the ungrouped rows. `first_rough` identifies the first substitution within the inferred burst. Inspect the individual passes for mixed results within an exposure. This grouping cannot identify files.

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

The [ARM test](../../developer/host/test_grain_timing.py) runs the linked component with simulated firmware calls. One example advances the clock by 7 ms for native blending and 11 ms for the extra stage per band, with a 13 ms gap. Expected results are 49 ms span, 36 ms work and 22 ms extra even across clock wrap. A second example injects timings matching both LCD rows while holding the request counter constant. This shows why repeated counter values cannot reliably group passes. The [menu tests](../../developer/host/test_ram.py) exercise review, torn reads and a synthetic change between passes within one exposure.

The [first linker fix](https://github.com/lpla/nova/commit/488dfc124ad72de6534d63696df2827cccaea54f) uses `p_memset` to avoid an unresolved `__aeabi_memclr8` on LLVM 18. With the new MP column the [Linux build](https://github.com/lpla/nova/actions/runs/53192156092) had 25,600 bytes left before the journal in NOVA.BIN. The Spanish block requires 26,100. [Revision 9fc11a2](https://github.com/lpla/nova/actions/runs/53192364919) also compiles `ui.c` with `-Os` in the diagnostic profile, leaving 30,208 bytes on Linux. Memory checks and image processing optimisation are unchanged.
