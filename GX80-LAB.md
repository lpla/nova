# NOVA GX80 lab

**[Guía en español](docs/gx80/README.es.md) · [Build for firmware 1.3](docs/gx80/build-13.md) · [Test history](https://github.com/lpla/nova/actions/workflows/gx80-simulator.yml?query=branch%3Alab%2Fgx80)**

This fork builds on [NOVA 1.0.0](https://github.com/frxncyyy/nova/tree/a9cc1b0e83dbb9e46ed2e8461c1ce703b6fa3fb1) and the GX80 Lab 2.1 development snapshot. Use [lab/gx80](https://github.com/lpla/nova/tree/lab/gx80) for development. The default branch, `main`, tracks upstream. **There is no camera release from this branch.** Keep lab outputs off your SD card.

| Goal | Start here | What you can establish |
| --- | --- | --- |
| Try the menu | [Desktop](#run-locally) | State changes, controls and saved choices on a virtual card |
| Check warm restart | [Journal and camera settings](docs/gx80/restart.md) | Repeated film changes and validated camera settings restores on both linked ARM profiles |
| Rehearse a shoot | [Shooting checks](docs/gx80/shooting.md) | Shutter and save interlocks, grain caveats and a RAW+JPEG test plan |
| Review a burst | [Grain timing](docs/gx80/grain-timing.md) | Processing time by pass, calibrated burst reports and Lumix to Rough changes in the optional diagnostic profile |
| Identify a zoom and a prime | [Lens D13](docs/gx80/lens.md) | Read-only model, range and mode checks in the 1.3 diagnostic build |
| Check the same behavior on ARM | [Unicorn](#arm-simulator) | The simulator code also runs as ARM instructions with simulated peripherals |
| Compile the camera component | [Firmware 1.3 build](docs/gx80/build-13.md) | The public inputs reproduce a checked mapping and a repeatable link for a given toolchain |
| Check display and webcam recovery | [Linked ARM tests](docs/gx80/restoration.md) | Display handoff, encoder restart timing and video state after stop in both 1.3 builds |
| Contribute a fix | [Independent branches](#standalone-fixes) and [review checklist](#reviewing-a-change) | A small reproduction and the relevant regression tests |

Both simulators work with generated LUTs, without a camera or firmware images. The browser controls are in Spanish. The simulated camera menu defaults to English. Follow [optional data setup](#optional-local-data) for the Spanish pack.

## Optional GX80 RAM monitor

The [diagnostic profile](docs/gx80/ram.md) measures the free total and largest block of pool 3 and records shelf allocations. The [Spanish walkthrough](docs/gx80/ram.es.md) shows the locally armed colour test. The Mac compares the same four preview states with and without webcam encoding. The standard image omits this profile. On one GX80, `b5c3f6c` preserved the largest free block through three home visits and completed the short colour test. A longer stream failed with a USB error after 635 received JPEGs. With the [display and webcam fixes](docs/gx80/restoration.md), the camera confirmed stop and returned to still capture after one skipped frame. Avoid relying on sustained webcam use.

## What to try

- In Film Simulation or Live LUT, press **F** in the browser or use the star to mark the highlighted item. Films and LUTs each have 48 slots, in the order you marked them.
- Open **Live LUT → Groups** or press **G** in the browser to jump directly to a group. In the full list, **Left** and **Right** on a LUT or a horizontal swipe across its row move between nonempty groups.
- Click a saved item to position the cursor. **DISP** previews the selection. Press **C** to alternate between the original color (A) and the trial (B). **SET** keeps the visible side. Confirming an already active row in the normal list turns it off.
- Check the two eight-entry histories, then restart. Changing the catalog can hide a missing or ambiguous item. Its position remains reserved. Card favorites follow the relative path. When the saved active table changes, NOVA asks for a fresh selection by leaving it off.
- Switch between the simulated zoom and prime at 25 mm, edit one recipe, save it and switch back. A film selected manually after the swap wins, even if the lens changed while the menu was open. The next lens change or restart can load a saved recipe again. The diagnostic build for 1.3 reads lens identity without applying recipes.

Try a reversible check in **Live LUT**. Mark a LUT without applying it. Preview it with **DISP**, then cancel. It should appear only in favorites. Confirm it with **SET** to add it to recent LUTs. Choose another one, then the first again. The first entry moves to the front without a duplicate. Turning the effect off keeps the history. A full favorites list requires removing a star before adding another. See the [library tests](developer/host/test_library.py) for card rescans, duplicate display names and failed reads.

## Card LUTs and readability

| Control | Expected behavior | Regression |
| --- | --- | --- |
| **Live LUT → Groups** | Card root, nonempty subfolders, then built-in groups. More than twelve groups use a scrolling list. Select a group to position the cursor. Press SET on a LUT to apply it. | [Directory tests](developer/host/test_card.py) |
| **Interface → Larger text** | Grow labels that fit, Live LUT details and settings help. Longer labels still fit beside values. | [ARM screenshot in Spanish](docs/gx80/large-type.png) |
| **Interface → High contrast** | Brighten secondary text independently. Both options default to off. | [UTF-8 tests](developer/host/test_utf8.c) |
| **Tools → Redundant saves** | Keep the old CFG and rotate two verified snapshots. | [Power loss tests](developer/host/test_saves.py) |

**Catalog limits.** The firmware sees short names. Use `LUTS/FILE.CUB` or `LUTS/ALPHA/FILE.CUB`. The root and up to six direct subfolders share 32 CUB entries. Each component uses at most eight visible ASCII characters before the extension. Avoid spaces, separators, `=` and wildcard characters. The first six eligible folders in ASCII order count toward the limit, including empty ones. Root files take priority. Hidden and system files, deeper levels and long names are skipped. The array fallback is limited to the entries that fit the directory workspace. The 16 root `LUT01.GX3` through `LUT16.GX3` slots are separate. A 376-entry catalog fits the 326-entry pack, two built-in tables, 16 GX3 and 32 CUB files. A larger custom pack can reduce the available card slots.

[Folders in the ARM simulator](docs/gx80/folder-groups.png) are synthetic. Browsing uses sorted indices, source labels and a 24-patch chart. Only nine CUB conversions are cached in the background with the menu closed. An uncached file may need explicit selection before a chart is available. The lab never reads photos for thumbnails. The two browser styles share the same film and LUT data.

**File identity.** Stars, recents and per-file bases continue to use paths. The current LUT additionally stores `lutstamp`, a 29-bit check of the unblended hardware table. A rescan or a restart clears a changed active LUT and its stale preview. A move or rename needs a new selection. A missing bookmark can return when the original path returns. The stamp ignores opacity, text-only edits and changes that quantize to the same table. Collisions remain possible. Older files lack the stamp until the next successful save. CUB input checks cover sizes, finite sample syntax, complete nondegenerate domains and sample count. GX3 requires GX3L v1, a 16-byte header, 2,187 six-bit values and an exact file length when the platform reports it. See [parser fixtures](developer/host/test_cube.c).

**Text.** Both menu styles wrap long words at code point boundaries and substitute `?` for an unsupported glyph. The tests exercise Latin accents, symbols, unspaced Chinese and four-byte characters at several widths. The lab includes no Chinese translation or CJK font pack. For optional font generation, `NOVA_NOTO_DIR` locates the Noto Sans and Noto Sans Symbols 2 TTF files. `NOVA_MATERIAL_FONT` is the full Material Symbols font path. The default Linux paths remain usable. Normal simulator and camera builds use the existing assets.

### Optional redundant settings

1. Start on a temporary card and save a setting normally. Enable **Tools → Redundant saves**, close the menu and wait for a verified write. [Tools shows elapsed time](docs/gx80/verified-save.png) since the last success in this session.
2. On first save NOVA creates `NVA80A.SAV` and `NVA80B.SAV`. On each later change it writes the inactive slot. Each has a `GXS` version 1 header, little-endian 32-bit sequence and length, the normal configuration body and a trailing 32-bit FNV-1a checksum. Startup validates records before applying them and falls back from the newest usable generation to the older one, then CFG and NEW. A recovered state does not trigger a rewrite by itself. The checksum detects accidental damage.
3. Keep the two slots together. While enabled, they take precedence over manual CFG edits. The previous `NOVA.CFG` and `NOVA.NEW` remain untouched. This fork leaves other implementations' `NOVA.SAV` alone. A foreign file under either reserved name blocks dual writes. A card change pauses dual writes until restart.
4. Disable the toggle and close the menu to export the current settings through verified NEW and CFG. Only then are the snapshots retired, older one first. To roll back to the original legacy files instead, stop the simulator and move **both** snapshots outside the virtual card before restarting. Preserve the entire directory before investigating a damaged card.
5. The automatic writer waits for the file gate and a closed menu. It makes at most three failed attempts per unchanged payload with two- and four-second delays. After fixing the cause, use **Tools → Retry save** or edit a setting. Unknown key/value lines outside reserved records have a 512-byte allowance. Overflow pauses saving. Neither mode guarantees survival of card-wide damage.

Run from `developer/` after building the two simulators. All inputs in these tests are synthetic and temporary.

```sh
python3 host/test_card.py
NOVA_TEST_ARM=1 python3 host/test_card.py
python3 host/test_saves.py
NOVA_TEST_ARM=1 python3 host/test_saves.py
```

## Compare films and LUTs

| Live LUT group index | Film preview in DISP |
| --- | --- |
| ![Ten nonempty groups with counts in the generated catalog](docs/gx80/lut-groups.png) | ![Category, manufacturer and selected film in the lower strip](docs/gx80/preview-film.png) |

These are simulator frames from a clean checkout. The generated pack has different group sizes from NOVA 1.0.0. The background in DISP is synthetic.

1. Open **Live LUT**. **Groups** sits below the chart. The browser also offers **Grupos** and **G**. The simulator sends the AF/AE key event on this screen. The physical button still needs testing on a GX80.
2. The index lists the entire catalog, including when you start in Favorites or Recent. Card files come first when present. Empty groups disappear. Amber marks the group under the cursor. **Back** preserves the current filter and position.
3. Tap **Negative colour** or use the arrows and **SET**. The full list opens at **Agfa Ultra 100** in the demo. Check that the applied LUT and the history are unchanged. Press **DISP** to try it, or **SET** to toggle that row.
4. In **DISP**, use **Left/Right** for neighbors and **Up/Down** for the previous or next group. Swipe up to advance and down to go back. Films remember your place in each category during the session. A full LUT list jumps to the first LUT in each group. Filtered LUT lists stay inside the filter. Exit DISP to reopen the index.
5. Press **Back** or **DISP** to recover the original film, variant, strength and overlaid LUT. **SET** on B accepts the trial and updates Recent. Dragging vertically from the confirmation strip used to act as a tap. It now leaves the preview open.

### Compare with the starting color

| A · Before opening DISP | B · Trial |
| --- | --- |
| ![Portra 400 variant 2 at 70% with Sepia at 80%](docs/gx80/compare-a.png) | ![Classic Chrome at 70% with Sepia still at 80%](docs/gx80/compare-b.png) |

1. Apply **Portra 400**. In **Fine-tune**, select variant 2 and 70% strength. In **Live LUT**, apply **Sepia** and set opacity to 80%. Highlight **Classic Chrome** in Film Simulation and press **DISP**. You start on B.
2. Press **C** in the browser or tap **Show A**. A includes the entire starting combination, even if a film and LUT were already active. The top strip shows the visible film or base, strength, variant number when nonzero, LUT and opacity. Film strength and LUT opacity are independent. Tap **Show B** to return. The simulator also accepts the AF/AE key event inside this preview. The physical mapping still needs a camera check.
3. Block the virtual card **after** loading B. Alternate twice. Both sides still work. Arrows always navigate from B. If loading another entry fails while viewing A, you keep A and the previous cursor. Unblock the card to try another entry.
4. **SET** or a tap in the center of the bottom strip keeps the visible side. On A it closes without adding B to Recent. **Back**, **DISP** or a half-press cancels from either side. Try this again from Live LUT with an active film.

The [regression tests](developer/host/test_library.py) check the composed tables, settings, history, file operations and V-Log film restoration. The simulator uses a static background. Compare the labels and computed tables here. Judge color on photographs separately.

**File reads.** Switching sides exchanges the two DISP backups and their cache information. It needs no additional full-size tables. For the chart, the active LUT is reused only when the index and input base match. In the simulator, changing Sepia from 100% to 90% to 80% went from two additional file opens to zero, with the same computed tables for each opacity. Changing to an uncached LUT still opens a file. Camera timing still needs a separate measurement.

The comparison draws on [Try Live](https://github.com/Elaina0510/nova/pull/1), [quick restore in #29](https://github.com/frxncyyy/nova/pull/29) and the [film indicator in the GX85 fork](https://github.com/frxncyyy/nova/issues/74). [Text size and contrast](https://github.com/frxncyyy/nova/issues/53) need checking in daylight. It is limited to DISP. The chart optimization builds on the opacity work in [#31](https://github.com/frxncyyy/nova/issues/31) and the caching idea in [A墨白’s port](https://github.com/zxy-10/lumix-gx85-by-xhs-amobai). This branch keeps only the active table and the existing preview backups.

**Try a failed read.** Choose the simulated 25 mm prime and open **Fine-tune → Film variant**. Block the virtual card under **Pruebas de tarjeta y apagado**, then press **Right** in the simulated menu. The previous scan, table and automatic recipe should remain active. Unblock the card and retry. A successful edit becomes manual. The [library tests](developer/host/test_library.py) also use a synthetic `.GX3` to check **Input base** in both directions. If the read fails, the previous base, film, LUT and saved settings survive. V-Log temporarily replaces the film on a successful change. Returning to camera style restores it.

This work follows [esmuz's navigation request](https://github.com/frxncyyy/nova/issues/56), the categories in [Elaina0510's proposal](https://github.com/frxncyyy/nova/pull/29) and [MajorTon23's DISP navigation](https://github.com/MajorTon23/nova/commit/bf8e902db8f3ab6432a27b9dc136265e890b4e74) from the [GX85 integration](https://github.com/frxncyyy/nova/issues/74). The grid, preview recovery and read checks use this branch's existing picker, history and color buffers.

## Film by lens

The demo starts with Classic Chrome on a simulated 12–32 mm zoom and Portra 400 on a simulated 25 mm prime. Both start at 80%. The zoom stays on Chrome when you turn it to 25 mm. A match needs the model name and both ends of the focal range. Identical models share a recipe.

1. Select the prime, change strength to 70% and warmth to +1. **Recuperar receta** restores the saved settings without changing lenses. In the simulated NOVA menu use **Fine-tune → Recall lens recipe** and close the menu.
2. Make the same adjustments and choose **Guardar receta** instead. This updates one of four bindings. Switch to the zoom, back to the prime, then restart. The prime should still be at 70% and +1.
3. Try another 25 mm prime. An unassigned lens keeps the current color. An active Live LUT also blocks automatic film selection. Turn it off before recalling a film recipe.

Automatic application waits for a stable identification in P or A with the menu closed. The [polling code](developer/src/rolls.c) requires at least four consistent samples across at least 600 ms. A gap over 450 ms resets sampling. It does not change exposure, focus or custom modes. Recall uses the same checks. A manual selection cancels a pending recall. **Desvincular** frees the current slot. Disabling **Receta por objetivo** leaves the visible color in place.

### Confirming a LUT over a lens recipe

In the simulator, select Gold 200 manually on the zoom. Switch to the prime, wait for Portra 400 and confirm Sepia in Live LUT. Set opacity to 80%, close the menu and wait for saving to finish. Restart with the prime and switch back to the zoom. Both views should retain **Portra 400 + Sepia at 80%**. Earlier versions restored Gold under Sepia after a restart.

Direct SET or accepting B in DISP confirms the visible combination. Preview, cancellation and accepting A leave the previous choice intact. Turning off Sepia leaves Portra visible for the session. Recall the zoom recipe to restore Classic Chrome. Only an explicit link updates a saved recipe. Gold remains the last manual choice.

The simulator stores an optional `lens_colour=v1,...` record for an explicitly confirmed normal-base LUT over an automatic film. It includes the film, variant and LUT identities, recipe adjustments and a checksum. The existing deferred writer and optional dual saves handle this record. A malformed record invalidates that copy before applying its settings. If the combination cannot be reconstructed, the LUT is dropped to prevent a different film from being used underneath it. V-Log replacements keep their existing behaviour.

The [recipe tests](developer/host/test_recipes.py) use disposable cards. This extension is simulator-only. The 1.3 camera still saves manual choices and does not apply automatic lens recipes. Keep simulated settings off physical cards.

## Run locally

Use Git, Make, Clang and Python 3.12. On macOS, the Xcode Command Line Tools provide the native compiler and Make. On Ubuntu 24.04 install `git make clang python3 python3-venv`. Start in a new directory. If you have already cloned the lab, skip the first command and enter your existing `developer/` directory.

```sh
git clone --branch lab/gx80 --single-branch https://github.com/lpla/nova.git nova-gx80-lab
cd nova-gx80-lab/developer
make -j2 CC=clang test
python3 host/desk.py --temporary
```

The test target builds the simulator and a synthetic pack. For a faster start, `make all` just builds them. The server opens a loopback URL. Use `--no-browser` and open the printed URL yourself if needed. Stop with **Ctrl+C** in the terminal. Closing the browser alone leaves the server running.

### ARM simulator

Follow the [platform setup](docs/gx80/build-13.md#start-with-a-clean-clone) through the LLVM `PATH` and virtual environment steps. Reuse an existing `.venv` if you already built 1.3. You can skip the 1.3 downloads and compilation for this test. From `developer/` run the following.

```sh
. .venv/bin/activate
python3 -m pip install --only-binary=:all: -r requirements-arm.txt
make -j2 CC=clang unicorn
python3 host/desk.py --arm --temporary
```

The ARM image built here is `out/arm-lab.bin`. It uses [Unicorn](developer/host/unicorn_lab.py) to execute the simulator. The older `make arm-check`, `arm-build` and `arm-test` targets belong to a different [1.2 research workflow](developer/host/arm_check.py) with extra inputs. They are unnecessary for these instructions.

### Virtual cards and recovery

- `--temporary` discards the virtual card when you stop the server. **Reiniciar** within the same session still reads it back.
- To keep changes between sessions, use `make run` for desktop or `make run-arm` for Unicorn. They store settings in `out/card-mac/` and `out/card-arm/` respectively, even on Linux. Only run one instance per persistent card.
- Close the simulated menu and let pending writes finish. The clock advances with actions. **Estado del simulador → Avanzar 1,5 s** advances it manually. **Reiniciar** waits for saving. **Apagar sin guardar y arrancar** drops pending edits and reads the last saved state.
- For a fault test, start with `--temporary`. Under **Pruebas de tarjeta y apagado**, select **Tarjeta virtual no disponible**, attempt another film, unblock the card and retry. A failed read should leave the old choice intact.
- By default, settings are written and checked in `NOVA.NEW` before updating `NOVA.CFG`. Startup tries the primary file first, then the recovery copy. If both are damaged, stop the server and keep the directory for diagnosis. Start a new temporary session, or move the whole virtual card aside before restarting. Avoid copying real card files into this directory. See the [recovery tests](developer/host/test_recipes.py).

### Optional local data

The generated colors are for checking transitions and table contents. Only `test_original_lut_pack` needs original data and skips when absent. Git ignores the following files. Keep them local.

| File | Input for the test suite |
| --- | --- |
| `out/NOVALUTS.BIN` | Import a local [NOVA 1.0.0](https://github.com/frxncyyy/nova/releases/tag/v1.0.0) archive with `python3 host/pack.py /path/to/release.zip`. The importer validates one 326-table pack. The simulator checks `out/` first, then `host/data/`, then the generated fixture. The optional original pack test checks the selected file against the release SHA-256. |
| `host/data/NOVALANG.BIN` | With Pillow from `requirements-arm.txt` and local [Noto fonts](https://github.com/notofonts/noto-fonts/tree/ffebf8c1ee449e544955a7e813c54f9b73848eac), run `python3 host/spanish.py /path/to/NotoSans-Regular.ttf /path/to/NotoSansSymbols2-Regular.ttf`. A few menus still use English strings. |

Restart the server after changing data. To reproduce the default CI setup without disturbing your virtual cards, use a fresh clone and omit these steps.

### Language file checks

The [language loader](developer/src/i18n.c) reads the complete version 1 directory and validates the selected block before publishing translations. It checks sorted IDs, offsets, UTF-8, string boundaries and all eight font packs. Each glyph must decode to its declared pixel count. The loader uses the existing arena. Both builds now compile `i18n.c` for size. No new file or conversion is required.

If opening or validating the file fails, NOVA keeps its built-in English and discards all supplemental glyphs. The language preference stays saved. Replace the damaged file from your backup with the camera off, then restart or switch away from that language and back. The loader does not re-read a failing file on every menu frame. A structurally valid but incorrect translation can still pass.

From `developer/`, run `make CC=clang out/test-language` and `./out/test-language`. Supply a local `NOVALANG.BIN` path as an optional argument to check its blocks. The [synthetic test](developer/host/test_language.c) covers every truncation of a 176-byte fixture and errors in the directory, text and glyphs. [The linked ARM test](developer/host/test_language_payload.py) loads a 26,100-byte Spanish fixture, exercises fallback and recovers after replacement. Run `python3 host/test_language_payload.py out/gx80-fw13/ram-a` and repeat with `first`. Use temporary files on the computer for fault tests. The checks do not measure startup time on the camera or validate other card formats.

## Standalone fixes

Each branch starts at upstream `a9cc1b0`. Run the listed command from `developer/` **on that branch** in a separate clone. The integrated lab exercises these paths in [library](developer/host/test_library.py), [card](developer/host/test_card.py) and [save](developer/host/test_saves.py) tests.

| Branch | Reproduction and expected behavior | Standalone test |
| --- | --- | --- |
| [fix/keep-active-lut](https://github.com/lpla/nova/tree/fix/keep-active-lut) | A short read of a second LUT leaves the first one active. Retry or turn it off. | `python3 host/test_lut_selection.py` |
| [fix/card-lut-rescan](https://github.com/lpla/nova/tree/fix/card-lut-rescan) | Two card files with identical screen labels stay distinct. Removing the active file restores the previous color. | `python3 host/test_lut_rescan.py` |
| [fix/lut-group-navigation](https://github.com/lpla/nova/tree/fix/lut-group-navigation) | Left on the first LUT in a group reaches the preceding nonempty group. Moving the cursor preserves the applied LUT. | `python3 host/test_lut_groups.py` |
| [fix/disp-drag](https://github.com/lpla/nova/tree/fix/disp-drag) | On upstream a vertical drag dismisses DISP. Keep it open while preserving taps and horizontal movement. The lab also supports vertical navigation. | `python3 host/test_disp_drag.py` |
| [fix/lut-base](https://github.com/lpla/nova/tree/fix/lut-base) | A short read during a switch to or from V-Log leaves the active card LUT, film and input base intact. | `python3 host/test_lut_base.py` |
| [fix/film-variant](https://github.com/lpla/nova/tree/fix/film-variant) | Reject incomplete scans, invalid samples and a variant that resolves to the canonical scan. Allow retry. | `python3 host/test_film_variant.py` |
| [fix/cube-validation](https://github.com/lpla/nova/tree/fix/cube-validation) | Reject bad domains, invalid sizes and malformed samples. Avoid shifting negative chroma values. | `cc -std=c11 -DCUBE_HOST -fsanitize=address,undefined -fno-sanitize-recover=all host/test_cube.c -o /tmp/nova-cube && /tmp/nova-cube` |
| [fix/gx3-validation](https://github.com/lpla/nova/tree/fix/gx3-validation) | Reject an unsupported GX3 version, extra bytes or out-of-range nodes, including a change after scanning. | `python3 host/test_gx3.py` |
| [fix/menu-utf8](https://github.com/lpla/nova/tree/fix/menu-utf8) | Truncate and wrap complete code points, even with no spaces or a truncated last character. | `cc -std=c11 -fsanitize=address,undefined host/test_utf8.c -o /tmp/nova-utf8 && /tmp/nova-utf8` |
| [fix/config-retries](https://github.com/lpla/nova/tree/fix/config-retries) | Retain a verified NEW after a failed CFG write, back off and stop retrying until the user intervenes. | `python3 host/test_config_retries.py` |
| [fix/pool-release](https://github.com/lpla/nova/tree/fix/pool-release) | Keep the lease outstanding if the pool refuses its return. Exercise the standard policy with a simulated failure. | `python3 host/test_pool_release.py` |
| [fix/webcam-encoder-restart](https://github.com/lpla/nova/tree/fix/webcam-encoder-restart) | Allow one restart after the full recovery pause. Check slow acknowledgement and unexpected stops with LLVM, LLD and Unicorn. | `python3 test/video/test_encoder_restart.py` |
| [fix/grain-status](https://github.com/lpla/nova/tree/fix/grain-status) | Changing grain level or type stays quiet on success. Exercise both video limit states, real rejection messages and a retry. | `python3 test/grain/test_grain_status.py` |
| [fix/about-firmware](https://github.com/lpla/nova/tree/fix/about-firmware) | About follows the selected build target, including the simulator. | `python3 host/test_about.py` |
| [fix/lang-block](https://github.com/lpla/nova/tree/fix/lang-block) | Reject incomplete language data and return to English with no stale glyphs. | `cc -std=c11 -fsanitize=address,undefined host/test_language.c -o /tmp/nova-language && /tmp/nova-language` |
| [fix/lumix-mono](https://github.com/lpla/nova/tree/fix/lumix-mono) | Keep the two [Lumix monochrome curves](docs/gx80/shooting.md#lumix-monochrome-curves) neutral at positive strength, including a manual tint and removal. | `python3 host/test_lumix_mono.py` |

The standalone host harnesses use synthetic inputs. The Python harnesses that compile the upstream simulator substitute host fences for ARM fences only in temporary sources. When testing several branches together, use GX3L version 1 in the older rescan and base fixtures. The pre-validation fixtures put zero in the version byte.

## Reviewing a change

1. Link the original report or design and describe the smallest failing case. Start from the intended target branch. Keep unrelated menu changes out of a focused fix.
2. Add a regression test next to [menu behavior](developer/host/test_regressions.py), [the HTTP bridge](developer/host/test_desk.py), [the browser](developer/host/test_ui.py), [the library](developer/host/test_library.py), [recipes](developer/host/test_recipes.py) or [the isolated reader](developer/host/test_reader.py). For storage changes cover a restart, a missing card and an interrupted write.
3. Run `make test` and `make unicorn`. For memory-sensitive changes also run `make CC=clang sanitize` locally. That target covers a subset on the host. Record optional data and skipped tests.
4. Commit locally and run the [two 1.3 builds](docs/gx80/build-13.md#build-twice-then-compare) for changes to camera sources. Review the output and both memory margins. The [workflow](.github/workflows/gx80-simulator.yml) checks pushes and pull requests targeting `lab/gx80`.
5. Include the commit, tool versions, steps, expected and actual behavior, results and remaining hardware questions. Use synthetic settings for reproductions. Keep dumps, binaries and personal card contents out of Git.

For the optional browser check, install `playwright` in the simulator virtual environment and run `python3 host/test_ui.py --chromium "/path/to/chrome"` with your existing Chromium or Chrome executable. Repeat with `--arm`. It uses a temporary card and checks G and C, the A/B button, a drag starting on SET, preview cancellation and a 390 px viewport. CI covers the HTTP bridge separately.

When updating these instructions, run `python3 tools/check_gx80_docs.py` in `developer/`. CI checks the local links, shell syntax and agreement between the English and Spanish commands. Try the steps in a new clone before changing the reference results.

## Still photography controls

**Field checks on one GX80 running 1.3.** With Live LUT off, Portra 400 at 60% looked the same before pausing and after restoring with Fn1. The paused JPEG looked different. Selecting Portra 400 and Classic Chrome recalled 60% and 80% respectively. The first Classic Chrome JPEG after restart matched the reference visually. Previewing Portra with DISP and cancelling with a half-press preserved the next shot's appearance and kept Classic Chrome first in Recents.

With **Hold Fn2 → Film Simulation**, tapping Fn2 opened Q.MENU once. Holding for about a second and releasing opened the film shelf. A half-press while holding Fn2 cancelled the gesture, and the next hold worked. Both actions survived restart. AF/AE and MENU/SET worked normally in Panasonic's interface. After switching the shortcut off, the operator checked Q.MENU, a RAW+JPEG shot, colour, playback zoom and the viewfinder. Actual latency and S9 behaviour remain unmeasured.

**Fn1 on the earlier 1.3 build.** With **Hold Fn1 → Recall film tuning**, a hold restored Classic Chrome from 60% to 80%. A later tap opened the Panasonic filter picker unexpectedly. In P or A, **Rec → Filter Settings → Filter Effect → OFF** cleared Expressive. With Hold Fn1 back at Off, Panasonic showed Post Focus under **Custom → Fn Button Set → Setting in REC mode** and a tap opened Post Focus. Re-enabling the shortcut reproduced the filter picker on the very first tap. Leave this shortcut off on older builds. See the [GX80 manual, p. 58](https://eww.pavc.panasonic.co.jp/dscoi/DMC-GX80/EG_EC_EF_EB/guideENG.pdf#page=58) and [filter controls, p. 190](https://eww.pavc.panasonic.co.jp/dscoi/DMC-GX80/EG_EC_EF_EB/guideENG.pdf#page=190).

**[Fn1 safeguard](https://github.com/lpla/nova/commit/0e07e0ed3b4701f0c27576716b483fe51eb6971d).** In 1.3 and the simulators, Hold Fn1 is read-only and off. Old `hold_fn1` values fall back to zero on load and the next save writes zero. The ARM test checks direct delivery of the original key samples. The reason for the different native menu remains unknown. Use the default Hold MENU to open NOVA. The older Fn1 menu-opening gesture has its own replay path and remains untested. The 1.2 profile retains its previous shortcut options.

**GX80 1.3 retest on [0269469](https://github.com/lpla/nova/commit/0269469e2c9f7e187884bc36840041960a9003a1).** Hold Fn1 stayed locked at Off and Hold Fn2 was off. Tapping Fn1 in live view opened Post Focus once. Fn1 on NOVA's classic home screen paused and restored Classic Chrome at 80%. The next live-view tap opened only Post Focus. This also worked after a restart before opening NOVA. The operator exited without enabling Post Focus and confirmed normal shooting, playback zoom and return to the viewfinder.

On the classic home screen, **Fn1** temporarily suspends the NOVA look, LUT, tone, mixer, grain and texture. Press it again to restore the selection. Favorites on the shelves and the saved configuration are unchanged. Restarting clears the pause. See the [Spanish field guide](docs/gx80/photo.es.md) for the procedure and test limits.

In Fine-tune, **Save film tuning** stores up to 16 explicit per-film presets. **Recall film tuning** discards temporary edits. Selecting a saved film or previewing it with DISP uses the stored strength, variant, film WB, shifts and contrast. Grain and Live LUT remain separate. Use [film_tuning.py](developer/tools/film_tuning.py) on copies of ordinary CFG files to transfer presets without overwriting existing files.

**Interface → Long presses** offers Fn2, Fn3 and Fn4 on 1.3. Hold for 55 scans and release in plain live view. A tap is replayed for eight scans on release. The menu combo and existing NOVA Fn A/B assignments take priority. Fn2 uses a known key mask. Identify Fn3/Fn4 twice and confirm with SET each boot. Their emulator signals are synthetic. Short MENU in S9 is now restricted to plain shooting. Try normal Panasonic SET in a submenu and check AF/AE before relying on any assignment.

**Interface → Compact colour chip** splits the existing status area between the shelf name and Live LUT, with the camera's battery bars. Enable the normal status chip first. Notes and Synchro Scan take priority. Active tone controls and the recording limit override retain the classic label. The [ARM preview](docs/gx80/compact-colour.png) uses a simulated background.

On one GX80 running 1.3, the operator saw Classic Chrome in yellow and three battery bars. The position changed in the viewfinder without covering Panasonic data. After magnified playback the label returned once. DISP worked with and without shooting information on both displays. Adding Bleach bypass showed “Classic Chr…” and “Bleach byp…” in separate colours beside the battery. Turning off the status chip removed the label. With the original settings restored, “Doc Chrome” returned for Classic Chrome at 80% with Live LUT off.

**With finder scaling off, use the rear LCD for NOVA framing guides.** In the viewfinder, the 2.39:1 lines and 90% safe area were confined to a small window and did not match the scene. The whole classic menu appeared in the upper left with live view around it, whether opened before or after switching to the finder. This persisted with the compact chip off. Panasonic's menu filled the finder. See [upstream #55](https://github.com/frxncyyy/nova/issues/55) and the [GX80 1.3 report for S9](https://github.com/frxncyyy/nova/issues/55#issuecomment-7890689846). The [linked ARM tests](developer/host/test_hud_payload.py) check indicator pixels, logical placement, visibility and guide cleanup. The original behaviour is the baseline for the opt-in correction below.

**Finder style comparison on 1.3 with 4:3 photos.** Switching Panasonic's **Custom → LVF Disp.Style** from the second option to the first reduced the live image. The operator saw no apparent change in NOVA's classic home screen, which occupied just over half the width and height from the top left. The 90% safe area alone remained displaced towards the top left in both styles. Restoring the second option and turning off the safe area cleared the lines from both displays. Leave **Monitor Disp. Style** unchanged during this check. See the [GX80 manual, p. 48](https://eww.pavc.panasonic.co.jp/dscoi/DMC-GX80/EG_EC_EF_EB/guideENG.pdf#page=48). The ARM checks cover LCD bounds and recovery in both finder styles across four simulated aspect ratios. The reduced live picture still needs calibration.

**Interface → Live view → Scale finder** is an experimental control for GX80 firmware 1.3. It resets to Off at startup. The classic menu appeared centred in the finder and filled the LCD again when the operator moved away. Opening directly in the finder, scrolling Tools and closing also worked on this camera. The full-height 4:3 picture passed visual checks for the 90% safe area and 2.39:1 guides. The follow-up moved “Doc Chrome” clear of the frame. One earlier fallback remains unexplained. A stale loop tick independently triggered immediate cleanup in ARM tests. The clock fix awaits a body test. All three releases on the follow-up took at most 70 ms. See the [finder guide](docs/gx80/finder.md) for picture bounds, limits, tests and hand-back timings.

**Interface → High quality playback** adapts [s3rcc's PR 51](https://github.com/frxncyyy/nova/pull/51) for 1.3 only. It defaults to off each boot. Only a matching two-image MPF preview is bypassed. The [linked tests](developer/host/test_playback_payload.py) cover marker selection and restoration with a simulated reader.

**Leave it off for fast review.** On one GX80 running 1.3, switching between the same landscape and portrait photos felt slightly slower with the option on. The operator could not reliably tell whether the image was sharper at 1×. Orientation, 4× zoom, panning, returning to 1× and selecting another photo from the thumbnail grid all worked. Turning the option off restored the original browsing speed without a reboot. There was no timing measurement or trace of which image the decoder used.

After enabling the option again, the operator took a single RAW+JPEG shot and checked playback at 1×, 4× and back at 1×. The camera powered down with the setting enabled. It was off again at the next boot.

**Photo recipe warning for builds before [0269469](https://github.com/lpla/nova/commit/0269469e2c9f7e187884bc36840041960a9003a1).** On a GX80 running 1.3, both single RAW+JPEG shots showed the next file number in NOVA. Avoid saving notes on those builds. Check any existing note against the actual scene. A later shot could match the wrong name and pass the exporter's file check. Existing notes are never renumbered automatically.

**Tools → Tag next photo** arms one still for one minute. Press it again to cancel. Wait at least four seconds after a single shot and let the camera finish writing. Check that the folder and file in playback match **Keep photo recipe** before confirming. For example, `101-0100` should show as `P1010100`. The [updated ARM test](developer/host/test_photo_note_payload.py) checks the number observed before capture and requires exactly one advance. On the same GX80 running the corrected diagnostic, the next tagged single RAW+JPEG shot matched playback. After confirmation and closing the menu, the operator checked the saved number on the Clear photo recipe row. It survived a restart and cancellation of a second tagged shot.

A confirmed note replaces one record in the ordinary CFG. Use [photo_xmp.py](developer/tools/photo_xmp.py) with copies of that CFG and the corresponding JPEG. It creates a separate `.JPG.xmp` file and rejects mismatched names or existing output. An empty LUT field means no active LUT even if the opacity control retains a value. GrainPending marks a requested level that NOVA has yet to activate in the current session. The sidecar records settings and keywords. It does not contain the colour table or apply a preset in a RAW editor.

## What goes into this fork

The target is practical GX80 still photography. Keep `main` aligned with [NOVA](https://github.com/frxncyyy/nova). Test features in `lab/gx80` and keep independent fixes small enough to review upstream. For each change, record the source or report, reproduce it, and check the existing behavior on both simulators. Features that affect a physical camera need a separate on-camera result before a release.

| Area | Evidence and next check |
| --- | --- |
| Film and LUT selection | [Favorites request](https://github.com/frxncyyy/nova/issues/23), [LUT navigation](https://github.com/frxncyyy/nova/issues/56) and [opacity after restart](https://github.com/frxncyyy/nova/issues/31) have simulator coverage. The separate request for a physical shortcut still needs button mapping tests. |
| Card paths and validation | [Card groups](https://github.com/frxncyyy/nova/issues/56), [LUT import](https://github.com/frxncyyy/nova/issues/31) and [card behavior](https://github.com/frxncyyy/nova/issues/70). Check enumeration and timing on real FAT and exFAT media. |
| Text and translations | [Menu changes](https://github.com/frxncyyy/nova/pull/29), [font paths](https://github.com/frxncyyy/nova/issues/53) and [Chinese port](https://github.com/seiry/nova-zh-cn). Verify physical readability and the language block budget before shipping new fonts. |
| Recovery | [Alternative save implementation](https://github.com/YukinoWD/nova-addFavorite/releases) and [upstream settings work](https://github.com/frxncyyy/nova/pull/49). Test interrupted saves on disposable virtual cards first. |
| Lens recognition | The open panel passed seven field checks on one GX80 running 1.3. Press **→** in Tools → Lens D13 to inspect the [last closed-menu reading](docs/gx80/lens.md#checking-background-detection). [Both field sessions](docs/gx80/lens.md#background-results-on-a-gx80) ended with zero rejections. Automatic application remains disabled. |
| Card and startup behavior | [Warm restart fixes #46 and #49](docs/gx80/restart.md) pass linked ARM tests. Physical restart and the [power-off report](https://github.com/frxncyyy/nova/issues/13) need separate checks. Compare card organization with [MajorTon23's integration](https://github.com/frxncyyy/nova/issues/74). |
| Photo quality and responsiveness | Measure time to the next shot and burst recovery for the [GX80 grain report](https://github.com/frxncyyy/nova/issues/77). Compare [JPEG playback](https://github.com/frxncyyy/nova/pull/51) on matched images before adopting a default. |

Related implementations include SYSTEM 85's [LUT favorites](https://github.com/xyztomi/system-85/pull/18), [film favorites](https://github.com/xyztomi/system-85/pull/20) and [recent films](https://github.com/xyztomi/system-85/pull/22). Settings files from other variants have not been verified for interchange.

## Validation boundary

In the [first public build check](https://github.com/lpla/nova/actions/runs/53066389361), 90 native tests passed with one optional pack test skipped, 64 ARM tests passed and six build guard tests passed. The two 1.3 links matched. The native and ARM suites share cases. The native suite includes a test that the 1.3 lens reader stays disabled with saved bindings.

The [card and recovery run](https://github.com/lpla/nova/actions/runs/53136080252) passed 125 native cases with one optional pack test skipped, 99 ARM cases and six build guard tests. The generated NLUT file has ten nonempty groups. The optional original pack has eleven. Tests calculate the expected total using the input pack plus the root and two virtual folders. Check [both memory budgets](docs/gx80/build-13.md#static-memory-with-both-menus-and-redundant-saves) when adding translations or features.

The ARM simulator runs the menu and color engine with simulated peripherals. It never boots `payload.arm`. Screenshots cannot establish JPEG color, camera timing, power use or lens compatibility. A repeatable link does not validate installation or operation on hardware. Before enabling automatic selection on a physical GX80, record model, firmware, lens model, focal range and shooting state across cold starts, zoom positions, an unassigned lens and manual overrides. Keep the zoom and prime at the same focal length for the key comparison.

## Credits and scope

The initial snapshot includes the scrolling change by [zsavajji in #44](https://github.com/frxncyyy/nova/pull/44), the camera-style submenu change by [DylanEhv in #67](https://github.com/frxncyyy/nova/pull/67) and the menu adjustment proposed by [MajorTon23 in #32](https://github.com/frxncyyy/nova/issues/32). They retain the original NOVA attribution. [#29](https://github.com/frxncyyy/nova/pull/29) and [#33](https://github.com/frxncyyy/nova/pull/33) are related designs, reviewed separately.

See [LICENSE](LICENSE) for NOVA's MIT terms with the Commons Clause and [third-party credits](developer/DEVELOPERS.md#12-licences-of-bundled-data). The simulator inputs, camera files and build outputs used during development are supplied locally.
