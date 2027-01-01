# GX80 1.3 · Display release and webcam recovery

[Español](restoration.es.md) · [Lab guide](../../GX80-LAB.md) · [Earlier camera measurements](ram.md) · [ARM tests](../../developer/host/test_restore_payload.py)

**Experimental.** One GX80 running the new diagnostic build passed ordinary screen, shutter and webcam stop checks. The rare display race and the two recovery stages have only been exercised in ARM emulation. No three-minute USB trial has completed yet.

## What changed

1. **Closing the menu.** [Andrea Faggin's PR #47](https://github.com/frxncyyy/nova/pull/47), applied in [b1d7d0e](https://github.com/lpla/nova/commit/b1d7d0e), protects the display handoff. If the GUI finishes while the NOVA task is asleep, the task skips the second clear and release count. If the GUI never presents a frame, the task can still clear all 480 rows of its own buffer after 1,500 ms.
2. **Stopping video.** [PR #48 by the same author](https://github.com/frxncyyy/nova/pull/48), applied in [2cd430b](https://github.com/lpla/nova/commit/2cd430b), retains the information needed to undo the virtual display and 1080p overrides on stop. Stage three of recovery reapplies only the changes the camera has already undone. Stop preserves unrelated changes.
3. **Restarting the encoder.** During the deliberate 300 ms pause in stage two, routine polling could mistake the pause for an unexpected stop. The [fork fix](https://github.com/lpla/nova/commit/df9cc3b) lets recovery issue the start. If the encoder is slow to acknowledge it, subsequent retries respect the existing two-second delay. Unexpected stops outside the pause still trigger a restart.

## Reproduce without a camera

From `developer/`, prepare the [1.3 build environment](build-13.md) and run `fetch` once for the six pinned inputs. Pick fresh output names on subsequent runs. The builder reads committed sources. Once the dependencies and inputs are present, builds and tests work offline.

```sh
python3 -m pip install --only-binary=:all: -r requirements-arm.txt -r requirements-fw13.txt
python3 -I tools/port13/gx80_lab.py build restore-normal
python3 -I tools/port13/gx80_lab.py build restore-ram --ram
python3 host/test_restore_payload.py out/gx80-fw13/restore-normal
python3 host/test_restore_payload.py out/gx80-fw13/restore-ram
python3 host/test_ram_payload.py out/gx80-fw13/restore-ram
```

Each `test_restore_payload.py` run uses `payload.arm`, `payload.sym` and `report.json` from one build directory. The [virtual machine](../../developer/host/payload_vm.py) checks the image digest, return address and stack. The symbol map stays on the computer. These tests run without USB and do not boot Panasonic firmware.

- **Two display tests.** Advance the clock to just before the deadline and then to the deadline. Run the real `disp_swap_post` during the wait inside `disp_poll` in one case and let the wait expire in the other. Count clears, cache flushes, HUD invalidations and releases.
- **Twelve webcam tests.** Deliver synthetic data through a callback, then stop delivering frames to trigger the stall detector. Check encoder timing, the intermediate stopping state at 149 ms and idle at 150 ms. Cases include ordinary shutdown, reopening, all four combinations of previously reverted overrides, unrelated changes and delayed acknowledgement.
- **RAM monitor.** Also run all eight colour phases in the diagnostic build. The webcam test checks that this build skips the stall log and intercepts the normal build's write in the emulator.

The test controls time and peripheral states. It cannot model the Mac USB driver, electrical link, real GPU timing, cross-core scheduling or JPEGs from the sensor.

## Regression results

The same 14 cases ran against each linked build on the Mac. The first row uses the original code with a symbol map for the test runner. Each row includes the preceding changes.

| Code | Standard | RAM monitor |
| --- | ---: | ---: |
| `c1354f6` | 5/14 | 5/14 |
| + #47 | 6/14 | 6/14 |
| + #48 | 11/14 | 11/14 |
| + encoder restart fix | 14/14 | 14/14 |

The [standalone fix](https://github.com/lpla/nova/tree/fix/webcam-encoder-restart) includes four ARM checks that can be run with LLVM, LLD and Unicorn directly on the upstream code with the fix. See [standalone branches](../../GX80-LAB.md#standalone-fixes).

## Distinguishing a sequence gap from a disconnect

Run the [seven reader checks](../../developer/host/test_stream_timing.py) from `developer/`. They use NOVA's Python `Ring.frames` with a synthetic three-slot producer and a controlled clock.

```sh
python3 host/test_stream_timing.py -v
```

At 30 Hz, a 100 ms delay in the consumer, a RAM query, header polling or keep-alive can all produce the same jump from 815 to 818 in 127 ms. In all four models frames 819–821 then arrive. A slow payload read instead lets a slot be overwritten and the reader rejects that frame. Each scenario produces identical sequence numbers and counters with and without timing enabled. These examples show why the two observed timestamps cannot identify the cause.

[StreamTiming](../../developer/host/stream_timing.py) is opt-in. Wrap one single-threaded diagnostic client in `watch(camera)` before creating its iterator, call `next_frame(iterator)` for each delivery and use `report()` after stop. It sends no requests on its own. Each entry contains an operation, sequence number, start offset and duration in microseconds. The trace keeps the last 96 events, up to 96 around the first gap and the last 32 operations of at least 40 ms. It retains no frame contents. Consumer and reader intervals include sub-operations such as RAM queries and header reads. Do not add them together.

`GapWindow` lets a test client observe at most three subsequent frames or 500 ms after one forward jump, checked between synchronous calls. It cannot interrupt a pending USB call. A gap still fails continuity. Stop on any second gap, overwritten slot, transport or camera error, low battery or stale telemetry. Check the original session deadline throughout. The ordinary webcam client is unchanged.

A [third trial on the old build](ram.md) supplied a different trace. In [the reader](../../webcam/engine/gx80cam.py), the same header can confirm the pending frame and select the next slot. A slow read of 976 followed by slow verification can leave 976 valid while 978 is already the newest. The reader delivers 976 and moves to 978. The RAM query after delivery happens after this header has been read.

The corresponding test uses three slots, a 30 Hz producer, a chosen publication phase and delays rounded to milliseconds. A 38 ms payload read and a 37 ms verification reproduce the observed 100 ms and 18 ms delivery intervals. Removing the subsequent 7 ms client delay still skips 977. Substituting either a 9 ms payload read or a 2 ms verification removes the gap in this model. The real device's slot timings were not recorded. These wall times include driver waits and scheduling delays on a heavily loaded host. They cannot establish which system was responsible.

The next test uses the [new diagnostic build's trace](ram.md). Between 552 and 554 the host spent 61.151 ms inside one header query, compared with 0.748 ms for the RAM query and 10.578 ms reading the next JPEG. In a model where that slow header was sampled before the delay, the reader delivers 554 after 84 ms and 555 after another 15 ms, matching the trace. Reducing the header delay to 1 ms in that model restores continuity. A real request can wait in the host, driver, connection or camera. This test does not locate the wait.

## Checks on a GX80

1. Start with a charged battery and no USB or HDMI. Open and dismiss NOVA, half-press the shutter, check playback, return to live view and take a RAW+JPEG pair before testing video.
2. In a separate trial, use a direct cable with the diagnostic monitor idle. Start without film or LUT. Check reception and a confirmed stop. Record sequence gaps, transport errors and memory counters separately.
3. Check EVF, LCD, playback and a fresh exposure afterwards. Once a full baseline run passes, repeat later with film, LUT and both. Stop on warnings or loss of control. Avoid forcing a physical disconnect or encoder stall.

The [previous camera trials](ram.md) include a disconnect and two separate sequence gaps. There is no evidence that either recovery stage was reached on the camera. The initial USB link loss remains unexplained.
