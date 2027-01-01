# GX80 simulator experiments

This branch builds on [NOVA 1.0.0](https://github.com/frxncyyy/nova/tree/a9cc1b0e83dbb9e46ed2e8461c1ce703b6fa3fb1) and the GX80 Lab 2.1 development snapshot. The changes here are for desktop and ARM simulator review. Keep upstream's release downloads separate from this branch.

## What to try

- In Film Simulation or Live LUT, press **F** in the browser or use the star to mark the highlighted item. Films and LUTs each have 48 slots, in the order you marked them.
- In the full Live LUT list, use **Left** and **Right** on a LUT, or swipe horizontally across its row, to jump between nonempty groups. Card LUTs come first. The cursor moves without applying a LUT. In a DISP preview the arrows still compare adjacent entries.
- Click a saved item to position the cursor. **DISP** previews the selection. **Back** restores the previous color, even with the virtual card unavailable. **SET** confirms the choice. Confirming an already active row in the normal list turns it off.
- Check the two eight-entry histories, then restart. Changing the catalog can hide a missing or ambiguous item. Its position remains reserved. File identity depends on the source and name. Replacing the content under the same name can change the resulting color.
- Switch between the simulated zoom and prime at 25 mm, edit one recipe, save it and switch back. A film selected manually after the swap wins, even if the lens changed while the menu was open. The next lens change or restart can load a saved recipe again. These are synthetic lens identities. The automatic reader for real firmware 1.3 remains disabled pending on-camera identification.

## Film by lens

The demo starts with Classic Chrome on a simulated 12–32 mm zoom and Portra 400 on a simulated 25 mm prime. Both start at 80%. The zoom stays on Chrome when you turn it to 25 mm. A match needs the model name and both ends of the focal range. Identical models share a recipe.

1. Select the prime, change strength to 70% and warmth to +1. **Recuperar receta** restores the saved settings without changing lenses. In the simulated NOVA menu use **Fine-tune → Recall lens recipe** and close the menu.
2. Make the same adjustments and choose **Guardar receta** instead. This updates one of four bindings. Switch to the zoom, back to the prime, then restart. The prime should still be at 70% and +1.
3. Try another 25 mm prime. An unassigned lens keeps the current color. An active Live LUT also blocks automatic film selection. Turn it off before recalling a film recipe.

Automatic application waits for a stable identification in P or A with the menu closed. It does not change exposure, focus or custom modes. Recall uses the same checks. A manual selection cancels a pending recall.

## Run locally

Use Python 3.12, a C compiler and Make. For the ARM simulator put LLVM Clang, LLD, llvm-nm and llvm-objcopy on PATH and install the Python requirements in a virtual environment with `python3 -m pip install -r requirements-arm.txt`. Run the following in the developer directory.

```sh
make all
python3 host/desk.py --temporary
```

The desktop and ARM simulators work from a clean checkout. They generate synthetic LUTs and use the built-in English interface when no local data is available. The recipe and menu tests exercise the same paths in both modes. The test that explicitly requires the original NOVA pack is skipped when that file is absent. The generated colors are only for checking transitions and table contents.

```sh
make test
make unicorn
make run-arm
```

For comparison with the NOVA tables and the Spanish layout, create the data directory with `mkdir -p host/data` and supply the two local files below. Git ignores both files. Keep the working tree free of real settings and card backups.

| File | Input for the test suite |
| --- | --- |
| NOVALUTS.BIN | LUT pack from the [upstream NOVA 1.0.0 release](https://github.com/frxncyyy/nova/releases/tag/v1.0.0). Run `python3 host/pack.py /path/to/release.zip` and copy `out/NOVALUTS.BIN` to `host/data/NOVALUTS.BIN`. |
| NOVALANG.BIN | Spanish lab pack. Use the existing lab input or generate it with `python3 host/spanish.py /path/to/NotoSans-Regular.ttf /path/to/NotoSansSymbols2-Regular.ttf`. |

Use Ctrl+C to stop the server. The desktop and ARM modes normally keep separate virtual cards under `out/`. For a disposable ARM session use `python3 host/desk.py --arm --temporary` after building the ARM simulator. Neither mode needs a camera connection or a Panasonic firmware image.

## What goes into this fork

The target is practical GX80 still photography. Keep `main` aligned with [NOVA](https://github.com/frxncyyy/nova). Test features in `lab/gx80` and keep independent fixes small enough to review upstream. For each change, record the source or report, reproduce it, and check the existing behavior on both simulators. Features that affect a physical camera need a separate on-camera result before a release.

| Area | Evidence and next check |
| --- | --- |
| Film and LUT selection | [Favorites request](https://github.com/frxncyyy/nova/issues/23), [LUT navigation](https://github.com/frxncyyy/nova/issues/56) and [opacity after restart](https://github.com/frxncyyy/nova/issues/31) have simulator coverage. The separate request for a physical shortcut still needs button mapping tests. |
| Lens recognition | Check repeated cold starts and the zoom and prime at the same focal length on GX80 1.3. Keep the reader disabled until the identity and shooting-state readings are reliable. |
| Card and startup behavior | Compare settings recovery and card organization with [MajorTon23's integration](https://github.com/frxncyyy/nova/issues/74). Check [warm restart](https://github.com/frxncyyy/nova/pull/46) separately from the reported [power-off problem](https://github.com/frxncyyy/nova/issues/13). |
| Photo quality and responsiveness | Measure time to the next shot and burst recovery for the [GX80 grain report](https://github.com/frxncyyy/nova/issues/77). Compare [JPEG playback](https://github.com/frxncyyy/nova/pull/51) on matched images before adopting a default. |

Related implementations include SYSTEM 85's [LUT favorites](https://github.com/xyztomi/system-85/pull/18), [film favorites](https://github.com/xyztomi/system-85/pull/20) and [recent films](https://github.com/xyztomi/system-85/pull/22). Settings files from other variants have not been verified for interchange.

## Validation boundary

The ARM simulator runs the menu and color engine with simulated peripherals. The background is synthetic. Screenshots cannot establish JPEG color, camera timing, power use or lens compatibility. A separate local link check for firmware 1.3 used extra porting tools, outside this branch. The link check does not validate installation or operation on hardware.

## Credits and scope

The initial snapshot includes the scrolling change by [zsavajji in #44](https://github.com/frxncyyy/nova/pull/44), the camera-style submenu change by [DylanEhv in #67](https://github.com/frxncyyy/nova/pull/67) and the menu adjustment proposed by [MajorTon23 in #32](https://github.com/frxncyyy/nova/issues/32). They retain the original NOVA attribution. [#29](https://github.com/frxncyyy/nova/pull/29) and [#33](https://github.com/frxncyyy/nova/pull/33) are related designs, reviewed separately.

See [LICENSE](LICENSE) for NOVA's MIT terms with the Commons Clause and [third-party credits](developer/DEVELOPERS.md#12-licences-of-bundled-data). The simulator inputs, camera files and build outputs used during development are supplied locally.
