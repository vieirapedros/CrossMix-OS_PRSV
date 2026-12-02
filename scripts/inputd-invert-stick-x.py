#!/usr/bin/env python3
"""Mirror the horizontal (X) axis of both analog sticks in a JukaMix trimui_inputd (aarch64).

Why
---
On the Trimui Smart Pro (TG5040) the pad frame reports left/right the other way round for
both sticks: pushing left gives a positive ABS_X (0) and right gives a negative one, while
up/down and the D-pad are right. The daemon passes the value on unchanged, so every reader
of the TRIMUI Player1 device sees it reversed: the frontend and System Tools menus, the
RomM selector and every emulator. Calibration cannot fix it (the sign of the output is the
sign of raw - zero), so the sign has to change in the daemon.

What it changes
---------------
The X conversion is inlined in trimui_poll_thread_right (right stick, ABS_RX) and
trimui_poll_thread_left (left stick, ABS_X). Each has two branches: raw above zero scales
by the positive side, raw below zero by the negative side. For each branch the patch

  * swaps the subtraction operands:      raw - zero   ->  zero - raw
  * swaps the clamp limit and condition: +32760 with `le`  <->  -32760 with `ge`

so the output is exactly the negated original, clamped the same way. The magnitude (used
for the deadzone and for the change threshold) is taken with `cneg` after the clamp and is
unchanged. The Y axes, the triggers, the D-pad and the calibration reader are not touched.

Twelve 32-bit instructions change, nothing else in the file.

Usage
-----
  inputd-invert-stick-x.py --check FILE            prints original | patched | unknown
  inputd-invert-stick-x.py FILE -o OUT             writes the patched copy (FILE is not touched)

Exit status: 0 on success (also when already patched), 1 when the file is not the build
this script knows how to patch (nothing is written in that case).

Not verified on a device when written: check the sticks in the menus and in a game after
installing, and keep the original file to put back if anything else misbehaves.
"""
import argparse
import hashlib
import struct
import sys

# (address, original word, patched word, what the instruction does)
SITES = (
    # trimui_poll_thread_right, X of the right stick (ABS_RX)
    (0x403014, 0x4B050021, 0x4B0100A1, "sub w1,w1,w5 -> sub w1,w5,w1   (raw>zero branch)"),
    (0x40301C, 0x528FFF04, 0x128FFEE4, "mov w4,#32760 -> mov w4,#-32760"),
    (0x403030, 0x1A84D294, 0x1A84A294, "csel w20,w20,w4,le -> ge"),
    (0x403160, 0x4B050021, 0x4B0100A1, "sub w1,w1,w5 -> sub w1,w5,w1   (raw<zero branch)"),
    (0x403168, 0x128FFEE4, 0x528FFF04, "mov w4,#-32760 -> mov w4,#32760"),
    (0x40317C, 0x1A84A294, 0x1A84D294, "csel w20,w20,w4,ge -> le"),
    # trimui_poll_thread_left, X of the left stick (ABS_X)
    (0x4036E8, 0x4B070000, 0x4B0000E0, "sub w0,w0,w7 -> sub w0,w7,w0   (raw>zero branch)"),
    (0x4036F0, 0x528FFF04, 0x128FFEE4, "mov w4,#32760 -> mov w4,#-32760"),
    (0x403704, 0x1A84D000, 0x1A84A000, "csel w0,w0,w4,le -> ge"),
    (0x403868, 0x4B070000, 0x4B0000E0, "sub w0,w0,w7 -> sub w0,w7,w0   (raw<zero branch)"),
    (0x403870, 0x128FFEE4, 0x528FFF04, "mov w4,#-32760 -> mov w4,#32760"),
    (0x403884, 0x1A84A000, 0x1A84D000, "csel w0,w0,w4,ge -> le"),
)
# Sanity anchors: the daemon build this script was written for (tsp/tsps, FF patch applied).
KNOWN_FILE_SIZE = 41144


def load_segments(data):
    if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
        raise ValueError("not a 64-bit little-endian ELF file")
    if struct.unpack_from("<H", data, 0x12)[0] != 0xB7:
        raise ValueError("not an aarch64 ELF file")
    phoff = struct.unpack_from("<Q", data, 0x20)[0]
    phentsize, phnum = struct.unpack_from("<HH", data, 0x36)
    segs = []
    for i in range(phnum):
        ptype, _flags, off, va, _pa, filesz, _memsz, _align = struct.unpack_from(
            "<IIQQQQQQ", data, phoff + i * phentsize)
        if ptype == 1:
            segs.append((va, off, filesz))
    return segs


def file_offset(segs, addr):
    for va, off, filesz in segs:
        if va <= addr < va + filesz:
            return addr - va + off
    raise ValueError("address 0x%x is not in a loadable segment" % addr)


def classify(data):
    """Return 'original', 'patched' or 'unknown' for every site."""
    segs = load_segments(data)
    states = set()
    for addr, orig, new, _what in SITES:
        word = struct.unpack_from("<I", data, file_offset(segs, addr))[0]
        if word == orig:
            states.add("original")
        elif word == new:
            states.add("patched")
        else:
            return "unknown"
    if states == {"original"}:
        return "original"
    if states == {"patched"}:
        return "patched"
    return "unknown"


def patch(data):
    out = bytearray(data)
    segs = load_segments(data)
    for addr, orig, new, _what in SITES:
        off = file_offset(segs, addr)
        word = struct.unpack_from("<I", out, off)[0]
        if word != orig:
            raise ValueError("site 0x%x is not the expected original (0x%08x)" % (addr, word))
        struct.pack_into("<I", out, off, new)
    return bytes(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("file")
    ap.add_argument("-o", "--output", help="write the patched copy here")
    ap.add_argument("--check", action="store_true", help="only report original/patched/unknown")
    args = ap.parse_args()

    with open(args.file, "rb") as fh:
        data = fh.read()
    print("file    :", args.file)
    print("size    :", len(data), "(expected %d)" % KNOWN_FILE_SIZE if len(data) != KNOWN_FILE_SIZE else "")
    print("md5     :", hashlib.md5(data).hexdigest())
    state = classify(data)
    if args.check or not args.output:
        print(state)
        return 0 if state in ("original", "patched") else 1
    if state == "patched":
        print("already patched; nothing to write")
        with open(args.output, "wb") as fh:
            fh.write(data)
        return 0
    if state != "original":
        print("unknown build: this script does not know these bytes; nothing written", file=sys.stderr)
        return 1
    patched = patch(data)
    with open(args.output, "wb") as fh:
        fh.write(patched)
    print("patched :", args.output, "md5", hashlib.md5(patched).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
