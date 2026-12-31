#!/usr/bin/env python3
"""Pack a release's .cfw installer as the two core files of TRX64U-MultiCore.

usage: multicore_cor.py <release-tag> <installer.cfw> <out-dir>

Writes ecru.cor (XC7A50T) and ecru_100T.cor (XC7A100T): each holds that part's
FPGA bitstream and the application, both unchanged. Nothing is written unless
both files can be made. The version is <year>.<month>.<day>-<build of the day>,
so ecru-20270105-2 gives 2027.1.5-2.

The file format and the way the installer is read follow tools/cor_pack.py and
tools/cfw_core.py of https://github.com/Jondalar/TRX64U-MultiCore (GPL v3).
"""

from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import sys
import tempfile


BIT_MAGIC = bytes.fromhex("00090ff00ff00ff00ff0000001")
CFW_HEADER = b"\xde\xad\x15\x41U64MK2"
APP_ADDRESS = 0x30000
# The largest parts MultiCore loads.
MAX_BITSTREAM = 0x800000
MAX_APP = 0x400000
# FPGA name, IDCODE without its revision, file name
PARTS = (("xc7a50t", 0x0362C093, "ecru.cor"), ("xc7a100t", 0x03631093, "ecru_100T.cor"))


def release_version(tag: str) -> str:
    """The SemVer version of a release tag; a later build of a day is newer.

    Every build has its number, because SemVer ranks 2027.1.5-2 below 2027.1.5.
    MultiCore compares the number as text, so a tenth build would rank below the
    second and is refused. The registry refuses leading zeros.
    """
    match = re.fullmatch(r"ecru-([0-9]{4})([0-9]{2})([0-9]{2})(?:-([2-9]|[1-9][0-9]+))?", tag)
    if not match:
        raise ValueError(f"not a release tag: {tag!r}")
    year, month, day = (int(part) for part in match.groups()[:3])
    date(year, month, day)
    build = int(match.group(4) or 1)
    if build > 9:
        raise ValueError(f"more than 9 builds on one day: {tag!r}")
    return f"{year}.{month}.{day}-{build}"


def bitstream_at(data: bytes, pos: int):
    """(end, payload) of the .bit file at pos, or None if no header is there."""
    p = pos + len(BIT_MAGIC)
    for tag in b"abcd":
        if data[p:p + 1] != bytes([tag]) or p + 3 > len(data):
            return None
        p += 3 + struct.unpack_from(">H", data, p + 1)[0]
    if data[p:p + 1] != b"e" or p + 5 > len(data):
        return None
    start = p + 5
    end = start + struct.unpack_from(">I", data, p + 1)[0]
    if end > len(data):
        raise ValueError("the installer is cut off inside a bitstream")
    return end, data[start:end]


def registers(payload: bytes):
    """(IDCODE, AXSS) as the configuration packets write them, None if not."""
    i = payload.find(bytes.fromhex("aa995566"))
    if i < 0:
        raise ValueError("a bitstream has no sync word")
    i += 4
    idcode = axss = None
    while i + 4 <= len(payload):
        word = struct.unpack_from(">I", payload, i)[0]
        i += 4
        if word >> 29 == 1:
            op, register, count = (word >> 27) & 3, (word >> 13) & 0x3FFF, word & 0x7FF
            if op == 2 and count == 1 and i + 4 <= len(payload):
                value = struct.unpack_from(">I", payload, i)[0]
                if register == 0x0C:
                    idcode = value
                elif register == 0x0D:
                    axss = value
                elif register == 0x04 and value == 0x0D:  # DESYNC
                    break
            i += 4 * count
        elif word >> 29 == 2:
            i += 4 * (word & 0x7FFFFFF)
        else:
            break
    return idcode, axss


