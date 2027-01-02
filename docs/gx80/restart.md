# Warm restart on the GX80 running 1.3

[Español](restart.es.md) · [Lab guide](../../GX80-LAB.md) · [Finder checks](finder.md)

Some memory can survive a power cycle with the battery in place. NOVA records the original bytes of its temporary changes in a journal. On its next load it tries to undo changes that still match the bytes NOVA wrote. Two independent bugs affect this process. This branch integrates Andrea Faggin's two contributions separately.

## Film changes

[PR #46](https://github.com/frxncyyy/nova/pull/46) · [Integration](https://github.com/lpla/nova/commit/954c256f1d687a58d558ee0cdda1d596f602f742)

The journal groups adjacent writes of up to eight bytes. Updating a byte within a group used to consume more space. A write fully contained in the newest overlapping entry now updates NOVA's bytes while keeping the originals. A partial overlap creates a separate entry that replays first. Capacity stays at 926 entries, with 48 reserved and 878 available for data.

With Classic Chrome at 80%, Portra 400 at 60% and Vivid at 100%, the earlier ARM image used 337, 769 and 878 entries in turn. It missed 1,891 writes and left 257 bytes different in the colour tables after replay. Ending on Classic Chrome also filled the journal, although the final result hid the problem. With the fix, twelve consecutive applications stayed at 289 entries with no missed writes. Both the descriptors and the family tables matched their original bytes after replay. The smaller C test writes just five colour blocks and stays at 199 entries after six passes.

## Panasonic settings recovery

[PR #49](https://github.com/frxncyyy/nova/pull/49) · [Integration](https://github.com/lpla/nova/commit/1331842c25923ffa617a0e76efe563ae02564987)

Files `NOVACS01.BIN` through `NOVACS10.BIN` contain camera settings. `NOVA.CFG` holds NOVA preferences. Restoring style 1 over style 2 used to add 88 journal entries and bring back style 2 at the next load. Validated restores and rollbacks now leave the journal alone. Style 1 survives replay, as does a later manual selection of style 3. File and camera state checks, custom slot opt-in and automatic reload policy remain in place.

## Reproducing the checks

From `developer/`, after [building both profiles](build-13.md), use the CI directory names below or substitute your own.

```sh
sh test/boot/journal_check.sh
for profile in first ram-a; do
  python3 host/test_restart_payload.py "out/gx80-fw13/$profile"
done
```

| ARM image | Journal | Settings | Total |
| --- | ---: | ---: | ---: |
| [Baseline](https://github.com/lpla/nova/commit/8fa065f530283a9d64a724847e385b4f104cdf12) | 2/6 | 3/7 | 5/13 |
| #46 only | 6/6 | 3/7 | 9/13 |
| #49 only | 2/6 | 7/7 | 9/13 |
| Both, separately on normal and diagnostic | 6/6 | 7/7 | 13/13 |

[Unicorn](../../developer/host/test_restart_payload.py) runs the linked ARM routines from NOVA. Memory, time, input curves, storage and Panasonic responses are synthetic. Cases include a still-running task, the journal limit, external changes, a modified file, custom mode, six optional slot blocks and rollback on a failed second validation. The boot test checks when a reload is requested. The emulator runs the restore job separately.

## First check on a GX80

With the [restart diagnostic](https://github.com/lpla/nova/commit/1331842c25923ffa617a0e76efe563ae02564987), the camera started, took the first RAW+JPEG before opening NOVA and allowed playback magnification. Classic Chrome stayed at 80% with LUT and grain off. The baseline showed no missing journal writes and no automatic reload requests. One save completed. Hardware confirmation of the #49 restore is still pending. This build predates the [release clock fix](finder.md).

## Camera test procedure

1. With a verified backup and the GX80 in P or A, note the initial colour, with LUT and grain off. Check the first JPEG before opening NOVA and record initial journal counters if available.
2. Select the three films in the same order and repeat. Compare entry and overflow counts. A real body also logs other operations. The 289 entries apply only to this fixture. Return to the original colour. Changing films can reorder Recents.
3. Close NOVA, wait for card activity to finish and switch off. Power on with the same battery and check the first JPEG and controls before opening NOVA. Stop on any warning or loss of control.
4. For #49, first note **Auto save + reload** without changing it. The camera needs a valid snapshot different from current settings to request a reload. Startup without a reload leaves the restore path untested. Reserve intentional changes for a separate test copy and preserve the owner's custom slots.

The [power-off and battery drain report #13](https://github.com/frxncyyy/nova/issues/13) needs independent measurements on the camera. These tests establish neither idle power draw nor full shutdown.
