# GX80 finder scaling on firmware 1.3

[Español](finder.es.md) · [Shooting checks](shooting.md) · [Building 1.3](build-13.md)

**Interface → Live view → Scale finder** is experimental. It starts off at each boot, including a warm restart that retains RAM. It leaves film, LUT, aspect ratio and Panasonic display settings alone. For critical framing, use the rear LCD until you have checked your finder style and aspect ratio.

## What changes

The operator reproduced [upstream #55](https://github.com/frxncyyy/nova/issues/55) with NOVA's classic home screen. The complete menu sat in the top left. Changing Panasonic's finder style shrank the live image while the menu remained in place. The status chip was legible.

* The menu keeps its 720 × 480 layout. The [renderer](../../developer/src/fw.c) maps each 2 × 2 block to 3 × 3 in the finder. This gives a 1080 × 720 menu with transparent 100-pixel side strips. The rear LCD keeps its original coordinates and the chip keeps its size.
* [Framing guides](../../developer/src/ovl.c) follow the picture. In the style with information over the image, the model puts a 960 × 720 picture at x = 160 for 4:3. Its 90% action safe area runs from (208, 36) to (1072, 684), end exclusive. Simulated widths for 3:2, 16:9 and 1:1 are 1080, 1280 and 720. Gaps over native controls are intentional.
* With scaling enabled, finder guides, safe area and shading are hidden for the reduced picture style, movie mode or recording. Those crops still need calibration. The menu remains centred in either style. The red recording frame follows the surface edge. This experiment excludes HDMI.

## Baseline on a GX80

An eyepiece photo in 4:3 placed the old menu's lower right corner about 59% across and 67% down the **live picture**, excluding the black side bars. Drawing 720 × 480 from the origin of a 1280 × 720 surface predicts 58.3% and 66.7%. Perspective and optics limit the precision.

With the [previous diagnostic](https://github.com/lpla/nova/commit/0269469e2c9f7e187884bc36840041960a9003a1), four separate USB observations found that the buffer index and scan-out address agreed in all 443 samples. Both buffers were seen. The first run captured only the LCD. Separate readings distinguished the finder with NOVA open from rear live view. A visual check of the full-height Panasonic image established the style value as 1. Identify it by the image, as the order of icons caused confusion during testing.

For that finder style, seven distinct menu frame numbers gave draw times of 74–84 ms, median 79 ms. The final observation showed five acquisitions, five releases, no timeout and a maximum release time of 81 ms. These are counter snapshots. Neither the sample interval nor NOVA's draw time measures the panel scan rate.

## First scaling trial on one GX80

With the [632,928-byte diagnostic](https://github.com/lpla/nova/commit/4a83e91ddc78f374254ec4ae3b02e06c2c4fce91), the operator confirmed a centred classic home screen in the finder and a full rear LCD on return. Opening directly in the finder, scrolling Tools, closing and cleaning both displays worked. With the full-height 4:3 image, the 90% action safe area and 2.39:1 lines were centred. Hiding Panasonic information with DISP restored the line segments that overlapped its icons.

| Finder home screen, ten bands | Previous | Scaling on |
| --- | ---: | ---: |
| Distinct redraws sampled | 7 | 7 |
| Total time, median (range) | 79 ms (74–84) | 76 ms (70–82) |
| Median conversion and presentation | 11 ms | 23 ms |
| Median cache cleaning | 2 ms | 4 ms |

Presentation cost increased. Generating the content took less time in the second sample. Two short series on separate boots cannot establish a speedup. Stage medians are calculated independently.

The actual surface record reported 1280 × 720 and a stride of 5,120 bytes in all 28 finder and 27 LCD samples. Every sample matched the active buffer. The isolated final release took 60 ms including 22 ms for the copy. Eleven acquisitions and eleven releases showed no address mismatch or dead-task recovery. **One of the first ten releases triggered fallback cleanup.** The counter recorded that event without measuring its duration. The maximum of 143 ms covers only normal releases. The measured version did not identify which output or event preceded the timeout.

NOVA's own indicator could also interrupt a guide. In ARM, “Doc Chrome” and the left edge of the 90% safe area both started at x = 208. The [follow-up](https://github.com/lpla/nova/commit/75c89171cba6b1bf25a44d8cdc45c67097a7cceb) moves the indicator away from active segments on guide changes, leaving colour settings and the native pixel guard intact. Future timeouts record the release number, eye flag, extended footprint, request type and elapsed time.

## Retest with the indicator fix

On the same GX80 with the 632,688-byte diagnostic, “Doc Chrome” appeared near the top left of the finder without interrupting the left edge of the 90% safe area. On the LCD it appeared closer to the centre, above the level gauge. The chip keeps its size and looks for a free position in each layout. To distinguish native control protection from a missing line, compare the same view with and without information using a brief press of DISP.

The operator confirmed the label was legible. With guides off, the operator twice opened on the LCD, moved to the finder, closed there with a half-press and returned to the LCD. The diagnostic counted three acquisitions and three releases on that boot. The final release took 70 ms including a 22 ms copy, and the maximum was also 70 ms. All 26 consecutive idle samples showed the menu closed, the extended footprint released, the expected front buffer, zero ownership violations and zero timeouts. The previous fallback did not recur in this short run. Its cause is still open.

Finally the operator reviewed and magnified an existing photo, returned to live view and power-cycled with scaling enabled. Playback, magnification and live view worked normally. **Scale finder** returned to Off automatically. New capture and panel refresh rate were outside this trial.

## Memory and refresh

The two OSD buffers begin at `0x0564cd00` and `0x059d0d00`. Each occupies 3,686,400 bytes at 5,120 bytes per row. The second ends just before `0x05d54d00`. Scaling reuses the 720 × 48 × 4 = 138,240-byte band. It needs no additional framebuffer or pool lease.

| macOS with LLVM 23.1.8 | SD component | Space before restart journal | FAR free | NOVA.BIN headroom |
| --- | ---: | ---: | ---: | ---: |
| First version, standard | 623,444 B | 105,984 B | 1,904 B | 58,368 B |
| First version, RAM diagnostic | 632,928 B | 95,744 B | 1,904 B | 47,616 B |
| Indicator fix, standard | 623,204 B | 106,496 B | 1,904 B | 58,368 B |
| Indicator fix, RAM diagnostic | 632,688 B | 95,744 B | 1,904 B | 48,128 B |

Two builds per profile at [4a83e91](https://github.com/lpla/nova/commit/4a83e91ddc78f374254ec4ae3b02e06c2c4fce91) and two at [75c8917](https://github.com/lpla/nova/commit/75c89171cba6b1bf25a44d8cdc45c67097a7cceb) matched within each pair in binary, symbols, report and all 703 rewrites. Allowing 26,100 bytes for the test language block leaves 69,644 bytes before the journal in the diagnostic SD component. These are independent linker limits. Free memory in Panasonic's allocator is a separate measurement.

[Display ownership](../../developer/src/disp.c) checks the surface record, buffer pair, index, active address and ownership before projecting a band. The indicator revision also verifies width, height and stride before scaling. A screen change triggers a full repaint on the next menu iteration even when the band hashes match. Each finder band occupies 72 rows. Partial updates clean only the rows sent. The existing once-per-second precautionary redraw remains. The return to the LCD clears the extended area. Normal release copies the complete Panasonic frame back into the released buffer. Timeout and restart cleanup require the expected surface to be current.

## Closing while switching from finder to LCD

[Clock fix](https://github.com/lpla/nova/commit/99d221bea756a4d5544376a090b50c024ea96e0c). The task samples the clock at the start of the loop, processes keys and requests release with a fresh timestamp. It then checks the deadline with the first sample. When the request was just 1 ms newer, the unsigned difference was 4,294,967,295 ms. The previous code cleared the screen immediately. This reproduces on ARM for both ordinary close and hand-over to a native screen.

The poll now ignores intervals of half the 32-bit clock range or more. The next poll checks again. This assumes a request completes within 24.9 days. The 1,500 ms deadline and buffer sizes are unchanged.

On both linked 1.3 ARM profiles, a present at 1,499 ms completes a single release, even when the 32-bit clock wraps during the wait. With no present by 1,500 ms, NOVA clears the extended surface even though the sensor now reports LCD. A late present at 1,501 ms leaves the other buffer intact and does not count a second release. The emulator supplies these clock values.

A stale tick could explain the camera fallback. That build lacked the elapsed-time field needed to confirm this. Hardware testing of the clock fix is pending. For follow-up, separate LCD, finder and finder-to-LCD closures. Compare × and half-press, with scaling on and off where applicable. Record releases, timeouts and the maximum normal release delay for each series.

## Reproducing the checks

From `developer/`, after [building both profiles](build-13.md), use the CI directory names below or substitute your own.

```sh
for profile in first ram-a; do
  python3 host/test_finder_payload.py "out/gx80-fw13/$profile"
  python3 host/test_hud_payload.py "out/gx80-fw13/$profile"
  python3 host/test_restore_payload.py "out/gx80-fw13/$profile"
done
```

[Unicorn](../../developer/host/test_finder_payload.py) runs the linked ARM program with deterministic test bands and synthetic memory. It compares every pixel including zero-alpha colours and checks guards and the neighbouring buffer. Cases include both styles, zero unchanged bands sent, three changed bands, mid-frame interruption, mismatched scan-out, screen changes, hand-back, timeout, warm restart and native controls. The [guide suite](../../developer/host/test_hud_payload.py) exercises 540 combinations per profile across four aspect ratios, nine guide settings, three safe area settings and five display states in sequence. GPU behaviour, physical timings, power and optics require the camera.

1. In P or A with single drive, USB, Wi-Fi and HDMI disconnected, set 4:3 and the finder style with information over the full-height image. Enable **Scale finder** on the LCD. Return to the home screen and bring your eye to the finder and back. Check the four edges, close icon and footer. Half-press to close.
2. Open NOVA directly in the finder. Navigate and return. Check the right and bottom edges after closing. Alternate with the rear LCD. Stop on warnings, a persistent black display or loss of control.
3. If all guides are off, try **Overlays → Safe area → 90% (action)** alone and then with **Frame guide → 2.39:1**. Compare margins with the 4:3 picture. Restore the initial settings and check that all lines disappear.
4. If responsive, check playback, magnification and return to live view. Restart without pressing DISP and verify that the option is off again. To revert earlier, switch it off on the LCD.
