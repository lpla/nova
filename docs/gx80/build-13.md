# Building NOVA for a GX80 running Panasonic firmware 1.3

[Guía en español](README.es.md) · [GX80 lab](../../GX80-LAB.md) · [Build script](../../developer/tools/port13/gx80_lab.py) · [CI](https://github.com/lpla/nova/actions/workflows/gx80-simulator.yml?query=branch%3Alab%2Fgx80)

This builds the **NOVA component** against the 1.3 address map. Use the result for binary comparisons. It does not rebuild Panasonic firmware, prepare an SD card or test a camera. **Keep the output off your camera.** For menus and lens recipes, run the [two simulators](../../GX80-LAB.md#run-locally) instead.

## Start with a clean clone

Choose one setup below. Use a normal user account, Git and a native terminal. A ZIP download lacks the Git history the helper uses to isolate the source tree. The default branch tracks upstream. Select the lab branch explicitly.

```sh
git clone --branch lab/gx80 --single-branch https://github.com/lpla/nova.git nova-gx80-lab
cd nova-gx80-lab/developer
git status --short --branch
git rev-parse HEAD
```

Run everything below from `developer/` in that same terminal. The helper builds the camera sources committed at `HEAD`. Commit changes on a local branch to test them. Uncommitted edits to the camera sources are excluded, even if staged. The helper itself runs from your working tree.

### macOS with Homebrew

Install the Xcode Command Line Tools if Git is missing. In a terminal with Homebrew available, run the following. Both Intel and Apple Silicon use `brew --prefix` to locate the tools. The local reference run used an Intel Mac.

```sh
brew install python@3.12 llvm lld
export PATH="$(brew --prefix llvm)/bin:$(brew --prefix lld)/bin:$PATH"
"$(brew --prefix python@3.12)/bin/python3.12" -m venv .venv
```

### Ubuntu 24.04

```sh
sudo apt-get update
sudo apt-get install -y git make python3.12-venv clang-18 llvm-18 lld-18
export PATH="/usr/lib/llvm-18/bin:$PATH"
python3.12 -m venv .venv
```

### Both platforms

Check the versions. Use LLVM's `clang`, `ld.lld`, `llvm-nm` and `llvm-objcopy` from a consistent installation. The compiler must support the ARM target. Python 3.12 and the pinned NumPy wheel are sufficient for this path. Unicorn has its own dependencies.

```sh
. .venv/bin/activate
python3 --version
clang --version
ld.lld --version
llvm-nm --version
llvm-objcopy --version
python3 -m pip install --only-binary=:all: -r requirements-fw13.txt
python3 tools/port13/test_gx80_lab.py
python3 -I tools/port13/gx80_lab.py fetch
```

`fetch` downloads six public files into `out/gx80-fw13/inputs/`. It checks every SHA-256 before replacing any cached file. Inspect the [pinned code and data](#provenance-and-trust) before building. The build rechecks the files and executes the downloaded conversion code locally. Hashes identify the reviewed versions. They do not sandbox code.

For long-term local reproducibility, keep a private copy of that `inputs/` directory with the commit ID and your report. Restore it to the same relative path in a clean clone of that revision to build without fetching again. A new clone without that cache depends on the pinned public sources remaining available.

### Build twice, then compare

The following works offline after setup. In a new shell restore the LLVM `PATH` above and reactivate the virtual environment. Each run needs a fresh name. The names `first` and `second` are examples.

```sh
python3 -I tools/port13/gx80_lab.py build first
python3 -I tools/port13/gx80_lab.py build second
cmp out/gx80-fw13/first/payload.arm out/gx80-fw13/second/payload.arm
cmp out/gx80-fw13/first/payload.sym out/gx80-fw13/second/payload.sym
cmp out/gx80-fw13/first/V13_REWRITE.tsv out/gx80-fw13/second/V13_REWRITE.tsv
cmp out/gx80-fw13/first/report.json out/gx80-fw13/second/report.json
cat out/gx80-fw13/first/report.json
git status --short
```

Expect `0 unresolved`, two equal byte counts and hashes, a silent `cmp` with exit code 0 and a clean checkout. Each successful run keeps four files under `out/gx80-fw13/<name>/`, ignored by Git.

| File | How to use it |
| --- | --- |
| `report.json` | Compare the source commit, tools, input hashes, link order, payload size, SHA-256 and remaining space in each memory region. `hardware_tested` is always false. |
| `V13_REWRITE.tsv` | Inspect each changed source location, old and new values, classification and evidence. Keep it with the report. |
| `payload.sym` | Local symbol map for the [display and webcam tests](restoration.md). Keep it with the matching build on the host. |
| `payload.arm` | Byte-for-byte copy of the linked `GX80LDR_nova.BIN` from a temporary build. The separate `NOVA.BIN` and the intermediate trees are discarded. |

## Why the inherited command can fail

[Upstream #76](https://github.com/frxncyyy/nova/issues/76) reports `mksites refused` on macOS. We reproduced it from a clean checkout. The [inherited script](../../developer/build.sh) defaults to **1.2**. Its `FW=13 ./build.sh` path first regenerates a warm-restart restoration table using [mksites.py](../../developer/tools/mksites.py). That step requires an external firmware research workspace, including the 1.2 loader image and firmware images for both versions. The script hides the underlying error. A working 1.2 build therefore says little about the 1.3 prerequisites.

There is a second, independent problem. [PR #45](https://github.com/frxncyyy/nova/pull/45) documents the address scanner treating ordinary constants as addresses, including two original words in the restoration table. A build can link and still contain incorrect data. [PR #72](https://github.com/frxncyyy/nova/pull/72) covers the table as well as a separate video change. This profile uses the broader classification correction from #45 and retains the 68-site table. It has no dependency on the video changes.

The public path here uses a **recorded conversion**. It checks the existing table and replays previously recorded answers. It cannot regenerate the table or independently verify those answers against Panasonic images. New camera addresses, patch sites and changes to the restoration logic need fresh review with the corresponding research inputs. Even an unchanged conversion inventory cannot prove that the table covers every runtime change.

## Provenance and trust

Source commits and SHA-256 values live together in [gx80_lab.py](../../developer/tools/port13/gx80_lab.py). There are no downloads from moving branch tips.

| Source | Files or contribution |
| --- | --- |
| [seiry/nova-zh-cn at c80cdba](https://github.com/seiry/nova-zh-cn/tree/c80cdba19bc047068d5206d3cdfab1420ef7e454/developer/tools/port13) and [the replay design](https://github.com/seiry/nova-zh-cn/pull/7) | `answers.py`, `v13_answers.tsv`, `extract_addrs.py`, `fwreloc.py` and `mkv13.py`. Only the conversion tools and answers are used. |
| [zsavajji/nova at 6efae47](https://github.com/zsavajji/nova/blob/6efae4729cf05d0ece42b8ecdf13c0a59dd1e936/developer/tools/port13/extract_addrs.py) | A second `extract_addrs.py` cached as `pr45.py`. The helper applies the difference against the pinned upstream scanner to seiry's version so the replay interface survives. It verifies the combined file. |
| [This branch](../../developer) | Camera source, SDK, original scanner, address and exception maps, [restoration table](../../developer/src/unhook_tab.inc), link scripts and build flags. The two maps, original scanner and table have separate hash checks. |

The build runs in a temporary directory, using `git archive` and a separate empty workspace for the replay. No local firmware data is needed. It includes the upstream test and emulator references used by the conversion. It excludes the separate `host/` programs, which are never linked into the camera component. Scanning them caused a real failure on the simulator stack address `0xfff000`.

The helper checks the converted table again and fingerprints the sorted multiset of `file, old, new, kind`. Moving a line alone is harmless. A change to a value, file, class or number of occurrences stops the build. The reference has **692 address changes, 7 encodings and 4 layout entries**, 703 in total. `0 unresolved` means the scanner's questions were answered by this dataset.

The temporary build script compiles serially and uses an explicit object order for both links. This makes failures visible and removes locale-dependent shell expansion. It uses the release compiler flags, S9 menu and generated 1.3 SDK. The helper checks both ELFs for undefined symbols, the expected library and recipe entry points, the GXLD header and size, the 1 MiB file limit and both RAM boundaries. The [linker's own assertions](../../developer/nova_payload.ld) still apply. The word `release` in compiler output names a build configuration.

## Reference result

Both platforms built [226059a](https://github.com/lpla/nova/commit/226059a605593727ed71e96d7e5aaadb9e60ea31) twice with Python 3.12. Each pair matched byte for byte. The Intel Mac result also matched the earlier [b61c5a8 lab build](https://github.com/lpla/nova/commit/b61c5a8d7aff7ad9201686c1a75fac4dcd84f208) made with local tools. To reproduce this specific source snapshot, use a separate clone and run `git switch --detach 226059a605593727ed71e96d7e5aaadb9e60ea31` before setup.

| Measurement | Intel macOS, Homebrew LLVM/LLD 23.1.8 | [Ubuntu 24.04, LLVM/LLD 18](https://github.com/lpla/nova/actions/runs/53066389361/job/164323304328) |
| --- | --- | --- |
| `payload.arm` | 627,576 bytes | 634,680 bytes |
| Separate `NOVA.BIN` in log | 626,224 bytes | 633,376 bytes |
| Payload `_end` | `0x8fb200` | `0x8fce00` |
| Space before `0x90a800` | 62,976 bytes | 55,808 bytes |
| FAR space before `0x800000` | 1,904 bytes | 1,904 bytes |

SHA-256 of `payload.arm` for each toolchain

```text
macOS   668a445b9909ca0106b338b53ca9cdc215e745a6c92abf877dfdeaa9ba8e16b3
Ubuntu  60be14531992decd558afdb04da960187d4d2a849b932425411c480fc85a1def
```

The two memory regions are independent. Watch FAR separately. Four existing unused variables produced compiler warnings (`lease_n`, `was_open`, `as_any_t` and `fn_saved_u`). A different LLVM version or source revision can produce different bytes. Compare two runs of the **same configuration** first. The upstream NOVA 1.0.0 download has different source and is unsuitable as a reference hash for this fork.

### Group index and DISP comparison

On the same Intel Mac with LLVM 23.1.8, [b880988](https://github.com/lpla/nova/commit/b8809880bc64894719aa03023ecbc55f61de045e) produced a 629,660-byte `payload.arm` with SHA-256 `28cd3d95e7880730f70a5ce5cfb255acae85de3b1f3cc0cc7f853b0228df14d1`. Two builds matched for all three files. The 703 rewrites still passed. The main margin fell by 2,048 bytes to 60,928 bytes. FAR still had 1,904 bytes free. Use the [workflow history](https://github.com/lpla/nova/actions/workflows/gx80-simulator.yml?query=branch%3Alab%2Fgx80) for later revisions and the Ubuntu toolchain.

After [A/B comparison in DISP](https://github.com/lpla/nova/commit/4ef5d66cfd18258833377b04bd4cc8ad7ea494ff), the same Mac produced a 631,716-byte `payload.arm` with SHA-256 `4f913d7decdacbea060e7cb41ccbcfc7afdc6cd2ca5af842c0c3b8bed5c4f5b9`. Both builds matched for the payload, rewrite table and report. The 703 rewrites passed with zero unresolved addresses. The main margin was 58,880 bytes and FAR had 1,904 bytes free.

### Static memory with both menus and redundant saves

The first combined link with redundant saves crossed the warm-restart journal in the PC-loaded image. Both simulator builds still worked. Leave the linker assertion at `0x90a800` in place. The classic and S9 menus already delegate to the film shelf and Live LUT screen. Removing their duplicate item trees and reducing settings row metadata lets both images fit. The tests enter both shared screens through S9. `report.json` now includes `nova_bin_end` alongside `_end` and `__far_end` in `headroom_bytes`.

The [tested source](https://github.com/lpla/nova/commit/86cb909e084c3a1c668e3b0b2e6010351fa7655e) reserves switch animations and page pointers for 64 settings rows. Build-time assertions cover the current pages, including the combined Exposure and Focus list. The separate LUT list still holds 400 rows. The smaller settings arrays make the Spanish block fit on the PC-loaded Ubuntu build as well. This was the tightest combination in the [public tests](https://github.com/lpla/nova/actions/runs/53136080252).

The local Spanish block occupies 26,100 bytes according to its language directory. Locale data shares the space up to the journal. Both link addresses already meet the 64-byte alignment requirement. The last column subtracts that block from static headroom. It is an estimate based on the same local file for both toolchains. CI runs without the optional pack.

| Toolchain | Image | File bytes | Linked end | Room to journal | After the Spanish block |
| --- | --- | ---: | --- | ---: | ---: |
| macOS, LLVM 23.1.8 | `payload.arm` | 639,888 | `0x8f6600` | 82,432 | 56,332 |
| macOS, LLVM 23.1.8 | `NOVA.BIN` | 638,536 | `0x902200` | 34,304 | 8,204 |
| Ubuntu, LLVM 18 | `payload.arm` | 647,000 | `0x8f8200` | 75,264 | 49,164 |
| Ubuntu, LLVM 18 | `NOVA.BIN` | 645,696 | `0x903c00` | 27,648 | 1,548 |

Two builds per toolchain matched byte for byte within each environment. The payload SHA-256 values were

```text
macOS   70f21367c25fbe86b9c783f7b6711925e0a3b8089df3aea14f5e07eab6fc4afd
Ubuntu  e6e1aa4b71c0ec7aa8b441e1bef2f56b8095d5fe880069bcc6d7f956234ed5d1
```

FAR has 1,904 bytes left. Treat these numbers as link and language budgets. The camera's dynamic pool, the largest available contiguous allocation and free stack depend on live usage. The simulator stubs the webcam and cannot measure those values. Compare [camera-side leases](../../developer/src/fw.c) with the [webcam source](../../developer/src/usbcam.c) before combining features. A webcam transport test should track new frames, gaps, startup and confirmed shutdown separately. The [webcam guide](../webcam.md#pauses-menus-and-battery) explains expected pauses during camera operations.

### Five still photography controls

The [generated PR 51 table](https://github.com/s3rcc/nova/blob/faaebeeffaaf10e20524cb4e6ab16aa5bb259d4a/developer/src/unhook_tab.inc) adds playback at index 67. The converter pins its full digest. [A guard test](../../developer/tools/port13/test_gx80_lab.py) independently removes just this record and checks the original 68-entry file hash. All 703 rewrites remain unchanged. The playback module uses the pinned dual-version record and checks the live instruction before enabling the option on 1.3. Byte comparisons avoid the unavailable `__aeabi_uread4` helper.

The diagnostic build hit the 8 KiB initialized data limit when the photo recipe rows were added. [5ffe54d](https://github.com/lpla/nova/commit/5ffe54dba929f38ff18a348ad566cc6aeacf6e25) puts immutable menu descriptors in read-only memory. Dynamic headers, the group picker and the selected values remain writable. Size optimizations in the 1.3 interface and playback modules leave colour, grain and webcam processing at their original optimization levels. The original linker checks remain in force.

On macOS with LLVM 23.1.8 both linked profiles used 760 of 8,192 initialized bytes. The regular payload measured 619,932 bytes. Two diagnostic builds matched across payload, symbols, report and conversion inventory. Their 629,408-byte payload had SHA-256 `3e5f2273f3f5f24897ea17ae0b6672d6311997e23f593927232a0419208eb1c1`. Room to the journal was 97,792 bytes for the payload and 49,664 bytes for `NOVA.BIN`. FAR had 1,904 bytes left. Measure dynamic memory separately on hardware.

## Optional pool monitor

The [RAM profile](ram.md) adds an opt-in `--ram` build and an eight-phase Unicorn check. Both builds now produce a symbol map for the linked tests. Ordinary builds omit the monitor. `ram_diagnostics` in each report identifies the profile. Both profiles target the same firmware map and keep the same linker assertions. See the [Spanish operator guide](ram.es.md) for what the counters mean.

## Troubleshooting

| Symptom | Next step |
| --- | --- |
| Missing `gx80_lab.py` or `requirements-fw13.txt` | Check `git branch --show-current` and `pwd`. Use `lab/gx80` and enter `developer/`. |
| `mksites refused` | You are on the inherited research path. Follow the public build above from a clean clone. Leave the restoration table intact. |
| Missing Python module, wrong linker or unsupported ARM target | Reapply the platform `PATH`, activate `.venv`, check `command -v clang` and install the pinned wheel. Changing only `CC` does not affect `build.sh`. |
| Missing input, HTTP error or unexpected SHA-256 | Run `fetch` with network access. If the origin is unavailable, an already verified cache for this revision still works. Stop on a repeated mismatch and check the commit and file. |
| `already exists` | Pick two fresh names, for example `third` and `fourth`. Keep the previous reports for comparison. |
| Stale answers, unresolved literal, changed reference, inventory or restoration table | Save stderr, compare your commit with the reference and identify the changed source. Review the conversion against authoritative inputs before changing any pins. Never force a conversion or add guessed answers. |
| Missing symbol or linker limit | Check the module list, flags and tool versions. Keep the linker assertions. A smaller output file alone does not establish RAM usage. |
| `cmp` reports a difference | Compare the two reports, then the two TSVs and the first differing offset. Check versions and object order. Reproduce in a clean clone before proposing a change. |

For a useful bug report include OS and architecture, branch and commit, the failing command, first error, tool versions and the two reports when available. Remove local paths and identifying information. Keep camera dumps, card contents and binaries private. [GitHub Actions](../../.github/workflows/gx80-simulator.yml) runs the offline guard tests, downloads the pinned inputs, builds twice and compares all three files. It prints the report and publishes no camera file.