def read_installer(data: bytes):
    """({fpga: (bitstream file, AXSS)}, application) of a .cfw installer."""
    if not data.startswith(CFW_HEADER):
        raise ValueError("not a .cfw installer")
    found = {}
    last_end = 0
    pos = data.find(BIT_MAGIC)
    while pos >= 0:
        bitstream = bitstream_at(data, pos)
        if bitstream is None:
            pos = data.find(BIT_MAGIC, pos + 1)
            continue
        end, payload = bitstream
        idcode, axss = registers(payload)
        for fpga, part_id, _ in PARTS:
            if idcode is not None and idcode & 0x0FFFFFFF == part_id:
                if fpga in found:
                    raise ValueError(f"two bitstreams for the {fpga}")
                if end - pos > MAX_BITSTREAM or len(payload) % 4:
                    raise ValueError(f"the {fpga} bitstream has an unusable size")
                found[fpga] = (data[pos:end], axss)
        last_end = end
        pos = data.find(BIT_MAGIC, end)
    for fpga, _, _ in PARTS:
        if fpga not in found:
            raise ValueError(f"no bitstream for the {fpga}")

    # The application record follows the last bitstream, after at most 16 bytes
    # of alignment: load address, length, start address, then the application.
    apps = []
    for at in range((last_end + 3) & ~3, last_end + 17, 4):
        if at + 12 <= len(data):
            load, size, start = struct.unpack_from("<III", data, at)
            if load == start == APP_ADDRESS and 0x10000 <= size <= min(MAX_APP, len(data) - at - 12):
                apps.append(data[at + 12:at + 12 + size])
    if len(apps) != 1:
        raise ValueError(f"expected one application record behind the bitstreams, found {len(apps)}")
    return found, apps[0]


def record(kind: int, value: bytes) -> bytes:
    return struct.pack("<II", kind, len(value)) + value


def core_file(version: str, fpga: str, idcode: int, bitstream: bytes, axss, app: bytes) -> bytes:
    """One .cor: the manifest (record 1), the application (3), the bitstream (5)."""
    manifest = {
        "format": 2, "kind": "large", "origin": "foreign",
        "id": "ecru", "name": "Ecru", "version": version,
        "fpga": fpga, "idcode": f"{idcode:08x}",
        # which memory layout MultiCore uses to load the application
        "map": "gideon_bl4" if axss is None else "identity",
        "bit_size": len(bitstream), "bit_sha256": hashlib.sha256(bitstream).hexdigest(),
        "app_size": len(app), "app_load": APP_ADDRESS, "app_entry": APP_ADDRESS,
        "app_sha256": hashlib.sha256(app).hexdigest(),
    }
    text = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("ascii")
    body = record(1, text) + record(3, app) + record(5, bitstream)
    return b"TRXCOR01" + struct.pack("<I", len(body)) + body


def core_files(tag: str, installer: bytes) -> dict:
    """{file name: content} of both core files."""
    version = release_version(tag)
    bitstreams, app = read_installer(installer)
    files = {}
    for fpga, part_id, name in PARTS:
        bitstream, axss = bitstreams[fpga]
        # the IDCODE as the bitstream writes it, revision included
        idcode = registers(bitstream_at(bitstream, 0)[1])[0]
        files[name] = core_file(version, fpga, idcode, bitstream, axss, app)
    return files


def write_all(out: Path, files: dict) -> None:
    """Write every file, or none of them."""
    with tempfile.TemporaryDirectory(dir=out) as work:
        for name, content in files.items():
            (Path(work) / name).write_bytes(content)
        written = []
        try:
            for name in files:
                os.replace(Path(work) / name, out / name)
                written.append(out / name)
        except OSError:
            for path in written:
                path.unlink()
            raise


def main() -> None:
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    tag, installer, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    try:
        files = core_files(tag, installer.read_bytes())
        write_all(out, files)
    except (OSError, ValueError) as error:
        sys.exit(f"multicore_cor: {error}")
    for name, content in files.items():
        print(f"{name}: {release_version(tag)}, {len(content)} bytes")


if __name__ == "__main__":
    main()
